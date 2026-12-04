# Examen: detección de bordes en un clúster real (Ruta A: laptops)

El mismo proyecto de `app/`, con el mismo dataset (imagewoof, 3,929 fotos), pero en un clúster k3s de varias máquinas en lugar de kind dentro de una sola laptop. La pregunta central es qué cambia en el rendimiento cuando los pods corren en máquinas distintas de verdad.

## Máquinas

| Nodo | Máquina | Rol | CPU | RAM | Sistema |
|---|---|---|---|---|---|
| `bordes-lider` | Laptop de Adrian (Lenovo Legion 5 Pro) | k3s server + servidor NFS | AMD Ryzen 7 5800H, 16 hilos | 26 GB | Ubuntu 26.04 |
| `bordes-w1` | VM en la laptop de Adrian | k3s agent | 4 vCPU | 6 GB | Ubuntu 24.04 |
| `bordes-w2` | VM en la laptop de Adrian (la maneja Oscar) | k3s agent | 4 vCPU | 6 GB | Ubuntu 24.04 |

> Los dos workers son máquinas virtuales (KVM/libvirt) dentro de la laptop del líder. La laptop de Oscar no aguanta k3s, y la de Roberto no se pudo conectar porque no había cable de red ni red común entre las laptops. Por eso los 3 nodos comparten los mismos 16 hilos físicos, la misma RAM y el mismo disco. Son 3 sistemas operativos y 3 nodos de Kubernetes distintos, con su propia red de pods, pero no 3 máquinas físicas; esto se toma en cuenta en el análisis.

## Red

Los nodos se comunican por la red virtual de libvirt (`virbr0`, 192.168.122.0/24). El líder es la propia laptop, que tiene la IP .1 de esa red.

```
Laptop de Adrian (Ryzen 7 5800H, 16 hilos, 26 GB)
│
├── bordes-lider   192.168.122.1    k3s server + NFS /srv/datos   (la laptop misma)
│        │
│     virbr0  (puente virtual 192.168.122.0/24)
│        ├── bordes-w1  192.168.122.82   VM, k3s agent, 4 vCPU, 6 GB
│        └── bordes-w2  192.168.122.81   VM, k3s agent, 4 vCPU, 6 GB
│
└── Red de pods (flannel VXLAN): lider 10.42.0.0/24, w2 10.42.1.0/24, w1 10.42.2.0/24
```

Para usar laptops separadas, se instala el líder con la IP de la red compartida (hotspot o router) en lugar de 192.168.122.1, y los workers se unen a esa IP; los scripts son los mismos.

Puertos abiertos entre nodos: 6443/TCP (API), 10250/TCP (kubelet), 8472/UDP (red de pods), 2049/TCP (NFS hacia el líder).

## Cómo reproducirlo

### 1. Líder (k3s server + NFS)

```bash
sudo examen/scripts/instalar-lider.sh <IP_DEL_LIDER> <RED>/24
cp -r datos/entrada/. /srv/datos/entrada/     # o descargar el dataset directo ahí
export KUBECONFIG=~/.kube/k3s.yaml
```

El script instala el servidor NFS (comparte `/srv/datos` solo con esa red), abre los puertos en ufw e instala k3s con el nombre `bordes-lider`. El token para unir workers queda en `~/.kube/k3s-token`.

> Si sale "Too many open files", subir el límite de inotify:
> `sudo sysctl -w fs.inotify.max_user_instances=512` y `sudo sysctl -w fs.inotify.max_user_watches=524288`.

### 2. Workers

```bash
sudo examen/scripts/instalar-worker.sh <IP_DEL_LIDER> <TOKEN> bordes-w1
```

Instala el cliente NFS, prueba montar `/srv/datos` a mano y une el nodo con k3s. Si el internet es lento, copiar antes el binario del líder a `/usr/local/bin/k3s` y el script ya no lo descarga.

En este examen los workers son VMs de Ubuntu 24.04 creadas con `virt-install` (imagen cloud de Ubuntu, 4 vCPU, 6 GB) con IP fija en la red `default` de libvirt. Dentro de cada VM se corrió el mismo `instalar-worker.sh` con `IP_DEL_LIDER=192.168.122.1`.

### 3. Imagen y volumen compartido

#### Imagen en GHCR (multiplataforma)

