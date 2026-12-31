#!/usr/bin/env python3
"""Regiones del mundo que no son oficiales pero tienen nombre: las tierras altas de un país, un valle, una costa. Uso: regiones.py carpeta parte

osm        zonas dibujadas en OpenStreetMap (© colaboradores, ODbL), con QLever
wikidata   regiones, sierras, valles y costas de Wikidata (CC0): nombres, punto, partes y lo que hay adentro
montes     GMBA Mountain Inventory v2 (CC BY 4.0): sierras y cordilleras con su contorno
naturales  Ecoregions 2017 (CC BY 4.0)
viajes     las regiones en que Wikivoyage (CC BY-SA 4.0) divide cada país
"""
import bz2
import gzip
import html
import json
import pathlib
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

SALE, QUE = pathlib.Path(sys.argv[1]), sys.argv[2]
SALE.mkdir(exist_ok=True)
QUIEN = {"User-Agent": "Mapas/1.0"}


def bajar(url, datos=None, mas={}, veces=4, espera=280):
    for vez in range(veces):
        try:
            return urllib.request.urlopen(urllib.request.Request(url, datos, {**QUIEN, **mas}), timeout=espera).read()
        except (urllib.error.URLError, TimeoutError, ConnectionError) as e:
            print("de nuevo", url[:90], e, (e.read()[:300] if hasattr(e, "read") else ""), flush=True)
            time.sleep(8 * (vez + 1))
    return None


PREFIJOS = """PREFIX osmkey: <https://www.openstreetmap.org/wiki/Key:>
PREFIX geo: <http://www.opengis.net/ont/geosparql#>
PREFIX wd: <http://www.wikidata.org/entity/>
PREFIX wdt: <http://www.wikidata.org/prop/direct/>
PREFIX rdfs: <http://www.w3.org/2000/01/rdf-schema#>
PREFIX skos: <http://www.w3.org/2004/02/skos/core#>
PREFIX schema: <http://schema.org/>
PREFIX wikibase: <http://wikiba.se/ontology#>
"""


def qlever(base, q):
    """Filas de texto, una lista por columna pedida."""
    for sitio in ("https://qlever.dev/api/", "https://qlever.cs.uni-freiburg.de/api/"):
        r = bajar(sitio + base, urllib.parse.urlencode({"query": PREFIJOS + q}).encode(), {"Accept": "text/tab-separated-values", "Content-Type": "application/x-www-form-urlencoded"}, 2)
        if r is not None:
            return [l.split("\t") for l in r.decode().split("\n")[1:] if l]
    print("NO CONTESTA", q[:120], flush=True)
    return []


def texto(v):
    """De "Hola"@es, o de una dirección, lo que dice."""
    if v.startswith('"'):
        return v[1 : v.rindex('"')].replace('\\"', '"').replace("\\\\", "\\")
    return v.strip("<>").rsplit("/", 1)[-1]


def guardar(nombre, que):
    with gzip.open(SALE / f"regiones-{nombre}.json.gz", "wt") as f:
        json.dump(que, f, ensure_ascii=False, separators=(",", ":"))
    print(nombre, len(que), flush=True)


