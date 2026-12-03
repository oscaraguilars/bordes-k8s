#!/usr/bin/env bash
# Descarga el dataset y deja solo la carpeta val en datos/entrada/
# Uso: scripts/descargar-datos.sh imagewoof
set -euo pipefail

DATASET=${1:-imagewoof}
case "$DATASET" in
  imagewoof)  URL=https://s3.amazonaws.com/fast-ai-imageclas/imagewoof2.tgz;  CARPETA=imagewoof2/val ;;
  imagenette) URL=https://s3.amazonaws.com/fast-ai-imageclas/imagenette2.tgz; CARPETA=imagenette2/val ;;
  *) echo "Dataset no soportado: $DATASET"; exit 1 ;;
esac

cd "$(dirname "$0")/.."          # siempre trabaja desde la raíz del repo
mkdir -p datos/entrada datos/salida

ARCHIVO=datos/$(basename "$URL")
# Se baja a un .part y solo se renombra si curl terminó bien.
# Así, si la descarga se corta, nunca queda un .tgz incompleto que se reutilice.
if [ ! -f "$ARCHIVO" ]; then
  curl -L --fail -o "$ARCHIVO.part" "$URL"
  mv "$ARCHIVO.part" "$ARCHIVO"
fi

# Solo se extrae val/ y se quitan los 2 primeros niveles: queda datos/entrada/<clase>/<foto>
rm -rf datos/entrada/*
tar -xzf "$ARCHIVO" -C datos/entrada --strip-components=2 "$CARPETA"

N=$(find datos/entrada -type f | wc -l)
echo "DATASET=$DATASET"  >  datos/dataset.env
echo "CARPETA=$CARPETA" >> datos/dataset.env
echo "N_FOTOS=$N"       >> datos/dataset.env

echo "Listo: $N fotos en datos/entrada ($(du -sh datos/entrada | cut -f1))"