La imagen se construye y se publica sola con GitHub Actions (`.github/workflows/imagen.yml`).
Cada push que cambia `app/` (o el workflow) en `main`, `develop` o `feature/examen-imagen`
corre el workflow en los servidores de GitHub. También se puede lanzar a mano desde la pestaña Actions.

Pasos del workflow:
1. `actions/checkout`: baja el código del repo.
2. `docker/setup-qemu-action`: instala QEMU, que emula otros procesadores. Así una máquina amd64 puede construir la versión arm64.
3. `docker/setup-buildx-action`: activa buildx, que construye varias plataformas en una sola corrida.
4. `docker/login-action`: entra a `ghcr.io` con el `GITHUB_TOKEN` del propio repo (por eso el permiso `packages: write`).
5. `docker/build-push-action`: construye `app/` para `linux/amd64,linux/arm64` y sube `ghcr.io/oscaraguilars/bordes:1.0`.

Se publica para las dos arquitecturas porque los nodos del clúster pueden ser laptops x86 (amd64) o equipos ARM (Raspberry Pi, Mac con Apple Silicon).
GHCR guarda las dos versiones bajo la misma etiqueta y cada nodo descarga la que le corresponde.

**Hacer público el paquete** (si no, los nodos necesitan credenciales para descargarla):
en GitHub, perfil → *Packages* → `bordes` → *Package settings* → *Change visibility* → *Public*.

#### Volumen compartido por NFS

El líder comparte `/srv/datos` por NFS (`entrada/` con las fotos y `salida/` para los resultados).
`examen/k8s/pv-pvc.yaml.tpl` crea un PersistentVolume y un PersistentVolumeClaim llamados `bordes-datos`, que apuntan a ese NFS.
Los pods lo montan en `/data`, sin importar en qué nodo corran.

Se aplica desde el líder, poniendo su IP:

    IP_LIDER=<ip> envsubst < examen/k8s/pv-pvc.yaml.tpl | kubectl apply -f -
    kubectl get pv,pvc          # los dos deben quedar en STATUS Bound

- **`ReadWriteMany`:** los pods de los 3 nodos leen las fotos y escriben su `part-XXXX` al mismo tiempo. Un disco normal (`ReadWriteOnce`) solo se puede montar en un nodo.
- **`storageClassName: ""`:** sin clase, k3s no usa su provisionador `local-path`, que crearía una carpeta vacía en un solo nodo. Así el PVC se une al PV de NFS que hicimos (`volumeName: bordes-datos`).
- **`persistentVolumeReclaimPolicy: Retain`:** si se borra el PVC, las fotos y los resultados no se borran del NFS.

Evidencias (en `examen/evidencias/`): `04-pv-pvc` (PV y PVC en Bound), `05-imagen-ghcr` (paquete público, amd64 y arm64) y `06-actions` (workflow en verde).

### 4. Job en el clúster

#### Plantilla del Job (`examen/k8s/job.yaml.tpl`)

Respecto a la plantilla del proyecto en `kind`, se realizaron tres ajustes para el clúster real `k3s`:

- **Imagen remota:** se usa `ghcr.io/oscaraguilars/bordes:1.0` con `imagePullPolicy: IfNotPresent` para que cada nodo descargue la imagen desde GHCR y la reutilice en caché.
- **Almacenamiento compartido (NFS):** se reemplazó `hostPath` por un `persistentVolumeClaim` apuntando a `bordes-datos` (`ReadWriteMany`), permitiendo que los pods en distintas máquinas lean las mismas fotos y escriban sus resultados en `/srv/datos`.
- **Tolerancia a desalojos (`podFailurePolicy`):** se agregó una regla con `action: Ignore` para la condición `DisruptionTarget`, evitando que un `kubectl drain` gaste el reintento configurado en `backoffLimitPerIndex: 1`.
- Se mantienen `completionMode: Indexed`, `requests/limits` (1 CPU, 512Mi–1Gi), `runAsUser: 1000` y `topologySpreadConstraints` para repartir los pods entre todos los nodos.

#### Demo en el clúster (8 tareas, 4 en paralelo, 400 fotos)

```bash
export KUBECONFIG=~/.kube/k3s.yaml
PLANTILLA=examen/k8s/job.yaml.tpl DATOS=/srv/datos scripts/correr-job.sh block 4 demo 400 1 8
kubectl get pods -l job-name=bordes-demo -o wide
```

