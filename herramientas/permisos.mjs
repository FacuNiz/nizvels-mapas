// Qué permiso declara cada servidor de fotos aéreas, leído de su propia ficha.
import { writeFileSync, mkdirSync } from 'node:fs';
const F = {
  'br-rj': ['https://pgeo3.rio.rj.gov.br/arcgis/rest/services/Imagens/Mosaico_2024/ImageServer/info/iteminfo?f=json', 'https://pgeo3.rio.rj.gov.br/arcgis/rest/services/Imagens/Mosaico_2024/ImageServer?f=json'],
  'be-wa': ['https://geoservices.wallonie.be/arcgis/rest/services/IMAGERIE/ORTHO_LAST/MapServer/info/iteminfo?f=json', 'https://geoservices.wallonie.be/arcgis/rest/services/IMAGERIE/ORTHO_LAST/MapServer?f=json'],
  'au-tas': ['https://services.thelist.tas.gov.au/arcgis/rest/services/Basemaps/Orthophoto/MapServer?f=json', 'https://services.thelist.tas.gov.au/arcgis/rest/services/Basemaps/Orthophoto/MapServer/info/iteminfo?f=json'],
  'au-nsw': ['https://maps.six.nsw.gov.au/arcgis/rest/services/public/NSW_Imagery/MapServer?f=json', 'https://maps.six.nsw.gov.au/arcgis/rest/services/public/NSW_Imagery/MapServer/info/iteminfo?f=json'],
  'au-qld': ['https://spatial-img.information.qld.gov.au/arcgis/rest/services/Basemaps/LatestStateProgram_AllUsers/ImageServer?f=json', 'https://spatial-img.information.qld.gov.au/arcgis/rest/services/Basemaps/LatestStateProgram_AllUsers/ImageServer/info/iteminfo?f=json'],
  'ca-on': ['https://ws.geoservices.lrc.gov.on.ca/arcgis5/rest/services/AerialImagery/GEO_Imagery_Data_Service_2018to2022/ImageServer?f=json'],
  tw: ['https://wmts.nlsc.gov.tw/wmts?SERVICE=WMTS&REQUEST=GetCapabilities', 'https://maps.nlsc.gov.tw/S09SOA/homePage.action', 'https://data.gov.tw/api/v2/rest/dataset?q=%E6%AD%A3%E5%B0%84%E5%BD%B1%E5%83%8F'],
  hk: ['https://portal.csdi.gov.hk/csdi-webpage/apidoc/MapAPI', 'https://www.landsd.gov.hk/en/survey-mapping/mapping/multi-scale-topographic-mapping/map-api.html', 'https://api.portal.hkmapservice.gov.hk/disclaimer'],
  'no-sj': ['https://geodata.npolar.no/arcgis/rest/services/Basisdata/NP_Ortofoto_Svalbard_WMTS_3857/MapServer?f=json', 'https://geodata.npolar.no/'],
  'be-vl': ['https://geo.api.vlaanderen.be/OMWRGBMRVL/wms?SERVICE=WMS&REQUEST=GetCapabilities&VERSION=1.3.0'],
  ar: ['https://imagenes.ign.gob.ar/geoserver/ows?SERVICE=WMS&REQUEST=GetCapabilities&VERSION=1.3.0', 'https://www.ign.gob.ar/NuestrasActividades/InformacionGeoespacial/CapasSIG'],
  cz: ['https://ags.cuzk.gov.cz/arcgis1/rest/services/ORTOFOTO_WM/MapServer?f=json', 'https://geoportal.cuzk.gov.cz/Default.aspx?mode=TextMeta&text=dSady_podminky&side=dSady_RUIAN'],
  si: ['https://ipi.eprostor.gov.si/jgp/data', 'https://www.e-prostor.gov.si/dostop/dostop-do-podatkov/dostop-do-javnih-geodetskih-podatkov/'],
  ee: ['https://geoportaal.maaamet.ee/est/ruumiandmed/ortofotod/teenused-p620.html', 'https://geoportaal.maaamet.ee/docs/Avaandmed/Licence-of-open-data-of-Estonian-Land-Board.pdf'],
  fi: ['https://kartat.kapsi.fi/'],
  jp: ['https://maps.gsi.go.jp/development/ichiran.html'],
  at: ['https://basemap.at/en/', 'https://basemap.at/standard-5/'],
};
mkdirSync('p', { recursive: true });
const interesa = /(licen[cs][ei]|lizenz|creative|cc[- ]?by|copyright|terms|condi[tc]i|uso |usage|nutzung|授權|開放|使用|free of charge|open data|avoin|k[äa]ytt|podm[ií]nky|AccessConstraints|Fees)/i;
const r = {};
await Promise.all(Object.entries(F).flatMap(([k, us]) => us.map(async (u) => {
  try {
    const q = await fetch(u, { signal: AbortSignal.timeout(40000) }); const t = await q.text();
    const limpio = t.replace(/<script[\s\S]*?<\/script>|<style[\s\S]*?<\/style>/g, ' ').replace(/<[^>]+>/g, '\n').replace(/&nbsp;/g, ' ');
    const L = limpio.split(/\n|(?<=[.;,}])\s*(?=["A-Z])/).map((l) => l.trim()).filter((l) => l.length > 3 && interesa.test(l));
    (r[k] ??= {})[u] = [q.status, t.length, [...new Set(L)].slice(0, 25).map((l) => l.slice(0, 500))];
  } catch (e) { (r[k] ??= {})[u] = String(e.cause?.code ?? e.name); }
})));
mkdirSync('c', { recursive: true });
writeFileSync('c/permisos.json', JSON.stringify(r, null, 1));
