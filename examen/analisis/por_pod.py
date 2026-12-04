"""Cuello de botella del clúster: tiempos por pod en cada parallelism.
Lee los part-XXXX.json que deja cada corrida del barrido en el NFS (/srv/datos/salida/<estrategia>-p<p>-r<rep>)
y calcula, por parallelism, el promedio de cómputo y de listado por tarea, y el cómputo por nodo.
Si el cómputo por tarea crece al subir p, los pods se están peleando la CPU.
Uso: python examen/analisis/por_pod.py [carpeta_salida]   (por defecto /srv/datos/salida)
Guarda examen/resultados/por-pod.csv y la gráfica examen/resultados/por-pod.png"""
import csv
import json
import sys
from collections import defaultdict
from pathlib import Path
from statistics import mean

import matplotlib.pyplot as plt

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

# Gráfica: a la izquierda, cómputo y listado por tarea al subir p; a la derecha, cómputo por nodo
ps = [f["parallelism"] for f in filas]
fig, (izq, der) = plt.subplots(1, 2, figsize=(13, 4.5))
x = range(len(ps))
b1 = izq.bar([i - 0.2 for i in x], [f["computo_por_tarea_s"] for f in filas], 0.4, label="Procesar sus fotos")
b2 = izq.bar([i + 0.2 for i in x], [f["listado_por_tarea_s"] for f in filas], 0.4, label="Listar la carpeta (NFS)")
izq.bar_label(b1, fmt="%.2f", fontsize=8)
izq.bar_label(b2, fmt="%.2f", fontsize=8)
izq.set_xticks(list(x), ps)
izq.set_xlabel("Pods en paralelo (parallelism)")
izq.set_ylabel("Segundos por tarea (promedio)")
izq.set_title("La misma tarea tarda más cuando hay más pods a la vez")
izq.grid(axis="y", alpha=0.3)
izq.legend()

ancho = 0.8 / len(nodos)
for k, n in enumerate(nodos):
    valores = [f[f"computo_{n}_s"] or 0 for f in filas]
    der.bar([i + (k - (len(nodos) - 1) / 2) * ancho for i in x], valores, ancho, label=n)
der.set_xticks(list(x), ps)
der.set_xlabel("Pods en paralelo (parallelism)")
der.set_ylabel("Cómputo por tarea [s]")
der.set_title("Por nodo: las VMs son un poco más lentas que el líder")
der.grid(axis="y", alpha=0.3)
der.legend()
fig.suptitle("Cuello de botella: los pods comparten los mismos 8 núcleos físicos")
fig.tight_layout()
fig.savefig(CSV.with_suffix(".png"), dpi=150)
print(f"Guardado: {CSV} y {CSV.with_suffix('.png')}")
