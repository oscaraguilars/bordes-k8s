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

_Pendiente (Oscar): imagen en GHCR y PV/PVC NFS._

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
