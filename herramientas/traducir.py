#!/usr/bin/env python3
"""Pasa al español los artículos que solo están en inglés. Corre en Actions. Uso: traducir.py CARPETA (textos-en.json → textos-traducidos.json)
El modelo es OPUS-MT, de la Universidad de Helsinki (CC BY 4.0). Se usa el original de Marian: la copia de Hugging Face viene en un formato que puede traer programas adentro.
"""
import json
import pathlib
import re
import subprocess
import sys
import time
import urllib.request
import zipfile

import ctranslate2
import sentencepiece

QUIEN = "listas-de-lugares/1.0"


def corto(t, tope=900):
    """Los primeros párrafos, sin cortar una oración."""
    t = re.sub(r"\s*\((?:[^()]*(?:pronunciación|pronounced|listen|/)[^()]*)\)", "", t.strip())
    if len(t) <= tope:
        return t
    fin = max(t.rfind(". ", 0, tope), t.rfind(".\n", 0, tope))
    return t[: fin + 1] if fin > 200 else t[:tope].rsplit(" ", 1)[0] + "…"

SITIO = "https://object.pouta.csc.fi/"
MODELOS = ("Tatoeba-MT-models/eng-spa/opus-2020-08-18.zip", "Tatoeba-MT-models/eng-spa/opus-2021-02-19.zip", "OPUS-MT-models/en-es/opus-2020-01-08.zip")
sale = pathlib.Path(sys.argv[1])

for m in MODELOS:
    try:
        with urllib.request.urlopen(urllib.request.Request(SITIO + m, headers={"User-Agent": QUIEN}), timeout=60) as r, open("modelo.zip", "wb") as f:
            while b := r.read(1 << 22):
                f.write(b)
        print("modelo", m, flush=True)
        break
    except OSError as e:
        print(m, e, flush=True)
else:
    raise SystemExit("No se pudo bajar el modelo")
zipfile.ZipFile("modelo.zip").extractall("original")
subprocess.run(["ct2-opus-mt-converter", "--model_dir", "original", "--output_dir", "modelo", "--quantization", "int8", "--force"], check=True)
de, a = (sentencepiece.SentencePieceProcessor(f"original/{n}.spm") for n in ("source", "target"))
modelo = ctranslate2.Translator("modelo", inter_threads=1, intra_threads=4)

piezas = []
for t, art in json.loads((sale / "textos-en.json").read_text()).items():
    for i, parrafo in enumerate(corto(art["texto"]).split("\n")):
        # No corta en "St. Regis" ni en iniciales.
        piezas += [(t, i, o) for o in re.split(r"(?<=[a-z0-9)\"][.!?])\s+(?=[A-Z\"])", parrafo.strip()) if o]
t0 = time.time()
hechas = modelo.translate_batch([de.encode(o, out_type=str)[:400] for _, _, o in piezas], beam_size=2, max_batch_size=2048, batch_type="tokens", max_decoding_length=450)
r = {}
for (t, i, _), h in zip(piezas, hechas):
    r.setdefault(t, {}).setdefault(i, []).append(a.decode(h.hypotheses[0]))
r = {t: "\n".join(" ".join(o) for _, o in sorted(p.items())) for t, p in r.items()}
(sale / "textos-traducidos.json").write_text(json.dumps(r, ensure_ascii=False))
print("traducidos", len(r), "|", len(piezas), "oraciones en", round(time.time() - t0), "s")
for t in sorted(r)[:: max(1, len(r) // 8)]:
    print("   ", t, "|", r[t][:300].replace("\n", " / "))
