---
title: "Detección de bordes por lotes con Jobs indexados en Kubernetes"
subtitle: "Proyecto de Cómputo de Alto Rendimiento - Equipo 2"
author: "Oscar Aguilar Silva, Roberto Carlos Lisjuan, Adrian Cano"
date: "Diciembre 2026"
lang: es
---

**Repositorio:** https://github.com/oscaraguilars/bordes-k8s

# 1. Objetivo

Procesar un lote de 3,929 fotos con detección de bordes usando un Job indexado de Kubernetes, donde cada pod toma una parte del lote. Después se mide cuánto mejora el tiempo al aumentar el número de pods en paralelo y se comparan tres formas de repartir las fotos.

# 2. Datos y equipo

- **Dataset:** Imagewoof, carpeta `val`. Son 3,929 fotos JPEG de 10 razas de perro, unos 394 MB. Los tamaños van de casi 0 a 8.15 megapíxeles (mediana de 0.19 MP).
- **Equipo de cómputo:** laptop con AMD Ryzen 7 5800H (8 núcleos, 16 hilos) y 26 GB de RAM, Ubuntu, con el cargador conectado.
- **Clúster:** kind con 1 control-plane y 3 workers, todos como contenedores de Docker dentro de la misma laptop. Kubernetes 1.37.

# 3. Arquitectura

1. **Datos compartidos.** La carpeta `datos/` del repositorio está montada en `/data` de los 3 workers. Las fotos están en `/data/entrada` y los resultados se escriben en `/data/salida`.
2. **Job indexado.** `completionMode: Indexed` con 16 tareas (`completions: 16`). Kubernetes crea los pods con índices del 0 al 15, con un máximo de `parallelism` pods al mismo tiempo. Cada pod pide y tiene como límite 1 CPU y de 512 MiB a 1 GiB de memoria. Con `topologySpreadConstraints` los pods se reparten entre los 3 workers, y `backoffLimitPerIndex: 1` permite reintentar un índice que falle sin afectar a los demás.
3. **Worker (`app/worker.py`).** Cada pod lista todas las fotos en el mismo orden, se queda con las que le tocan según su índice y la estrategia, y a cada foto le aplica: escala de grises, desenfoque gaussiano, filtro Sobel y umbral. Escribe `part-XXXX.csv` (una fila por foto) y `part-XXXX.json` (nodo, número de fotos y tiempos). Una foto dañada no detiene al pod.
4. **Merge (`app/merge.py`).** Une las partes en `resultados.csv` y `summary.json` (con el desbalance) y arma un mosaico con las imágenes de bordes.
5. **Barrido y análisis.** `scripts/barrido.sh` corre todas las combinaciones y guarda los tiempos; `app/analyze.py` calcula las métricas y hace las gráficas.

![Mosaico de bordes de la corrida de demostración (8 tareas, 4 en paralelo, 400 fotos)](../evidencias/05-mosaico-demo.png){width=45%}

# 4. Estrategias de reparto

- **block:** bloques seguidos de la lista ordenada. Cada índice recibe el mismo número de fotos.
- **cyclic:** la foto *i* va a la tarea *i* mod 16.
- **lpt:** las fotos se ordenan de mayor a menor tamaño de archivo y cada una se asigna a la tarea con menos bytes acumulados.

# 5. Resultados

Se corrieron 36 ejecuciones: 3 estrategias, 4 niveles de paralelismo (1, 2, 4 y 8 pods) y 3 repeticiones, siempre con 16 tareas y las 3,929 fotos. El tiempo T(p) se toma del propio Job (`completionTime - startTime`) y se reporta el promedio de las 3 repeticiones.

Métricas: S(p) = T(1) / T(p), E(p) = S(p) / p, fracción serial f = (1/S(p) - 1/p) / (1 - 1/p) y desbalance I = max(tᵢ) / promedio(tᵢ), con tᵢ el tiempo de cómputo de cada pod.

