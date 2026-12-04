# Detección de bordes por lotes con Jobs indexados en Kubernetes

Proyecto final de Cómputo de Alto Rendimiento (HPC) — Equipo 2: Oscar Aguilar, Roberto Lisjuan y Adrian Cano.

Un Job indexado de Kubernetes reparte miles de fotos entre varios pods. Cada pod procesa solo las fotos que le tocan según su índice y les aplica detección de bordes. Después se mide cuánto mejora el tiempo al aumentar el número de pods en paralelo y con distintas formas de repartir el trabajo.

## Dataset

**Imagewoof** (carpeta `val`): 3,929 fotos JPEG de 10 razas de perro de ImageNet, unos 394 MB.

Las fotos tienen tamaños distintos, así que darle el mismo número de fotos a cada pod no significa darle el mismo trabajo.

Las fotos **no se suben al repositorio**: se descargan con el script.

## Requisitos

| Componente | Versión mínima | Para qué |
|---|---|---|
| Docker | 24 | Construir la imagen y alojar los nodos de kind |
| kind | 0.23 | Clúster local de 1 control-plane + 3 workers |
| kubectl | 1.33 | Aplicar los manifiestos y ver el estado del Job |
| Python | 3.10 | numpy, pillow y matplotlib para probar en local y graficar |
| curl, tar, envsubst | — | Descargar el dataset y llenar las plantillas YAML |

Equipo recomendado: 4 núcleos, 8 GB de RAM y 4 GB libres en disco.

## Estructura

```
app/
  reparto.py     elige qué fotos le tocan a cada índice (block, cyclic, lpt)
  worker.py      procesa las fotos de un índice y escribe part-XXXX.csv/json
  merge.py       une las partes en resultados.csv y summary.json y arma el mosaico
  analyze.py     speedup, eficiencia, fracción serial, desbalance y sus gráficas
  desglose.py    de dónde sale el tiempo del Job y cuánto tardó cada tarea
  pregunta2.py   bytes vs. megapíxeles como estimador del costo de una foto
  Dockerfile     imagen bordes:1.0
scripts/
  descargar-datos.sh   baja el dataset a datos/entrada/
  crear-cluster.sh     clúster kind con 3 workers
  correr-job.sh        lanza un Job indexado y mide cuánto tarda
  barrido.sh           las 36 corridas del experimento
  prueba-fallos.sh     hace fallar un índice para ver el reintento
  gantt.py             línea de tiempo de un Job (qué pod corrió dónde y cuándo)
k8s/             plantillas del clúster kind y del Job
resultados/      tiempos, resumen y gráficas
examen/          el mismo proyecto en un clúster k3s de 3 nodos
datos/           (no se sube) fotos de entrada y resultados
```

## Cómo funciona

Cada pod hace lo mismo:

1. Lista todas las fotos de `/data/entrada` en el mismo orden.
2. Se queda solo con las suyas según su índice (`JOB_COMPLETION_INDEX`) y la estrategia de reparto.
3. A cada foto le aplica: escala de grises → desenfoque gaussiano → filtro Sobel → umbral.
4. Escribe `part-XXXX.csv` (una fila por foto: tamaño, ancho, alto, milisegundos y proporción de bordes) y `part-XXXX.json` (nodo, número de fotos, errores y tiempos).

Una foto dañada no detiene al pod: se cuenta como error y se sigue con la siguiente.

Al final, `merge.py` une todas las partes y calcula el desbalance de carga:

I = max(tᵢ) / promedio(tᵢ)

Un valor cercano a 1 indica que el trabajo quedó parejo entre los pods.

### Variables de entorno del worker

