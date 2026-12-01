# Clúster local: 1 control-plane + 3 workers.
# La carpeta datos/ del repo se monta en /data de cada nodo, así todos los pods
# ven las mismas fotos (datos/entrada) y escriben en el mismo lugar (datos/salida).
# ${DATOS} lo llena scripts/crear-cluster.sh con la ruta absoluta de datos/.
kind: Cluster
apiVersion: kind.x-k8s.io/v1alpha4
nodes:
  - role: control-plane
  - role: worker
    extraMounts:
      - hostPath: ${DATOS}
        containerPath: /data
  - role: worker
    extraMounts:
      - hostPath: ${DATOS}
        containerPath: /data
  - role: worker
    extraMounts:
      - hostPath: ${DATOS}
        containerPath: /data
