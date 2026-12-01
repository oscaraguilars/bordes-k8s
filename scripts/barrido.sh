#!/usr/bin/env bash
# Barrido de experimentos: 3 estrategias x 4 niveles de paralelismo x 3 repeticiones = 36 corridas,
# siempre con 16 tareas y sin guardar imágenes de bordes. Cada corrida agrega una fila a resultados/tiempos.csv.
# Si se interrumpe, al volver a correrlo se salta las corridas que ya están en el CSV.
# Uso: scripts/barrido.sh
# Para una prueba corta: ESTRATEGIAS=block PARALELISMOS="1 4" REPETICIONES=1 MAX_FOTOS=200 scripts/barrido.sh
set -euo pipefail
cd "$(dirname "$0")/.."

ESTRATEGIAS=${ESTRATEGIAS:-"block cyclic lpt"}
PARALELISMOS=${PARALELISMOS:-"1 2 4 8"}
REPETICIONES=${REPETICIONES:-3}
MAX_FOTOS=${MAX_FOTOS:-0}
CSV=${CSV:-resultados/tiempos.csv}

mkdir -p "$(dirname "$CSV")"
[ -f "$CSV" ] || echo "estrategia,parallelism,repeticion,segundos,desbalance" > "$CSV"

for r in $(seq 1 "$REPETICIONES"); do
  for e in $ESTRATEGIAS; do
    for p in $PARALELISMOS; do
      if grep -q "^$e,$p,$r," "$CSV"; then
        echo "Ya está: $e p=$p rep=$r"
        continue
      fi
      corrida="$e-p$p-r$r"
      echo -n "Corriendo $corrida ... "
      segundos=$(scripts/correr-job.sh "$e" "$p" "$corrida" "$MAX_FOTOS" 0 16 | tail -1)

      # Desbalance I = max(t_i) / promedio(t_i) con el tiempo de cómputo de cada pod
      desbalance=$(python3 -c '
import json, sys, glob
t = [json.load(open(f))["compute_seconds"] for f in glob.glob(sys.argv[1] + "/part-*.json")]
print(round(max(t) / (sum(t) / len(t)), 3))' "datos/salida/$corrida")

      echo "$e,$p,$r,$segundos,$desbalance" >> "$CSV"
      echo "$segundos s, I = $desbalance"
      kubectl delete job "bordes-$corrida" --wait=false >/dev/null
    done
  done
done
echo "Listo: $(($(wc -l < "$CSV") - 1)) corridas en $CSV"
