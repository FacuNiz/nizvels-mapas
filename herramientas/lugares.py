#!/usr/bin/env python3
"""Lugares del mundo con nombre, en archivos chicos para comparar listas sin volver a leer todo. Uso: lugares.py carpeta dormir|comer|naturaleza|buceo

Overture Maps (lugares: CDLA Permissive 2.0; base: © OpenStreetMap, ODbL), GeoNames (CC BY 4.0) y © OpenStreetMap (ODbL).
"""
import json
import pathlib
import sys
import time
import urllib.parse
import urllib.request
import zipfile

SALE, QUE = pathlib.Path(sys.argv[1]), sys.argv[2]
SALE.mkdir(exist_ok=True)
VERSION = "2026-12-16.0"
S3 = f"s3://overturemaps-us-west-2/release/{VERSION}"


def base():
    import duckdb

    db = duckdb.connect()
    db.execute("install httpfs; load httpfs; set s3_region='us-west-2'; set enable_progress_bar=false; set preserve_insertion_order=false")
    return db


def lugares(rubros, minimo, maximo=2):
    db = base()
    de = f"read_parquet('{S3}/theme=places/type=place/*', hive_partitioning=true)"
    hay = {r[0] for r in db.execute(f"describe select * from {de} limit 1").fetchall()}
    print(sorted(hay), flush=True)
    rubro = "lower(concat_ws(' ', " + ", ".join(f"cast({c} as varchar)" for c in ("categories", "basic_category", "taxonomy") if c in hay) + "))"
    estado = "operating_status" if "operating_status" in hay else "null"
    db.execute(f"""copy (
      select names.primary n, nullif(array_to_string(list_distinct(map_values(names.common)), '|'), '') otros, addresses[1].country pais, addresses[1].locality ciudad,
             addresses[1].freeform calle, websites[1] web, phones[1] tel, round(confidence, 2)::float c, basic_category rubro, {estado} estado,
             round((bbox.xmin + bbox.xmax) / 2, 5) x, round((bbox.ymin + bbox.ymax) / 2, 5) y
      from {de} where names.primary is not null and confidence >= {minimo} and confidence < {maximo} and regexp_matches({rubro}, '{rubros}')
    ) to '{SALE}/{QUE}.parquet' (format parquet, compression zstd, compression_level 9)""")
    print(db.execute(f"select count(*) from '{SALE}/{QUE}.parquet'").fetchone())


if QUE == "dormir":
    lugares("hotel|resort|lodg|accommodation|bed_and_breakfast|hostel|guest_house|riad|ryokan|retreat|safari|cruise|\\binn\\b", 0)
elif QUE == "comer":
    lugares("restaurant|bistro|brasserie|gastropub|steakhouse|fine_dining", 0.5)
elif QUE == "comer-resto":
    lugares("restaurant|bistro|brasserie|gastropub|steakhouse|fine_dining|\\bbar\\b|cafe", 0, 0.5)
elif QUE == "por-nombre":
    # Todo lo que se llame igual que alguno de datos/nombres.json, sea lo que sea.
    db = base()
    db.execute("create table pide as select unnest(from_json(content, '[\"VARCHAR\"]')) n from read_text('datos/nombres.json')")
    db.execute(f"""create table hay as
      select names.primary n, nullif(array_to_string(list_distinct(map_values(names.common)), '|'), '') otros, addresses[1].country pais, addresses[1].locality ciudad, basic_category clase,
             round(confidence, 2)::float c, round((bbox.xmin + bbox.xmax) / 2, 5) x, round((bbox.ymin + bbox.ymax) / 2, 5) y
      from read_parquet('{S3}/theme=places/type=place/*', hive_partitioning=true)
      where lower(names.primary) in (select n from pide) or list_has_any(list_transform(map_values(names.common), lambda v: lower(v)), (select list(n) from pide))""")
    print(db.execute("select count(*) from hay").fetchone(), flush=True)
    for tipo in ("land", "water", "land_use", "infrastructure"):
        db.execute(f"""insert into hay
          select names.primary, nullif(array_to_string(list_distinct(map_values(names.common)), '|'), ''), null, null, concat_ws('/', subtype, class), null,
                 round((bbox.xmin + bbox.xmax) / 2, 5), round((bbox.ymin + bbox.ymax) / 2, 5)
          from read_parquet('{S3}/theme=base/type={tipo}/*', hive_partitioning=true)
          where lower(names.primary) in (select n from pide) or list_has_any(list_transform(map_values(names.common), lambda v: lower(v)), (select list(n) from pide))""")
        print(tipo, db.execute("select count(*) from hay").fetchone(), flush=True)
    db.execute(f"copy hay to '{SALE}/por-nombre.json' (format json, array true)")
