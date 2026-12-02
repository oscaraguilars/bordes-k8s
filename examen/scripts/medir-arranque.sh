#!/usr/bin/env bash
# Mide cuánto tarda en arrancar un pod en un nodo, con y sin la imagen ya descargada.
# Lanza un pod mínimo fijo en ese nodo y toma el tiempo desde que se crea hasta que arranca
# el contenedor. Guarda una fila en examen/resultados/arranque.csv.
# Uso: examen/scripts/medir-arranque.sh <nodo> <sin-imagen|con-imagen>
#
# Para medir "sin-imagen", primero se borra la imagen EN ESE NODO:
#   sudo k3s crictl rmi ghcr.io/oscaraguilars/bordes:1.0
# Luego se corre este script con sin-imagen, y enseguida otra vez con con-imagen.
set -euo pipefail
cd "$(dirname "$0")/../.."

NODO=${1:?Falta el nodo, por ejemplo bordes-w2}
CASO=${2:?Falta el caso: sin-imagen o con-imagen}
IMAGEN=${IMAGEN:-ghcr.io/oscaraguilars/bordes:1.0}
export KUBECONFIG=${KUBECONFIG_CLUSTER:-$HOME/.kube/k3s.yaml}
POD=arranque-$NODO-$CASO

kubectl delete pod "$POD" --ignore-not-found --wait=true >/dev/null
kubectl run "$POD" --image="$IMAGEN" --restart=Never \
  --overrides="{\"spec\":{\"nodeName\":\"$NODO\"}}" \
  --command -- python -c "print('arranqué')" >/dev/null
kubectl wait --for=jsonpath='{.status.phase}'=Succeeded "pod/$POD" --timeout=20m >/dev/null

creado=$(kubectl get pod "$POD" -o jsonpath='{.metadata.creationTimestamp}')
inicio=$(kubectl get pod "$POD" -o jsonpath='{.status.containerStatuses[0].state.terminated.startedAt}')
segundos=$(( $(date -d "$inicio" +%s) - $(date -d "$creado" +%s) ))
# El evento "Pulled" dice cuánto tardó la descarga (o que la imagen ya estaba)
descarga=$(kubectl get events --field-selector "involvedObject.name=$POD,reason=Pulled" \
  -o jsonpath='{.items[0].message}' | tr ',' ';')

CSV=examen/resultados/arranque.csv
[ -f "$CSV" ] || echo "nodo,caso,segundos_hasta_arrancar,evento_pulled" > "$CSV"
echo "$NODO,$CASO,$segundos,$descarga" >> "$CSV"
echo "$NODO ($CASO): $segundos s hasta arrancar el contenedor"
echo "  $descarga"
kubectl delete pod "$POD" --wait=false >/dev/null
