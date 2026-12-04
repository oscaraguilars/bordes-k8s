#!/usr/bin/env bash
set -euo pipefail

# Asegura correr desde la raíz del repositorio (sube desde examen/scripts)
cd "$(dirname "$0")/../.."

if [ $# -lt 1 ]; then
  echo "Uso: $0 <nombre_del_nodo>"
  exit 1
fi

NODO="$1"
CORRIDA="drain"
JOB="bordes-${CORRIDA}"

mkdir -p examen/resultados
SALIDA="examen/resultados/prueba-drain.txt"

# Garantiza que el nodo siempre vuelva a quedar habilitado aunque ocurra un error
trap 'kubectl uncordon "${NODO}" >/dev/null 2>&1 || true' EXIT

{
  echo "=== 1. Lanzando Job con todas las fotos (8 tareas, 4 en paralelo, guardando bordes) en segundo plano ==="
  PLANTILLA=examen/k8s/job.yaml.tpl DATOS=/srv/datos \
    scripts/correr-job.sh block 4 "${CORRIDA}" 0 1 8 &
  PID_JOB=$!

  echo "=== 2. Esperando pods corriendo en ${NODO} ==="
  while true; do
    PODS_EN_NODO=$(kubectl get pods -l "job-name=${JOB}" \
      --field-selector="spec.nodeName=${NODO},status.phase=Running" \
      --no-headers 2>/dev/null | wc -l)
    if [ "${PODS_EN_NODO}" -ge 1 ]; then
      break
    fi
    sleep 2
  done

  echo "Pods antes del drain:"
  kubectl get pods -l "job-name=${JOB}" -o wide

  echo ""
  echo "=== 3. Drenando el nodo ${NODO} ==="
  kubectl drain "${NODO}" --ignore-daemonsets --delete-emptydir-data --grace-period=1

  echo ""
  echo "Pods despues del drain (indices reasignados a otros nodos):"
  kubectl get pods -l "job-name=${JOB}" -o wide

  echo ""
  echo "=== 4. Esperando a que el Job termine ==="
  wait "${PID_JOB}"

  echo ""
  echo "Estado final de los pods:"
  kubectl get pods -l "job-name=${JOB}" -o wide

  echo ""
  echo "Resumen del Job:"
  kubectl describe job "${JOB}" | grep -E "Name:|Duration:|Pods Statuses:|Completed Indexes:"

  echo ""
  echo "=== 5. Rehabilitando el nodo ${NODO} ==="
  kubectl uncordon "${NODO}"
  kubectl get nodes
} 2>&1 | tee "${SALIDA}"

echo "Evidencia guardada en ${SALIDA}"