| Variable | Valor por defecto | Para qué |
|---|---|---|
| `JOB_COMPLETION_INDEX` | 0 | Índice del pod (lo pone Kubernetes) |
| `TOTAL_TAREAS` | 1 | Número total de tareas del Job (16) |
| `ESTRATEGIA` | block | `block`, `cyclic` o `lpt` |
| `MAX_FOTOS` | 0 | 0 = todas; 400 para la demostración |
| `GUARDAR_BORDES` | 0 | 1 = guarda las imágenes de bordes |
| `CORRIDA` | prueba | Nombre de la carpeta de salida |
| `FALLAR_INDICE` | -1 | Índice que falla a propósito en su primer intento |
| `ENTRADA` | /data/entrada | Carpeta de las fotos |
| `SALIDA` | /data/salida | Carpeta de los resultados |

## Cómo reproducirlo

### 1. Descargar el dataset

```bash
scripts/descargar-datos.sh imagewoof
```

Deja las fotos en `datos/entrada/` y guarda en `datos/dataset.env` cuántas son.

### 2. Probar en local sin Kubernetes

Se simulan 4 índices con un ciclo en la terminal:

```bash
python3 -m venv venv
source venv/bin/activate
pip install numpy pillow matplotlib

for i in 0 1 2 3; do
  JOB_COMPLETION_INDEX=$i TOTAL_TAREAS=4 MAX_FOTOS=40 GUARDAR_BORDES=1 \
  ENTRADA=datos/entrada SALIDA=datos/salida python app/worker.py
done

python app/merge.py datos/salida/prueba
```

Los resultados quedan en `datos/salida/prueba/`: `resultados.csv`, `summary.json` y `mosaico.png`.

### 3. Construir la imagen

```bash
docker build -t bordes:1.0 app/
```

### 4. Clúster kind y Job indexado

_#### Requisitos previos (`kind` y `kubectl`)

En Linux (x86_64):

```bash
# Instalar kind
curl -Lo ./kind https://kind.sigs.k8s.io/dl/v0.24.0/kind-linux-amd64
chmod +x ./kind && sudo mv ./kind /usr/local/bin/kind

# Instalar kubectl
curl -LO "https://dl.k8s.io/release/$(curl -L -s https://dl.k8s.io/release/stable.txt)/bin/linux/amd64/kubectl"
chmod +x ./kubectl && sudo mv ./kubectl /usr/local/bin/kubectl
```

#### Creación del clúster y ejecución de pruebas

1. **Levantar el clúster local (`1 control-plane + 3 workers`) y cargar la imagen Docker:**
   ```bash
   scripts/crear-cluster.sh
   ```

2. **Ejecutar una corrida de demostración (8 tareas, 4 pods en paralelo, 400 fotos):**
   ```bash
   scripts/correr-job.sh block 4 demo 400 1 8
   kubectl get pods -o wide
   python3 app/merge.py datos/salida/demo
   ```

3. **Ejecutar la prueba de tolerancia a fallos (fallo inyectado en el índice 3):**
   ```bash
   scripts/prueba-fallos.sh
   ```

#### Anatomía del Job indexado (`k8s/job.yaml.tpl`)

- **`completionMode: Indexed`:** Asigna un índice único (`0` a `completions - 1`) a cada pod mediante la variable `JOB_COMPLETION_INDEX`, permitiendo que cada trabajador calcule qué subconjunto de fotos le corresponde sin coordinarse por red.
- **`completions`:** Número total de tareas independientes en las que se divide el procesamiento completo del dataset (16 en las pruebas de rendimiento).
- **`parallelism`:** Cantidad máxima de pods ejecutándose al mismo tiempo en el clúster (`1`, `2`, `4` u `8` para medir el speedup).
- **`backoffLimitPerIndex`:** Número de reintentos permitidos por cada índice de forma aislada (`1`). Si un pod falla, Kubernetes solo relanza ese índice sin reiniciar los demás.
- **`requests` y `limits`:** Garantizan recursos mínimos de CPU y memoria para que el planificador coloque los pods correctamente y evitan que un pod acapare toda la RAM del nodo al procesar imágenes.
- **`topologySpreadConstraints`:** Distribuye los pods equitativamente entre los 3 nodos `worker` de `kind` para aprovechar los núcleos físicos disponibles y evitar saturar un solo nodo.._

### 5. Experimentos y análisis

