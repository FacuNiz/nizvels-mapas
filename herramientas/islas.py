#!/usr/bin/env python3
"""Las islas y los archipiélagos del mundo que tienen nombre, en todos sus idiomas. Uso: islas.py carpeta overture|wikidata

De Overture Maps (base/land, © colaboradores de OpenStreetMap, ODbL): nombres, tipo, un punto adentro y, de los archipiélagos, su forma.
De Wikidata (CC0): cómo se llaman en español y en inglés, y de qué archipiélago es cada isla.
"""
import json
import pathlib
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

SALE, QUE = pathlib.Path(sys.argv[1]), sys.argv[2]
SALE.mkdir(exist_ok=True)
S3 = "s3://overturemaps-us-west-2/release/2026-12-16.0/theme=base/type=land/*"


def sparql(q):
    for vez in range(6):
        try:
            r = urllib.request.Request("https://query.wikidata.org/sparql", urllib.parse.urlencode({"query": q}).encode(), {"User-Agent": "Mapas/1.0", "Accept": "application/sparql-results+json"})
            return json.loads(urllib.request.urlopen(r, timeout=100).read(), strict=False)["results"]["bindings"]
        except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as e:
            print("de nuevo", e, flush=True)
            time.sleep(int(getattr(e, "headers", None) and e.headers.get("Retry-After") or 15) + 5 * vez)
    raise SystemExit("Wikidata no contesta")


if QUE == "overture":
    import duckdb

    db = duckdb.connect()
    db.execute("install httpfs; load httpfs; install spatial; load spatial; set s3_region='us-west-2'; set enable_progress_bar=false; set preserve_insertion_order=false")
    db.execute(f"""create table t as select id, names.primary n, names.common comunes, names.rules reglas, class, subtype, wikidata, geometry g
      from read_parquet('{S3}') where class in ('island', 'islet', 'archipelago', 'peninsula', 'cape', 'desert', 'plain', 'plateau', 'valley') and names.primary is not null""")
    print(db.execute("select subtype, class, st_geometrytype(g) t, count(*), count(wikidata) from t group by all order by 4 desc").fetchall(), flush=True)
    db.execute(f"""copy (select n, to_json(comunes) comunes, to_json(list_transform(reglas, lambda r: r.value)) otros, class, wikidata,
        round(st_x(st_pointonsurface(g)), 6) x, round(st_y(st_pointonsurface(g)), 6) y, round(st_xmin(g), 4) o, round(st_ymin(g), 4) s, round(st_xmax(g), 4) e, round(st_ymax(g), 4) t,
        st_geometrytype(g)::varchar forma, case when class not in ('island', 'islet') and st_dimension(g) = 2 then st_astext(st_reduceprecision(st_simplifypreservetopology(g, 0.001), 0.0001)) end borde
      from t) to '{SALE}/islas-overture.parquet' (format parquet, compression zstd)""")
    print(db.execute("select count(*) from t").fetchone())
else:
    # Grupos de islas: los archipiélagos y lo que Wikidata cuenta como uno.
    grupos = {}
    for clase in ("Q33837", "Q1402592", "Q42523"):
        for b in sparql(f"SELECT ?g ?c WHERE {{ ?g wdt:P31/wdt:P279* wd:{clase}. OPTIONAL {{ ?g wdt:P625 ?c }} }}"):
            grupos[b["g"]["value"].rsplit("/", 1)[1]] = b.get("c", {}).get("value", "")
        print(clase, len(grupos), flush=True)
    ids = sorted(grupos)
    de, nombres = [], {}
    for i in range(0, len(ids), 400):
        v = " ".join(f"wd:{q}" for q in ids[i:i + 400])
        de += [[b["i"]["value"].rsplit("/", 1)[1], b["g"]["value"].rsplit("/", 1)[1], b["c"]["value"]] for b in sparql(
            f"SELECT DISTINCT ?i ?g ?c WHERE {{ VALUES ?g {{ {v} }} {{ ?i wdt:P361 ?g }} UNION {{ ?g wdt:P527 ?i }} UNION {{ ?i wdt:P706 ?g. ?i wdt:P31/wdt:P279* wd:Q23442 }} ?i wdt:P625 ?c }}")]
        time.sleep(1)
    print("miembros", len(de), flush=True)
    # Todas las islas con algún artículo en español o en inglés, y sus nombres.
    islas = {}
    for idioma in ("es", "en"):
        for b in sparql(f"SELECT DISTINCT ?i ?c WHERE {{ ?i wdt:P31/wdt:P279* wd:Q23442; wdt:P625 ?c. ?a schema:about ?i; schema:isPartOf <https://{idioma}.wikipedia.org/> }}"):
            islas[b["i"]["value"].rsplit("/", 1)[1]] = b["c"]["value"]
        print("islas", idioma, len(islas), flush=True)
    todas = sorted({*grupos, *islas, *(x[0] for x in de)})
    for i in range(0, len(todas), 1500):
        v = " ".join(f"wd:{q}" for q in todas[i:i + 1500])
        for b in sparql(f"SELECT ?i ?l (LANG(?l) AS ?k) ?t WHERE {{ VALUES ?i {{ {v} }} {{ ?i rdfs:label ?l. BIND(1 AS ?t) }} UNION {{ ?i skos:altLabel ?l. BIND(2 AS ?t) }} FILTER(LANG(?l) IN ('es', 'en', 'mul')) }}"):
            nombres.setdefault(b["i"]["value"].rsplit("/", 1)[1], []).append([b["k"]["value"], int(b["t"]["value"]), b["l"]["value"]])
        time.sleep(1)
    print("con nombre", len(nombres), flush=True)
    (SALE / "islas-wikidata.json").write_text(json.dumps({"grupos": grupos, "de": de, "islas": islas, "nombres": nombres}, ensure_ascii=False, separators=(",", ":")))
