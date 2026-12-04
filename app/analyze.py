"""Calcula speedup, eficiencia, fracción serial (Amdahl) y desbalance a partir de resultados/tiempos.csv
y genera las gráficas (speedup, eficiencia, tiempos y desbalance). Uso: python app/analyze.py [tiempos.csv]"""
import csv
import sys
from collections import defaultdict
from pathlib import Path

import matplotlib.pyplot as plt

archivo = Path(sys.argv[1] if len(sys.argv) > 1 else "resultados/tiempos.csv")
carpeta = archivo.parent

# 1. Juntar las repeticiones de cada (estrategia, parallelism)
tiempos = defaultdict(list)
desbalances = defaultdict(list)
with open(archivo) as f:
    for fila in csv.DictReader(f):
        clave = (fila["estrategia"], int(fila["parallelism"]))
        tiempos[clave].append(float(fila["segundos"]))
        desbalances[clave].append(float(fila["desbalance"]))

# 2. Promedios y métricas por estrategia
filas = []
estrategias = sorted({e for e, _ in tiempos})
for e in estrategias:
    ps = sorted(p for est, p in tiempos if est == e)
    t1 = sum(tiempos[(e, 1)]) / len(tiempos[(e, 1)])  # T(1): tiempo con un solo pod
    for p in ps:
        tp = sum(tiempos[(e, p)]) / len(tiempos[(e, p)])
        s = t1 / tp                                    # S(p) = T(1) / T(p)
        ef = s / p                                     # E(p) = S(p) / p
        f = (1 / s - 1 / p) / (1 - 1 / p) if p > 1 else None  # Amdahl despejando f
        i = sum(desbalances[(e, p)]) / len(desbalances[(e, p)])
        filas.append([e, p, round(tp, 2), round(s, 3), round(ef, 3), None if f is None else round(f, 3), round(i, 3)])

with open(carpeta / "resumen.csv", "w", newline="") as out:
    w = csv.writer(out)
    w.writerow(["estrategia", "parallelism", "T_promedio_s", "speedup", "eficiencia", "fraccion_serial", "desbalance"])
    w.writerows(filas)

print(f"{'estrategia':<10} {'p':>2} {'T(p) s':>8} {'S(p)':>6} {'E(p)':>6} {'f':>6} {'I':>6}")
for e, p, tp, s, ef, f, i in filas:
    print(f"{e:<10} {p:>2} {tp:>8} {s:>6} {ef:>6} {'-' if f is None else f:>6} {i:>6}")

# 3. Gráficas: una línea por estrategia
for columna, nombre, etiqueta in [(3, "speedup", "Speedup S(p)"), (4, "eficiencia", "Eficiencia E(p)")]:
    plt.figure(figsize=(6, 4))
    for e in estrategias:
        datos = [fila for fila in filas if fila[0] == e]
        plt.plot([d[1] for d in datos], [d[columna] for d in datos], marker="o", label=e)
    ps = sorted({fila[1] for fila in filas})
    if nombre == "speedup":
        plt.plot(ps, ps, "--", color="gray", label="ideal")
    else:
        plt.axhline(1, linestyle="--", color="gray", label="ideal")
    plt.xticks(ps)
    plt.xlabel("Pods en paralelo (parallelism)")
    plt.ylabel(etiqueta)
    plt.title(f"{etiqueta} - imagewoof, 16 tareas")
    plt.grid(alpha=0.3)
    plt.legend()
    plt.tight_layout()
    plt.savefig(carpeta / f"{nombre}.png", dpi=150)
    plt.close()

# 4. Barras agrupadas: tiempo T(p) y desbalance I por estrategia
ps = sorted({fila[1] for fila in filas})
ancho = 0.8 / len(estrategias)
for columna, nombre, etiqueta, titulo in [
    (2, "tiempos", "Tiempo del Job T(p) [s]", "Tiempo por estrategia (promedio de 3 repeticiones)"),
    (6, "desbalance", "Desbalance I = tarea más lenta / promedio", "Desbalance por estrategia (1.0 = todas tardan igual)"),
]:
    plt.figure(figsize=(7, 4.2))
    for k, e in enumerate(estrategias):
        valores = [next(f[columna] for f in filas if f[0] == e and f[1] == p) for p in ps]
        xs = [i + (k - (len(estrategias) - 1) / 2) * ancho for i in range(len(ps))]
        barras = plt.bar(xs, valores, ancho, label=e)
        plt.bar_label(barras, fmt="%.1f" if nombre == "tiempos" else "%.2f", fontsize=7)
    if nombre == "desbalance":
        plt.axhline(1, linestyle="--", color="gray", label="perfecto")
        plt.ylim(0.9, max(f[6] for f in filas) + 0.12)
    plt.xticks(range(len(ps)), ps)
    plt.xlabel("Pods en paralelo (parallelism)")
    plt.ylabel(etiqueta)
    plt.title(titulo)
    plt.grid(axis="y", alpha=0.3)
    plt.legend(loc="upper center", ncol=4, fontsize=8)
    plt.tight_layout()
    plt.savefig(carpeta / f"{nombre}.png", dpi=150)
    plt.close()

print(f"Guardado: {carpeta / 'resumen.csv'} y las gráficas speedup, eficiencia, tiempos y desbalance en {carpeta}")