```bash
scripts/barrido.sh                           # 3 estrategias x p = 1, 2, 4, 8 x 3 repeticiones -> resultados/tiempos.csv
python app/analyze.py                        # resumen.csv + speedup, eficiencia, tiempos y desbalance
python app/desglose.py                       # desglose-t1.png y tareas-p8.png (usa datos/salida/)
python app/pregunta2.py datos/salida/completo/resultados.csv   # ms_vs_bytes.png y ms_vs_megapixeles.png
scripts/correr-job.sh block 4 gantt-p4 0 0 16 && python scripts/gantt.py bordes-gantt-p4 resultados/gantt-p4.png
scripts/prueba-fallos.sh && python scripts/gantt.py bordes-fallos resultados/gantt-fallos.png
```

Las gráficas necesitan `matplotlib` y `pillow` (`pip install matplotlib pillow`). El barrido se corrió con el cargador conectado: en batería la CPU baja de frecuencia y los tiempos no son comparables.

## Resultados

Promedio de 3 repeticiones, 3,929 fotos, 16 tareas (`resultados/resumen.csv`). El análisis completo está en `reporte/reporte.docx`.

| p | block T / E | cyclic T / E | lpt T / E |
|---|---|---|---|
| 1 | 79.3 s / 1.00 | 80.3 s / 1.00 | 79.7 s / 1.00 |
| 2 | 39.0 s / 1.02 | 40.3 s / 1.00 | 39.7 s / 1.00 |
| 4 | 22.0 s / 0.90 | 21.7 s / 0.93 | 20.3 s / 0.98 |
| 8 | 13.3 s / 0.74 | 12.7 s / 0.79 | 11.7 s / 0.85 |

**Speedup y eficiencia.** Con 8 pods, lpt es la más rápida (speedup 6.8) y block la más lenta (6.0). Ninguna llega a la línea ideal.

![Speedup](resultados/speedup.png)
![Eficiencia](resultados/eficiencia.png)

**Tiempo y desbalance por estrategia.** El desbalance es cuánto tarda la tarea más lenta contra el promedio (1.0 = todas iguales).

![Tiempos](resultados/tiempos.png)
![Desbalance](resultados/desbalance.png)

**¿A dónde se va el tiempo?** Con 1 pod, solo el 30 % de T(1) es procesar fotos; casi el 70 % es arrancar los 16 pods uno tras otro (unos 3.4 s cada uno). Por eso la eficiencia baja al subir p: ese costo no se reparte igual que el trabajo.

![Desglose de T(1)](resultados/desglose-t1.png)

**Cada tarea con 8 pods.** El Job termina cuando acaba la tarea más lenta (en rojo).

![Tareas con 8 pods](resultados/tareas-p8.png)

**Línea de tiempo de un Job.** Con 4 pods a la vez, las 16 tareas van en 4 tandas; entre tanda y tanda hay unos 2 s en que Kubernetes detecta que un pod terminó y crea el siguiente.

![Gantt con 4 pods](resultados/gantt-p4.png)

**Prueba de fallos.** El índice 3 falla a propósito; `backoffLimitPerIndex` lo reintenta solo a él y el Job termina con los 16 índices (`resultados/prueba-fallos.txt`).

![Gantt de la prueba de fallos](resultados/gantt-fallos.png)

**Pregunta 2.** Los megapíxeles predicen el tiempo de una foto mucho mejor (r = 0.975) que el tamaño del archivo (r = 0.632).

![ms vs megapíxeles](resultados/ms_vs_megapixeles.png)

**Mosaico de la demo** (8 tareas, 4 en paralelo, 400 fotos): `evidencias/05-mosaico-demo.png`.

## División del trabajo

| Integrante | Parte | Rama |
|---|---|---|
| Oscar Aguilar | Datos, worker, merge y contenedor | `feature/datos-worker` |
| Roberto Lisjuan | Clúster kind, Job indexado, balanceo y prueba de fallos | `feature/cluster-job` |
| Adrian Cano | Barrido de experimentos, análisis y gráficas | `feature/experimentos-analisis` |
