#!/usr/bin/env python3
"""El principio y la foto principal de todos los artículos con coordenadas, de las copias que publica Wikimedia. Uso: principios.py idioma carpeta

En español van todos. En inglés, los que no existen en español y están en cuatro Wikipedias o más.
Deja principios-IDIOMA.tsv.gz: título, foto, texto (con \\n escrito).
"""
import concurrent.futures
import csv
import gzip
import json
import pathlib
import re
import subprocess
import sys
import tempfile
import time

import pyarrow.parquet as pq

IDIOMA, SALE = sys.argv[1], pathlib.Path(sys.argv[2])
SALE.mkdir(parents=True, exist_ok=True)
csv.field_size_limit(1 << 30)
SITIO = "https://huggingface.co"
COPIA = "20231101"
curl = ["curl", "-sfL", "--retry", "5", "-A", "Mapas/1.0"]
t0 = time.time()
T = rb"'((?:[^'\\]|\\.)*)'"


def tabla(nombre):
    f = subprocess.Popen(f"{' '.join(curl)} https://dumps.wikimedia.org/{IDIOMA}wiki/latest/{IDIOMA}wiki-latest-{nombre}.sql.gz | gzip -dc", shell=True, stdout=subprocess.PIPE, bufsize=1 << 22)
    for l in f.stdout:
        if l.startswith((b"INSERT INTO", b"(")):
            yield l


def lugares():
    if IDIOMA == "es":
        fila = re.compile(rb"\(\d+,(\d+),'earth',1,")
        return {int(p) for l in tabla("geo_tags") for p in fila.findall(l)}, None
    subprocess.run(["gh", "release", "download", "lugares", "-p", "articulos-con-punto-en.tsv.gz", "--clobber"], check=True)
    with gzip.open("articulos-con-punto-en.tsv.gz", "rt") as f:
        return None, {c[0] for c in csv.reader(f, delimiter="\t", quoting=csv.QUOTE_NONE) if int(c[5]) >= 4 and not c[6]}


def fotos():
    fila = re.compile(rb"\((\d+),'page_image_free'," + T)
    return {int(p): re.sub(rb"\\(.)", rb"\1", f).decode() for l in tabla("page_props") for p, f in fila.findall(l)}


def entrada(t):
    """Lo que va antes del primer título. En la copia, un título es un renglón corto sin punto, con texto abajo."""
    r = []
    for b in re.split(r"\n\s*\n", t[:12000]):
        renglones = [x.strip() for x in b.split("\n") if x.strip()]
        if not renglones or "|" in renglones[0] or re.match(r"(miniatura|thumb|right|left|derecha|izquierda)\b", renglones[0]):
            continue
        if r and len(renglones[0]) < 80 and renglones[0][-1] not in ".:;,)":
            break
        r += [x for x in renglones if len(x) > 40]
    t = re.sub(r"\(\s*[,;:\s]*\)", "", "\n".join(r))
    t = re.sub(r"\(\s*[,;:]\s*", "(", t)
    return re.sub(r" +([,.;])", r"\1", re.sub(r"[ \u00a0\t]{2,}", " ", t)).strip()[:1500]


ids, titulos = lugares()
print("lugares", len(ids or titulos), round(time.time() - t0), flush=True)
arbol = json.loads(subprocess.run([*curl, f"{SITIO}/api/datasets/wikimedia/wikipedia/tree/main/{COPIA}.{IDIOMA}"], check=True, capture_output=True).stdout)


def uno(ruta):
    with tempfile.NamedTemporaryFile(suffix=".parquet") as f:
        subprocess.run([*curl, "-o", f.name, f"{SITIO}/datasets/wikimedia/wikipedia/resolve/main/{ruta}"], check=True)
        r = []
        for b in pq.ParquetFile(f.name).iter_batches(4000, columns=["id", "title", "text"]):
            for i, t, x in zip(*(b[k].to_pylist() for k in ("id", "title", "text"))):
                if int(i) in ids if ids else t in titulos:
                    r.append((int(i), t, entrada(x)))
    print(ruta, len(r), round(time.time() - t0), flush=True)
    return r


with concurrent.futures.ThreadPoolExecutor(5) as grupo:
    foto = grupo.submit(fotos)
    todos = [x for r in grupo.map(uno, [a["path"] for a in arbol if a["path"].endswith(".parquet")]) for x in r]
    foto = foto.result()
print("fotos", len(foto), round(time.time() - t0), flush=True)
with gzip.open(SALE / f"principios-{IDIOMA}.tsv.gz", "wt") as s:
    for i, t, x in todos:
        s.write("\t".join([t, foto.get(i, ""), x.replace("\\", "").replace("\n", "\\n")]) + "\n")
print("artículos", len(todos), "con foto", sum(i in foto for i, *_ in todos))
