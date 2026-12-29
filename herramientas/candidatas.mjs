// Prueba las fotos aéreas oficiales de datos/fotos-candidatas.json: cuánto tardan en dar una pantalla entera, y cómo marcan lo que no tienen.
import { mkdirSync, readFileSync, writeFileSync } from 'node:fs';
const F = JSON.parse(readFileSync('datos/fotos-candidatas.json', 'utf8'));
const W = 20037508.342789244;
const WMS = 'STYLES=&CRS=EPSG:3857&WIDTH=512&HEIGHT=512&VERSION=1.3.0&SERVICE=WMS&REQUEST=GetMap&BBOX={bbox}';
const url = (u, z, x, y) => { const t = (2 * W) / 2 ** z; return u.replace('{wms}', WMS).replace('{z}', z).replace('{x}', x).replace('{-y}', 2 ** z - 1 - y).replace('{y}', y).replace('{bbox}', [x * t - W, W - (y + 1) * t, (x + 1) * t - W, W - y * t].join(',')); };
const cuadro = (x, y, z) => [Math.floor(((x + 180) / 360) * 2 ** z), Math.floor(((1 - Math.asinh(Math.tan((y * Math.PI) / 180)) / Math.PI) / 2) * 2 ** z)];
mkdirSync('c', { recursive: true });
const r = {};
const pedir = async (u) => { const t = Date.now(); try { const q = await fetch(u, { headers: { Origin: 'https://localhost' }, signal: AbortSignal.timeout(20000) }); const d = Buffer.from(await q.arrayBuffer()); return { e: q.status, n: d.length, tipo: q.headers.get('content-type') ?? '', cors: q.headers.get('access-control-allow-origin'), guarda: q.headers.get('cache-control'), ms: Date.now() - t, d }; } catch (e) { return { e: String(e.cause?.code ?? e.name), ms: Date.now() - t }; } };
const claves = Object.keys(F);
// De a cuatro sitios a la vez, para que midan bien. A cada uno, una sola pantalla: 4x6 cuadritos de 256 o 2x3 de 512, de a seis.
await Promise.all([0, 1, 2, 3].map(async () => { for (let k; (k = claves.shift()); ) {
  const [u, puntos] = F[k]; r[k] = {};
  const [lon, lat] = puntos[0]; const wms = u.includes('512');
  const a = await pedir(url(u, 15, ...cuadro(lon, lat, 15)));
  r[k].primero = [a.e, a.n, a.tipo, a.cors, a.guarda, a.ms]; if (a.d) writeFileSync(`c/${k}_a.${a.tipo.includes('png') ? 'png' : a.tipo.includes('jp') ? 'jpg' : 'txt'}`, a.d);
  if (a.e !== 200) continue;
  const [cx, cy] = cuadro(lon, lat, 16); const L = []; for (let i = 0; i < (wms ? 2 : 4); i++) for (let j = 0; j < (wms ? 3 : 6); j++) L.push([cx + i, cy + j]);
  const t = Date.now(); const ms = []; let bytes = 0;
  await Promise.all([0, 1, 2, 3, 4, 5].map(async () => { for (let c; (c = L.shift()); ) { const q = await pedir(url(u, 16, ...c)); ms.push(q.ms); bytes += q.n ?? 0; } }));
  r[k].pantalla = { ms: Date.now() - t, medio: ms.sort((p, q) => p - q)[ms.length >> 1], peor: ms.at(-1), kb: bytes >> 10 };
  // Un borde: ahí se ve cómo marca lo que no tiene.
  if (puntos[1]) for (const z of [12, 14, 16]) { const b = await pedir(url(u, z, ...cuadro(...puntos[1], z))); r[k][`borde${z}`] = [b.e, b.n]; if (b.d && b.tipo.startsWith('image')) writeFileSync(`c/${k}_b${z}.${b.tipo.includes('png') ? 'png' : 'jpg'}`, b.d); }
} }));
writeFileSync('c/r.json', JSON.stringify(r, null, 1));
