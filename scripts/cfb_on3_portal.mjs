// Copyright (c) 2025-2026 Noah Dengler. All rights reserved. See LICENSE.
// On3's college football transfer portal, one cycle at a time, for the landing model (scripts/cfb_landing_fit.py)
// and the portal tracker. A cycle is On3's year (2026 = the moves between the 2025 and 2026 seasons).
//   node scripts/cfb_on3_portal.mjs 2025 2026 [--force]      past cycles, every listed player with his profile
//   node scripts/cfb_on3_portal.mjs 2027 --live               this cycle: the list every run; a player already in
//                                                               data/cfb_on3_portal.json keeps its high school list, and his
//                                                               picks are pulled again only when On3 shows predictions for him
//   -> scripts/.cache/on3_portal/cfb-<year>.jsonl, one player a line (resumable); then scripts/cfb_on3_portal.py --pack <year>
//   node scripts/cfb_on3_portal.mjs 2027 --wire               the wire alone (recruit-news.yml, every 3 hours)
//   --live also reads On3's transfer wire (on3.com/transfer-portal/wire/football/, newest first, every player On3 has
//   reported as entering, expected to enter, committed or withdrawn) into scripts/data/cfb_on3_wire.json for the portal
//   tracker (scripts/cfb_portal_track.py): [name, position, school left, status, status day, school committed to, slug]
// The list is On3's public API (api.on3.com/public/rdb/v2/transfers/best-available, 50 a page). Each player's profile
// (the high school recruitment: schools that offered him, his dated visits; and every dated RPM expert pick) is read
// from the profile's Next.js JSON routes inside one Chromium page, which clears Cloudflare. On3's robots.txt is open
// to us (it bars xAI's crawlers only). What is kept:
//   from, to, entered, withdrawn, status, status date, position, class year, On3 transfer rating and stars, NIL value,
//   the high school schools (slug, status, official and unofficial visit counts), the dated high school visits, and the
//   dated expert picks (date, school, expert, confidence). On3's own RPM percentages on the list are read after the
//   fact (they sit near 100 for the school he picked) and are kept apart as `rpmEnd`, never a model input.
import fs from 'fs';
import path from 'path';
import { fileURLToPath } from 'url';

const OUT = path.join(path.dirname(fileURLToPath(import.meta.url)), '.cache', 'on3_portal');
const UA = 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/140.0 Safari/537.36';
const API = 'https://api.on3.com/public/rdb/v2/transfers/best-available';
const sleep = ms => new Promise(r => setTimeout(r, ms));
const args = process.argv.slice(2);
const years = args.filter(a => /^\d{4}$/.test(a)).map(Number);
const force = args.includes('--force'), wireOnly = args.includes('--wire'), live = args.includes('--live') || wireOnly;
const PAR = 6;
if (!years.length) throw new Error('years: e.g. 2025 2026');

async function loadPlaywright() {
  for (const spec of ['playwright', '/opt/node22/lib/node_modules/playwright/index.mjs']) {
    try { return await import(spec); } catch {}
  }
  throw new Error('needs playwright');
}

const { chromium } = await loadPlaywright();
const proxy = process.env.HTTPS_PROXY || process.env.https_proxy;
const exe = process.env.CHROMIUM_PATH;
const browser = await chromium.launch({ ...(proxy ? { proxy: { server: proxy } } : {}), ...(exe ? { executablePath: exe } : {}) });
const ctx = await browser.newContext({ userAgent: UA, ignoreHTTPSErrors: !!proxy });
const page = await ctx.newPage();
await page.route(/\.(png|jpe?g|svg|gif|webp|woff2?|css)(\?|$)|doubleclick|amazon-adsystem|googletag/, r => r.abort());
let bid = null;

async function boot(url) {
  for (let i = 0; i < 4; i++) {
    try {
      await page.goto(url, { waitUntil: 'domcontentloaded', timeout: 90000 });
      const nd = JSON.parse(await page.evaluate(() => document.getElementById('__NEXT_DATA__')?.textContent));
      bid = nd.buildId; return nd.props.pageProps;
    } catch (e) { console.log(`  retry ${url}: ${e.message.slice(0, 60)}`); await sleep(3000 * 2 ** i); }
  }
  throw new Error(`blocked: ${url}`);
}

async function data(route, id) {
  for (let i = 0; i < 4; i++) {
    const r = await page.evaluate(async u => {
      try { const x = await fetch(u); return [x.status, x.status === 200 ? await x.text() : '']; } catch (e) { return [0, '']; }
    }, `/_next/data/${bid}/${route}.json?id=${id}`);
    if (r[0] === 200) { const pp = JSON.parse(r[1]).pageProps || {}; return pp.__N_REDIRECT ? null : pp; }
    if (r[0] === 404) { await boot(`https://www.on3.com/${route}/`); continue; }
    await sleep(2000 * 2 ** i);
  }
  return null;
}

async function list(y) {
  const out = [];
  for (let pg = 1, pages = 1; pg <= pages; pg++) {
    let j = null;
    for (let i = 0; i < 4 && !j; i++) {
      const r = await ctx.request.get(`${API}?sportKey=1&year=${y}&orderBy=Industry&page=${pg}`, { headers: { 'user-agent': UA } }).catch(() => null);
      if (r && r.ok()) j = await r.json(); else await sleep(2000 * 2 ** i);
    }
    if (!j) throw new Error(`On3 portal list ${y} page ${pg}: no answer`);
    pages = j.pagination.pageCount; out.push(...j.list);
  }
  return out;
}

const day = v => !v || String(v).startsWith('0001') ? null : (typeof v === 'number' ? new Date(v * 1000).toISOString() : String(v)).slice(0, 10);

