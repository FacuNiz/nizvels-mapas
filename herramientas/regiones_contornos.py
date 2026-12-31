#!/usr/bin/env python3
"""Hasta dónde llegan las regiones con nombre, y los municipios y provincias que las arman. Uso: regiones_contornos.py carpeta overture|osm|unidades

overture  los límites de municipios y provincias, y las sierras, valles y penínsulas dibujadas (Overture Maps, ODbL), por su número de Wikidata
unidades  todas las provincias y condados del mundo con su nombre, y los municipios de unidades.txt (Overture Maps)
osm       las regiones que no son oficiales, de OpenStreetMap (© colaboradores, ODbL), con Overpass: un pedido por vez
"""
import gzip
import json
import pathlib
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

import shapely

SALE, QUE = pathlib.Path(sys.argv[1]), sys.argv[2]
SALE.mkdir(exist_ok=True)
S3 = "s3://overturemaps-us-west-2/release/2026-12-16.0"
forma, punto = {}, {}


def codigo(f):
    """Partes de anillos, en dos milésimas de grado y cada punto como diferencia con el anterior."""
    r = []
    for p in shapely.get_parts(f):
        if p.geom_type != "Polygon":
            continue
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


def sumar(q, que, nivel, g):
    f = shapely.set_precision(shapely.make_valid(g), 0.0005)
    if f.area:
        forma.setdefault(q, []).append([que, nivel, codigo(f)])


def guardar(mas={}):
    # Con otro nombre hasta que está entero: si se corta el tiempo, lo último que se guardó sirve.
    de = pathlib.Path(f"{QUE}.gz")
    with gzip.open(de, "wt") as f:
        json.dump({"formas": forma, "puntos": punto, **mas}, f, ensure_ascii=False, separators=(",", ":"))
    de.replace(SALE / f"regiones-trozo-{QUE}.json.gz")
    print(len(forma), "contornos", len(punto), "puntos", flush=True)


if QUE == "overture":
    import duckdb

    leer = lambda n: json.load(gzip.open(f"regiones-{n}.json.gz"))
    v, w = leer("viajes"), leer("wikidata")
    quiero = {q for q, x in w.items() if x.get("s", 0) >= 2}
    quiero |= {p for q in quiero for p in w[q].get("partes", []) + w[q].get("contiene", [])}
    quiero |= {x[0] for x in v["paginas"].values()} | {i for r in v["regiones"] for f in r["formas"] for i in f[1]} | {c[1] for r in v["regiones"] for c in r["ciudades"]}
    quiero = sorted(q for q in quiero if re.fullmatch(r"Q\d+", q))
    print("a buscar", len(quiero), flush=True)
    db = duckdb.connect()
    db.execute("INSTALL spatial; LOAD spatial; INSTALL httpfs; LOAD httpfs; SET s3_region='us-west-2'; SET preserve_insertion_order=false; SET http_retries=8")
    pathlib.Path("quiero.csv").write_text("q\n" + "\n".join(quiero))
    db.execute("CREATE TABLE quiero AS SELECT * FROM read_csv('quiero.csv', header=true, columns={'q': 'VARCHAR'})")
    empezo = time.time()
    db.execute(f"CREATE TABLE d AS SELECT id, wikidata q, subtype, ST_X(geometry) x, ST_Y(geometry) y FROM read_parquet('{S3}/theme=divisions/type=division/*') WHERE wikidata IN (SELECT q FROM quiero)")
    print("divisiones", db.execute("SELECT subtype, count(*) FROM d GROUP BY 1").fetchall(), round(time.time() - empezo), "s", flush=True)
    for q, x, y in db.execute("SELECT q, x, y FROM d").fetchall():
        punto.setdefault(q, [round(x, 4), round(y, 4)])
    db.execute(f"CREATE TABLE a AS SELECT d.q, d.subtype, ST_AsWKB(ST_SimplifyPreserveTopology(a.geometry, 0.0003)) g FROM read_parquet('{S3}/theme=divisions/type=division_area/*') a JOIN d ON a.division_id = d.id WHERE a.is_land")
    print("áreas", round(time.time() - empezo), "s", flush=True)
    for q, t, g in db.execute("SELECT * FROM a").fetchall():
        sumar(q, "administrative", t, shapely.from_wkb(bytes(g)))
    guardar()
    for tipo in ("land", "land_use"):
        filas = db.execute(f"SELECT wikidata, class, ST_AsWKB(ST_SimplifyPreserveTopology(geometry, 0.0003)) FROM read_parquet('{S3}/theme=base/type={tipo}/*') WHERE wikidata IN (SELECT q FROM quiero) AND ST_GeometryType(geometry)::VARCHAR LIKE '%POLYGON'").fetchall()
        print(tipo, len(filas), round(time.time() - empezo), "s", flush=True)
        for q, c, g in filas:
            sumar(q, c or tipo, "", shapely.from_wkb(bytes(g)))
        guardar()

