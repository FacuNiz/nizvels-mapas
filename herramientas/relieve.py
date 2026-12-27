#!/usr/bin/env python3
"""Alivia las alturas de Mapterhorn y las pega al final de un mapa. Uso: relieve.py alturas.pmtiles mapa.pmtiles salida.pmtiles

De lejos sobra precisión: se redondean a 10 metros y pesan la mitad. Lo que está bajo el nivel del mar queda en cero.
"""
import io
import shutil
import sys
from concurrent.futures import ProcessPoolExecutor

import numpy as np
from PIL import Image
from pmtiles.reader import MmapSource, Reader, all_tiles
from pmtiles.tile import Compression, TileType, zxy_to_tileid
from pmtiles.writer import Writer

PASO = 10


def aliviar(cuadro):
    (z, x, y), datos = cuadro
    a = np.asarray(Image.open(io.BytesIO(datos)).convert("RGB")).astype(float)
    metros = a[..., 0] * 256 + a[..., 1] + a[..., 2] / 256 - 32768
    v = (np.round(np.maximum(metros, 0) / PASO) * PASO + 32768).astype(int)
    sale = np.zeros(a.shape, np.uint8)
    sale[..., 0], sale[..., 1] = v // 256, v % 256
    b = io.BytesIO()
    Image.fromarray(sale).save(b, "webp", lossless=True, quality=100, method=5)
    return zxy_to_tileid(z, x, y), b.getvalue()


def main(alturas, mapa, salida):
    with open(alturas, "rb") as f, open("relieve.pmtiles", "wb") as g, ProcessPoolExecutor() as varios:
        fuente = MmapSource(f)
        zoom = Reader(fuente).header()["max_zoom"]
        w = Writer(g)
        cuantos = 0
        # map() devuelve en el mismo orden en que entran, que es el que pide el formato.
        for tileid, datos in varios.map(aliviar, all_tiles(fuente), chunksize=8):
            w.write_tile(tileid, datos)
            cuantos += 1
        w.finalize(
            {
                "tile_type": TileType.WEBP,
                "tile_compression": Compression.NONE,
                "min_zoom": 0,
                "max_zoom": zoom,
                "min_lon_e7": -1800000000,
                "min_lat_e7": -850511287,
                "max_lon_e7": 1800000000,
                "max_lat_e7": 850511287,
                "center_zoom": 0,
                "center_lon_e7": 0,
                "center_lat_e7": 0,
            },
            {"attribution": "© Mapterhorn"},
        )
    with open(salida, "wb") as s:
        for parte in (mapa, "relieve.pmtiles"):
            with open(parte, "rb") as p:
                shutil.copyfileobj(p, s)
    print(f"{cuantos} cuadros de relieve, hasta zoom {zoom}")


if __name__ == "__main__":
    main(*sys.argv[1:])
