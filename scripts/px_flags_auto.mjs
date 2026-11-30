// Pixel flags for every country with no hand-drawn one (Noah, Nov 30: no player's flag may come up missing again).
// Renders each 4x3 SVG of the MIT-licensed flag-icons package (lipis/flag-icons) at 10 px a cell, cuts it to at most ten of
// its own colours and gives each cell of a 32 x 22 grid (twice the 16 x 11 flag box, so half-unit pixels) its heaviest colour,
// where a colour that is rare on the flag (a star, a crescent, an emblem) outweighs the field. Writes
// scripts/data/px_flags_auto.json ({ code: [palette, rows] }, a row = one base-36 palette index a cell); scripts/pixelart.py
// draws every country from it (the flags it draws by hand stay for codes the file lacks). Run by hand when flag-icons changes:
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
const W = 32, Hh = 22, K = 10, MAXC = +(process.env.MAXC ?? 10), BOOST = +(process.env.BOOST ?? 1.2), RARE = 0.12;   // twice the site's 16 x 11 grid; a colour under RARE of the flag counts up to 1 + BOOST times
const codes = fs.readdirSync(dir).map(f => f.replace(/\.svg$/, '')).filter(c => /^[a-z]{2}$/.test(c) && !SKIP.has(c)).sort();
const { createRequire } = await import('node:module');
const { chromium } = createRequire(import.meta.url)('playwright');   // the global install resolves through require, not import
const b = await chromium.launch(), p = await b.newPage({ viewport: { width: W * K, height: Hh * K } });
const out = {};
for (const c of codes) {
  const svg = fs.readFileSync(path.join(dir, c + '.svg'), 'utf8');
  await p.setContent(`<body style="margin:0"><img id="f" style="display:block;width:${W * K}px;height:${Hh * K}px" src="data:image/svg+xml;base64,${Buffer.from(svg).toString('base64')}">`);
  await p.waitForFunction(() => document.getElementById('f').complete);
  out[c] = await p.evaluate(({ W, Hh, K, MAXC, BOOST, RARE }) => {
    const cv = document.createElement('canvas'); cv.width = W * K; cv.height = Hh * K;
    const g = cv.getContext('2d'); g.fillStyle = '#fff'; g.fillRect(0, 0, cv.width, cv.height); g.drawImage(document.getElementById('f'), 0, 0, cv.width, cv.height);
    const d = g.getImageData(0, 0, cv.width, cv.height).data, n = cv.width * cv.height;
    // the flag's colours: 4-bit bins by pixel count, each named by its most common exact colour (so no anti-aliased
    // mix), merged when close, most common first
    const bins = new Map();
    for (let i = 0; i < n; i++) { const k = (d[i * 4] >> 4) << 8 | (d[i * 4 + 1] >> 4) << 4 | d[i * 4 + 2] >> 4; let e = bins.get(k); if (!e) bins.set(k, e = { n: 0, ex: new Map() }); e.n++; const x = d[i * 4] << 16 | d[i * 4 + 1] << 8 | d[i * 4 + 2]; e.ex.set(x, (e.ex.get(x) || 0) + 1); }
    const dist = (a, b) => Math.abs(a[0] - b[0]) + Math.abs(a[1] - b[1]) + Math.abs(a[2] - b[2]);
    const pal = [];
    for (const e of [...bins.values()].sort((a, b) => b.n - a.n)) {
      const x = [...e.ex.entries()].sort((a, b) => b[1] - a[1])[0][0], col = [x >> 16, x >> 8 & 255, x & 255], near = pal.find(q => dist(q.c, col) < 72);
      if (near) near.n += e.n; else if (pal.length < 14 && e.n > n * 0.0015) pal.push({ c: col, n: e.n });
    }
    pal.sort((a, b) => b.n - a.n); pal.length = Math.min(pal.length, MAXC);
    const idx = (r, gg, bb) => { let best = 0, bd = 1e9; for (let j = 0; j < pal.length; j++) { const x = dist(pal[j].c, [r, gg, bb]); if (x < bd) { bd = x; best = j; } } return best; };
    // each pixel's colour, then each cell's: the colour with the most weight, where a colour that is rare on the whole flag
    // (a star, a crescent, an emblem's outline) counts for more than the field around it, so small charges survive the cut
    const px = new Uint8Array(n), tot = new Array(pal.length).fill(0);
    for (let i = 0; i < n; i++) { px[i] = idx(d[i * 4], d[i * 4 + 1], d[i * 4 + 2]); tot[px[i]]++; }
    const wt = tot.map(t => 1 + BOOST * Math.pow(1 - Math.min(1, t / n / RARE), 2) * (t / n < RARE ? 1 : 0));
    const rows = [];
    for (let y = 0; y < Hh; y++) { let row = ''; for (let x = 0; x < W; x++) {
      const cnt = new Array(pal.length).fill(0);
      for (let yy = 0; yy < K; yy++) for (let xx = 0; xx < K; xx++) cnt[px[(y * K + yy) * W * K + x * K + xx]]++;
      let best = 0, bv = -1; cnt.forEach((c, j) => { const v = c * wt[j]; if (v > bv) { bv = v; best = j; } });
      row += best.toString(36); } rows.push(row); }
    const hex = q => '#' + q.c.map(v => Math.round(v).toString(16).padStart(2, '0')).join('');
    const used = [...new Set(rows.join(''))].map(ch => parseInt(ch, 36)).sort((a, b) => a - b);
    return [used.map(j => hex(pal[j])), rows.map(r => [...r].map(ch => used.indexOf(parseInt(ch, 36)).toString(36)).join(''))];
  }, { W, Hh, K, MAXC, BOOST, RARE });
}
await b.close();
// hand fixes on the cut grid, where the cut loses what makes the flag: the US canton's stars as a staggered field of dots
const FIX = {
  us(pal, rows) {
    const g = rows.map(r => [...r]), blue = g[0][0], white = pal.findIndex(c => /^#f[0-9a-f]f[0-9a-f]f[0-9a-f]$/i.test(c));
    if (white < 0) return rows;
    let cw = 0; while (cw < W && g[1][cw] === blue) cw++;
    let chh = 0; while (chh < Hh && g[chh][1] === blue) chh++;
    for (let y = 0; y < chh; y++) for (let x = 0; x < cw; x++) g[y][x] = blue;
    for (let y = 1, k = 0; y < chh - 1; y += 2, k++) for (let x = 1 + (k % 2); x < cw - 1; x += 2) g[y][x] = white.toString(36);
    return g.map(r => r.join(''));
  },
};
FIX.um = FIX.us;
for (const [c, f] of Object.entries(FIX)) if (out[c]) out[c][1] = f(out[c][0], out[c][1]);
fs.writeFileSync(path.join(ROOT, 'scripts', 'data', 'px_flags_auto.json'), '{\n' + Object.entries(out).map(([c, v]) => ` ${JSON.stringify(c)}: ${JSON.stringify(v)}`).join(',\n') + '\n}\n');
console.log(`px_flags_auto: ${codes.length} flags`);
