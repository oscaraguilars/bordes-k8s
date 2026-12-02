#!/usr/bin/env bash
set -euo pipefail

# Asegura que el script corra desde la raíz del repositorio
cd "$(dirname "$0")/.."

mkdir -p resultados
ARCHIVO_SALIDA="resultados/prueba-fallos.txt"

echo "Ejecutando Job con fallo simulado en el índice 3..."
scripts/correr-job.sh block 4 fallos 400 0 16 3

echo "Guardando evidencia en ${ARCHIVO_SALIDA}..."
{
  echo "=== KUBECTL DESCRIBE JOB bordes-fallos ==="
  kubectl describe job bordes-fallos
  echo ""
  echo "=== KUBECTL GET PODS -L job-name=bordes-fallos -O WIDE ==="
  kubectl get pods -l job-name=bordes-fallos -o wide
} > "${ARCHIVO_SALIDA}"

echo "Listo. Evidencia guardada en ${ARCHIVO_SALIDA}"
