#!/usr/bin/env bash
# Lanza UN Job indexado, espera a que termine e imprime en la última línea los segundos que tardó
# (completionTime - startTime del Job).
# Uso: scripts/correr-job.sh <estrategia> <parallelism> <corrida> [max_fotos] [guardar_bordes] [completions] [fallar_indice]
# Ejemplo (demo): scripts/correr-job.sh block 4 demo 400 1 8
# Variables opcionales: PLANTILLA (otra plantilla del Job, por ejemplo la del examen) y
# DATOS (carpeta donde quedan las salidas; en el examen es /srv/datos del NFS).
set -euo pipefail
cd "$(dirname "$0")/.."
PLANTILLA=${PLANTILLA:-k8s/job.yaml.tpl}
DATOS=${DATOS:-datos}

export ESTRATEGIA=$1 PARALLELISM=$2 CORRIDA=$3
export MAX_FOTOS=${4:-0} GUARDAR_BORDES=${5:-0} COMPLETIONS=${6:-16} FALLAR_INDICE=${7:--1}
JOB=bordes-$CORRIDA

# Si quedó una corrida anterior con el mismo nombre, se borra
kubectl delete job "$JOB" --ignore-not-found --wait=true >/dev/null
rm -rf "$DATOS/salida/$CORRIDA"

envsubst < "$PLANTILLA" | kubectl apply -f - >/dev/null

# Esperar a que el Job termine bien (Complete) o mal (Failed)
while true; do
  estado=$(kubectl get job "$JOB" -o jsonpath='{range .status.conditions[?(@.status=="True")]}{.type}{" "}{end}')
  case "$estado" in
    *Complete*) break ;;
    *Failed*) echo "El Job $JOB falló" >&2; kubectl describe job "$JOB" >&2; exit 1 ;;
  esac
  sleep 2
done

inicio=$(kubectl get job "$JOB" -o jsonpath='{.status.startTime}')
fin=$(kubectl get job "$JOB" -o jsonpath='{.status.completionTime}')
echo $(( $(date -d "$fin" +%s) - $(date -d "$inicio" +%s) ))
