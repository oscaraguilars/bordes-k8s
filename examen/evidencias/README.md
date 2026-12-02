# Evidencias del examen (clúster k3s)

Tomadas en la práctica del 1 de diciembre con 2 nodos (líder y la VM bordes-w2) en la red de las VMs (192.168.122.0/24). Se repiten el día del examen con los 3 nodos en la red del hotspot.

| Archivo | Qué muestra |
|---|---|
| `01-nodos-k3s` | Nodos del clúster k3s en Ready |
| `02-nfs-exports` | El líder comparte `/srv/datos` por NFS |
| `03-nfs-montaje-worker` | El worker bordes-w2 monta el NFS a mano y ve las 3,929 fotos |
| `04-pv-pvc` | PersistentVolume y PVC `bordes-datos` (ReadWriteMany) en Bound |
| `05-imagen-ghcr` | La imagen `ghcr.io/oscaraguilars/bordes:1.0` existe para amd64 y arm64 |
| `06-actions` | GitHub Actions publicó la imagen sin errores |

Pendientes: demo del Job en el clúster con pods en los 3 nodos, prueba de drenar un nodo y tiempos de arranque con y sin imagen.
