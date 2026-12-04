---
title: "Detección de bordes en un clúster k3s de varios nodos"
subtitle: "Examen de Cómputo de Alto Rendimiento - Equipo 2"
author: "Oscar Aguilar Silva, Roberto Carlos Lisjuan, Adrian Cano"
date: "Diciembre 2026"
lang: es
---

**Repositorio:** https://github.com/oscaraguilars/bordes-k8s (carpeta `examen/`)

# 1. Objetivo y ruta

Se repite el proyecto de detección de bordes (imagewoof, 3,929 fotos, Job indexado de 16 tareas) en un clúster k3s de 3 nodos, en lugar de kind dentro de una sola laptop, para responder con datos qué cambia en el rendimiento.

Se eligió la **Ruta A (laptops)**. La laptop de Oscar no aguanta k3s y la de Roberto no se pudo conectar porque no había cable de red ni una red común entre las laptops. Por eso los dos workers son **máquinas virtuales dentro de la laptop del líder**. Son 3 nodos de Kubernetes distintos, con su propio sistema operativo, su propia IP y su propia red de pods, pero comparten el mismo procesador, la misma RAM y el mismo disco. Esto es lo más importante para entender los resultados.

| Nodo | Qué es | Rol | CPU / RAM | IP |
|---|---|---|---|---|
| `bordes-lider` | Laptop Legion 5 Pro (Ryzen 7 5800H) | k3s server + NFS | 8 núcleos / 16 hilos, 26 GB | 192.168.122.1 |
| `bordes-w1` | VM Ubuntu 24.04 (KVM) | k3s agent | 4 vCPU, 6 GB | 192.168.122.82 |
| `bordes-w2` | VM Ubuntu 24.04 (KVM) | k3s agent | 4 vCPU, 6 GB | 192.168.122.81 |

# 2. Arquitectura

- **Clúster:** k3s v1.37.2. El líder se instala con `examen/scripts/instalar-lider.sh` y cada worker con `instalar-worker.sh`, que primero prueba montar el NFS a mano y luego se une con el token del líder.
- **Imagen:** GitHub Actions construye `ghcr.io/oscaraguilars/bordes:1.0` para amd64 y arm64 (QEMU + buildx) y la publica en GHCR como paquete público. Cada nodo la descarga la primera vez (`imagePullPolicy: IfNotPresent`); en kind se cargaba con `kind load`.
- **Datos:** el líder comparte `/srv/datos` por NFS. Un PersistentVolume y un PVC `bordes-datos` (`ReadWriteMany`, sin storage class, `Retain`) lo montan en `/data` de cada pod, en cualquier nodo. Las fotos se leen y los `part-XXXX` se escriben en el mismo lugar, así que `merge.py` no cambia.
- **Job:** el mismo Job indexado del proyecto, con la imagen de GHCR, el PVC, `topologySpreadConstraints` para repartir los pods entre nodos y un `podFailurePolicy` que ignora la condición `DisruptionTarget`, para que drenar un nodo no gaste el reintento de `backoffLimitPerIndex`.

**Demo** (8 tareas, 4 en paralelo, 400 fotos): el Job terminó en 10 s con pods en los 3 nodos (4 en el líder, 2 en cada VM) y se generó el mosaico (evidencias 07 a 09).

# 3. Experimentos

- **Barrido:** block y lpt, 16 tareas, parallelism 1, 2, 4, 8 y 16, 3 repeticiones (30 corridas). Se agregó p = 16 porque es el total de hilos físicos de la laptop; los 24 vCPU que reporta el clúster (16 + 4 + 4) no son núcleos reales extra. Corrido con cargador conectado.
- **Arranque:** se borró la imagen en un worker y se midió cuánto tarda un pod desde que se crea hasta que arranca, sin y con la imagen.
- **Por pod:** `examen/analisis/por_pod.py` lee los `part-XXXX.json` del NFS y saca el cómputo y el listado promedio por tarea en cada p.

