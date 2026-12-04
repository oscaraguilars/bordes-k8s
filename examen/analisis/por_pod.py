"""Cuello de botella del clúster: tiempos por pod en cada parallelism.
Lee los part-XXXX.json que deja cada corrida del barrido en el NFS (/srv/datos/salida/<estrategia>-p<p>-r<rep>)
y calcula, por parallelism, el promedio de cómputo y de listado por tarea, y el cómputo por nodo.
Si el cómputo por tarea crece al subir p, los pods se están peleando la CPU.
Uso: python examen/analisis/por_pod.py [carpeta_salida]   (por defecto /srv/datos/salida)
Guarda examen/resultados/por-pod.csv"""
import csv
import json
import sys
from collections import defaultdict
from pathlib import Path
from statistics import mean

SALIDA = Path(sys.argv[1] if len(sys.argv) > 1 else "/srv/datos/salida")
CSV = Path("examen/resultados/por-pod.csv")

tareas = defaultdict(list)  # p -> lista de resúmenes de tarea
for parte in SALIDA.glob("*-p*-r*/part-*.json"):
    p = int(parte.parent.name.split("-p")[1].split("-r")[0])
    tareas[p].append(json.loads(parte.read_text()))

nodos = sorted({t["nodo"] for lista in tareas.values() for t in lista})
filas = []
for p in sorted(tareas):
    lista = tareas[p]
    fila = {
        "parallelism": p,
        "tareas": len(lista),
        "computo_por_tarea_s": round(mean(t["compute_seconds"] for t in lista), 2),
        "listado_por_tarea_s": round(mean(t["list_seconds"] for t in lista), 2),
    }
    for n in nodos:
        del_nodo = [t["compute_seconds"] for t in lista if t["nodo"] == n]
        fila[f"tareas_{n}"] = len(del_nodo)
        fila[f"computo_{n}_s"] = round(mean(del_nodo), 2) if del_nodo else ""
    filas.append(fila)

CSV.parent.mkdir(parents=True, exist_ok=True)
with open(CSV, "w", newline="") as f:
    w = csv.DictWriter(f, fieldnames=list(filas[0]))
    w.writeheader()
    w.writerows(filas)

for fila in filas:
    print(fila)
print(f"Guardado: {CSV}")
