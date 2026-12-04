# Evidencias del examen (clúster k3s)

Las evidencias 02 a 06 se tomaron el 1 de diciembre con 2 nodos (líder y la VM bordes-w2). La 01 y las de la 07 en adelante se tomaron el 3 de diciembre con los 3 nodos (líder, bordes-w1 y bordes-w2) en la red de las VMs (192.168.122.0/24).

| Archivo | Qué muestra |
|---|---|
| `01-nodos-k3s` | Los 3 nodos del clúster k3s en Ready |
| `02-nfs-exports` | El líder comparte `/srv/datos` por NFS |
| `03-nfs-montaje-worker` | El worker bordes-w2 monta el NFS a mano y ve las 3,929 fotos |
| `04-pv-pvc` | PersistentVolume y PVC `bordes-datos` (ReadWriteMany) en Bound |
| `05-imagen-ghcr` | La imagen `ghcr.io/oscaraguilars/bordes:1.0` existe para amd64 y arm64 |
| `06-actions` | GitHub Actions publicó la imagen sin errores |
| `07-demo-pods` | Demo (8 tareas, 4 en paralelo, 400 fotos): pods en los 3 nodos y Job en Complete |
| `08-demo-merge` | Resumen del merge de la demo: pods por nodo y desbalance |
| `09-mosaico-demo.png` | Mosaico de bordes de la demo |
| `10-arranque` | Arranque de un pod con y sin la imagen descargada en el nodo |
| `11-drain` | Prueba de drenar un nodo a mitad del Job: los índices desalojados se recrean en otro nodo |