# 4. Resultados: kind contra el clúster

Promedio de 3 repeticiones. kind es el barrido del proyecto (misma laptop, mismo dataset).

| p | kind block T / E | kind lpt T / E | clúster block T / E | clúster lpt T / E |
|---|---|---|---|---|
| 1 | 79.3 s / 1.00 | 79.7 s / 1.00 | 81.3 s / 1.00 | 81.7 s / 1.00 |
| 2 | 39.0 s / 1.02 | 39.7 s / 1.00 | 41.0 s / 0.99 | 40.3 s / 1.01 |
| 4 | 22.0 s / 0.90 | 20.3 s / 0.98 | 21.7 s / 0.94 | 21.7 s / 0.94 |
| 8 | 13.3 s / 0.74 | 11.7 s / 0.85 | 13.0 s / 0.78 | 12.7 s / 0.81 |
| 16 | - | - | 10.0 s / 0.51 | 9.3 s / 0.55 |

Speedup con 8 pods: kind 5.95 (block) y 6.83 (lpt); clúster 6.26 (block) y 6.45 (lpt). Con 16 pods el clúster llega a 8.1 (block) y 8.8 (lpt).

![T(p), S(p) y E(p) de kind y del clúster en la misma figura](../resultados/kind-vs-cluster.png){width=100%}

**Arranque de un pod:**

| Nodo | Sin imagen | Con imagen |
|---|---|---|
| bordes-w1 | 12 s (descarga de 74 MB en 9.1 s) | 1 s |
| bordes-w2 | 8 s (descarga en 7.6 s) | 1 s |

**Tiempo por tarea al subir p** (promedio de las 96 tareas de cada p):

| p | 1 | 2 | 4 | 8 | 16 |
|---|---|---|---|---|---|
| Cómputo por tarea | 1.51 s | 1.67 s | 1.88 s | 2.55 s | 3.53 s |
| Listar la carpeta por NFS | 0.20 s | 0.21 s | 0.23 s | 0.27 s | 0.75 s |

# 5. Análisis

**¿Escala mejor o peor el clúster real?** Prácticamente igual que kind, y eso se explica porque en los dos casos el hardware es el mismo: una laptop de 8 núcleos. Hasta p = 8 las curvas casi se enciman. Con block, el clúster sale un poco mejor (E(8) = 0.78 contra 0.74); con lpt, un poco peor (0.81 contra 0.85). Las diferencias son de 1 s o menos, y los tiempos se miden en segundos enteros, así que están dentro del ruido. El clúster sí agrega costos que kind no tenía, pero son pequeños comparados con el total:

- **Más núcleos totales:** no hubo. Las VMs usan los mismos 16 hilos que el líder. Con 3 laptops separadas sí habría más núcleos, y ahí el clúster le ganaría a kind con p alto.
- **Latencia de red:** la red es un puente virtual dentro de la laptop, sin latencia real. Además, los pods no se comunican entre sí; solo hablan con el NFS.
- **NFS en vez de disco local:** listar la carpeta tarda 0.20 s por tarea con p = 1 y 0.75 s con p = 16, porque los 16 pods le piden el listado al mismo servidor a la vez. Oscar midió que leer las fotos por NFS es unas 4 veces más lento que del disco local (53 contra 228 MB/s). Es una parte chica del tiempo, pero es la que más crece al subir p.
- **Descarga de la imagen:** la primera vez cuesta de 8 a 12 s por nodo, contra 1 s con la imagen ya descargada. Se paga solo una vez por nodo, por eso no aparece en el barrido (las imágenes ya estaban en caché). En un Job corto como este, si un pod cae en un nodo nuevo, la descarga puede tardar más que su trabajo.

**¿Cuántas fotos por segundo procesa el clúster?** Con 1 pod, unas **48 fotos/s** (3,929 en 81 s). Con 8 pods, unas **310 fotos/s** (lpt), y con 16 pods, unas **421 fotos/s** (lpt, 9.3 s), que es lo máximo medido.

