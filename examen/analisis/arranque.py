"""Gráfica del arranque de un pod en un nodo sin la imagen (la descarga de GHCR) y con ella ya descargada.
Lee examen/resultados/arranque.csv (lo llena examen/scripts/medir-arranque.sh) y guarda
examen/resultados/arranque.png. Uso: python examen/analisis/arranque.py"""
import csv
import re
from pathlib import Path

import matplotlib.pyplot as plt

CSV = Path("examen/resultados/arranque.csv")
datos = {}  # nodo -> {caso: (segundos hasta arrancar, segundos de descarga)}
for fila in csv.DictReader(open(CSV)):
    # El evento "Pulled" dice cuánto tardó la descarga, por ejemplo "... in 9.116s ..."
    descarga = re.search(r"in ([0-9.]+)s", fila["evento_pulled"])
    datos.setdefault(fila["nodo"], {})[fila["caso"]] = (
        float(fila["segundos_hasta_arrancar"]), float(descarga.group(1)) if descarga else 0.0)

nodos = sorted(datos)
plt.figure(figsize=(8, 4.5))
for k, (caso, color) in enumerate([("sin-imagen", "tab:orange"), ("con-imagen", "tab:blue")]):
    xs = [i + (k - 0.5) * 0.38 for i in range(len(nodos))]
    total = [datos[n][caso][0] for n in nodos]
    barras = plt.bar(xs, total, 0.38, color=color, label=f"{caso}: segundos hasta arrancar")
    plt.bar_label(barras, fmt="%.0f s")
    if caso == "sin-imagen":
        # Parte de la barra que fue solo la descarga de la imagen (74 MB)
        plt.bar(xs, [datos[n][caso][1] for n in nodos], 0.38, color="none", edgecolor="black",
                hatch="//", label="de eso, descargar la imagen de GHCR")
plt.xticks(range(len(nodos)), nodos)
plt.ylabel("Segundos desde que se crea el pod")
plt.title("Arranque de un pod: la primera vez en un nodo hay que descargar la imagen")
plt.grid(axis="y", alpha=0.3)
plt.legend(fontsize=9)
plt.tight_layout()
plt.savefig(CSV.with_suffix(".png"), dpi=150)
print(f"Guardado: {CSV.with_suffix('.png')}")
