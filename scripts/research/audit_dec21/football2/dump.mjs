// Copyright (c) 2025-2026 Noah Dengler. All rights reserved. See LICENSE.
// Research dump of the CFB history walk-forward: every game's inputs, the model margin before the FPI stack (m0), the
// FPI gap (g), the market gap (md) and the served margin (m), with both sides' Elo and efficiency for the decomposition.
//   node scripts/research/audit_dec21/football2/dump.mjs <out.json.gz>
// Needs scripts/.cache/cfb (cfb_espn_pbp.py --current, control_ratings.py cfblive, cfb_ret_war.mjs). Changes nothing.
import zlib from 'node:zlib'; import fs from 'node:fs'; import path from 'node:path'; import { fileURLToPath } from 'node:url';
const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..', '..', '..', '..') + '/';
const SEASON = 2026;
const { liveInput } = await import(ROOT + 'scripts/cfb_espn_md.mjs');
const { runModel, HIST_FIT, fpiGap, _internals: I } = await import(ROOT + 'scripts/cfb_model.mjs');
const data = liveInput(SEASON);
data.roster = JSON.parse(fs.readFileSync(ROOT + 'scripts/data/cfb_roster_feats.json', 'utf8')).feats;
data.pfnRet = JSON.parse(fs.readFileSync(ROOT + 'scripts/.cache/cfb/ret_war.json', 'utf8')); data.weather = {};
data.fpi = JSON.parse(zlib.gunzipSync(fs.readFileSync(ROOT + 'scripts/data/public_ratings/cfb_fpi.json.gz')));
const snap = {}, betas = {}, first = []; let feats = null;
const r4 = v => v == null ? null : Math.round(v * 1e6) / 1e6;
I.setHook({ week: (S, w, st, fbs) => { snap[S + ':' + w] = { st, fbs }; }, fit: (S, beta, F, tr) => { betas[S] = beta; feats = F;
  // the first season is only ever trained on, so its rows come from the first fit's training set
  if (!first.length) for (const p of tr || []) if (p.r.done && p.r.fbsGame) first.push({ id: p.r.id, S: p.r.S, w: p.r.w, date: p.r.date, h: p.r.h, a: p.r.a, hc: p.r.hc, ac: p.r.ac, n: p.r.n ? 1 : 0, y: p.r.m, L: p.r.close ?? null, x: p.x.map(r4) }); } });
const mdl = await runModel(data, SEASON, { hist: { ...HIST_FIT, wf: true }, sim: false });
I.setHook(null);
const gap = fpiGap(data.fpi, HIST_FIT.fpi.from);
let bad = 0;
const rows = mdl.wf.map(q => {
  const z = snap[q.r.S + ':' + q.r.w], x = I.features(q.r, z.st, z.fbs), m0 = I.dot(betas[q.r.S], [1, ...x]);
  if (Math.abs(m0 - q.m0) > 1e-6) bad++;
  const e = t => z.st.elo[t] ?? z.st.elo.fcsMean ?? null;
  return { id: q.r.id, S: q.r.S, w: q.r.w, date: q.r.date, h: q.r.h, a: q.r.a, hn: q.r.hn, an: q.r.an, hc: q.r.hc, ac: q.r.ac, hconf: q.r.hconf, aconf: q.r.aconf,
    n: q.r.n ? 1 : 0, y: q.r.m, L: q.r.close ?? null, Lo: q.r.open ?? null, x: x.map(r4), g: r4(gap(q.r)), m0: r4(q.m0), m: r4(q.m), md: r4(q.md), mc: r4(q.mc), ek: q.ek, ld: q.ld,
    sigma: r4(q.sigma), fold: q.fold, eh: r4(e(q.r.h)), ea: r4(e(q.r.a)) };
});
fs.writeFileSync(process.argv[2], zlib.gzipSync(JSON.stringify({ feats, betas, first, rows })));
console.log(rows.length, 'games', first.length, 'first-season rows', feats.join(' '), 'm0 mismatches', bad, JSON.stringify(rows.at(-1)));
