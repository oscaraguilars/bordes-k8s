# Volumen compartido por NFS para el clúster del examen.
# El líder comparte /srv/datos (fotos en entrada/, resultados en salida/) y todos los pods
# lo montan en /data a través de este PVC, sin importar en qué nodo corran.
# ${IP_LIDER} se llena con envsubst:
#   IP_LIDER=192.168.122.1 envsubst < examen/k8s/pv-pvc.yaml.tpl | kubectl apply -f -
apiVersion: v1
kind: PersistentVolume
metadata:
  name: bordes-datos
spec:
  capacity:
    storage: 5Gi
  accessModes:
    - ReadWriteMany                 # muchos pods en distintos nodos leen y escriben a la vez
  persistentVolumeReclaimPolicy: Retain   # si se borra el PVC, las fotos no se borran
  storageClassName: ""              # sin clase: así k3s no crea un volumen local por su cuenta
  mountOptions:
    - nfsvers=4.2
  nfs:
    server: ${IP_LIDER}
    path: /srv/datos
---
apiVersion: v1
kind: PersistentVolumeClaim
metadata:
  name: bordes-datos
spec:
  accessModes:
    - ReadWriteMany
  storageClassName: ""
  volumeName: bordes-datos          # se une directo al PV de arriba
  resources:
    requests:
      storage: 5Gi