if QUE == "osm":
    import shapely

    for clave in ("boundary", "natural", "place", "region:type"):
        f = qlever("osm-planet", f"SELECT ?v (COUNT(?x) AS ?n) WHERE {{ ?x osmkey:{clave.replace(':', chr(92) + ':')} ?v . ?x osmkey:name ?m . ?x osmkey:wikidata ?w }} GROUP BY ?v ORDER BY DESC(?n) LIMIT 70")
        print(clave, [(texto(a), b) for a, b in f], flush=True)
    QUIERO = {
        "place": ["region", "historic_region", "cultural_region", "area", "peninsula", "territory"],
        "boundary": ["region", "historic", "historical", "cultural", "traditional", "natural", "natural_region", "geographic", "geographical", "tourism", "tourist", "place", "landscape", "wine", "wine_region", "vineyard", "unofficial", "physiographic", "ecoregion", "comarca", "informal"],
        "natural": ["mountain_range", "massif", "highland", "highlands", "upland", "plateau", "valley", "peninsula", "desert", "hills", "plain", "isthmus", "gorge", "canyon", "basin", "region", "mountain", "mountains", "dune", "dunes", "lowland", "steppe", "delta", "fjord", "mesa", "badlands", "forest", "cape", "coast"],
    }
    r = {}
    for clave, valores in QUIERO.items():
        for v in valores:
            filas = qlever("osm-planet", f'SELECT ?x ?n ?es ?en ?w ?g WHERE {{ ?x osmkey:{clave} "{v}" ; osmkey:name ?n ; geo:hasGeometry/geo:asWKT ?g . OPTIONAL {{ ?x osmkey:name\\:es ?es }} OPTIONAL {{ ?x osmkey:name\\:en ?en }} OPTIONAL {{ ?x osmkey:wikidata ?w }} }}')
            bien = 0
            for x, n, es, en, w, g in filas:
                g = texto(g) if g.startswith('"') else g
                if "POLYGON" not in g[:20]:
                    # Un punto con nombre también sirve: dice que existe y dónde.
                    if g.startswith("POINT") and x not in r:
                        r[x] = [clave, v, texto(n), texto(es) if es else "", texto(en) if en else "", texto(w) if w else "", g]
                    continue
                try:
                    f = shapely.make_valid(shapely.from_wkt(g))
                    o, s, e, t = f.bounds
                    f = shapely.set_precision(f.simplify(max(0.0003, min(0.01, max(e - o, t - s) / 400))), 0.0001)
                    if f.is_empty:
                        continue
                    r[x] = [clave, v, texto(n), texto(es) if es else "", texto(en) if en else "", texto(w) if w else "", shapely.to_wkt(f, rounding_precision=4)]
                    bien += 1
                except Exception as e:
                    print("mal", x, str(e)[:80])
            print(clave, v, len(filas), "con forma", bien, flush=True)
    guardar("osm", r)

elif QUE == "wikidata":
    CLASES = """natural region|cultural region|historical region|geographic region|geographical region|region|tourist region|tourism region|tourist area|mountain range|mountain system|massif|highland|highlands|upland|hill range|hills|plateau|high plateau|valley|glacial valley|river valley|peninsula|desert|plain|lowland|coast|coastal region|coastal plain|seashore|riviera|wine region|wine-producing region|wine-growing region|lake district|lakeland|canyon|gorge|delta|river delta|historical country|historic region|traditional region|landscape|cultural landscape|physiographic region|ecoregion|WWF ecoregion|terrestrial ecoregion|biome|subregion|steppe|savanna|rainforest|tropical forest|forest|woodland|swamp|wetland|marsh|basin|drainage basin|depression|isthmus|metropolitan area|metropolitan region|megalopolis|transnational region|transborder region|cross-border region|economic region|industrial region|agricultural region|homeland|territory|geographic area|geographical feature|badlands|tundra|taiga|salt flat|oasis|fjord|fjord system|archipelago|island group|volcanic field|volcanic belt|mountain group|mountainous region|mountain area|mountain chain|subrange|comarca|natural area|natural landscape|macroregion|informal region|unofficial region|vernacular region|belt region|corridor|geopolitical region|pays|terroir|scenic area|road trip|scenic route""".split("|")
    v = " ".join(f'"{c}"@en' for c in CLASES)
    clases = qlever("wikidata", f"SELECT DISTINCT ?c ?l WHERE {{ VALUES ?l {{ {v} }} ?c rdfs:label ?l . ?i wdt:P31 ?c }}")
    print("clases", len(clases), flush=True)
    cosas = {}
    for c, l in clases:
        q = texto(c)
        for i, p in qlever("wikidata", f"SELECT DISTINCT ?i ?p WHERE {{ ?i wdt:P31 wd:{q} . ?i wdt:P625 ?p . ?a schema:about ?i }}"):
            cosas.setdefault(texto(i), [[], texto(p)])[0].append(texto(l))
        print(texto(l), q, len(cosas), flush=True)
    r = {q: {"c": c, "p": p} for q, (c, p) in cosas.items()}
    ids = sorted(r)
    print("cosas", len(ids), flush=True)
    for a in range(0, len(ids), 8000):
        v = "VALUES ?i { " + " ".join(f"wd:{q}" for q in ids[a : a + 8000]) + " }"
        for i, l in qlever("wikidata", f'SELECT ?i ?l WHERE {{ {v} ?i rdfs:label ?l . FILTER(LANG(?l) IN ("es", "en", "pt", "fr", "it", "de", "mul")) }}'):
            r[texto(i)].setdefault("n", {})[l.rsplit("@", 1)[1]] = texto(l)
        for i, l in qlever("wikidata", f'SELECT ?i ?l WHERE {{ {v} ?i skos:altLabel ?l . FILTER(LANG(?l) IN ("es", "en")) }}'):
            r[texto(i)].setdefault("a", []).append(texto(l))
        for i, l in qlever("wikidata", f"SELECT ?i ?l WHERE {{ {v} ?i wdt:P1705|wdt:P1448 ?l }}"):
            r[texto(i)].setdefault("a", []).append(texto(l))
        for clave, p in (("o", "P402"), ("m", "P3896"), ("pais", "P17"), ("partes", "P527"), ("contiene", "P150"), ("de", "P361"), ("km2", "P2046"), ("en", "P131")):
            for i, x in qlever("wikidata", f"SELECT ?i ?x WHERE {{ {v} ?i wdt:{p} ?x }}"):
                r[texto(i)].setdefault(clave, []).append(texto(x))
        for i, x in qlever("wikidata", f"SELECT ?i ?x WHERE {{ {v} ?i wikibase:sitelinks ?x }}"):
            r[texto(i)]["s"] = int(re.sub(r"\D", "", x.split("^")[0]) or 0)
        # Lo que está en esa sierra o esa región dice hasta dónde llega.
        for i, x in qlever("wikidata", f"SELECT DISTINCT ?i ?x WHERE {{ {v} ?y wdt:P706|wdt:P361|wdt:P276|wdt:P131 ?i ; wdt:P625 ?x }}"):
            r[texto(i)].setdefault("hay", []).append(texto(x)[6:-1])
        print(a, flush=True)
    guardar("wikidata", r)
    mapas = sorted({m for x in r.values() for m in x.get("m", [])})
    print("con mapa en Commons", len(mapas), mapas[:3], flush=True)
    guardar("mapas-de-commons", mapas)

