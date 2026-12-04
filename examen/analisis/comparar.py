"""Compara el proyecto en kind contra el clúster real del examen, con el mismo dataset.
Lee resultados/tiempos.csv (kind) y examen/resultados/tiempos-cluster.csv (clúster real),
imprime la tabla y guarda examen/resultados/kind-vs-cluster.png con T(p), S(p) y E(p)
y examen/resultados/fotos-por-segundo.png (fotos procesadas por segundo en cada p).
Uso: python examen/analisis/comparar.py"""
import csv
from collections import defaultdict
from pathlib import Path

import matplotlib.pyplot as plt

FUENTES = {"kind": Path("resultados/tiempos.csv"), "clúster": Path("examen/resultados/tiempos-cluster.csv")}


def promedios(archivo):
    """Regresa {(estrategia, p): tiempo promedio de las repeticiones}."""
    tiempos = defaultdict(list)
    with open(archivo) as f:
        for fila in csv.DictReader(f):
            tiempos[(fila["estrategia"], int(fila["parallelism"]))].append(float(fila["segundos"]))
    return {clave: sum(v) / len(v) for clave, v in tiempos.items()}


datos = {nombre: promedios(ruta) for nombre, ruta in FUENTES.items() if ruta.exists()}
# Solo se comparan las estrategias que están en los dos lados
estrategias = sorted(set.intersection(*[{e for e, _ in d} for d in datos.values()]))

filas = []
for nombre, d in datos.items():
    for e in estrategias:
        t1 = d[(e, 1)]
        for p in sorted(p for est, p in d if est == e):
            s = t1 / d[(e, p)]
            filas.append([nombre, e, p, round(d[(e, p)], 2), round(s, 3), round(s / p, 3)])

print(f"{'dónde':<8} {'estrategia':<10} {'p':>3} {'T(p) s':>8} {'S(p)':>6} {'E(p)':>6}")
for f in filas:
    print(f"{f[0]:<8} {f[1]:<10} {f[2]:>3} {f[3]:>8} {f[4]:>6} {f[5]:>6}")

fig, ejes = plt.subplots(1, 3, figsize=(15, 4.5))
estilos = {"kind": "-", "clúster": "--"}
for nombre in datos:
    for e in estrategias:
        puntos = [f for f in filas if f[0] == nombre and f[1] == e]
        ps = [f[2] for f in puntos]
        for eje, col in zip(ejes, [3, 4, 5]):
            eje.plot(ps, [f[col] for f in puntos], estilos[nombre], marker="o", label=f"{nombre} - {e}")

ps = sorted({f[2] for f in filas})
ejes[1].plot(ps, ps, ":", color="gray", label="ideal")
ejes[2].axhline(1, linestyle=":", color="gray", label="ideal")
for eje, titulo, etiqueta in zip(ejes, ["Tiempo de pared", "Speedup", "Eficiencia"],
                                 ["T(p) [s]", "S(p) = T(1)/T(p)", "E(p) = S(p)/p"]):
    eje.set_title(titulo)
    eje.set_xlabel("Pods en paralelo (parallelism)")
    eje.set_ylabel(etiqueta)
    eje.set_xticks(ps)
    eje.grid(alpha=0.3)
ejes[0].legend(fontsize=8)
fig.suptitle("kind (1 laptop) vs. clúster real k3s - imagewoof, 16 tareas")
fig.tight_layout()
salida = Path("examen/resultados/kind-vs-cluster.png")
salida.parent.mkdir(parents=True, exist_ok=True)
fig.savefig(salida, dpi=150)
print(f"Guardado: {salida}")

# Fotos por segundo: 3,929 fotos entre el tiempo del Job
FOTOS = 3929
plt.figure(figsize=(9, 4.5))
nombres = [(n, e) for n in datos for e in estrategias]
ancho = 0.8 / len(nombres)
for k, (n, e) in enumerate(nombres):
    puntos = {f[2]: FOTOS / f[3] for f in filas if f[0] == n and f[1] == e}
    xs = [i + (k - (len(nombres) - 1) / 2) * ancho for i, p in enumerate(ps) if p in puntos]
    barras = plt.bar(xs, [puntos[p] for p in ps if p in puntos], ancho, label=f"{n} - {e}",
                     hatch="//" if n == "clúster" else None, edgecolor="white")
    plt.bar_label(barras, fmt="%.0f", fontsize=7)
plt.xticks(range(len(ps)), ps)
plt.xlabel("Pods en paralelo (parallelism)")
plt.ylabel("Fotos por segundo")
plt.title(f"Rendimiento: {FOTOS:,} fotos / T(p)")
plt.grid(axis="y", alpha=0.3)
plt.legend(fontsize=8)
plt.tight_layout()
plt.savefig(salida.with_name("fotos-por-segundo.png"), dpi=150)
print(f"Guardado: {salida.with_name('fotos-por-segundo.png')}")
