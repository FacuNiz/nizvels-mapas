#!/usr/bin/env python3
"""Saca de un mapa de Protomaps lo que la app no dibuja. Uso: aliviar.py entra.pmtiles sale.pmtiles

Los terrenos chicos (parques, barrios) son casi todo el peso desde el zoom 7. La app usa los del zoom 6 y los estira.
"""
import gzip
import sys
from multiprocessing import Pool

from pmtiles.reader import MmapSource, Reader, all_tiles
from pmtiles.tile import zxy_to_tileid
from pmtiles.writer import Writer

NUNCA = {b"pois", b"boundaries", b"buildings", b"transit"}
DE_CERCA = NUNCA | {b"landuse"}


def numero(b, i):
    r = s = 0
    while True:
        c = b[i]
        i += 1
        r |= (c & 127) << s
        s += 7
        if c < 128:
            return r, i


def nombre(b, i, fin):
    """El nombre de una capa: el campo 1. Las demás partes se saltean."""
    while i < fin:
        k, i = numero(b, i)
        n, i = numero(b, i)
        if k == 10:
            return b[i : i + n]
        if k & 7 == 2:
            i += n
    return b""


def aliviar(t):
    (z, x, y), datos = t
    b = gzip.decompress(datos)
    saca = DE_CERCA if z >= 7 else NUNCA
    queda = []
    i = 0
    while i < len(b):
        ini = i
        k, i = numero(b, i)
        assert k == 26, f"{z}/{x}/{y}: esto no es una capa"
        n, i = numero(b, i)
        if nombre(b, i, i + n) not in saca:
            queda.append(b[ini : i + n])
        i += n
    return zxy_to_tileid(z, x, y), gzip.compress(b"".join(queda), 9, mtime=0)


if __name__ == "__main__":
    with open(sys.argv[1], "rb") as entra, open(sys.argv[2], "wb") as sale, Pool() as varios:
        de = MmapSource(entra)
        lector = Reader(de)
        w = Writer(sale)
        n = 0
        for ident, datos in varios.imap(aliviar, all_tiles(de), chunksize=64):
            w.write_tile(ident, datos)
            n += 1
        w.finalize(lector.header(), lector.metadata())
    print(f"{n} cuadritos")
