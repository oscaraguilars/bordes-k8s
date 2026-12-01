"""Procesa las fotos que le tocan a un índice del Job y escribe part-XXXX.csv/json."""
import csv
import json
import os
import socket
import sys
import time
from pathlib import Path

import numpy as np
from PIL import Image, ImageFilter

from reparto import elegir_fotos

inicio_total = time.perf_counter()

# Variables acordadas (las pone el Job; los valores por defecto sirven para probar en local)
indice = int(os.environ.get("JOB_COMPLETION_INDEX", 0))
total = int(os.environ.get("TOTAL_TAREAS", 1))
estrategia = os.environ.get("ESTRATEGIA", "block")
max_fotos = int(os.environ.get("MAX_FOTOS", 0))
guardar = os.environ.get("GUARDAR_BORDES", "0") == "1"
corrida = os.environ.get("CORRIDA", "prueba")
fallar = int(os.environ.get("FALLAR_INDICE", -1))
entrada = Path(os.environ.get("ENTRADA", "/data/entrada"))
salida = Path(os.environ.get("SALIDA", "/data/salida")) / corrida
nodo = os.environ.get("NODE_NAME", socket.gethostname())
UMBRAL = 100  # magnitud de Sobel a partir de la cual un píxel cuenta como borde

salida.mkdir(parents=True, exist_ok=True)

# Prueba de fallos: el índice elegido falla solo en su primer intento
marca = salida / ".fallo-hecho"
if indice == fallar and not marca.exists():
    marca.touch()
    print(f"Fallo provocado en el índice {indice}", file=sys.stderr)
    sys.exit(1)


def bordes(img):
    """Grises -> desenfoque gaussiano -> Sobel -> umbral. Regresa una matriz de True/False."""
    gris = img.convert("L").filter(ImageFilter.GaussianBlur(radius=1))
    a = np.asarray(gris, dtype=np.float32)
    gx = (a[:-2, 2:] + 2 * a[1:-1, 2:] + a[2:, 2:]) - (a[:-2, :-2] + 2 * a[1:-1, :-2] + a[2:, :-2])
    gy = (a[2:, :-2] + 2 * a[2:, 1:-1] + a[2:, 2:]) - (a[:-2, :-2] + 2 * a[:-2, 1:-1] + a[:-2, 2:])
    return np.hypot(gx, gy) > UMBRAL


# 1. Listar todas las fotos en el mismo orden en todos los pods
t = time.perf_counter()
fotos = sorted((str(p), p.stat().st_size) for p in entrada.rglob("*") if p.is_file())
if max_fotos > 0:
    fotos = fotos[:max_fotos]
list_seconds = time.perf_counter() - t

# 2. Quedarse solo con las fotos de este índice
mias = elegir_fotos(fotos, indice, total, estrategia)

# 3. Procesarlas
filas = []
errores = 0
t = time.perf_counter()
for ruta, tam in mias:
    try:
        t_foto = time.perf_counter()
        with Image.open(ruta) as img:
            ancho, alto = img.size
            b = bordes(img)
        ms = (time.perf_counter() - t_foto) * 1000
        nombre = str(Path(ruta).relative_to(entrada))
        filas.append([nombre, tam, ancho, alto, round(ms, 2), round(float(b.mean()), 4)])
        if guardar:
            (salida / "bordes").mkdir(exist_ok=True)
            Image.fromarray((b * 255).astype(np.uint8)).save(salida / "bordes" / f"{Path(ruta).stem}.png")
    except Exception as e:  # una foto dañada no detiene al pod
        errores += 1
        print(f"Error en {ruta}: {e}", file=sys.stderr)
compute_seconds = time.perf_counter() - t

# 4. Guardar resultados de este índice
with open(salida / f"part-{indice:04d}.csv", "w", newline="") as f:
    w = csv.writer(f)
    w.writerow(["foto", "bytes", "ancho", "alto", "ms", "proporcion_bordes"])
    w.writerows(filas)

resumen = {
    "indice": indice,
    "nodo": nodo,
    "estrategia": estrategia,
    "n_fotos": len(filas),
    "errores": errores,
    "list_seconds": round(list_seconds, 3),
    "compute_seconds": round(compute_seconds, 3),
    "total_seconds": round(time.perf_counter() - inicio_total, 3),
}
with open(salida / f"part-{indice:04d}.json", "w") as f:
    json.dump(resumen, f, indent=2)

print(json.dumps(resumen))