elif QUE == "unidades":
    import duckdb

    piden = [(l.split("|")[0], n.strip().lower()) for l in open(pathlib.Path(__file__).parent / "unidades.txt") for n in l.split("|")[1].split(",")]
    db = duckdb.connect()
    db.execute("INSTALL spatial; LOAD spatial; INSTALL httpfs; LOAD httpfs; SET s3_region='us-west-2'; SET preserve_insertion_order=false; SET http_retries=8")
    db.execute("CREATE TABLE p (c VARCHAR, n VARCHAR)")
    db.executemany("INSERT INTO p VALUES (?, ?)", piden)
    filas = db.execute(f"""SELECT country, region, subtype, names.primary, list_distinct(map_values(names.common)), ST_AsWKB(ST_SimplifyPreserveTopology(geometry, 0.0005))
        FROM read_parquet('{S3}/theme=divisions/type=division_area/*') WHERE is_land AND names.primary IS NOT NULL
        AND (subtype IN ('region', 'county') OR (subtype IN ('localadmin', 'locality') AND (country, lower(names.primary)) IN (SELECT (c, n) FROM p)))""").fetchall()
    van = []
    for c, r, t, n, otros, g in filas:
        f = shapely.set_precision(shapely.make_valid(shapely.from_wkb(bytes(g))), 0.0005)
        if f.area:
            van.append([c, r or "", t, n, sorted(otros or [])[:60], codigo(f)])
    with gzip.open(SALE / "regiones-unidades.json.gz", "wt") as f:
        json.dump(van, f, ensure_ascii=False, separators=(",", ":"))
    print(len(van), "unidades")
    hay = {(v[0], v[3].lower()) for v in van}
    print("no están", [x for x in piden if x not in hay])

elif QUE.startswith("osm"):
    # osm-1-3: la segunda de tres partes.
    k, de = (int(x) for x in (QUE.split("-") + ["0", "1"])[1:3]) if "-" in QUE else (0, 1)

    def pedir(q):
        for vez in range(4):
            try:
                r = urllib.request.Request("https://overpass-api.de/api/interpreter", urllib.parse.urlencode({"data": q}).encode(), {"User-Agent": "Mapas/1.0"})
                return json.load(urllib.request.urlopen(r, timeout=400))["elements"]
            except (urllib.error.URLError, TimeoutError, ConnectionError, ValueError) as e:
                print("falló", e, flush=True)
                if getattr(e, "code", 0) in (400, 403):
                    raise
                time.sleep(45 * (vez + 1))
        return []

    TIENEN = '["place"="region"]', '["region:type"]', '["boundary"~"^(region|historic|natural|tourism|touristic|landscape|cultural|geographic|geographical|statistical_region|wine|viticulture)$"]', '["natural"~"^(mountain_range|valley|peninsula|plateau|desert|plain|isthmus|highland|highlands|basin|delta|coastline_region)$"]["wikidata"]'
    todas = {}
    for t in TIENEN:
        for e in pedir(f"[out:json][timeout:300];rel{t}[name];out tags;"):
            todas[e["id"]] = e["tags"]
        print(t, len(todas), flush=True)
        time.sleep(5)
    fuera = [i for i, t in todas.items() if t.get("boundary") in ("administrative", "political", "postal_code", "census") or t.get("admin_level")]
    for i in fuera:
        if todas[i].get("place") != "region" and "region:type" not in todas[i]:
            del todas[i]
    print("quedan", len(todas), [t.get("name:en", t["name"]) for t in list(todas.values())[:60]], flush=True)
    otros = {}
    ids = sorted(todas)[k::de]
    for a in range(0, len(ids), 60):
        for e in pedir(f"[out:json][timeout:300];rel(id:{','.join(map(str, ids[a : a + 60]))});out geom;"):
            lineas = [shapely.LineString([(p["lon"], p["lat"]) for p in m["geometry"] if p]) for m in e.get("members", []) if m["type"] == "way" and len([p for p in m.get("geometry", []) if p]) > 1]
            if not lineas:
                continue
            f = shapely.build_area(shapely.union_all(lineas))
            if f is None or f.is_empty:
                continue
            f = f.simplify(0.0003)
            t = todas[e["id"]]
            q = t.get("wikidata", "")
            q = q if re.fullmatch(r"Q\d+", q) else f"r{e['id']}"
            sumar(q, t.get("boundary") or t.get("place") or t.get("natural") or "region", t.get("admin_level", ""), f)
            otros[q] = {k: v for k, v in t.items() if k in ("name", "name:es", "name:en", "alt_name", "place", "region:type", "boundary", "natural")}
        print(a, len(ids), len(forma), flush=True)
        if a % 600 == 0:
            guardar({"rotulos": otros})
        time.sleep(3)
    guardar({"rotulos": otros})
