// Renderiza una plantilla de RECURSOS/GRAFICOS/_plantillas/graficos.html cuadro por cuadro con Chromium
// (Playwright), con fondo transparente. Lo usa graficos.py; no hace falta llamarlo a mano.
//   node render_graficos.mjs '<json de parámetros>' carpeta_salida fps submuestras escala
// Escribe <carpeta>/<cuadro>_<submuestra>.png y <carpeta>/info.json (tamaño y tiempos).
import { createRequire } from 'node:module';
import { writeFileSync, mkdirSync } from 'node:fs';
import { fileURLToPath, pathToFileURL } from 'node:url';
import path from 'node:path';
const { chromium } = createRequire(import.meta.url)('playwright');  // instalación global (NODE_PATH)

const [json, salida, fpsS = '30', subS = '4', escS = '1'] = process.argv.slice(2);
const P = JSON.parse(json), fps = +fpsS, sub = +subS, esc = +escS;
mkdirSync(salida, { recursive: true });
const aqui = path.dirname(fileURLToPath(import.meta.url));
const html = pathToFileURL(path.join(aqui, '..', 'GRAFICOS', '_plantillas', 'graficos.html')).href;

let browser;
try { browser = await chromium.launch(); }
catch { browser = await chromium.launch({ executablePath: '/opt/pw-browsers/chromium' }); }
const page = await browser.newPage({ deviceScaleFactor: esc, viewport: { width: 400, height: 400 } });
await page.goto(html);
await page.evaluate(() => document.fonts.ready);
await page.evaluate(() => Promise.all([500, 700, 800].map(w => document.fonts.load(`${w} 64px Inter`))));
const info = await page.evaluate(p => window.preparar(p), P);
await page.setViewportSize({ width: info.ancho, height: info.alto });
const n = Math.round(info.duracion * fps);
info.cuadros = n + 1; info.fps = fps; info.submuestras = sub; info.escala = esc;
const lienzo = page.locator('#lienzo');
for (let f = 0; f <= n; f++) {
  for (let k = 0; k < sub; k++) {
    // submuestras repartidas en medio cuadro (obturador de 180°), centradas en el instante del cuadro
    const t = Math.min(info.duracion, Math.max(0, (f + (sub > 1 ? (k / (sub - 1) - 0.5) * 0.5 : 0)) / fps));
    await page.evaluate(t => window.render(t), t);
    await lienzo.screenshot({ path: path.join(salida, `${String(f).padStart(4, '0')}_${k}.png`), omitBackground: true });
  }
}
writeFileSync(path.join(salida, 'info.json'), JSON.stringify(info));
await browser.close();
