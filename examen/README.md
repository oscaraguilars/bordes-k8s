# Examen: detección de bordes en un clúster real (Ruta A: laptops)

El mismo proyecto de `app/`, con el mismo dataset (imagewoof, 3,929 fotos), pero en un clúster k3s de varias máquinas en lugar de kind dentro de una sola laptop. La pregunta central es qué cambia en el rendimiento cuando los pods corren en máquinas distintas de verdad.

## Máquinas

| Nodo | Máquina | Rol | CPU | RAM | Sistema |
|---|---|---|---|---|---|
| `bordes-lider` | Laptop de Adrian (Lenovo Legion 5 Pro) | k3s server + servidor NFS | AMD Ryzen 7 5800H, 16 hilos | 26 GB | Ubuntu 26.04 |
| `bordes-w1` | Laptop de Roberto | k3s agent | _pendiente_ | _pendiente_ | _pendiente_ |
| `bordes-w2` | VM en la laptop de Adrian (la maneja Oscar) | k3s agent | 4 vCPU | 6 GB | Ubuntu 24.04 |

> `bordes-w2` es una VM porque la laptop de Oscar no aguanta. Comparte CPU y disco con el líder; esto se toma en cuenta en el análisis.

## Red

_Pendiente: diagrama con las IPs del hotspot del día del examen._

```
            Hotspot / router  (192.168.X.0/24)
            ┌───────────┴────────────┐
   bordes-lider (192.168.X.A)     bordes-w1 (192.168.X.B)
   k3s server + NFS /srv/datos     k3s agent
       └── bordes-w2 (VM, puente, 192.168.X.C)  k3s agent
```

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

_Pendiente (Roberto): Job con la imagen de GHCR, el PVC y repartido entre nodos; demo y prueba de drenar un nodo._

### 5. Experimentos

```bash
examen/scripts/barrido-cluster.sh                       # block y lpt, p = 1, 2, 4, 8, 3 repeticiones
examen/scripts/medir-arranque.sh bordes-w2 sin-imagen   # después de borrar la imagen en ese nodo
examen/scripts/medir-arranque.sh bordes-w2 con-imagen
python examen/analisis/comparar.py                      # gráfica kind vs. clúster
```

Resultados en `examen/resultados/`: `tiempos-cluster.csv`, `arranque.csv` y `kind-vs-cluster.png`.

## Resultados y análisis

_Pendiente._
