// Prueba qué servicios públicos de fotos aéreas contestan, hasta qué zoom, y saca vistas en 3D con cada uno.
import { chromium } from 'playwright';
import { mkdirSync, readFileSync, writeFileSync } from 'node:fs';
const G = '&style=default&TileMatrixSet=GoogleMapsCompatible&TileMatrix={z}&TileRow={y}&TileCol={x}';
const F = {
  mundo: 'https://tiles.maps.eox.at/wmts/1.0.0/s2cloudless-2025_3857/default/g/{z}/{y}/{x}.jpg',
  suiza: 'https://wmts.geo.admin.ch/1.0.0/ch.swisstopo.swissimage/default/current/3857/{z}/{x}/{y}.jpeg',
  espana: 'https://www.ign.es/wmts/pnoa-ma?service=WMTS&request=GetTile&version=1.0.0&Format=image/jpeg&layer=OI.OrthoimageCoverage' + G,
  francia: 'https://data.geopf.fr/wmts?SERVICE=WMTS&REQUEST=GetTile&VERSION=1.0.0&LAYER=ORTHOIMAGERY.ORTHOPHOTOS&STYLE=normal&FORMAT=image/jpeg&TILEMATRIXSET=PM&TILEMATRIX={z}&TILEROW={y}&TILECOL={x}',
  eeuu: 'https://basemap.nationalmap.gov/arcgis/rest/services/USGSImageryOnly/MapServer/tile/{z}/{y}/{x}',
  japon: 'https://cyberjapandata.gsi.go.jp/xyz/seamlessphoto/{z}/{x}/{y}.jpg',
  austria: 'https://mapsneu.wien.gv.at/basemap/bmaporthofoto30cm/normal/google3857/{z}/{y}/{x}.jpeg',
  holanda: 'https://service.pdok.nl/hwh/luchtfotorgb/wmts/v1_0/Actueel_orthoHR/EPSG:3857/{z}/{x}/{y}.jpeg',
  taiwan: 'https://wmts.nlsc.gov.tw/wmts/PHOTO2/default/GoogleMapsCompatible/{z}/{y}/{x}',
  uruguay: 'https://mapas.ide.uy/geoserver-raster/ortofotos/ows?SERVICE=WMS&VERSION=1.1.1&REQUEST=GetMap&LAYERS=ORTOFOTOS_2019&STYLES=&SRS=EPSG:3857&BBOX={bbox-epsg-3857}&WIDTH=256&HEIGHT=256&FORMAT=image/jpeg',
  altura: 'https://tiles.mapterhorn.com/{z}/{x}/{y}.webp',
};
const V = { // nombre: [fuente, x, y, zoom, inclinación, rumbo]
  cervino: ['suiza', 7.6695, 45.9895, 13.9, 74, 215], teide: ['espana', -16.6425, 28.262, 13.7, 72, 20], fuji: ['japon', 138.731, 35.352, 13.2, 72, 0], canon: ['eeuu', -112.113, 36.065, 13.8, 72, 10],
  montblanc: ['francia', 6.872, 45.863, 13.7, 72, 160], casapueblo: ['uruguay', -55.0445, -34.9085, 15.6, 62, 330], hallstatt: ['austria', 13.65, 47.56, 14.4, 70, 200],
};
const W = 20037508.342789244;
const url = (u, z, x, y) => { const t = (2 * W) / 2 ** z; return u.replace('{z}', z).replace('{x}', x).replace('{y}', y).replace('{bbox-epsg-3857}', [x * t - W, W - (y + 1) * t, (x + 1) * t - W, W - y * t].join(',')); };
const cuadro = (x, y, z) => [Math.floor(((x + 180) / 360) * 2 ** z), Math.floor(((1 - Math.asinh(Math.tan((y * Math.PI) / 180)) / Math.PI) / 2) * 2 ** z)];
mkdirSync('s', { recursive: true });
const r = {};
await Promise.all([...Object.values(V).map(([f, x, y]) => [f, x, y, 'z']), ['holanda', 4.9, 52.37], ['taiwan', 121.5, 25.03], ...Object.entries(V).map(([n, [, x, y]]) => ['altura', x, y, n]), ['altura', 86.925, 27.988, 'everest'], ['altura', -43.16, -22.95, 'rio']].map(async ([f, x, y, n]) => {
  const k = f === 'altura' ? `altura ${n}` : f; r[k] = {};
  for (const z of f === 'altura' ? [12, 13, 14, 15, 16] : [8, 12, 15, 17, 18, 19, 20]) {
    const [a, b] = cuadro(x, y, z); const t = Date.now();
    try { const q = await fetch(url(F[f], z, a, b), { headers: { Origin: 'https://localhost' }, signal: AbortSignal.timeout(15000) }); const d = await q.arrayBuffer(); r[k][z] = [q.status, d.byteLength, q.headers.get('content-type'), q.headers.get('access-control-allow-origin'), Date.now() - t]; } catch (e) { r[k][z] = [String(e.cause?.code ?? e.name)]; }
  }
}));
try { const c = await (await fetch('https://mapas.ide.uy/geoserver-raster/ortofotos/ows?SERVICE=WMS&REQUEST=GetCapabilities', { signal: AbortSignal.timeout(20000) })).text(); r.capasUruguay = [...c.matchAll(/<Name>([^<]{3,60})<\/Name>/g)].map((m) => m[1]).slice(0, 40); r.condicionesUruguay = [...c.matchAll(/<(Fees|AccessConstraints)>([^<]*)</g)].map((m) => m[2]); } catch (e) { r.capasUruguay = String(e.cause?.code ?? e); }
writeFileSync('s/fotos.json', JSON.stringify(r, null, 1));
const b = await chromium.launch({ args: ['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--disable-web-security'] });
await Promise.all(Object.entries(V).flatMap(([n, v]) => [[n, v, v[0]], ...(['cervino', 'casapueblo'].includes(n) ? [[n + '-hoy', v, 'mundo']] : [])]).map(async ([n, [, x, y, z, pitch, bearing], f]) => {
  const p = await b.newPage({ viewport: { width: 393, height: 760 }, deviceScaleFactor: 2 });
  await p.route('http://muestra/**', (q) => { const a = new URL(q.request().url()).pathname.slice(1); return a ? q.fulfill({ contentType: a.endsWith('css') ? 'text/css' : 'text/javascript', body: readFileSync('node_modules/maplibre-gl/dist/' + a) }) : q.fulfill({ contentType: 'text/html', body: '<!doctype html><link rel=stylesheet href=/maplibre-gl.css><style>body{margin:0}#m{position:absolute;inset:0}</style><div id=m></div>' }); });
  await p.goto('http://muestra/');
  await p.evaluate(async ([x, y, z, pitch, bearing, foto, altura, tam]) => {
    const m = await import('/maplibre-gl.mjs'); const M = m.default ?? m; try { M.setWorkerUrl('/maplibre-gl-worker.mjs'); } catch {}
    const mapa = new M.Map({ container: 'm', center: [x, y], zoom: z, pitch, bearing, maxPitch: 80, attributionControl: false, style: { version: 8, sources: { sat: { type: 'raster', tiles: [foto], tileSize: tam, maxzoom: 18 }, alt: { type: 'raster-dem', tiles: [altura], tileSize: 512, encoding: 'terrarium', maxzoom: 13 } }, layers: [{ id: 'f', type: 'background', paint: { 'background-color': '#7f9bb0' } }, { id: 'sat', type: 'raster', source: 'sat' }], terrain: { source: 'alt', exaggeration: 1.1 }, sky: { 'sky-color': '#5b9bd8', 'horizon-color': '#dcebf7', 'fog-color': '#dcebf7', 'sky-horizon-blend': 0.7, 'horizon-fog-blend': 0.6, 'fog-ground-blend': 0.75 } } });
    await Promise.race([new Promise((ok) => mapa.once('idle', ok)), new Promise((ok) => setTimeout(ok, 60000))]);
  }, [x, y, z, pitch, bearing, F[f], F.altura, 256]);
  await p.waitForTimeout(500); await p.screenshot({ path: `s/${n}.jpg`, type: 'jpeg', quality: 90 }); console.log(n);
}));
await b.close();