elif QUE == "wikidata":
    PEDIDOS = {
        "hotel": "?i wdt:P31/wdt:P279* wd:Q27686.", "resort": "?i wdt:P31/wdt:P279* wd:Q875157.", "restaurante": "?i wdt:P31/wdt:P279* wd:Q11707.",
        "michelin": "?i wdt:P4160 [].", "estrella": "?i wdt:P166 wd:Q20824563.", "naufragio": "?i wdt:P31/wdt:P279* wd:Q852190.", "hundido": "?i wdt:P793 wd:Q906512.", "barco": "?i wdt:P31/wdt:P279* wd:Q11446.", "arrecife": "?i wdt:P31/wdt:P279* wd:Q184358.",
    }
    filas = {}
    for que, cual in PEDIDOS.items():
        q = f"SELECT ?i ?c ?l WHERE {{ {cual} ?i wdt:P625 ?c; rdfs:label|skos:altLabel ?l. FILTER(lang(?l) IN ('en','es','de','fr','it','ja','zh','ko','nl','mul')) }}"
        for vez in range(3):
            try:
                r = urllib.request.Request("https://query.wikidata.org/sparql", urllib.parse.urlencode({"query": q}).encode(), {"User-Agent": "Mapas/1.0", "Accept": "application/sparql-results+json"})
                b = json.loads(urllib.request.urlopen(r, timeout=100).read(), strict=False)["results"]["bindings"]
                break
            except Exception as e:
                print(que, e, flush=True)
                time.sleep(15)
        else:
            continue
        for f in b:
            if not f["c"]["value"].startswith("Point("):
                continue
            x, y = map(float, f["c"]["value"][6:-1].split())
            e = filas.setdefault(f["i"]["value"].rsplit("/", 1)[1], {"x": round(x, 5), "y": round(y, 5), "que": que, "n": []})
            if f["l"]["value"] not in e["n"]:
                e["n"].append(f["l"]["value"])
        print(que, len(b), len(filas), flush=True)
    (SALE / "wikidata.json").write_text(json.dumps([{"id": k, **v} for k, v in filas.items()], ensure_ascii=False))
elif QUE == "hoteles-osm-todos":
    # El mundo en cuadros, más chicos donde hay muchos hoteles.
    cuadros = [(o, s, o + 10, s + 10) for o in range(-10, 30, 10) for s in (30, 40, 50)] + [(o, 0, o + 20, 30) for o in range(60, 140, 20)] + [(o, 30, o + 20, 55) for o in range(100, 160, 20)]
    cuadros += [(-180, -60, -100, 15), (-180, 15, -100, 72), (-100, 15, -80, 72), (-80, 15, -30, 72), (-100, -60, -60, 15), (-60, -60, -20, 15), (-20, -40, 30, 30), (30, -40, 60, 30), (30, 30, 60, 72), (-30, 60, 30, 75), (60, 30, 100, 72), (100, 55, 180, 75), (60, -50, 100, 0), (100, -10, 140, 0), (100, -50, 140, -10), (140, -50, 180, 30), (-30, 30, -10, 60)]
    van = ("name", "name:en", "alt_name", "old_name", "official_name", "website", "contact:website", "phone", "contact:phone", "addr:street", "addr:housenumber", "addr:city")
    sale, falla = {}, []
    for c in cuadros:
        caja = f"({c[1]},{c[0]},{c[3]},{c[2]})"
        pedido = f'[out:json][timeout:300][maxsize:1000000000];(nwr["tourism"~"^(hotel|resort)$"]["name"]{caja};nwr["leisure"="resort"]["name"]{caja};nwr["tourism"="guest_house"]["website"]["name"]{caja};);out center tags;'
        for vez in range(4):
            try:
                r = urllib.request.Request(["https://overpass-api.de/api/interpreter", "https://overpass.kumi.systems/api/interpreter"][vez % 2], urllib.parse.urlencode({"data": pedido}).encode(), {"User-Agent": "Mapas/1.0"})
                for e in json.load(urllib.request.urlopen(r, timeout=330))["elements"]:
                    d = e.get("center") or e
                    if "lon" in d:
                        sale[f"{e['type'][0]}{e['id']}"] = {"x": d["lon"], "y": d["lat"], **{k: v for k, v in e["tags"].items() if k in van}}
                break
            except Exception as e:
                print(c, e, flush=True)
                time.sleep(20)
        else:
            falla.append(c)
        print(c, len(sale), flush=True)
    print("sin traer", falla)
    (SALE / "hoteles-osm-todos.json").write_text(json.dumps([{"id": k, **v} for k, v in sale.items()], ensure_ascii=False))
