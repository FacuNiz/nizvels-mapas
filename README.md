# Mapas

Mapa del mundo hasta zoom 8 en formato PMTiles, para verlo sin internet. Está en [Releases](../../releases).

Datos de © [OpenStreetMap](https://www.openstreetmap.org/copyright), con licencia ODbL, tomados de la versión diaria de [Protomaps](https://protomaps.com).

Al final del archivo va pegado un segundo PMTiles con las alturas del terreno hasta zoom 6 (Terrarium, WebP). Son de © [Mapterhorn](https://mapterhorn.com/attribution) y sus fuentes, que se publican en `fuentes-relieve.json`. Están modificadas: redondeadas a 10 metros y con lo que está bajo el nivel del mar en cero.

En la versión [paises](../../releases/tag/paises) están las calles de cada país, del zoom 9 al 13, un archivo por país. También son de © OpenStreetMap, ODbL. Los contornos con que se recortan salen de [Overture Maps](https://overturemaps.org), ODbL.

Ahí mismo, `subregiones-*.pmtiles` y `ciudades-*.pmtiles` tienen los límites de municipios y ciudades, y `ciudades-lista.tsv.gz` la lista de ciudades de 15.000 habitantes para arriba. Los límites son de [Overture Maps](https://overturemaps.org) y © OpenStreetMap, ODbL. Las ciudades salen de [GeoNames](https://www.geonames.org), CC BY 4.0. Donde no hay un límite publicado va lo construido, según [ESA WorldCover 2021](https://esa-worldcover.org), CC BY 4.0 (© ESA WorldCover project / contiene datos modificados de Copernicus Sentinel 2021), y los edificios de Overture Maps.

En la versión [lugares](../../releases/tag/lugares) hay lugares con nombre de Overture Maps, GeoNames y © OpenStreetMap, y textos de [Wikipedia](https://es.wikipedia.org) (CC BY-SA 4.0) y puntos de [Wikidata](https://www.wikidata.org) (CC0).
