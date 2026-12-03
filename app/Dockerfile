# Imagen bordes:1.0 -> la usa cada pod del Job indexado
FROM python:3.12-slim

WORKDIR /app

# Solo las librerías que usan worker.py y merge.py
RUN pip install --no-cache-dir numpy pillow

COPY reparto.py worker.py merge.py ./

# Por defecto el contenedor procesa las fotos de su índice (JOB_COMPLETION_INDEX)
CMD ["python", "worker.py"]
