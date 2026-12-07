// Render glossary GFX cards to PNG for a look before shipping: node scripts/gfx_terms/render.mjs OUTDIR [term ...] [--wide]
// Serves static/ plus assets/js/gfx.js (its Hugo template bits filled in), clicks each term's GFX card button the way
// Process does (data-gfx-term = the libterm.html card: t, s, sp, id merged with data/glossary_gfx.json) and saves the PNG.
import http from 'node:http'; import fs from 'node:fs'; import path from 'node:path'; import { createRequire } from 'node:module';
const require = createRequire(import.meta.url); const { chromium } = require('playwright');
const ROOT = path.resolve(path.dirname(new URL(import.meta.url).pathname), '../..');
const args = process.argv.slice(2), wide = args.includes('--wide'), out = args[0], want = args.slice(1).filter(a => a !== '--wide');
fs.mkdirSync(out, { recursive: true });
const lib = JSON.parse(fs.readFileSync(path.join(ROOT, 'data/library.json'))), G = JSON.parse(fs.readFileSync(path.join(ROOT, 'data/glossary_gfx.json')));
const ents = lib.sections.flatMap(s => s.entries).filter(e => !want.length || want.includes(e.term));
let js = fs.readFileSync(path.join(ROOT, 'assets/js/gfx.js'), 'utf8')
  .replace(/\{\{ with site\.Data\.cfb_war_backtest \}\}.*?\{\{ else \}\}(.*?)\{\{ end \}\}/, '$1')
  .replace(/\{\{ \$c := dict \}\}.*?\{\{ \$c \| jsonify \| safeJS \}\}/, () => JSON.stringify(Object.fromEntries(fs.readdirSync(path.join(ROOT, 'data/seasons')).filter(f => f.endsWith('.json')).map(f => {
    const k = (JSON.parse(fs.readFileSync(path.join(ROOT, 'data/seasons', f))).keys) || {}; return [f.slice(0, -5), { phase: k.phase, season: k.season }]; }))))   // SEASON_CAL, as Hugo fills it
  .replace(/\{\{ "([^"]+)" \| relURL \}\}/g, '/$1');
const css = fs.readFileSync(path.join(ROOT, 'static/style.css'), 'utf8').match(/@font-face \{[\s\S]*?\}/)[0];
const page = `<!doctype html><html><head><meta charset="utf-8"><style>${css}</style></head><body><div class="win" id="w"></div><script>${js}</script></body></html>`;
const srv = http.createServer((q, r) => {
  if (q.url === '/' ) { r.setHeader("content-type", "text/html; charset=utf-8"); return r.end(page); }
  const f = path.join(ROOT, 'static', decodeURIComponent(q.url.split('?')[0]));
  fs.readFile(f, (e, b) => { if (e) { r.statusCode = 404; return r.end(); } r.end(b); });
}).listen(0);
const port = srv.address().port, br = await chromium.launch(), pg = await br.newPage({ viewport: { width: 1400, height: 1000 } });
pg.on('pageerror', e => console.error('pageerror', e.message));
await pg.goto(`http://127.0.0.1:${port}/process/`.replace('/process/', '/')); await pg.evaluate(() => document.fonts.load('40px "MS PGothic Pixel"'));
const slug = t => t.normalize('NFD').replace(/[̀-ͯ]/g, '').toLowerCase().replace(/[^a-z0-9]+/g, '-').replace(/^-|-$/g, '');
for (const e of ents) {
  const card = Object.assign({ t: e.term, s: e.short, sp: e.sports || [], id: 'g-' + slug(e.term) }, G[e.term] || {});
  const url = await pg.evaluate(async ([card, wide]) => {
    document.querySelectorAll('.gfx').forEach(n => n.remove());
    const w = document.getElementById('w'); w.innerHTML = '';
    const b = document.createElement('button'); b.setAttribute('data-gfx', ''); b.setAttribute('data-gfx-mode', 'term'); b.textContent = 'GFX card';
    b.setAttribute('data-gfx-term', JSON.stringify(card)); w.appendChild(b); let c = b; if (wide) { c = document.createElement('button'); c.setAttribute('data-gfx', ''); c.setAttribute('data-gfx-mode', 'term'); c.setAttribute('data-gfx-wide', '1'); c.textContent = 'GFX 16:9'; w.appendChild(c); } c.click();
    for (let i = 0; i < 200; i++) { const im = document.querySelector('.gfx img'); if (im && im.src) return im.src; await new Promise(r => setTimeout(r, 50)); }
    return null;
  }, [card, wide]);
  if (!url) { console.error('no card', e.term); continue; }
  fs.writeFileSync(path.join(out, slug(e.term) + (wide ? '-wide' : '') + '.png'), Buffer.from(url.split(',')[1], 'base64'));
  console.log('ok', e.term, G[e.term] && G[e.term].x ? 'explainer' : 'plain');
}
await br.close(); srv.close();