function row(it, rec, pred) {
  const pl = it.player || {}, st = it.status || {}, tr = it.transferRating || {};
  const hist = it.organizationHistory || [];
  return {
    slug: pl.slug, key: pl.key, name: pl.fullName, pos: tr.positionAbbr || it.rating?.positionAbbr || null, cls: pl.classYear || null,
    from: it.organization?.slug || hist.at(-1)?.team?.slug || null, fromDiv: it.organization?.division || null,
    to: st.committedAsset?.slug || null, toDiv: st.committedAsset?.division || null, status: st.type || null, sdate: day(st.date),
    entered: day(st.transferEntered), withdrawn: day(st.transferWithdrawn),
    tr: tr.rating ?? null, trStars: tr.stars ?? null, trCons: tr.consensusRating ?? null, trRank: tr.nationalRank ?? null,
    hsRating: it.rating?.consensusRating ?? it.rating?.rating ?? null, nil: it.nilValue?.totalValue ?? null,
    rpmEnd: (it.rpm || []).map(x => [x.organization?.slug, +(+x.percent).toFixed(1)]),
    hs: (rec?.topTeams?.list || []).map(t => [t.team?.slug, t.status, t.officialVisitCount || 0, t.unOfficialVisitCount || 0]),
    hsVisits: (rec?.visits?.visits || []).map(v => [v.organization?.slug, v.type, day(v.dateOccurred)]),
    picks: (pred?.rpmPicks || []).filter(x => x.type === 'Pick').map(x => [day(x.dateAdded), x.organization?.slug || null, x.expert?.key ?? null,
      x.confidence ?? null, x.flippedFromOrganization?.slug || null]),
  };
}

const PACK = path.join(path.dirname(fileURLToPath(import.meta.url)), '..', 'data', 'cfb_on3_portal.json');
const known = new Map();
if (live && fs.existsSync(PACK)) for (const q of JSON.parse(fs.readFileSync(PACK, 'utf8')).players || []) known.set(q.slug, q);

async function wire(y) {
  const out = [];
  for (let pg = 1, pages = 1; pg <= pages; pg++) {
    let pp = null;
    for (let i = 0; i < 4 && !pp; i++) {
      const r = await page.evaluate(async u => {
        try { const x = await fetch(u); return [x.status, x.status === 200 ? await x.text() : '']; } catch (e) { return [0, '']; }
      }, `/_next/data/${bid}/transfer-portal/wire/football/${y}.json?sport=football&year=${y}&page=${pg}`);
      if (r[0] === 200) pp = JSON.parse(r[1]).pageProps;
      else if (r[0] === 404) await boot(`https://www.on3.com/transfer-portal/wire/football/${y}/`);
      else await sleep(2000 * 2 ** i);
    }
    if (!pp?.list) throw new Error(`On3 wire ${y} page ${pg}: no answer`);
    pages = pp.pagination?.pageCount || 1;
    for (const it of pp.list) {
      const pl = it.player || {}, st = it.status || {}, org = it.organization || it.organizationHistory?.at(-1)?.team || {};
      if (!pl.fullName) continue;
      out.push([pl.fullName, it.transferRating?.positionAbbr || it.rating?.positionAbbr || null, org.name || org.fullName || null,
        st.type || null, day(st.date), st.committedAsset?.name || null, pl.slug || null]);
    }
  }
  return out;
}

fs.mkdirSync(OUT, { recursive: true });
await boot('https://www.on3.com/transfer-portal/industry/football/2026/');
if (live) {
  const y = Math.max(...years);
  try {
    const rows = await wire(y);
    const f = path.join(path.dirname(fileURLToPath(import.meta.url)), 'data', 'cfb_on3_wire.json');
    fs.writeFileSync(f, JSON.stringify({ cycle: y, asof: new Date().toISOString().slice(0, 10), rows }) + '\n');
    console.log(`On3 wire ${y}: ${rows.length} players`);
  } catch (e) { console.log(`On3 wire ${y}: ${e.message} (the tracker keeps the last copy)`); }
}
if (wireOnly) years.length = 0;
for (const y of years) {
  const f = path.join(OUT, `cfb-${y}.jsonl`);
  if ((force || live) && fs.existsSync(f)) fs.unlinkSync(f);
  const done = new Set(fs.existsSync(f) ? fs.readFileSync(f, 'utf8').split('\n').filter(Boolean).map(l => JSON.parse(l).slug) : []);
  const L = (await list(y)).filter(it => it.player?.slug && !done.has(it.player.slug));
  console.log(`cfb ${y}: ${L.length} to pull, ${done.size} cached`);
  const fd = fs.openSync(f, 'a');
  let n = 0;
  for (let i = 0; i < L.length; i += PAR) {
    await Promise.all(L.slice(i, i + PAR).map(async it => {
      const s = it.player.slug, k = known.get(s);
      if (k) {   // live: the high school list does not change; picks only where On3 shows predictions
        const pred = it.rpm?.length || k.pk.length ? await data(`rivals/${s}/predictions`, s) : null;
        const o = row(it, null, pred);
        o.hs = k.hs.map(x => [x, 'Offered', 0, 0]);
        if (!pred) o.picks = k.pk.map(([d, sch, ex]) => [d, sch, ex, null, null]);
        fs.writeSync(fd, JSON.stringify(o) + '\n'); n++; return;
      }
      const rec = await data(`rivals/${s}/recruiting`, s), pred = await data(`rivals/${s}/predictions`, s);
      fs.writeSync(fd, JSON.stringify(row(it, rec, pred)) + '\n'); n++;
    }));
    if ((i / PAR) % 25 === 0) console.log(`  cfb ${y}: ${n}/${L.length}`);
  }
  fs.closeSync(fd);
  console.log(`cfb ${y}: wrote ${n}`);
}
await browser.close();