| Estrategia | p | T(p) [s] | S(p) | E(p) | f | I |
|--------------------|------|--------------|----------|----------|-----------|----------|
| block | 1 | 79.33 | 1.00 | 1.00 | - | 1.20 |
| block | 2 | 39.00 | 2.03 | 1.02 | -0.017 | 1.17 |
| block | 4 | 22.00 | 3.61 | 0.90 | 0.036 | 1.17 |
| block | 8 | 13.33 | 5.95 | 0.74 | 0.049 | 1.20 |
| cyclic | 1 | 80.33 | 1.00 | 1.00 | - | 1.13 |
| cyclic | 2 | 40.33 | 1.99 | 1.00 | 0.004 | 1.15 |
| cyclic | 4 | 21.67 | 3.71 | 0.93 | 0.026 | 1.13 |
| cyclic | 8 | 12.67 | 6.34 | 0.79 | 0.037 | 1.09 |
| lpt | 1 | 79.67 | 1.00 | 1.00 | - | 1.16 |
| lpt | 2 | 39.67 | 2.01 | 1.00 | -0.004 | 1.15 |
| lpt | 4 | 20.33 | 3.92 | 0.98 | 0.007 | 1.17 |
| lpt | 8 | 11.67 | 6.83 | 0.85 | 0.025 | 1.15 |

![Speedup por estrategia](../resultados/speedup.png){width=48%} ![Eficiencia por estrategia](../resultados/eficiencia.png){width=48%}

Con 1 pod las tres estrategias tardan lo mismo (unos 80 s), porque un solo pod hace todo el trabajo y el reparto no importa. Al subir a 8 pods, lpt es la más rápida (11.7 s, eficiencia de 0.85), luego cyclic (0.79) y al final block (0.74).

La fracción serial f sale cerca de 0 y en p = 2 un poco negativa. Esto pasa porque el tiempo del Job se mide en segundos enteros y porque casi todo el tiempo serial (el arranque de los pods) también se reparte entre los pods en paralelo (ver la pregunta 4).

# 6. Análisis del desbalance

El mismo número de fotos no es el mismo trabajo. Con block, en la corrida `block-p8-r1` cada índice recibió 245 o 246 fotos, pero entre 37.9 y 62.4 megapíxeles, así que el cómputo por pod fue de 1.54 s a 2.21 s. Los índices más lentos fueron el 10, el 13 y el 0.

Con lpt todos los índices quedaron con exactamente 25.3 MB, pero los megapíxeles siguieron variando (46.9 a 60.9), porque los bytes del JPEG no dicen exactamente cuántos píxeles hay. Aun así el rango de tiempos se cerró a 1.70 a 2.20 s, y por eso lpt fue la estrategia más rápida con 8 pods.

# 7. Prueba de fallos

Se lanzó un Job de 16 tareas donde el índice 3 sale con error en su primer intento (`FALLAR_INDICE=3`). Con `backoffLimitPerIndex: 1`, Kubernetes reintentó solo ese índice y los demás siguieron sin problema. `kubectl describe job` mostró `16 Succeeded / 1 Failed` y `Completed Indexes: 0-15`: el pod `bordes-fallos-3` quedó primero en `Error` y su reintento terminó en `Completed`. La evidencia está en `resultados/prueba-fallos.txt`.

# 8. Preguntas de análisis

**1. ¿Por qué repartir el mismo número de fotos a cada pod no garantiza que todos terminen al mismo tiempo?**

Porque las fotos no cuestan lo mismo: el tiempo de cada una depende casi por completo de sus megapíxeles. Con block, a un índice le puede tocar un grupo de fotos grandes y a otro uno de fotos chicas, porque la lista está ordenada por raza. Los índices más lentos (10, 13 y 0) tenían entre 56.7 y 62.4 MP; el más rápido (5) tenía 37.9 MP. Al índice 0 le tocó una foto de 5.95 MP. Con lpt el más lento fue el índice 3, que tenía la foto más grande del dataset (8.15 MP, 444 ms).

**2. ¿El tamaño del archivo es un buen estimador del costo de procesar una foto?**

No tanto. La correlación entre los milisegundos y los bytes del archivo es de 0.63 (R² = 0.40), mientras que con los megapíxeles es de 0.98 (R² = 0.95). El filtro Sobel recorre la imagen píxel por píxel, así que el costo depende de cuántos píxeles hay. El JPEG comprime más o menos según el contenido: una foto con mucho detalle pesa más que una lisa del mismo tamaño. Por eso lpt empareja los bytes, pero no el tiempo. Repartir por megapíxeles sería mejor.

