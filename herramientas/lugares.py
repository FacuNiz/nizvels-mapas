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


def lugares(rubros, minimo):
    db = base()
    de = f"read_parquet('{S3}/theme=places/type=place/*', hive_partitioning=true)"
    hay = {r[0] for r in db.execute(f"describe select * from {de} limit 1").fetchall()}
    print(sorted(hay), flush=True)
    rubro = "lower(concat_ws(' ', " + ", ".join(f"cast({c} as varchar)" for c in ("categories", "basic_category", "taxonomy") if c in hay) + "))"
    estado = "operating_status" if "operating_status" in hay else "null"
    db.execute(f"""copy (
      select names.primary n, nullif(array_to_string(list_distinct(map_values(names.common)), '|'), '') otros, addresses[1].country pais, addresses[1].locality ciudad,
             addresses[1].freeform calle, websites[1] web, phones[1] tel, round(confidence, 2)::float c, categories.primary rubro, {estado} estado,
             round((bbox.xmin + bbox.xmax) / 2, 5) x, round((bbox.ymin + bbox.ymax) / 2, 5) y
      from {de} where names.primary is not null and confidence >= {minimo} and regexp_matches({rubro}, '{rubros}')
    ) to '{SALE}/{QUE}.parquet' (format parquet, compression zstd, compression_level 9)""")
    print(db.execute(f"select count(*) from '{SALE}/{QUE}.parquet'").fetchone())


if QUE == "dormir":
    lugares("hotel|resort|lodg|accommodation|bed_and_breakfast|hostel|guest_house|riad|ryokan|retreat|safari|cruise|\\binn\\b", 0)
elif QUE == "comer":
    lugares("restaurant|bistro|brasserie|gastropub|steakhouse|diner|eat_and_drink|food_and_drink", 0.3)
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
