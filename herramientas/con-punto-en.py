#!/usr/bin/env python3
"""Todos los artículos de Wikipedia en inglés que tienen coordenadas, de la copia que publica Wikimedia. Uso: con-punto-en.py carpeta

Deja articulos-con-punto-en.tsv.gz: título, tipo, longitud, latitud, número de Wikidata, en cuántas Wikipedias está, título en español,
y las redirecciones que llevan a él separadas con |.
"""
import collections
import concurrent.futures
import gzip
import multiprocessing
import pathlib
import re
import subprocess
import sys
import time

SALE = pathlib.Path(sys.argv[1])
SALE.mkdir(parents=True, exist_ok=True)
AQUI = pathlib.Path("bajado")
AQUI.mkdir(exist_ok=True)
COPIA = "https://dumps.wikimedia.org/enwiki/latest/enwiki-latest-"
INDICE = "pages-articles-multistream-index.txt.bz2"


def bajar(nombre):
    if (AQUI / nombre).exists():
        return
    t0 = time.time()
    subprocess.run(["curl", "-sfL", "--retry", "5", "-A", "Mapas/1.0", "-o", AQUI / nombre, COPIA + nombre], check=True)
    print("bajado", nombre, round((AQUI / nombre).stat().st_size / 1e6), "MB en", round(time.time() - t0), "s", flush=True)


def renglones(tabla):
    f = subprocess.Popen(["gzip", "-dc", AQUI / f"{tabla}.sql.gz"], stdout=subprocess.PIPE, bufsize=1 << 22)
    for l in f.stdout:
        if l.startswith((b"INSERT INTO", b"(")):
            yield l


T = rb"'((?:[^'\\]|\\.)*)'"
limpio = lambda b: re.sub(rb"\\(.)", rb"\1", b).decode("utf-8", "replace").replace("_", " ")

# Dos descargas a la vez, que es lo que Wikimedia permite.
with concurrent.futures.ThreadPoolExecutor(2) as grupo:
    list(grupo.map(bajar, [INDICE, "geo_tags.sql.gz", "langlinks.sql.gz", "page_props.sql.gz", "redirect.sql.gz"]))

t0 = time.time()
puntos, otros = {}, {}
fila = re.compile(rb"\(\d+,(\d+)," + T + rb",(\d),(-?[\d.eE-]+),(-?[\d.eE-]+),(?:[^,']+),(NULL|" + T + rb")")
for l in renglones("geo_tags"):
    for pagina, globo, primero, y, x, _, tipo in fila.findall(l):
        if globo != b"earth":
            continue
        este = (float(x), float(y), tipo.decode())
        if primero == b"1":
            puntos[int(pagina)] = este
        else:
            otros.setdefault(int(pagina), []).append(este)
# A muchos artículos conocidos la tabla les anota el punto como uno más. Con pocos, el primero es el del lugar; con muchos, es una lista.
print("con punto principal", len(puntos), flush=True)
puntos.update((p, v[0]) for p, v in otros.items() if p not in puntos and len(v) <= 3)
print("con punto", len(puntos), round(time.time() - t0), flush=True)
assert len(puntos) > 500_000 or "ensayo" in sys.argv


def numeros():
    r, fila = {}, re.compile(rb"\((\d+),'wikibase_item'," + T)
    for l in renglones("page_props"):
        r.update((int(p), q.decode()) for p, q in fila.findall(l) if int(p) in puntos)
    return r


def idiomas():
    cuantas, es, fila = collections.Counter(), {}, re.compile(rb"\((\d+),'([^']+)'," + T + rb"\)")
    for l in renglones("langlinks"):
        for p, idioma, titulo in fila.findall(l):
            if (p := int(p)) in puntos:
                cuantas[p] += 1
                if idioma == b"es":
                    es[p] = limpio(titulo)
    return cuantas, es


def apuntan():
    """Número de la redirección → título adonde lleva, solo entre artículos."""
    fila = re.compile(rb"\((\d+),0," + T)
    return {int(p): limpio(a) for l in renglones("redirect") for p, a in fila.findall(l)}


def titulos(cuales):
    f = subprocess.Popen(["bzip2", "-dc", AQUI / INDICE], stdout=subprocess.PIPE, bufsize=1 << 22)
    r = {}
    for l in f.stdout:
        _, p, t = l.split(b":", 2)
        if int(p) in cuales:
            r[int(p)] = t.decode().rstrip("\n").replace("&amp;", "&").replace("&quot;", '"')
    return r


with concurrent.futures.ProcessPoolExecutor(3, multiprocessing.get_context("fork")) as grupo:
    n, i, a = grupo.submit(numeros), grupo.submit(idiomas), grupo.submit(apuntan)
    a = a.result()
    print("redirecciones", len(a), round(time.time() - t0), flush=True)
    suyos = titulos(puntos.keys())
    print("títulos", len(suyos), round(time.time() - t0), flush=True)
    buenos = set(suyos.values())
    a = {p: t for p, t in a.items() if t in buenos}
    desde = collections.defaultdict(list)
    for p, t in titulos(a.keys()).items():
        desde[a[p]].append(t)
    print("desde", len(desde), round(time.time() - t0), flush=True)
    n = n.result()
    cuantas, es = i.result()
print("numeros", len(n), "en español", len(es), round(time.time() - t0), flush=True)
with gzip.open(SALE / "articulos-con-punto-en.tsv.gz", "wt") as s:
    for p, t in suyos.items():
        x, y, tipo = puntos[p]
        s.write("\t".join([t, tipo, str(round(x, 5)), str(round(y, 5)), n.get(p, ""), str(cuantas[p] + 1), es.get(p, ""), "|".join(desde.get(t, []))]) + "\n")
print("artículos", len(suyos))
