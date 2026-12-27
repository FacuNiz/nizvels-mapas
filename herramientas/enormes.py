#!/usr/bin/env python3
"""Los zooms de cerca de un país que no entra entero en un celular. Se leen de a pedacitos, con internet. Uso: enormes.py dia pais zoom salida/"""
import gzip
import json
import os
import subprocess
import sys

from paises import escribir


def main(dia, pais, zoom, salida):
    os.makedirs(salida, exist_ok=True)
    with gzip.open(os.path.join(os.path.dirname(__file__), "../datos/contornos.geojson.gz")) as f:
        contorno = next(p["geometry"] for p in json.load(f)["features"] if p["id"] == int(pais))
    with open("contorno.geojson", "w") as f:
        json.dump(contorno, f)
    subprocess.run(
        ["go-pmtiles", "extract", f"https://build.protomaps.com/{dia}.pmtiles", "entero.pmtiles", f"--minzoom={zoom}", f"--maxzoom={zoom}", "--region=contorno.geojson", "--download-threads=8"],
        check=True,
        stdout=subprocess.DEVNULL,
    )
    final = os.path.join(salida, f"{pais}-{dia}-z{zoom}.pmtiles")
    cuadros = escribir("entero.pmtiles", final, int(zoom))
    subprocess.run(["go-pmtiles", "verify", final], check=True, stdout=subprocess.DEVNULL)
    print(pais, zoom, cuadros, "cuadritos", os.path.getsize(final) // 1_000_000, "MB")


if __name__ == "__main__":
    main(*sys.argv[1:])
