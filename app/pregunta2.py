"""Pregunta 2: ¿el tamaño del archivo (bytes) predice bien el costo (ms) de procesar una foto?
Lo compara contra los megapíxeles. Uso: python app/pregunta2.py [resultados.csv]"""
import csv
import sys
from pathlib import Path
from statistics import correlation  # correlación de Pearson (Python 3.10+)

import matplotlib.pyplot as plt

archivo = Path(sys.argv[1] if len(sys.argv) > 1 else "resultados/resultados.csv")
salida = Path("resultados")
salida.mkdir(exist_ok=True)

# 1. Leer el CSV: una fila por foto
kb, mpx, ms = [], [], []
with open(archivo) as f:
    for fila in csv.DictReader(f):
        kb.append(int(fila["bytes"]) / 1024)                          # tamaño en KB
        mpx.append(int(fila["ancho"]) * int(fila["alto"]) / 1e6)      # megapíxeles
        ms.append(float(fila["ms"]))                                  # tiempo real de procesarla

# 2. Correlación: 1 = relación lineal perfecta, 0 = no hay relación
r_bytes = correlation(kb, ms)
r_mpx = correlation(mpx, ms)
print(f"Fotos: {len(ms)}")
print(f"Correlación ms vs bytes:       r = {r_bytes:.3f}  (R² = {r_bytes**2:.3f})")
print(f"Correlación ms vs megapíxeles: r = {r_mpx:.3f}  (R² = {r_mpx**2:.3f})")

# 3. Dos gráficas de dispersión, una por estimador
for x, nombre, etiqueta, r in [(kb, "ms_vs_bytes", "Tamaño del archivo (KB)", r_bytes),
                               (mpx, "ms_vs_megapixeles", "Resolución (megapíxeles)", r_mpx)]:
    plt.figure(figsize=(6, 4))
    plt.scatter(x, ms, s=6, alpha=0.4)
    plt.xlabel(etiqueta)
    plt.ylabel("Tiempo de procesamiento (ms)")
    plt.title(f"Costo por foto vs {etiqueta.split(' (')[0].lower()}  (r = {r:.2f})")
    plt.grid(alpha=0.3)
    plt.tight_layout()
    plt.savefig(salida / f"{nombre}.png", dpi=120)
    plt.close()
    print(f"Gráfica: {salida / nombre}.png")
