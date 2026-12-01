"""Une los part-XXXX.csv/json de una corrida en resultados.csv y summary.json, y arma el mosaico."""
import csv
import json
import sys
from pathlib import Path

from PIL import Image

# Uso: python merge.py <carpeta de la corrida>   (por ejemplo /data/salida/demo)
carpeta = Path(sys.argv[1] if len(sys.argv) > 1 else "/data/salida/prueba")

# 1. Unir todos los CSV en uno solo
partes_csv = sorted(carpeta.glob("part-*.csv"))
with open(carpeta / "resultados.csv", "w", newline="") as salida:
    w = csv.writer(salida)
    w.writerow(["indice", "foto", "bytes", "ancho", "alto", "ms", "proporcion_bordes"])
    for p in partes_csv:
        indice = int(p.stem.split("-")[1])
        with open(p) as f:
            for fila in list(csv.reader(f))[1:]:  # se salta el encabezado
                w.writerow([indice] + fila)

# 2. Resumen con el desbalance I = max(t_i) / promedio(t_i)
partes = [json.loads(p.read_text()) for p in sorted(carpeta.glob("part-*.json"))]
tiempos = [p["compute_seconds"] for p in partes]
promedio = sum(tiempos) / len(tiempos)
pods_por_nodo = {}
for p in partes:
    pods_por_nodo[p["nodo"]] = pods_por_nodo.get(p["nodo"], 0) + 1

resumen = {
    "tareas": len(partes),
    "fotos": sum(p["n_fotos"] for p in partes),
    "errores": sum(p["errores"] for p in partes),
    "compute_max": max(tiempos),
    "compute_promedio": round(promedio, 3),
    "desbalance": round(max(tiempos) / promedio, 3) if promedio > 0 else None,
    "pods_por_nodo": pods_por_nodo,
}
(carpeta / "summary.json").write_text(json.dumps(resumen, indent=2))
print(json.dumps(resumen))

# 3. Mosaico 4x4 con las primeras imágenes de bordes (solo si se guardaron)
bordes = sorted((carpeta / "bordes").glob("*.png"))[:16]
if bordes:
    lado = 256
    mosaico = Image.new("L", (4 * lado, 4 * lado))
    for k, ruta in enumerate(bordes):
        with Image.open(ruta) as img:
            mosaico.paste(img.resize((lado, lado)), ((k % 4) * lado, (k // 4) * lado))
    mosaico.save(carpeta / "mosaico.png")
    print(f"Mosaico con {len(bordes)} imágenes en {carpeta / 'mosaico.png'}")
