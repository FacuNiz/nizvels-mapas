#!/usr/bin/env python3
"""Artículos de Wikipedia y puntos de Wikidata de los lugares de datos/pedidos.json. Uso: enciclopedia.py carpeta

Pide de a uno y despacio: sin identificarse, Wikimedia permite unos 10 por minuto.
"""
import json
import pathlib
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

SALE = pathlib.Path(sys.argv[1])
SALE.mkdir(parents=True, exist_ok=True)
PIDE = json.loads((pathlib.Path(__file__).parent.parent / "datos" / "pedidos.json").read_text())
PAUSA = 6.2
COMO = PIDE.get("nombre", "wiki")
ultimo = 0.0


def pedir(sitio, **q):
    global ultimo
    u = f"https://{sitio}/w/api.php"
    datos = urllib.parse.urlencode({"format": "json", "formatversion": 2, "maxlag": 5, **q}).encode()
    for intento in range(12):
        time.sleep(max(0, ultimo + PAUSA - time.monotonic()))
        ultimo = time.monotonic()
        try:
            r = json.load(urllib.request.urlopen(urllib.request.Request(u, datos, headers={"User-Agent": "Mapas/1.0"}), timeout=60))
            if "error" not in r:
                return r
            print(sitio, r["error"].get("code"), flush=True)
            time.sleep(10)
        except urllib.error.HTTPError as e:
            espera = int(e.headers.get("retry-after") or 0)
            print(sitio, e.code, "espera", espera, flush=True)
            time.sleep(max(espera, 15))
        except (OSError, ValueError) as e:
            print(sitio, e, flush=True)
            time.sleep(15)
    raise SystemExit(f"No contesta {sitio}")


def de_a(lista, n):
    lista = sorted(set(lista))
    return [lista[i : i + n] for i in range(0, len(lista), n)]


def guardar(nombre, d):
    (SALE / f"{nombre}.json").write_text(json.dumps(d, ensure_ascii=False))
    print(nombre, len(d), flush=True)


def articulos(idioma, titulos):
    sale = {}
    for grupo in de_a(titulos, 20):
        q = pedir(f"{idioma}.wikipedia.org", action="query", prop="extracts|pageimages|coordinates|description|pageprops", exintro=1, explaintext=1, exlimit=20, piprop="thumbnail", pithumbsize=640, pilimit=50, colimit=50, ppprop="disambiguation|wikibase_item", redirects=1, titles="|".join(grupo)).get("query", {})
        va = {x["from"]: x["to"] for x in [*q.get("normalized", []), *q.get("redirects", [])]}
        hay = {p["title"]: p for p in q.get("pages", []) if not p.get("missing") and "disambiguation" not in p.get("pageprops", {})}
        for t in grupo:
            a = t
            for _ in range(3):
                a = va.get(a, a)
            if p := hay.get(a):
                c = (p.get("coordinates") or [{}])[0]
                sale[t] = {"titulo": p["title"], "texto": p.get("extract", ""), "detalle": p.get("description", ""), "chica": p.get("thumbnail", {}).get("source", ""), "x": c.get("lon"), "y": c.get("lat"), "q": p.get("pageprops", {}).get("wikibase_item")}
    return sale


# Las listas de restaurantes con estrella y de hoteles con llave.
if PIDE.get("estrellas"):
    titulos = set()
    for b in PIDE["estrellas"]:
        titulos |= {m["title"] for m in pedir("en.wikipedia.org", action="query", list="search", srsearch=b, srlimit=100)["query"]["search"]}
    paginas = {}
    for grupo in de_a(titulos, 20):
        for p in pedir("en.wikipedia.org", action="query", prop="revisions", rvprop="content|timestamp", rvslots="main", titles="|".join(grupo))["query"]["pages"]:
            if p.get("revisions"):
                paginas[p["title"]] = [p["revisions"][0]["timestamp"], p["revisions"][0]["slots"]["main"]["content"]]
    guardar(f"{COMO}-estrellas", paginas)

sitios, datos = {}, {}
for grupo in de_a(PIDE["q"], 50):
    for q, e in pedir("www.wikidata.org", action="wbgetentities", ids="|".join(grupo), props="sitelinks", sitefilter="eswiki|enwiki")["entities"].items():
        s = e.get("sitelinks", {})
        if s:
            sitios[q] = ["es", s["eswiki"]["title"]] if "eswiki" in s else ["en", s["enwiki"]["title"]]
guardar(f"{COMO}-sitios", sitios)
en = articulos("en", PIDE["en"] + [t for i, t in sitios.values() if i == "en"])
guardar(f"{COMO}-en", en)
# De los pedidos en inglés, su versión en español, y el punto que dice Wikidata.
for grupo in de_a([en[t]["q"] for t in PIDE["en"] if t in en and en[t]["q"]], 50):
    for q, e in pedir("www.wikidata.org", action="wbgetentities", ids="|".join(grupo), props="sitelinks|claims|labels", sitefilter="eswiki", languages="es|en")["entities"].items():
        p = next((c["mainsnak"]["datavalue"]["value"] for c in e.get("claims", {}).get("P625", []) if "datavalue" in c["mainsnak"]), {})
        datos[q] = {"es": e.get("sitelinks", {}).get("eswiki", {}).get("title"), "nombre": e.get("labels", {}).get("es", {}).get("value"), "x": p.get("longitude"), "y": p.get("latitude")}
guardar(f"{COMO}-datos", datos)
guardar(f"{COMO}-es", articulos("es", PIDE["es"] + [t for i, t in sitios.values() if i == "es"] + [d["es"] for d in datos.values() if d["es"]]))