elif QUE == "montes":
    for u in ("https://data.earthenv.org/mountains/standard/GMBA_Inventory_v2.0_standard_300.zip", "https://data.earthenv.org/mountains/standard/GMBA_Inventory_v2.0_standard.zip"):
        d = bajar(u)
        print(u, d and len(d), flush=True)
        if d:
            (SALE / "regiones-montes.zip").write_bytes(d)
            break

elif QUE == "naturales":
    d = bajar("https://storage.googleapis.com/teow2016/Ecoregions2017.zip", espera=600)
    print(d and len(d), flush=True)
    if d:
        (SALE / "regiones-naturales.zip").write_bytes(d)

else:
    r = []
    for idioma in ("en", "es"):
        de = bajar(f"https://dumps.wikimedia.org/{idioma}wikivoyage/latest/{idioma}wikivoyage-latest-pages-articles.xml.bz2", espera=900)
        sql = gzip.decompress(bajar(f"https://dumps.wikimedia.org/{idioma}wikivoyage/latest/{idioma}wikivoyage-latest-page_props.sql.gz", espera=600)).decode("utf-8", "replace")
        q = dict(re.findall(r"\((\d+),'wikibase_item','(Q\d+)'", sql))
        print(idioma, len(de), len(q), flush=True)
        for pagina in bz2.decompress(de).decode("utf-8", "replace").split("<page>")[1:]:
            if "<ns>0</ns>" not in pagina or "<redirect" in pagina:
                continue
            titulo = html.unescape(re.search(r"<title>(.*?)</title>", pagina)[1])
            suyo = q.get(re.search(r"<id>(\d+)</id>", pagina)[1], "")
            t = html.unescape(re.search(r"<text[^>]*>(.*?)</text>", pagina, re.S)[1] if "</text>" in pagina else "")
            tipo = (re.findall(r"\{\{\s*(?:guide|usable|outline|stub|star|gu[ií]a|[uú]til|esbozo)(region|country|city|park|continent|regi[oó]n|pa[ií]s|ciudad|parque|district|state|province)", t, re.I) or [""])[-1].lower()
            en = (re.findall(r"\{\{\s*(?:IsPartOf|partof|est[aá] en|isin)\s*\|\s*([^}|]+)", t, re.I) or [""])[0].strip()
            lista = (re.findall(r"\{\{\s*(?:Regionlist|lista de regiones|regi[oó]nlist)\b(.*?)\n\}\}", t, re.S | re.I) or [""])[0]
            formas = re.findall(r"\{\{\s*mapshapes?\s*\|([^{}]*)\}\}", t, re.I) + re.findall(r"<mapframe[^>]*>(.*?)</mapframe>", t, re.S)
            if lista or formas or tipo in ("region", "región", "park", "parque"):
                r.append({"i": idioma, "t": titulo, "q": suyo, "tipo": tipo, "en": en, "lista": lista[:20000], "formas": [f[:6000] for f in formas][:60]})
    guardar("viajes", r)
