#!/usr/bin/env bash
# Barrido del examen en el clúster real (k3s): block y lpt, 16 tareas, 3 repeticiones.
# Usa el mismo scripts/barrido.sh del proyecto, pero con la plantilla del Job del examen,
# las salidas en el NFS (/srv/datos) y el CSV en examen/resultados/tiempos-cluster.csv.
# Uso: examen/scripts/barrido-cluster.sh
# Para subir hasta los núcleos del clúster: PARALELISMOS="1 2 4 8 12 16" examen/scripts/barrido-cluster.sh
set -euo pipefail
cd "$(dirname "$0")/../.."

export KUBECONFIG=${KUBECONFIG_CLUSTER:-$HOME/.kube/k3s.yaml}
export PLANTILLA=examen/k8s/job.yaml.tpl
export DATOS=/srv/datos
export ESTRATEGIAS=${ESTRATEGIAS:-"block lpt"}
export PARALELISMOS=${PARALELISMOS:-"1 2 4 8"}
export REPETICIONES=${REPETICIONES:-3}
export CSV=examen/resultados/tiempos-cluster.csv

kubectl get nodes -o wide
echo
exec scripts/barrido.sh