**¿Dónde está el cuello de botella?** En la **CPU**, que es la misma para los 3 nodos. Con p = 1, una tarea tarda 1.51 s en procesar sus fotos; con p = 16, la misma tarea tarda 3.53 s, 2.3 veces más, aunque cada pod tiene su CPU reservada (`requests: 1`). Esto pasa porque 16 pods corren sobre 8 núcleos físicos: dos hilos del mismo núcleo no rinden el doble. En las VMs la tarea tarda un poco más que en el líder (3.8 contra 3.2 s con p = 16) por la virtualización. El segundo factor es el **arranque de los pods**: con p = 1, de los 81 s solo unos 24 s son cómputo (16 × 1.5 s) y unos 3 s son listar; el resto, cerca de 3.4 s por pod, es crear el contenedor, montar el NFS e iniciar Python. Con p = 16 todo va en una sola tanda y el Job dura lo que su pod más lento: unos 3 a 4 s de arranque, más 0.75 s de listado, más 3.5 a 4.5 s de cómputo, unos 9 a 10 s. La **red** no es el límite, porque es virtual. El **disco del líder** (NFS) empieza a notarse en el listado con p = 16, pero sigue siendo menos de 1 s por tarea.

**Estrategias:** lpt fue igual o un poco mejor que block en todos los p (9.3 contra 10.0 s con p = 16), pero la diferencia es menor que en kind. En el clúster el desbalance medido es parecido para las dos (1.14 a 1.21), porque cuando los pods se pelean la CPU, la variación del tiempo depende más de dónde cae cada pod que de cómo se repartieron las fotos.

**Ruta B:** no aplica; no se usaron recursos de nube.

# 6. Prueba de fallo: drenar un nodo

`examen/scripts/prueba-drain.sh bordes-w1` lanza un Job de 8 tareas (4 en paralelo, todas las fotos, guardando bordes) y, en cuanto hay un pod corriendo en `bordes-w1`, ejecuta `kubectl drain bordes-w1 --ignore-daemonsets --delete-emptydir-data --grace-period=1` (evidencia 11).

El índice 1 corría en `bordes-w1`. El drain marcó el nodo como no programable (`cordon`) y desalojó ese pod. Como el pod se borró por un desalojo, Kubernetes le puso la condición `DisruptionTarget`; el `podFailurePolicy` del Job la ignora, así que no se gastó el reintento del índice. El controlador del Job vio que al índice 1 le faltaba un pod y creó uno nuevo, que el scheduler mandó a `bordes-lider` porque `bordes-w1` ya no aceptaba pods. Las fotos y los resultados están en el NFS del líder, así que el pod nuevo encontró lo mismo. El Job terminó con los 8 índices completos y 0 fallos, y al final se regresó el nodo con `kubectl uncordon`.

Se usa `--grace-period=1` porque cada tarea dura pocos segundos: con el periodo normal de 30 s, el pod alcanza a terminar en el nodo drenado y no se ve la reasignación.

Si se apagara el líder, se caerían el control-plane y el NFS al mismo tiempo: es el punto único de falla de esta arquitectura.

# 7. Conclusiones

- El Job indexado funcionó igual en un clúster de 3 nodos que en kind: la imagen se descarga de GHCR, los datos se comparten por NFS y los pods se reparten entre los nodos.
- El clúster escaló prácticamente igual que kind porque usa el mismo procesador. El límite es la CPU de la laptop (el cómputo por tarea se duplica con 16 pods) y el arranque de cada pod.
- Los costos propios de un clúster real se midieron: la primera descarga de la imagen (8 a 12 s por nodo) y el NFS, cuyo listado pasa de 0.20 a 0.75 s por tarea con 16 pods. Con máquinas físicas separadas habría más núcleos y estos costos de red pesarían más.
- Drenar un nodo a mitad del Job no lo rompe: los índices de ese nodo se vuelven a crear en otro y el Job termina sin fallos.