**3. Con parallelism = 8, ¿qué pasa con E(p)? ¿Qué pasaría si se quitan los limits de CPU?**

La laptop tiene 8 núcleos y 16 hilos, así que con 8 pods todavía hay CPU para todos. Aun así la eficiencia baja a 0.74-0.85, por tres razones: con 16 tareas y 8 pods el trabajo va en dos tandas y cada una termina con su pod más lento (desbalance); cada pod tarda unos 3.4 s en arrancar, lo que pesa más contra un total de 12 a 13 s; y los 3 workers de kind comparten la misma CPU y el mismo disco. Con menos de 8 núcleos los pods tendrían que turnarse la CPU y la eficiencia bajaría mucho más.

Se corrió 3 veces block con 8 pods sin limits de CPU: 13.67 s en promedio, contra 13.33 s con limits. Prácticamente igual, porque cada pod procesa con un solo hilo y no usa más de un núcleo aunque se le quite el límite. Sin limits, en una máquina con menos núcleos los pods se pelearían por la CPU y los tiempos serían más variables.

**4. ¿Cuánto tiempo se va en arrancar pods y en listar la carpeta?**

Con 1 pod (16 pods uno tras otro), promedio de las 9 corridas:

| | Segundos | % de T(1) |
|---|---|---|
| T(1) del Job | 80 | 100 % |
| Cómputo | 24 | 30 % |
| Listar la carpeta | 0.8 | 1 % |
| Arranque de pods | 55 | 69 % |

El arranque se calcula como T(1) menos la suma de los tiempos que reporta cada pod. Son unos 3.4 s por pod: crear el pod, arrancar el contenedor y cargar Python y las librerías. Listar la carpeta cuesta unos 0.05 s por pod. Por eso el `startTime` del Job queda varios segundos antes del inicio real del cómputo, y por eso el speedup sale alto: ese arranque también se reparte entre los pods en paralelo.

**5. ¿En qué se parece un Job indexado a un arreglo de trabajos de Slurm (`--array`) y en qué se diferencia?**

Se parecen en la idea: los dos lanzan el mismo programa muchas veces y a cada copia le dan un número para que sepa qué parte le toca (`SLURM_ARRAY_TASK_ID` en Slurm, `JOB_COMPLETION_INDEX` en Kubernetes). En los dos se limita cuántas copias corren al mismo tiempo (`--array=0-15%4` contra `parallelism: 4`) y se piden recursos por tarea (`--cpus-per-task` y `--mem` contra `requests` y `limits`).

Se diferencian en que en Slurm cada tarea corre directo en el nodo con lo que tenga instalado, mientras que en Kubernetes corre en un contenedor con su propio Python y librerías. Si una tarea falla, en Slurm se queda fallada a menos que se vuelva a mandar o se use `--requeue`; en Kubernetes `backoffLimitPerIndex` reintenta solo ese índice. Slurm supone un sistema de archivos compartido ya montado; en Kubernetes hay que montarlo (hostPath en kind). Y arrancar un pod tarda más que arrancar un proceso de Slurm, como se vio en la pregunta 4.

# 9. Conclusiones

- El Job indexado reparte bien el trabajo: con 8 pods el lote completo pasa de unos 80 s a 11.7 s con lpt (speedup de 6.8).
- Repartir el mismo número de fotos no reparte el mismo trabajo. Lpt, que reparte por tamaño, fue la mejor estrategia; block, la peor.
- En este problema la mayor parte del tiempo con 1 pod es arranque de pods (69 %), no cómputo. Para tareas tan cortas, conviene que cada pod procese más fotos para que el arranque pese menos.
- Quitar los limits de CPU no cambió el tiempo, porque el worker usa un solo hilo por pod.

# 10. Cómo reproducirlo

```
scripts/descargar-datos.sh imagewoof
scripts/crear-cluster.sh
scripts/barrido.sh
```

Los pasos completos están en el `README.md` del repositorio.
