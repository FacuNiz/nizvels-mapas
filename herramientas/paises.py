#!/usr/bin/env python3
"""Las calles de cada país, del zoom 9 al 13. Uso: paises.py dia parte partes salida/

Reparte los países en `partes` grupos y hace el grupo `parte`. Deja ID-DIA.pmtiles y un paises-PARTE.json con el peso y la huella de cada uno.
"""
import gzip
import hashlib
import json
import os
import subprocess
import sys
from multiprocessing import Pool

from pmtiles.reader import MmapSource, Reader, all_tiles
from pmtiles.writer import Writer

from aliviar import aliviar

DESDE, HASTA = 9, 13
# Un país más pesado que esto se deja con un zoom menos. Es para que entre en un celular.
TOPE = 700_000_000


def escribir(entra, sale, hasta):
    with open(entra, "rb") as f, open(sale, "wb") as g, Pool() as varios:
        de = MmapSource(f)
        lector = Reader(de)
        w = Writer(g)
        n = 0
        for ident, datos in varios.imap(aliviar, (t for t in all_tiles(de) if t[0][0] <= hasta), chunksize=64):
            w.write_tile(ident, datos)
            n += 1
        w.finalize({**lector.header(), "max_zoom": hasta}, lector.metadata())
    return n


def main(dia, parte, partes, salida):
    os.makedirs(salida, exist_ok=True)
    with gzip.open(os.path.join(os.path.dirname(__file__), "../datos/contornos.geojson.gz")) as f:
        todos = json.load(f)["features"]
    # Los más grandes primero, repartidos de a uno: ningún grupo se lleva todos los pesados.
    todos.sort(key=lambda p: -len(json.dumps(p["geometry"])))
    hechos = {}
    for p in todos[int(parte) :: int(partes)]:
        ident = p["id"]
        with open("contorno.geojson", "w") as f:
            json.dump(p["geometry"], f)
        subprocess.run(
            ["go-pmtiles", "extract", f"https://build.protomaps.com/{dia}.pmtiles", "entero.pmtiles", f"--minzoom={DESDE}", f"--maxzoom={HASTA}", "--region=contorno.geojson", "--download-threads=8"],
            check=True,
            stdout=subprocess.DEVNULL,
        )
        final = os.path.join(salida, f"{ident}-{dia}.pmtiles")
        for zoom in range(HASTA, DESDE, -1):
            cuadros = escribir("entero.pmtiles", final, zoom)
            if os.path.getsize(final) <= TOPE:
                break
        os.remove("entero.pmtiles")
        subprocess.run(["go-pmtiles", "verify", final], check=True, stdout=subprocess.DEVNULL)
        with open(final, "rb") as f:
            huella = hashlib.file_digest(f, "sha256").hexdigest()
        hechos[str(ident)] = {"version": dia, "bytes": os.path.getsize(final), "sha256": huella, "zoom": zoom}
        print(ident, cuadros, "cuadritos, zoom", zoom, os.path.getsize(final) // 1_000_000, "MB", flush=True)
    with open(os.path.join(salida, f"paises-{parte}.json"), "w") as f:
        json.dump(hechos, f)


if __name__ == "__main__":
    main(*sys.argv[1:])