elif QUE == "nombres":
    # Lo que por el nombre parece un hotel aunque tenga otro rubro, y todo lo de los países que son casi solo turismo.
    PALABRAS = "\\b(hotels?|hôtel|resorts?|lodge|suites|villas?|retreat|palace|palacio|palazzo|manor|castle|residences?|camp|ritz|four seasons|mandarin oriental|st\\.? regis|waldorf|fairmont|rosewood|shangri|aman\\w*|six senses|bulgari|bvlgari|hyatt|banyan tree|alila|taj|oberoi|raffles|soneva|belmond|cheval blanc|langham|jumeirah|one&only|capella|como|auberge|firmdale|dorchester|kempinski|sofitel|anantara|w)\\b"
    CHICOS = "'MV','SC','BT','BL','MF','TC','KY','BM','KN','AI','AG','VC','LC','VG','GD','AW','CW','BQ','PF','FJ','PW','BW','RW','MO'"
    db = base()
    db.execute(f"""copy (
      select names.primary n, nullif(array_to_string(list_distinct(map_values(names.common)), '|'), '') otros, addresses[1].country pais, addresses[1].locality ciudad,
             addresses[1].freeform calle, websites[1] web, phones[1] tel, round(confidence, 2)::float c, basic_category rubro, operating_status estado,
             round((bbox.xmin + bbox.xmax) / 2, 5) x, round((bbox.ymin + bbox.ymax) / 2, 5) y
      from read_parquet('{S3}/theme=places/type=place/*', hive_partitioning=true)
      where names.primary is not null and confidence >= 0.4 and (addresses[1].country in ({CHICOS}) or regexp_matches(lower(names.primary), '{PALABRAS}'))
        and not regexp_matches(lower(concat_ws(' ', basic_category, cast(taxonomy as varchar))), 'hotel|resort|lodg|accommodation|bed_and_breakfast|hostel|guest_house|real_estate|school|church|hospital|pharmacy|gas_station|bank')
    ) to '{SALE}/nombres.parquet' (format parquet, compression zstd, compression_level 9)""")
    print(db.execute(f"select count(*) from '{SALE}/nombres.parquet'").fetchone())
elif QUE == "hoteles-osm":
    AREAS = "MV SC BT BL MF TC KY BM KN AI AG VC LC VG GD PF FJ BW RW TZ KE MO ME MU".split()
    pedido = '[out:json][timeout:900];(nwr["tourism"~"^(hotel|resort|guest_house)$"]["stars"~"^5"]["name"];nwr["tourism"="hotel"]["brand"]["name"];nwr["leisure"="resort"]["name"];' + "".join(
        f'area["ISO3166-1"="{a}"]->.{a.lower()};nwr["tourism"~"^(hotel|resort|guest_house|camp_site|chalet)$"]["name"](area.{a.lower()});' for a in AREAS) + ");out center tags;"
    for sitio in ["https://overpass-api.de/api/interpreter", "https://overpass.kumi.systems/api/interpreter", "https://overpass-api.de/api/interpreter"]:
        try:
            r = urllib.request.Request(sitio, urllib.parse.urlencode({"data": pedido}).encode(), {"User-Agent": "Mapas/1.0"})
            datos = json.load(urllib.request.urlopen(r, timeout=1000))["elements"]
            break
        except Exception as e:
            print(sitio, e, flush=True)
            time.sleep(60)
    else:
        sys.exit("Overpass no contesta")
    print(len(datos))
    van = ("name", "name:en", "alt_name", "old_name", "official_name", "brand", "stars", "website", "contact:website", "phone", "contact:phone", "addr:street", "addr:housenumber", "addr:city", "tourism")
    (SALE / "hoteles-osm.json").write_text(json.dumps([{"id": f"{e['type'][0]}{e['id']}", "x": (e.get("center") or e)["lon"], "y": (e.get("center") or e)["lat"], **{k: v for k, v in e["tags"].items() if k in van}} for e in datos if "center" in e or "lon" in e], ensure_ascii=False))
