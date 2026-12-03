#!/usr/bin/env bash
# Instala la máquina LÍDER del clúster del examen:
#   - k3s en modo servidor (control-plane), con el nombre de nodo bordes-lider
#   - servidor NFS que comparte /srv/datos (fotos en entrada/, resultados en salida/)
#   - abre en ufw los puertos que usan k3s y NFS
# Uso: sudo examen/scripts/instalar-lider.sh <IP_DEL_LIDER> <RED_PERMITIDA>
# Ejemplo práctica con la VM:  sudo examen/scripts/instalar-lider.sh 192.168.122.1 192.168.122.0/24
# Ejemplo examen (hotspot):    sudo examen/scripts/instalar-lider.sh 192.168.43.10 192.168.43.0/24
set -euo pipefail

IP=${1:?Falta la IP del líder}
RED=${2:?Falta la red permitida, por ejemplo 192.168.43.0/24}
USUARIO=${SUDO_USER:-$USER}
[ "$(id -u)" -eq 0 ] || { echo "Córrelo con sudo"; exit 1; }

echo "== 1. Servidor NFS =="
apt-get update -qq
apt-get install -y -qq nfs-kernel-server
mkdir -p /srv/datos/entrada /srv/datos/salida
chown -R 1000:1000 /srv/datos          # los pods corren con el usuario 1000
LINEA="/srv/datos $RED(rw,sync,no_subtree_check,no_root_squash)"
grep -qxF "$LINEA" /etc/exports || echo "$LINEA" >> /etc/exports
exportfs -ra
exportfs -v | grep /srv/datos

echo "== 2. Firewall (ufw) =="
if ufw status | grep -q "Status: active\|Estado: activo"; then
  ufw allow from "$RED" to any port 6443 proto tcp   # API de Kubernetes
  ufw allow from "$RED" to any port 10250 proto tcp  # kubelet (logs, exec)
  ufw allow from "$RED" to any port 8472 proto udp   # red de pods (flannel VXLAN)
  ufw allow from "$RED" to any port 2049 proto tcp   # NFS
  ufw allow from 10.42.0.0/16                        # pods
  ufw allow from 10.43.0.0/16                        # servicios
fi

echo "== 3. k3s servidor =="
curl -sfL https://get.k3s.io | INSTALL_K3S_EXEC="server \
  --node-name bordes-lider \
  --node-ip $IP \
  --advertise-address $IP \
  --tls-san $IP \
  --write-kubeconfig-mode 644" sh -

# kubeconfig para el usuario normal (el de kind queda aparte en ~/.kube/config)
CASA=$(getent passwd "$USUARIO" | cut -d: -f6)
mkdir -p "$CASA/.kube"
cp /etc/rancher/k3s/k3s.yaml "$CASA/.kube/k3s.yaml"
chown "$USUARIO:" "$CASA/.kube/k3s.yaml"

# El token para unir workers queda en un archivo que solo lee el usuario
cp /var/lib/rancher/k3s/server/node-token "$CASA/.kube/k3s-token"
chown "$USUARIO:" "$CASA/.kube/k3s-token"
chmod 600 "$CASA/.kube/k3s-token"

sleep 5
KUBECONFIG=/etc/rancher/k3s/k3s.yaml k3s kubectl get nodes -o wide
echo
echo "Listo. Para usar este clúster:  export KUBECONFIG=~/.kube/k3s.yaml"
echo "Para unir un worker:  sudo examen/scripts/instalar-worker.sh $IP \$(cat ~/.kube/k3s-token) <nombre-nodo>"
