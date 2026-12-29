// Prueba las fotos aéreas oficiales de datos/fotos-candidatas.json: si contestan, si dejan usarse desde una app, cuánto tardan y qué dicen de permisos.
import { mkdirSync, readFileSync, writeFileSync } from 'node:fs';
const F = JSON.parse(readFileSync('datos/fotos-candidatas.json', 'utf8'));
const W = 20037508.342789244;
const WMS = 'STYLES=&CRS=EPSG:3857&WIDTH=512&HEIGHT=512&VERSION=1.3.0&SERVICE=WMS&REQUEST=GetMap&BBOX={bbox}';
const url = (u, z, x, y) => { const t = (2 * W) / 2 ** z; return u.replace('{wms}', WMS).replace('{z}', z).replace('{x}', x).replace('{-y}', 2 ** z - 1 - y).replace('{y}', y).replace('{bbox}', [x * t - W, W - (y + 1) * t, (x + 1) * t - W, W - y * t].join(',')); };
const cuadro = (x, y, z) => [Math.floor(((x + 180) / 360) * 2 ** z), Math.floor(((1 - Math.asinh(Math.tan((y * Math.PI) / 180)) / Math.PI) / 2) * 2 ** z)];
mkdirSync('c', { recursive: true });
const r = {};
await Promise.all(Object.entries(F).map(async ([k, [u, puntos]]) => {
  r[k] = {};
  for (const [i, [lon, lat]] of puntos.entries()) for (const z of i ? [13, 16] : [10, 13, 14, 16, 17, 18, 19]) {
    const t = Date.now();
    try {
      const q = await fetch(url(u, z, ...cuadro(lon, lat, z)), { headers: { Origin: 'https://localhost' }, signal: AbortSignal.timeout(20000) });
      const d = Buffer.from(await q.arrayBuffer()); const tipo = q.headers.get('content-type') ?? '';
      (r[k][`${lon},${lat}`] ??= {})[z] = [q.status, d.length, tipo.slice(0, 24), q.headers.get('access-control-allow-origin'), Date.now() - t, (q.headers.get('cache-control') ?? '').slice(0, 40)];
      if (tipo.startsWith('image') && (z === 16 || z === 13)) writeFileSync(`c/${k}_${i}_${z}.${tipo.includes('png') ? 'png' : 'jpg'}`, d);
      else if (!tipo.startsWith('image')) r[k][`dice ${z}`] = d.toString('utf8').slice(0, 300);
    } catch (e) { (r[k][`${lon},${lat}`] ??= {})[z] = [String(e.cause?.code ?? e.name)]; }
  }
  if (u.includes('{wms}')) try {
    const c = await (await fetch(u.split('?')[0] + '?' + (/map=[^&]*/.exec(u)?.[0] ?? '') + '&SERVICE=WMS&REQUEST=GetCapabilities&VERSION=1.3.0', { signal: AbortSignal.timeout(20000) })).text();
    r[k].permisos = [...c.matchAll(/<(Fees|AccessConstraints)>([^<]*)</g)].map((m) => m[2].slice(0, 400)); r[k].capas = [...c.matchAll(/<Name>([^<]{1,60})<\/Name>/g)].map((m) => m[1]).slice(0, 25);
  } catch (e) { r[k].permisos = String(e.cause?.code ?? e.name); }
}));
writeFileSync('c/r.json', JSON.stringify(r, null, 1));