elif QUE == "naturaleza":
    db = base()
    partes = []
    for tipo in ("land", "water"):
        partes.append(f"""select names.primary n, nullif(array_to_string(list_distinct(map_values(names.common)), '|'), '') otros, subtype, class clase,
          round((bbox.xmin + bbox.xmax) / 2, 5) x, round((bbox.ymin + bbox.ymax) / 2, 5) y, round(greatest(bbox.xmax - bbox.xmin, bbox.ymax - bbox.ymin), 4)::float mide
          from read_parquet('{S3}/theme=base/type={tipo}/*', hive_partitioning=true)
          where names.primary is not null and regexp_matches(concat_ws(' ', subtype, class), 'beach|reef|island|islet|archipelago|cape|peninsula|shoal|sand|cave|cliff|rock|bay|strait|lagoon|blue_hole|fjord|ocean|sea|sinkhole|cenote')""")
    db.execute(f"copy ({' union all by name '.join(partes)}) to '{SALE}/naturaleza.parquet' (format parquet, compression zstd)")
    print(db.execute(f"select clase, count(*) from '{SALE}/naturaleza.parquet' group by 1 order by 2 desc limit 30").fetchall(), flush=True)
    urllib.request.urlretrieve("https://download.geonames.org/export/dump/allCountries.zip", "/tmp/g.zip")
    codigos = set("RF RFC RFSU RFU SHL SHLS SHLU SHSU WRCK BNK BNKU RK RKS ISL ISLT ISLS ISLET ATOL PT PTS CAPE HDLD BAY BAYS COVE CHN CHNM LGN CAVE SMTU SMU BCH BCHS PEN SPIT STRT RDGU CNYU PNLU PNLSU KNLU LEDU ANCH HBR INLT GULF SD PRMN CLF CORA".split())
    with zipfile.ZipFile("/tmp/g.zip") as z, z.open("allCountries.txt") as f, open(SALE / "geonames.tsv", "w") as s:
        for l in f:
            c = l.decode().rstrip("\n").split("\t")
            if c[7] in codigos:
                s.write("\t".join((c[0], c[1], c[3], c[7], c[8], c[5], c[4])) + "\n")
else:
    pedido = """[out:json][timeout:900];(
      nwr["sport"~"scuba_diving"]["name"]; nwr["scuba_diving:divespot"]["name"]; nwr["leisure"="dive_centre"]["name"]; nwr["seamark:type"="wreck"]["name"];
      nwr["historic"="wreck"]["name"]; nwr["natural"="reef"]["name"]; nwr["natural"="shoal"]["name"]; nwr["reef"]["name"]; nwr["leisure"="diving"]["name"];
    );out center tags;"""
    for vuelta, sitio in enumerate(["https://overpass-api.de/api/interpreter", "https://overpass.kumi.systems/api/interpreter", "https://overpass-api.de/api/interpreter"]):
        try:
            r = urllib.request.Request(sitio, urllib.parse.urlencode({"data": pedido}).encode(), {"User-Agent": "Mapas/1.0"})
            datos = json.load(urllib.request.urlopen(r, timeout=1000))["elements"]
            break
        except Exception as e:
            print(sitio, e, flush=True)
            time.sleep(60)
    else:
        sys.exit("Overpass no contesta")
    print(len(datos))
    (SALE / "buceo.json").write_text(json.dumps([{"id": f"{e['type'][0]}{e['id']}", "x": (e.get("center") or e)["lon"], "y": (e.get("center") or e)["lat"], **e["tags"]} for e in datos if "center" in e or "lon" in e], ensure_ascii=False))
