#!/usr/bin/env python3
"""Todos los artículos de Wikipedia en español que tienen coordenadas, de la copia que publica Wikimedia. Uso: con-punto.py carpeta

Deja articulos-con-punto.tsv.gz: título, tipo, longitud, latitud, largo del artículo.
"""
import gzip
import pathlib
import re
import sys
import time
import urllib.request

SALE = pathlib.Path(sys.argv[1])
SALE.mkdir(parents=True, exist_ok=True)
COPIA = "https://dumps.wikimedia.org/eswiki/latest/eswiki-latest-%s.sql.gz"
FILA = re.compile(rb"\(((?:'(?:[^'\\]|\\.)*'|[^'()])*)\)[,;]")
CAMPO = re.compile(rb"'((?:[^'\\]|\\.)*)'|([^,']+)")


def filas(tabla):
    t0, n = time.time(), 0
    with urllib.request.urlopen(urllib.request.Request(COPIA % tabla, headers={"User-Agent": "Mapas/1.0"}), timeout=120) as r, gzip.open(r) as f:
        for l in f:
            # Según la versión, las filas van en el renglón del INSERT o en los de abajo.
            if l.startswith((b"INSERT INTO", b"(")):
                for m in FILA.finditer(l):
                    c = [a if a or not b else b for a, b in CAMPO.findall(m[1])]
                    if not n:
                        print(tabla, l[:160], c, flush=True)
                    n += 1
                    yield c
    print(tabla, n, "filas,", round(time.time() - t0), "s", flush=True)


puntos = {}
for c in filas("geo_tags"):
    if c[2] == b"earth" and c[3] == b"1":
        puntos[c[1]] = (float(c[4]), float(c[5]), b"" if c[7] == b"NULL" else c[7])
print("con punto", len(puntos), flush=True)
assert puntos
n = 0
with gzip.open(SALE / "articulos-con-punto.tsv.gz", "wt") as s:
    for c in filas("page"):
        if c[1] == b"0" and c[3] == b"0" and c[0] in puntos:
            y, x, tipo = puntos[c[0]]
            titulo = re.sub(rb"\\(.)", rb"\1", c[2]).decode().replace("_", " ")
            s.write(f"{titulo}\t{tipo.decode()}\t{round(x, 4)}\t{round(y, 4)}\t{int(c[9])}\n")
            n += 1
            if n % 40000 == 1:
                print(titulo, tipo.decode(), x, y, int(c[9]), flush=True)
print("artículos", n)
assert n > 100000
