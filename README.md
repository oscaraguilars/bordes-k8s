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
  Dockerfile     imagen bordes:1.0
scripts/
  descargar-datos.sh   baja el dataset a datos/entrada/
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

_Pendiente (Parte 2 — Roberto)._

### 5. Experimentos y análisis

_Pendiente (Parte 3 — Adrian)._

## Resultados

_Pendiente: tabla de T(p), S(p), E(p) y f por estrategia, gráficas y mosaico._

## División del trabajo

| Integrante | Parte | Rama |
|---|---|---|
| Oscar Aguilar | Datos, worker, merge y contenedor | `feature/datos-worker` |
| Roberto Lisjuan | Clúster kind, Job indexado, balanceo y prueba de fallos | `feature/cluster-job` |
| Adrian Cano | Barrido de experimentos, análisis y gráficas | `feature/experimentos-analisis` |
