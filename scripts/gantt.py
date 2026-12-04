"""Línea de tiempo (diagrama de Gantt) de un Job: una barra por pod, en qué nodo corrió y cuándo.
La parte clara de cada barra es el arranque (de que se crea el pod a que arranca el contenedor) y la
oscura es el trabajo. Un pod que falló se marca en rojo. Sirve para ver las tandas de pods, el costo
de arrancar y el reintento de un índice.
Kubernetes guarda las horas en segundos enteros, así que las barras van de segundo en segundo.
Lee los pods del Job con kubectl (usa el KUBECONFIG que esté activo), así que el Job debe existir.
Uso: python scripts/gantt.py <nombre_del_job> <salida.png> [título]
Ejemplo: python scripts/gantt.py bordes-demo resultados/gantt-demo.png"""
import json
import subprocess
import sys
from datetime import datetime

import matplotlib.pyplot as plt
from matplotlib.patches import Patch

job, salida = sys.argv[1], sys.argv[2]
titulo = sys.argv[3] if len(sys.argv) > 3 else f"Job {job}"

pods = json.loads(subprocess.run(["kubectl", "get", "pods", "-l", f"job-name={job}", "-o", "json"],
                                 capture_output=True, text=True, check=True).stdout)["items"]


def hora(texto):
    return datetime.fromisoformat(texto.replace("Z", "+00:00")).timestamp()


filas = []
for pod in pods:
    estado = pod["status"].get("containerStatuses", [{}])[0].get("state", {}).get("terminated")
    if not estado:
        continue  # pod que todavía no termina
    filas.append({
        "indice": int(pod["metadata"]["annotations"]["batch.kubernetes.io/job-completion-index"]),
        "nodo": pod["spec"]["nodeName"],
        "creado": hora(pod["metadata"]["creationTimestamp"]),
        "inicio": hora(estado["startedAt"]),
        "fin": hora(estado["finishedAt"]),
        "fallo": estado["exitCode"] != 0,
    })
if not filas:
    sys.exit(f"El Job {job} no tiene pods terminados")

cero = min(f["creado"] for f in filas)
filas.sort(key=lambda f: (f["indice"], f["creado"]))
nodos = sorted({f["nodo"] for f in filas})
colores = dict(zip(nodos, plt.cm.tab10.colors))

fig, eje = plt.subplots(figsize=(12.5, 0.38 * len(filas) + 1.6))
vistos = set()
for y, f in enumerate(filas):
    color = "tab:red" if f["fallo"] else colores[f["nodo"]]
    # Ancho mínimo de 0.3 s para que se vea un pod que duró menos de un segundo
    trabajo = max(f["fin"] - f["inicio"], 0.3)
    eje.barh(y, f["inicio"] - f["creado"], left=f["creado"] - cero, color=color, alpha=0.3)
    eje.barh(y, trabajo, left=f["inicio"] - cero, color=color)
    etiqueta = f"falló en {f['nodo']}" if f["fallo"] else f["nodo"]
    if f["indice"] in vistos:
        etiqueta = f"reintento en {f['nodo']}"
    vistos.add(f["indice"])
    eje.text(f["inicio"] - cero + trabajo + 0.2, y, etiqueta, va="center", fontsize=8)
eje.set_yticks(range(len(filas)), [f"índice {f['indice']}" for f in filas], fontsize=8)
eje.invert_yaxis()
eje.set_xlabel("Segundos desde que se creó el primer pod")
fin_job = max(f["fin"] for f in filas) - cero
eje.axvline(fin_job, linestyle="--", color="gray")
eje.set_title(f"{titulo}  (termina en {fin_job:.0f} s)")
eje.grid(axis="x", alpha=0.3)
leyenda = [Patch(color=colores[n], label=n) for n in nodos]
leyenda += [Patch(color="gray", alpha=0.3, label="arranque del pod"), Patch(color="gray", label="trabajo")]
if any(f["fallo"] for f in filas):
    leyenda.append(Patch(color="tab:red", label="pod que falló"))
eje.legend(handles=leyenda, fontsize=8, loc="upper left", bbox_to_anchor=(1.01, 1))
fig.tight_layout()
fig.savefig(salida, dpi=150)
print(f"Guardado: {salida}")
