"""Gráficas para explicar de dónde sale el tiempo del Job, con las salidas del barrido.
1. desglose-t1.png: con 1 pod, qué parte de T(1) es procesar fotos, listar la carpeta y el resto
   (arrancar los 16 pods uno tras otro).
2. tareas-p8.png: cuánto tardó cada una de las 16 tareas con 8 pods, por estrategia. El Job
   espera a la más lenta, así que mientras más parejas, mejor.
Uso: python app/desglose.py [carpeta_salida] [tiempos.csv]
     (por defecto datos/salida y resultados/tiempos.csv)"""
import csv
import json
import sys
from pathlib import Path
from statistics import mean

import matplotlib.pyplot as plt

SALIDA = Path(sys.argv[1] if len(sys.argv) > 1 else "datos/salida")
TIEMPOS = Path(sys.argv[2] if len(sys.argv) > 2 else "resultados/tiempos.csv")
carpeta = TIEMPOS.parent


def partes(corrida):
    """Resúmenes (part-XXXX.json) de una corrida, ordenados por índice."""
    return sorted((json.loads(f.read_text()) for f in (SALIDA / corrida).glob("part-*.json")),
                  key=lambda t: t["indice"])


filas = list(csv.DictReader(open(TIEMPOS)))
estrategias = sorted({f["estrategia"] for f in filas})

# 1. Desglose de T(1): promedio de las corridas con 1 pod
computo, listado, total = [], [], []
for f in filas:
    if f["parallelism"] != "1":
        continue
    tareas = partes(f"{f['estrategia']}-p1-r{f['repeticion']}")
    computo.append(sum(t["compute_seconds"] for t in tareas))
    listado.append(sum(t["list_seconds"] for t in tareas))
    total.append(float(f["segundos"]))
c, l, t1 = mean(computo), mean(listado), mean(total)
resto = t1 - c - l
partes_t1 = [("Procesar fotos", c, "tab:blue"), ("Listar la carpeta", l, "tab:orange"),
             ("Arrancar pods y esperar", resto, "tab:gray")]

plt.figure(figsize=(9, 2.8))
izquierda = 0
for nombre, segundos, color in partes_t1:
    plt.barh([0], [segundos], left=izquierda, color=color, label=f"{nombre}: {segundos:.1f} s ({segundos / t1:.0%})")
    izquierda += segundos
plt.yticks([])
plt.xlabel("Segundos")
plt.title(f"¿A dónde se van los {t1:.0f} s con 1 pod? (16 tareas una tras otra)")
plt.legend(loc="upper center", bbox_to_anchor=(0.5, -0.35), ncol=3, fontsize=9)
plt.tight_layout()
plt.savefig(carpeta / "desglose-t1.png", dpi=150)
plt.close()
print(f"T(1) = {t1:.1f} s: cómputo {c:.1f} s, listar {l:.1f} s, resto {resto:.1f} s ({resto / 16:.1f} s por pod)")

# 2. Tiempo de cada tarea con 8 pods (repetición 1), una gráfica por estrategia
fig, ejes = plt.subplots(1, len(estrategias), figsize=(13, 4), sharey=True)
for eje, e in zip(ejes, estrategias):
    tareas = partes(f"{e}-p8-r1")
    tiempos = [t["compute_seconds"] for t in tareas]
    lenta = tiempos.index(max(tiempos))
    colores = ["tab:red" if i == lenta else "tab:blue" for i in range(len(tiempos))]
    eje.bar(range(len(tiempos)), tiempos, color=colores)
    eje.axhline(mean(tiempos), linestyle="--", color="gray", label=f"promedio {mean(tiempos):.2f} s")
    eje.set_title(f"{e}: la más lenta tarda {max(tiempos) / mean(tiempos):.2f} veces el promedio", fontsize=10)
    eje.set_xlabel("Índice de la tarea")
    eje.set_xticks(range(0, len(tiempos), 3))
    eje.grid(axis="y", alpha=0.3)
    eje.legend(fontsize=8)
ejes[0].set_ylabel("Cómputo de la tarea [s]")
fig.suptitle("Con 8 pods: tiempo de cada una de las 16 tareas (en rojo, la más lenta)")
fig.tight_layout()
fig.savefig(carpeta / "tareas-p8.png", dpi=150)
print(f"Guardado: {carpeta / 'desglose-t1.png'} y {carpeta / 'tareas-p8.png'}")