#### Prueba de drenar un nodo (`drain`)

```bash
examen/scripts/prueba-drain.sh bordes-w1
```

El script lanza un Job con todas las fotos en 8 tareas, 4 en paralelo y guardando las imágenes de bordes, para que cada tarea dure lo suficiente (con 16 tareas sin guardar, una tarea dura menos de 2 s y termina antes de que llegue el drain). Espera a que haya pods activos en el nodo indicado, ejecuta `kubectl drain` con `--grace-period=1` (con el periodo normal de 30 s los pods alcanzan a terminar en el mismo nodo y no se ve la reasignación), verifica que los índices desalojados se recreen en los nodos sanos hasta completar el Job y finalmente rehabilita el nodo con `kubectl uncordon`. La evidencia se guarda en `examen/resultados/prueba-drain.txt`.

### 5. Experimentos

```bash
PARALELISMOS="1 2 4 8 16" examen/scripts/barrido-cluster.sh   # block y lpt, 3 repeticiones
examen/scripts/medir-arranque.sh bordes-w2 sin-imagen   # después de borrar la imagen en ese nodo
examen/scripts/medir-arranque.sh bordes-w2 con-imagen
python examen/analisis/comparar.py                      # kind-vs-cluster.png y fotos-por-segundo.png
python examen/analisis/arranque.py                      # arranque.png
```

Resultados en `examen/resultados/`: `tiempos-cluster.csv`, `arranque.csv` y `kind-vs-cluster.png`.

Para el cuello de botella: `python examen/analisis/por_pod.py` lee los `part-XXXX.json` del NFS y guarda `examen/resultados/por-pod.csv` y `por-pod.png` (cómputo y listado por tarea en cada parallelism, y por nodo).

Línea de tiempo de un Job en el clúster:

```bash
PLANTILLA=examen/k8s/job.yaml.tpl DATOS=/srv/datos scripts/correr-job.sh lpt 8 gantt-p8 0 0 16
python scripts/gantt.py bordes-gantt-p8 examen/resultados/gantt-cluster-p8.png
```

## Resultados y análisis

El reporte completo está en `examen/reporte/reporte-examen.docx` (fuente: `reporte-examen.md`). Resumen (promedio de 3 repeticiones):

| p | kind block | kind lpt | clúster block | clúster lpt |
|---|---|---|---|---|
| 1 | 79.3 s | 79.7 s | 81.3 s | 81.7 s |
| 2 | 39.0 s | 39.7 s | 41.0 s | 40.3 s |
| 4 | 22.0 s | 20.3 s | 21.7 s | 21.7 s |
| 8 | 13.3 s (E 0.74) | 11.7 s (E 0.85) | 13.0 s (E 0.78) | 12.7 s (E 0.81) |
| 16 | - | - | 10.0 s (E 0.51) | 9.3 s (E 0.55) |

![kind vs. clúster](resultados/kind-vs-cluster.png)

- **Escala prácticamente igual que kind**, porque los 3 nodos usan el mismo procesador (8 núcleos, 16 hilos).
- **Máximo:** unas 421 fotos/s con 16 pods (lpt, 9.3 s).

![Fotos por segundo](resultados/fotos-por-segundo.png)

- **Cuello de botella: la CPU.** El cómputo de una tarea pasa de 1.51 s con 1 pod a 3.53 s con 16 pods. Después, el arranque de cada pod (unos 3.4 s). El listado por NFS crece de 0.20 a 0.75 s por tarea con 16 pods.

![Cómputo por tarea](resultados/por-pod.png)

- **Línea de tiempo con 8 pods en los 3 nodos.** En las VMs un pod arranca en menos de 1 s; en el líder tarda más porque ahí también corren el control-plane de k3s y el servidor NFS.

![Gantt del clúster](resultados/gantt-cluster-p8.png)

- **Imagen:** un pod tarda de 8 a 12 s en arrancar en un nodo sin la imagen y 1 s con ella (`resultados/arranque.csv`).

![Arranque](resultados/arranque.png)

- **Drain:** al drenar `bordes-w1` a mitad del Job, su índice se recreó en `bordes-lider` y el Job terminó 8/8 sin fallos (`resultados/prueba-drain.txt`, evidencia 11).
