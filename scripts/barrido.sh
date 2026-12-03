#!/usr/bin/env bash
# Barrido de experimentos: 3 estrategias x 4 niveles de paralelismo x 3 repeticiones = 36 corridas,
# siempre con 16 tareas y sin guardar imágenes de bordes. Cada corrida agrega una fila a resultados/tiempos.csv.
# Mientras corre, muestra el avance y en qué nodo está cada pod. Al final ejecuta analyze.py.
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
export DATOS=${DATOS:-datos}   # dónde quedan las salidas de los pods (en el examen: /srv/datos)
TAREAS=16

# Colores
V=$'\e[32m'; A=$'\e[33m'; C=$'\e[36m'; G=$'\e[90m'; N=$'\e[1m'; R=$'\e[0m'

mkdir -p "$(dirname "$CSV")"
[ -f "$CSV" ] || echo "estrategia,parallelism,repeticion,segundos,desbalance" > "$CSV"

total=$(( $(wc -w <<< "$ESTRATEGIAS") * $(wc -w <<< "$PARALELISMOS") * REPETICIONES ))
n=0

barra() {  # barra <hechos> <total> <ancho>
  local llenos=$(( $1 * $3 / $2 )) i
  printf '%s' "$V"; for ((i = 0; i < llenos; i++)); do printf '█'; done
  printf '%s' "$G"; for ((i = llenos; i < $3; i++)); do printf '░'; done; printf '%s' "$R"
}

# Dibuja en qué nodo está cada pod: ■ terminado, ▶ corriendo, · esperando
dibujar_pods() {  # dibujar_pods <job> <segundos>
  local pods
  pods=$(kubectl get pods -l "job-name=$1" -o jsonpath='{range .items[*]}{.spec.nodeName}{" "}{.status.phase}{"\n"}{end}' 2>/dev/null || true)
  local hechos
  hechos=$(grep -c " Succeeded" <<< "$pods" || true)
  printf '\e[2K  Tareas: %s %2d/%d   %stiempo: %3d s%s\n' "$(barra "$hechos" $TAREAS 16)" "$hechos" $TAREAS "$C" "$2" "$R"
  for nodo in $NODOS; do
    local fila
    fila=$(grep "^$nodo " <<< "$pods" | awk -v v="$V" -v a="$A" -v r="$R" \
      '{ if ($2=="Succeeded") printf "%s■%s", v, r; else if ($2=="Running") printf "%s▶%s", a, r; else printf "·" }' || true)
    printf '\e[2K  %-15s %s\n' "$nodo" "$fila"
  done
}

# Nodos donde pueden correr pods (en kind se omite el control-plane)
NODOS=$(kubectl get nodes -o name | sed 's|node/||' | grep -v control-plane || true)
[ -n "$NODOS" ] || NODOS=$(kubectl get nodes -o name | sed 's|node/||')
LINEAS=$(( $(wc -w <<< "$NODOS") + 1 ))

echo "${N}Barrido: $total corridas (${ESTRATEGIAS// /, } × p = ${PARALELISMOS// /, } × $REPETICIONES repeticiones)${R}"
echo

for r in $(seq 1 "$REPETICIONES"); do
  for e in $ESTRATEGIAS; do
    for p in $PARALELISMOS; do
      n=$((n + 1))
      if grep -q "^$e,$p,$r," "$CSV"; then
        echo "${G}[$n/$total] $e p=$p rep=$r ya estaba en el CSV${R}"
        continue
      fi
      corrida="$e-p$p-r$r"
      printf '%s[%d/%d]%s %s  %sestrategia=%s  pods en paralelo=%s  repetición=%s%s\n' \
        "$N" "$n" "$total" "$R" "$(barra $((n - 1)) "$total" 30)" "$C" "$e" "$p" "$r" "$R"

      # Lanza el Job en segundo plano y mientras tanto dibuja los pods
      salida=$(mktemp)
      scripts/correr-job.sh "$e" "$p" "$corrida" "$MAX_FOTOS" 0 $TAREAS > "$salida" &
      pid=$!
      inicio=$SECONDS
      primera=1
      while kill -0 "$pid" 2>/dev/null; do
        [ $primera -eq 1 ] || printf '\e[%dA' $LINEAS
        dibujar_pods "bordes-$corrida" $((SECONDS - inicio))
        primera=0
        sleep 1
      done
      wait "$pid"
      [ $primera -eq 1 ] || printf '\e[%dA' $LINEAS
      dibujar_pods "bordes-$corrida" $((SECONDS - inicio))
      segundos=$(tail -1 "$salida"); rm -f "$salida"

      # Desbalance I = max(t_i) / promedio(t_i) con el tiempo de cómputo de cada pod
      desbalance=$(python3 -c '
import json, sys, glob
t = [json.load(open(f))["compute_seconds"] for f in glob.glob(sys.argv[1] + "/part-*.json")]
print(round(max(t) / (sum(t) / len(t)), 3))' "$DATOS/salida/$corrida")

      echo "$e,$p,$r,$segundos,$desbalance" >> "$CSV"
      echo "  ${V}listo: T = $segundos s   desbalance I = $desbalance${R}"
      echo
      kubectl delete job "bordes-$corrida" --wait=false >/dev/null
    done
  done
done

echo "${N}Listo: $(($(wc -l < "$CSV") - 1)) corridas en $CSV${R}"
echo
python app/analyze.py "$CSV"
