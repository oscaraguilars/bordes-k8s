#!/usr/bin/env bash
# Instala un WORKER del clúster del examen: cliente NFS + k3s en modo agente unido al líder.
# Uso: sudo examen/scripts/instalar-worker.sh <IP_DEL_LIDER> <TOKEN> <NOMBRE_NODO>
# El token se obtiene en el líder con:  cat ~/.kube/k3s-token
# Ejemplo: sudo examen/scripts/instalar-worker.sh 192.168.43.10 K10abc...::server:xyz bordes-w1
set -euo pipefail

IP_LIDER=${1:?Falta la IP del líder}
TOKEN=${2:?Falta el token}
NOMBRE=${3:?Falta el nombre del nodo, por ejemplo bordes-w1}
[ "$(id -u)" -eq 0 ] || { echo "Córrelo con sudo"; exit 1; }

echo "== 1. Cliente NFS y prueba de montaje a mano =="
apt-get update -qq
apt-get install -y -qq nfs-common curl
mkdir -p /mnt/prueba-nfs
mount -t nfs "$IP_LIDER:/srv/datos" /mnt/prueba-nfs
echo "Fotos visibles por NFS: $(find /mnt/prueba-nfs/entrada -type f | wc -l)"
umount /mnt/prueba-nfs

echo "== 2. k3s agente =="
# Si el internet es lento, se puede copiar el binario desde el líder a /usr/local/bin/k3s
# (scp /usr/local/bin/k3s ...) y el instalador lo usa en lugar de descargarlo.
SALTAR=false
[ -x /usr/local/bin/k3s ] && SALTAR=true
curl -sfL https://get.k3s.io | INSTALL_K3S_SKIP_DOWNLOAD=$SALTAR K3S_URL="https://$IP_LIDER:6443" K3S_TOKEN="$TOKEN" \
  INSTALL_K3S_EXEC="agent --node-name $NOMBRE" sh -

echo "Listo. En el líder revisa:  kubectl get nodes -o wide"
