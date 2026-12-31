#!/usr/bin/env python3
"""Regiones del mundo que no son oficiales pero tienen nombre: las tierras altas de un país, un valle, una costa. Uso: regiones.py carpeta parte

osm        zonas dibujadas en OpenStreetMap (© colaboradores, ODbL), con QLever
wikidata   regiones, sierras, valles y costas de Wikidata (CC0): nombres, punto, partes y lo que hay adentro
montes     GMBA Mountain Inventory v2 (CC BY 4.0): sierras y cordilleras con su contorno
naturales  Ecoregions 2017 (CC BY 4.0)
viajes     las regiones en que Wikivoyage (CC BY-SA 4.0) divide cada país, y qué ciudades pone en cada una
formas     el contorno en OpenStreetMap de todo lo anterior y de los municipios que lo arman. Necesita viajes y wikidata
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

elif QUE == "viajes":
    # Qué abarca cada región: sus subregiones, las unidades oficiales que la guía junta en su mapa, y las ciudades que pone adentro.
    paginas, vuelve, regiones = {}, {}, []
    ENLACE = r"\[\[([^\]|#]+)"
    for idioma in ("en", "es"):
        de = bajar(f"https://dumps.wikimedia.org/{idioma}wikivoyage/latest/{idioma}wikivoyage-latest-pages-articles.xml.bz2", espera=900)
        sql = gzip.decompress(bajar(f"https://dumps.wikimedia.org/{idioma}wikivoyage/latest/{idioma}wikivoyage-latest-page_props.sql.gz", espera=600)).decode("utf-8", "replace")
        q = dict(re.findall(r"\((\d+),'wikibase_item','(Q\d+)'", sql))
        for pagina in bz2.decompress(de).decode("utf-8", "replace").split("<page>")[1:]:
            if "<ns>0</ns>" not in pagina:
                continue
            titulo = html.unescape(re.search(r"<title>(.*?)</title>", pagina)[1])
            if m := re.search(r'<redirect title="(.*?)"', pagina):
                vuelve[f"{idioma}:{titulo}"] = f"{idioma}:{html.unescape(m[1])}"
                continue
            suyo = q.get(re.search(r"<id>(\d+)</id>", pagina)[1], "")
            t = html.unescape(re.search(r"<text[^>]*>(.*?)</text>", pagina, re.S)[1] if "</text>" in pagina else "")
            tipo = (re.findall(r"\{\{\s*(?:guide|usable|outline|stub|star|gu[ií]a|[uú]til|esbozo)\s*(region|country|city|park|continent|regi[oó]n|pa[ií]s|ciudad|parque|district|state|province)", t, re.I) or [""])[-1].lower()
            en = (re.findall(r"\{\{\s*(?:IsPartOf|partof|est[aá] en|isin)\s*\|\s*([^}|]+)", t, re.I) or [""])[0].strip().replace("_", " ")
            paginas[f"{idioma}:{titulo}"] = [suyo, tipo, en]
            formas = []
            for f in re.findall(r"\{\{\s*mapshapes?\s*\|((?:[^{}]|\{\{[^{}]*\}\})*)\}\}", t, re.I):
                ids = re.findall(r"Q\d+", " ".join(re.findall(r"wikidata\s*=\s*([^|]*)", f)))
                if ids and "geoline" not in f:
                    formas.append([(re.findall(ENLACE, f) or re.findall(r"title\s*=\s*([^|]*)", f) or [""])[0].strip(), ids])
            subs = []
            for k, n in re.findall(r"\|\s*(?:region|regi[oó]n)(\d+)(?:name|nombre)\s*=\s*([^\n]*)", t, re.I):
                cosas = re.findall(rf"\|\s*(?:region|regi[oó]n){k}(?:items|elementos)\s*=\s*(.*?)\n\s*\|\s*(?:region|regi[oó]n)\d", t, re.S | re.I)
                subs.append([(re.findall(ENLACE, n) or [n])[0].strip(), re.findall(ENLACE, cosas[0]) if cosas else []])
            ciudades = []
            for titulo2, cuerpo in re.findall(r"\n==\s*([^=\n]+?)\s*==[^=](.*?)(?=\n==[^=]|\Z)", t, re.S):
                if re.match(r"(cities|towns|villages|settlements|communities|islands|municipalities|other destinations|ciudades|pueblos|localidades|otros destinos)", titulo2, re.I):
                    for renglon in re.findall(r"\n\s*(?:\*|#|\{\{marker)([^\n]*)", cuerpo):
                        l = re.findall(ENLACE, renglon)
                        ids = re.findall(r"wikidata\s*=\s*(Q\d+)", renglon)
                        if l or ids:
                            ciudades.append([l[0].strip() if l else "", ids[0] if ids else ""])
            if subs or formas or ciudades or tipo in ("region", "región", "park", "parque"):
                regiones.append({"i": idioma, "t": titulo, "q": suyo, "tipo": tipo, "en": en, "subs": subs, "formas": formas, "ciudades": ciudades[:80]})
        print(idioma, len(paginas), len(regiones), flush=True)
    guardar("viajes", {"paginas": paginas, "vuelve": vuelve, "regiones": regiones})
    for t in ("Iceland", "Amalfi Coast", "Costa Brava"):
        print(json.dumps(next((r for r in regiones if r["t"] == t), None), ensure_ascii=False)[:1500], flush=True)

elif QUE == "formas":
    # De todo lo que se nombra, su contorno en OpenStreetMap: el de la región misma y el de cada municipio o provincia que la arma.
    from concurrent.futures import ThreadPoolExecutor
    import shapely

    leer = lambda n: json.load(gzip.open(f"regiones-{n}.json.gz"))
    v, w = leer("viajes"), leer("wikidata")
    chicas = {"valley", "forest", "marsh", "swamp", "plain", "basin", "wetland", "canyon", "depression", "geographical feature", "fjord", "upland", "peninsula", "mountain range", "mountain chain", "desert", "island group"}
    quiero = {q for q, x in w.items() if x.get("s", 0) >= (4 if set(x["c"]) <= chicas else 1)}
    quiero |= {p for q in list(quiero) for p in w[q].get("partes", []) + w[q].get("contiene", [])}
    quiero |= {x[0] for x in v["paginas"].values() if x[0] and x[1] not in ("country", "continent", "district", "país")}
    quiero |= {i for r in v["regiones"] if r["tipo"] != "continent" for f in r["formas"] for i in f[1]} | {c[1] for r in v["regiones"] for c in r["ciudades"] if c[1]}
    # Las regiones de la guía que no entraron por su clase: sus nombres, sus partes y qué son.
    nuevas = sorted({r["q"] for r in v["regiones"] if r["q"] and r["q"] not in w and r["tipo"] not in ("country", "continent", "city", "district")})
    mas = {q: {} for q in nuevas}
    clases = {}
    for a in range(0, len(nuevas), 4000):
        V = "VALUES ?i { " + " ".join(f"wd:{q}" for q in nuevas[a : a + 4000]) + " }"
        for i, c, l in qlever("wikidata", f'SELECT ?i ?c ?l WHERE {{ {V} ?i wdt:P31 ?c . ?c rdfs:label ?l . FILTER(LANG(?l) = "en") }}'):
            mas[texto(i)].setdefault("c", []).append(texto(l))
            clases.setdefault((texto(c), texto(l)), set()).add(texto(i))
    OFICIAL = re.compile(r"municipal|county|district|province|state|commune|city|town|village|prefecture|department|country|administrative|settlement|capital|island|park|governorate|oblast|canton|parish|subdivision|voivod|federated|republic|kingdom|entity|constituen|human|building|station|census", re.I)
    otras = sorted((c for c, i in clases.items() if len(i) >= 2 and not OFICIAL.search(c[1])), key=lambda c: -len(clases[c]))
    print("clases nuevas", [(l, len(clases[c, l])) for c, l in otras], flush=True)
    for c, l in otras:
        for i, x in qlever("wikidata", f"SELECT DISTINCT ?i ?x WHERE {{ ?i wdt:P31 wd:{c} . ?i wdt:P625 ?p . ?i wikibase:sitelinks ?x }}"):
            q = texto(i)
            if q not in w and int(re.sub(r"\D", "", x.split("^")[0]) or 0) >= 2:
                mas.setdefault(q, {}).setdefault("c", []).append(l)
    print("sumadas", len(mas), flush=True)
    ids = sorted(mas)
    for a in range(0, len(ids), 6000):
        V = "VALUES ?i { " + " ".join(f"wd:{q}" for q in ids[a : a + 6000]) + " }"
        for i, l in qlever("wikidata", f'SELECT ?i ?l WHERE {{ {V} ?i rdfs:label ?l . FILTER(LANG(?l) IN ("es", "en", "pt", "fr", "it", "de", "mul")) }}'):
            mas[texto(i)].setdefault("n", {})[l.rsplit("@", 1)[1]] = texto(l)
        for i, l in qlever("wikidata", f'SELECT ?i ?l WHERE {{ {V} ?i skos:altLabel ?l . FILTER(LANG(?l) IN ("es", "en")) }}') + qlever("wikidata", f"SELECT ?i ?l WHERE {{ {V} ?i wdt:P1705|wdt:P1448 ?l }}"):
            mas[texto(i)].setdefault("a", []).append(texto(l))
        for clave, p in (("p", "P625"), ("pais", "P17"), ("partes", "P527"), ("contiene", "P150"), ("km2", "P2046"), ("en", "P131")):
            for i, x in qlever("wikidata", f"SELECT ?i ?x WHERE {{ {V} ?i wdt:{p} ?x }}"):
                if clave == "p":
                    mas[texto(i)]["p"] = texto(x)
                else:
                    mas[texto(i)].setdefault(clave, []).append(texto(x))
        for i, x in qlever("wikidata", f"SELECT ?i ?x WHERE {{ {V} ?i wikibase:sitelinks ?x }}"):
            mas[texto(i)]["s"] = int(re.sub(r"\D", "", x.split("^")[0]) or 0)
        for i, x in qlever("wikidata", f"SELECT DISTINCT ?i ?x WHERE {{ {V} ?y wdt:P706|wdt:P361|wdt:P276|wdt:P131 ?i ; wdt:P625 ?x }}"):
            mas[texto(i)].setdefault("hay", []).append(texto(x)[6:-1])
    guardar("mas", mas)
    quiero |= set(mas) | {p for x in mas.values() for p in x.get("partes", []) + x.get("contiene", [])}
    quiero = sorted(q for q in quiero if re.fullmatch(r"Q\d+", q))
    print("a buscar", len(quiero), flush=True)

    COMO = {"texto": lambda q: f'?x osmkey:wikidata "{q}"', "enlace": lambda q: f"?x <https://osm2rdf.cs.uni-freiburg.de/rdf/key#wikidata> wd:{q}"}
    for n, c in COMO.items():
        print(n, [[c[:60] for c in f] for f in qlever("osm-planet", f"SELECT ?x ?g WHERE {{ {c('Q291004')} . ?x geo:hasGeometry/geo:asWKT ?g }}")], flush=True)
    forma, punto = {}, {}

    def codigo(f):
        """Partes de anillos, en dos milésimas de grado y cada punto como diferencia con el anterior."""
        r = []
        for p in shapely.get_parts(f):
            r.append([])
            for a in [p.exterior, *p.interiors]:
                x = y = 0
                d = []
                for u, v in a.coords[:-1]:
                    u, v = round(u * 2000), round(v * 2000)
                    d += [u - x, v - y]
                    x, y = u, v
                r[-1].append(d)
        return r

    def tanda(ids):
        V = "VALUES ?w { " + " ".join(f'"{q}"' for q in ids) + " }"
        return qlever("osm-planet", f"SELECT ?w ?x ?b ?l ?g WHERE {{ {V} ?x osmkey:wikidata ?w ; geo:hasGeometry/geo:asWKT ?g . OPTIONAL {{ ?x osmkey:boundary ?b }} OPTIONAL {{ ?x osmkey:admin_level ?l }} }}")

    tandas = [quiero[a : a + 1500] for a in range(0, len(quiero), 1500)]
    with ThreadPoolExecutor(3) as varios:
        for k, filas in enumerate(varios.map(tanda, tandas)):
            for q, x, b, l, g in filas:
                q, g = texto(q), texto(g)
                if g.startswith("POINT"):
                    punto.setdefault(q, [round(float(n), 4) for n in g[g.index("(") + 1 : -1].split()])
                    continue
                if "POLYGON" not in g[:14]:
                    continue
                try:
                    f = shapely.set_precision(shapely.make_valid(shapely.from_wkt(g)), 0.0005)
                    if f.is_empty or f.area == 0:
                        continue
                    f = shapely.union_all([p for p in shapely.get_parts(f) if p.geom_type == "Polygon"] or [f])
                    forma.setdefault(q, []).append([texto(b) if b else "", texto(l) if l else "", codigo(f)])
                except Exception as e:
                    print("mal", x, str(e)[:80])
            print(k, len(tandas), len(forma), len(punto), flush=True)
    guardar("puntos", punto)
    guardar("contornos", forma)

elif QUE == "trozo":
    # Lo mismo que `formas`, pero solo lo que se va a usar y repartido entre varios trabajos: el tercer y el cuarto argumento
    # son cuál y de cuántos. Si una tanda no contesta, se prueba por mitades.
    import shapely

    leer = lambda n: json.load(gzip.open(f"regiones-{n}.json.gz"))
    v, w = leer("viajes"), leer("wikidata")
    chicas = {"valley", "forest", "marsh", "swamp", "wetland", "canyon", "gorge", "depression", "basin", "fjord", "plain", "upland", "mountain chain", "glacial valley", "island group", "archipelago", "peninsula", "mountain range", "woodland"}
    fuera = {"historical country", "drainage basin", "geographical feature", "territory", "scenic route", "road trip", "corridor", "WWF ecoregion", "ecoregion", "terrestrial ecoregion"}
    propias = {q for q, x in w.items() if x.get("c") and not set(x["c"]) <= fuera and x.get("s", 0) >= (4 if set(x["c"]) <= chicas else 2)}
    quiero = propias | {p for q in propias for p in w[q].get("partes", []) + w[q].get("contiene", [])}
    quiero |= {x[0] for x in v["paginas"].values() if x[0] and x[1] not in ("country", "continent", "district", "país")}
    quiero |= {i for r in v["regiones"] if r["tipo"] != "continent" for f in r["formas"] for i in f[1]} | {c[1] for r in v["regiones"] for c in r["ciudades"] if c[1]}
    cual, cuantos = int(sys.argv[3]), int(sys.argv[4])
    suyas = sorted(q for q in quiero if re.fullmatch(r"Q\d+", q))[cual::cuantos]
    print("a buscar", len(quiero), "acá", len(suyas), flush=True)
    forma, punto = {}, {}

    def codigo(f):
        """Partes de anillos, en dos milésimas de grado y cada punto como diferencia con el anterior."""
        r = []
        for p in shapely.get_parts(f):
            r.append([])
            for a in [p.exterior, *p.interiors]:
                x = y = 0
                d = []
                for u, z in a.coords[:-1]:
                    u, z = round(u * 2000), round(z * 2000)
                    d += [u - x, z - y]
                    x, y = u, z
                r[-1].append(d)
        return r

    def pedir(ids):
        V = "VALUES ?w { " + " ".join(f'"{q}"' for q in ids) + " }"
        q = f"SELECT ?w ?x ?b ?l ?g WHERE {{ {V} ?x osmkey:wikidata ?w ; geo:hasGeometry/geo:asWKT ?g . OPTIONAL {{ ?x osmkey:boundary ?b }} OPTIONAL {{ ?x osmkey:admin_level ?l }} }}"
        r = bajar("https://qlever.dev/api/osm-planet", urllib.parse.urlencode({"query": PREFIJOS + q}).encode(), {"Accept": "text/tab-separated-values", "Content-Type": "application/x-www-form-urlencoded"}, 1, 100)
        if r is not None:
            return [l.split("\t") for l in r.decode().split("\n")[1:] if l]
        if len(ids) < 20:
            print("SIN RESPUESTA", ids, flush=True)
            return []
        return pedir(ids[: len(ids) // 2]) + pedir(ids[len(ids) // 2 :])

    empezo = time.time()
    for a in range(0, len(suyas), 500):
        for q, x, b, l, g in pedir(suyas[a : a + 500]):
            q, g = texto(q), texto(g)
            if g.startswith("POINT"):
                punto.setdefault(q, [round(float(n), 4) for n in g[g.index("(") + 1 : -1].split()])
            elif "POLYGON" in g[:14]:
                try:
                    f = shapely.set_precision(shapely.make_valid(shapely.from_wkt(g)), 0.0005)
                    ps = [p for p in shapely.get_parts(f) if p.geom_type == "Polygon"]
                    if ps:
                        forma.setdefault(q, []).append([texto(b) if b else "", texto(l) if l else "", codigo(shapely.union_all(ps))])
                except Exception as e:
                    print("mal", x, str(e)[:80])
        print(a, len(suyas), len(forma), len(punto), round(time.time() - empezo), "s", flush=True)
        if a % 2500 == 0 or a + 500 >= len(suyas):
            guardar(f"trozo-{cual}", {"formas": forma, "puntos": punto})
