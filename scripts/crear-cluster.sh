#!/usr/bin/env bash
# Crea el clúster kind "bordes" (1 control-plane + 3 workers), construye la imagen y la carga en los nodos.
# Uso: scripts/crear-cluster.sh
set -euo pipefail
cd "$(dirname "$0")/.."

export DATOS="$PWD/datos"
mkdir -p datos/entrada datos/salida

if kind get clusters | grep -qx bordes; then
  echo "El clúster bordes ya existe"
else
  envsubst < k8s/kind-config.yaml.tpl | kind create cluster --name bordes --config -
fi

docker build -t bordes:1.0 app/
kind load docker-image bordes:1.0 --name bordes
kubectl get nodes -o wide
