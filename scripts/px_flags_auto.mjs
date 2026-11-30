// Pixel flags for every country with no hand-drawn one (Noah, Nov 30: no player's flag may come up missing again).
// Renders each 4x3 SVG of the MIT-licensed flag-icons package (lipis/flag-icons) at 20 px a cell, cuts it to a handful of
// colours and keeps the most common colour of each cell of the site's 16 x 11 flag grid. Writes scripts/data/px_flags_auto.json
// ({ code: [palette, rows] }, a row = one palette index a cell); scripts/pixelart.py draws a code from it only when it has
// no flag of its own, so a hand-drawn flag always wins. Run by hand when flag-icons adds a country:
//   npm pack flag-icons && tar xzf flag-icons-*.tgz     (in a scratch folder)
//   node scripts/px_flags_auto.mjs <that folder>/package/flags/4x3 && python3 scripts/pixelart.py
// Needs Playwright. Sub-national and organisation flags (gb-eng, un, asean) are left out; codes in SKIP are drawn elsewhere.
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const dir = process.argv[2];
if (!dir) { console.log('usage: node scripts/px_flags_auto.mjs <flag-icons>/flags/4x3'); process.exit(1); }
const SKIP = new Set(['il', 'eu', 'un', 'xx', 'ic', 'pc', 'cp', 'dg', 'ea', 'ta']);   // il: Noah's placeholder; the rest are not countries
const W = 16, Hh = 11, K = 20, MAXC = 6;
const codes = fs.readdirSync(dir).map(f => f.replace(/\.svg$/, '')).filter(c => /^[a-z]{2}$/.test(c) && !SKIP.has(c)).sort();
const { createRequire } = await import('node:module');
const { chromium } = createRequire(import.meta.url)('playwright');   // the global install resolves through require, not import
const b = await chromium.launch(), p = await b.newPage({ viewport: { width: W * K, height: Hh * K } });
const out = {};
for (const c of codes) {
  const svg = fs.readFileSync(path.join(dir, c + '.svg'), 'utf8');
  await p.setContent(`<body style="margin:0"><img id="f" style="display:block;width:${W * K}px;height:${Hh * K}px" src="data:image/svg+xml;base64,${Buffer.from(svg).toString('base64')}">`);
  await p.waitForFunction(() => document.getElementById('f').complete);
  out[c] = await p.evaluate(({ W, Hh, K, MAXC }) => {
    const cv = document.createElement('canvas'); cv.width = W * K; cv.height = Hh * K;
    const g = cv.getContext('2d'); g.fillStyle = '#fff'; g.fillRect(0, 0, cv.width, cv.height); g.drawImage(document.getElementById('f'), 0, 0, cv.width, cv.height);
    const d = g.getImageData(0, 0, cv.width, cv.height).data, n = cv.width * cv.height;
    // the flag's main colours: 4-bit bins by pixel count, merged when close, most common first
    const bins = new Map();
    for (let i = 0; i < n; i++) { const k = (d[i * 4] >> 4) << 8 | (d[i * 4 + 1] >> 4) << 4 | d[i * 4 + 2] >> 4; const e = bins.get(k) || [0, 0, 0, 0]; e[0]++; e[1] += d[i * 4]; e[2] += d[i * 4 + 1]; e[3] += d[i * 4 + 2]; bins.set(k, e); }
    const dist = (a, b) => Math.abs(a[0] - b[0]) + Math.abs(a[1] - b[1]) + Math.abs(a[2] - b[2]);
    const pal = [];
    for (const e of [...bins.values()].sort((a, b) => b[0] - a[0])) {
      const col = [e[1] / e[0], e[2] / e[0], e[3] / e[0]], near = pal.find(q => dist(q.c, col) < 60);
      if (near) near.n += e[0]; else if (pal.length < 12) pal.push({ c: col, n: e[0] });
    }
    pal.sort((a, b) => b.n - a.n); pal.length = Math.min(pal.length, MAXC);
    const idx = (r, gg, bb) => { let best = 0, bd = 1e9; pal.forEach((q, j) => { const x = dist(q.c, [r, gg, bb]); if (x < bd) { bd = x; best = j; } }); return best; };
    const rows = [];
    for (let y = 0; y < Hh; y++) { let row = ''; for (let x = 0; x < W; x++) {
      const cnt = new Array(pal.length).fill(0);
      for (let yy = 0; yy < K; yy++) for (let xx = 0; xx < K; xx++) { const i = ((y * K + yy) * W * K + x * K + xx) * 4; cnt[idx(d[i], d[i + 1], d[i + 2])]++; }
      row += cnt.indexOf(Math.max(...cnt)); } rows.push(row); }
    const hex = q => '#' + q.c.map(v => Math.round(v).toString(16).padStart(2, '0')).join('');
    const used = [...new Set(rows.join(''))].map(Number).sort((a, b) => a - b);
    return [used.map(j => hex(pal[j])), rows.map(r => [...r].map(ch => used.indexOf(+ch)).join(''))];
  }, { W, Hh, K, MAXC });
}
await b.close();
fs.writeFileSync(path.join(ROOT, 'scripts', 'data', 'px_flags_auto.json'), '{\n' + Object.entries(out).map(([c, v]) => ` ${JSON.stringify(c)}: ${JSON.stringify(v)}`).join(',\n') + '\n}\n');
console.log(`px_flags_auto: ${codes.length} flags`);
