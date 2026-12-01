#!/usr/bin/env node
// Copyright (c) 2025-2026 Noah Dengler. All rights reserved. See LICENSE.
// Held-out test of the seven plus stats (Entry+, Duel+, Multi+, Clutch+, Util+, AWP+, Surv+) on league maps only: the ESEA
// archive (research/esea_matches.json.gz, S53 on), Main division by default. No pugs, no scrims.
//
//   node scripts/research/plus_nov30/test.mjs [rounds a half, 200] [divisions, Main] [confirm on, Advanced,Intermediate]   -> research/plus_nov30.json
//
// Each player's official maps are put in time order and cut in two. A stat built on his first half is asked to predict
// what the stat is about in his second half (its target: opening value a round, net kills after the opening duel,
// multi-kill rounds, clutch value, utility damage and enemies flashed, sniper kills, deaths against his team's rounds
// lost). A variant ships when it predicts the target better than the stat on the board at t >= 2 (paired bootstrap over
// players, 2,000 draws) and its odd / even reliability is no more than .02 lower, on Main and again on the two divisions
// above and below it (so a pick is not the luck of one sample).
import fs from 'node:fs';
import path from 'node:path';
import zlib from 'node:zlib';

const ROOT = path.resolve(path.dirname(new URL(import.meta.url).pathname), '..', '..', '..');
const MINR = +(process.argv[2] || 200);          // rounds a half to count a player
const DIVS = (process.argv[3] || 'Main').split(','), CONFIRM = (process.argv[4] || 'Advanced,Intermediate').split(',');

const blank = () => ({ maps: 0, R: 0, k: 0, d: 0, snip: 0, ent: 0, entW: 0, setups: 0, c11: 0, c12: 0, udmg: 0, flashed: 0, flashes: 0, utilN: 0, k2: 0, k3: 0, k4: 0, k5: 0, fsucc: 0, usucc: 0, ck: 0, adr: 0, lost: 0 });
// l = the 26-long box line (the same order fetch_esea.mjs caches); R rounds, lost = rounds his team lost
function add(q, l, R, lost) {
  q.maps++; q.R += R; q.k += l[0]; q.snip += l[1]; q.ent += l[2]; q.flashes += l[3]; q.utilN += l[4]; q.setups += l[5]; q.d += l[6]; q.adr += l[8] * R;
  q.k2 += l[9]; q.k3 += l[10]; q.k4 += l[11]; q.k5 += l[12]; q.entW += l[13]; q.c11 += l[14]; q.c12 += l[15]; q.udmg += l[16]; q.flashed += l[17];
  q.fsucc += l[19] || 0; q.usucc += l[20] || 0; q.ck += l[21] || 0; q.lost += lost;
}
// every player's league maps, oldest first (research/esea_matches.json.gz: ESEA S53 on, every division; the test reads DIVS)
const arch = JSON.parse(zlib.gunzipSync(fs.readFileSync(path.join(ROOT, 'research', 'esea_matches.json.gz'))).toString());
function run(DIVS) {
const P = {}; let nOff = 0, nAll = 0;
for (const m of arch.matches) for (const mp of m.maps || []) {
  const R = (mp.s1 || 0) + (mp.s2 || 0); if (!R) continue; nAll++;
  if (!DIVS.includes(m.div)) continue; nOff++;
  for (const [side, lost] of [[mp.p1, mp.s2], [mp.p2, mp.s1]]) for (const p of side || []) if (p[5]?.length >= 22) (P[p[0]] ||= []).push({ at: m.at || 0, l: p[5], R, lost });
}
const halves = [];   // [first, second, odd, even] totals a player
for (const [pid, rows] of Object.entries(P)) {
  rows.sort((a, b) => a.at - b.at);
  const h = Math.ceil(rows.length / 2), a = blank(), b = blank(), o = blank(), e = blank();
  rows.forEach((r, i) => { add(i < h ? a : b, r.l, r.R, r.lost); add(i % 2 ? o : e, r.l, r.R, r.lost); });
  halves.push({ pid, n: rows.length, a, b, o, e });
}
const lg = (() => { const s = blank(); for (const h of halves) for (const k of Object.keys(s)) s[k] += h.a[k] + h.b[k];
  const dk = s.k - s.entW, dd = s.d - (s.ent - s.entW);
  return { entry: s.entW / Math.max(1, s.ent), clutch: (s.c11 + s.c12) / Math.max(1, s.setups), duel: dk / Math.max(1, dk + dd), fpf: s.flashed / Math.max(1, s.flashes), dpr: s.d / s.R, loss: s.lost / s.R }; })();

// raw features of one stat line
function F(q) {
  const R = q.R, el = Math.max(0, q.ent - q.entW), dk = Math.max(0, q.k - q.entW), dd = Math.max(0, q.d - el);
  const sh = (w, n, p, k) => (w + k * p) / (n + k);
  return { R, entPct10: sh(q.entW, q.ent, lg.entry, 10), entPct25: sh(q.entW, q.ent, lg.entry, 25), entVal: 0.2 * (q.entW - el) / R, entRate: q.ent / R, entWinsR: q.entW / R,
    duel20: sh(dk, dk + dd, lg.duel, 20), duel40: sh(dk, dk + dd, lg.duel, 40), duel80: sh(dk, dk + dd, lg.duel, 80), kpr: q.k / R, duelNet: (dk - dd) / R, adr: q.adr / R,
    multi: (q.k2 + 2 * q.k3 + 3 * q.k4 + 4 * q.k5) / R, multiN: (q.k2 + q.k3 + q.k4 + q.k5) / R, multiSq: (q.k2 + 3 * q.k3 + 6 * q.k4 + 10 * q.k5) / R, multiK: (2 * q.k2 + 3 * q.k3 + 4 * q.k4 + 5 * q.k5) / R,
    cl10: sh(q.c11 + q.c12, q.setups, lg.clutch, 10), cl25: sh(q.c11 + q.c12, q.setups, lg.clutch, 25), clVal: (0.5 * q.c11 + 0.75 * q.c12) / R, ckr: q.ck / R, setR: q.setups / R,
    udr: q.udmg / R, fpf: q.flashes ? q.flashed / q.flashes : 0, fpf20: sh(q.flashed, q.flashes, lg.fpf, 20), fpr: q.flashes / R, flR: q.flashed / R, fsR: q.fsucc / R, usR: q.usucc / R, unR: q.utilN / R,
    snipKpr: q.snip / R, snipShare: q.k ? q.snip / q.k : 0, dpr: q.d / R, loss: q.lost / R };
}
const mean = v => v.reduce((a, x) => a + x, 0) / (v.length || 1);
const sd = v => { const m = mean(v); return Math.sqrt(v.reduce((a, x) => a + (x - m) ** 2, 0) / Math.max(1, v.length - 1)) || 1; };
const corr = (x, y) => { const mx = mean(x), my = mean(y); let a = 0, b = 0, c = 0; for (let i = 0; i < x.length; i++) { a += (x[i] - mx) * (y[i] - my); b += (x[i] - mx) ** 2; c += (y[i] - my) ** 2; } return b && c ? a / Math.sqrt(b * c) : 0; };
const slope = (x, y) => { const mx = mean(x), my = mean(y); let a = 0, b = 0; for (let i = 0; i < x.length; i++) { a += (x[i] - mx) * (y[i] - my); b += (x[i] - mx) ** 2; } return b ? a / b : 0; };

// a variant is a function of the feature rows of one half (so it can standardise across players) -> one score a player
const Z = (rows, k) => { const v = rows.map(f => f[k]), m = mean(v), s = sd(v); return v.map(x => (x - m) / s); };
const mix = (rows, w) => { const zs = Object.entries(w).map(([k, c]) => Z(rows, k).map(x => x * c)); return rows.map((_, i) => zs.reduce((a, z) => a + z[i], 0)); };
const shr = (rows, s, k) => s.map((x, i) => x * rows[i].R / (rows[i].R + k));   // toward average by rounds played
const survAdj = rows => { const b = slope(rows.map(f => f.loss), rows.map(f => f.dpr)); return rows.map(f => -(f.dpr - b * (f.loss - lg.loss))); };
const STATS = {
  'Entry+': { target: r => r.map(f => f.entVal), v: {
    board: r => mix(r, { entPct10: .5, entVal: .5 }), pct25: r => mix(r, { entPct25: .5, entVal: .5 }), value: r => mix(r, { entVal: 1 }),
    'value + wins a round': r => mix(r, { entVal: .5, entPct25: .25, entWinsR: .25 }), 'board, shrunk 150 rounds': r => shr(r, mix(r, { entPct10: .5, entVal: .5 }), 150), 'value + wins, shrunk 150': r => shr(r, mix(r, { entVal: .5, entPct25: .25, entWinsR: .25 }), 150), 'value + wins + rate': r => mix(r, { entVal: .4, entPct25: .2, entWinsR: .2, entRate: .2 }) } },
  'Duel+': { target: r => r.map(f => f.duelNet), v: {
    board: r => mix(r, { duel20: .5, kpr: .5 }), pct40: r => mix(r, { duel40: .5, kpr: .5 }), pct80: r => mix(r, { duel80: .5, kpr: .5 }), net: r => mix(r, { duelNet: 1 }),
    'pct + ADR': r => mix(r, { duel40: .5, adr: .5 }), 'pct + KPR + ADR': r => mix(r, { duel40: .4, kpr: .3, adr: .3 }), 'board, shrunk 150 rounds': r => shr(r, mix(r, { duel20: .5, kpr: .5 }), 150), 'pct80, shrunk 150': r => shr(r, mix(r, { duel80: .5, kpr: .5 }), 150) } },
  'Multi+': { target: r => r.map(f => f.multi), v: {
    board: r => mix(r, { multi: 1 }), count: r => mix(r, { multiN: 1 }), 'kills in multis': r => mix(r, { multiK: 1 }), squared: r => mix(r, { multiSq: 1 }),
    'board + KPR': r => mix(r, { multi: .5, kpr: .5 }), 'board, shrunk 150 rounds': r => shr(r, mix(r, { multi: 1 }), 150), 'board + KPR, shrunk 150': r => shr(r, mix(r, { multi: .5, kpr: .5 }), 150), 'kills in multis + KPR': r => mix(r, { multiK: .5, kpr: .5 }) } },
  'Clutch+': { target: r => r.map(f => f.clVal), v: {
    board: r => mix(r, { cl10: .5, clVal: .5 }), pct25: r => mix(r, { cl25: .5, clVal: .5 }), value: r => mix(r, { clVal: 1 }),
    'pct + value + clutch kills': r => mix(r, { cl25: .4, clVal: .4, ckr: .2 }), 'value + clutch kills': r => mix(r, { clVal: .5, ckr: .5 }), 'board, shrunk 150 rounds': r => shr(r, mix(r, { cl10: .5, clVal: .5 }), 150), 'value + clutch kills, shrunk 150': r => shr(r, mix(r, { clVal: .5, ckr: .5 }), 150), 'value + clutch kills, shrunk 400': r => shr(r, mix(r, { clVal: .5, ckr: .5 }), 400), 'clutch kills': r => mix(r, { ckr: 1 }) } },
  'Util+': { target: r => mix(r, { udr: .5, flR: .5 }), v: {
    board: r => mix(r, { udr: .4, fpf: .3, fpr: .3 }), 'flash rate shrunk': r => mix(r, { udr: .4, fpf20: .3, fpr: .3 }), 'damage + flashed a round': r => mix(r, { udr: .5, flR: .5 }),
    'damage + flashed + successes': r => mix(r, { udr: .35, flR: .35, fsR: .15, usR: .15 }), 'damage + flashed + thrown': r => mix(r, { udr: .4, flR: .4, unR: .2 }), 'board, shrunk 150 rounds': r => shr(r, mix(r, { udr: .4, fpf: .3, fpr: .3 }), 150), 'damage + flashed + successes + thrown': r => mix(r, { udr: .3, flR: .3, fsR: .1, usR: .1, unR: .2 }), 'damage + flashed + successes, shrunk 150': r => shr(r, mix(r, { udr: .35, flR: .35, fsR: .15, usR: .15 }), 150) } },
  'AWP+': { target: r => r.map(f => f.snipKpr), v: {
    board: r => mix(r, { snipKpr: .6, snipShare: .4 }), 'kills a round': r => mix(r, { snipKpr: 1 }), '80 / 20': r => mix(r, { snipKpr: .8, snipShare: .2 }), share: r => mix(r, { snipShare: 1 }), 'board, shrunk 150 rounds': r => shr(r, mix(r, { snipKpr: .6, snipShare: .4 }), 150) } },
  'Surv+': { target: survAdj, v: {
    board: r => r.map(f => -f.dpr), 'against team rounds lost': survAdj, 'board, shrunk 150 rounds': r => { const m = mean(r.map(f => f.dpr)); return r.map(f => -(m + (f.dpr - m) * f.R / (f.R + 150))); },
    'against rounds lost, shrunk 150': r => { const s = survAdj(r), m = mean(s); return s.map((x, i) => m + (x - m) * r[i].R / (r[i].R + 150)); } } },
};

const ok = halves.filter(h => h.a.R >= MINR && h.b.R >= MINR), okR = halves.filter(h => h.o.R >= MINR && h.e.R >= MINR);
const A = ok.map(h => F(h.a)), B = ok.map(h => F(h.b)), O = okR.map(h => F(h.o)), Ev = okR.map(h => F(h.e));
let seed = 20261130; const rnd = () => (seed = (seed * 48271) % 2147483647) / 2147483647;
const draws = Array.from({ length: 2000 }, () => Array.from({ length: ok.length }, () => Math.floor(rnd() * ok.length)));
const r3 = x => Math.round(x * 1000) / 1000;
const out = { asof: new Date().toISOString(), divisions: DIVS, seasons: [arch.from, arch.to], maps: { archive: nAll, tested: nOff }, players: { any: halves.length, test: ok.length, reliability: okR.length }, minRounds: MINR, league: Object.fromEntries(Object.entries(lg).map(([k, v]) => [k, r3(v)])), stats: {} };
for (const [name, S] of Object.entries(STATS)) {
  const y = S.target(B), res = {};
  const base = S.v.board(A);
  for (const [vn, fn] of Object.entries(S.v)) {
    const x = fn(A), r = corr(x, y), rel = corr(fn(O), fn(Ev));
    let t = null, d = null;
    if (vn !== 'board') {
      const ds = draws.map(ix => corr(ix.map(i => x[i]), ix.map(i => y[i])) - corr(ix.map(i => base[i]), ix.map(i => y[i])));
      d = mean(ds); t = d / sd(ds);
    }
    res[vn] = { r: r3(r), rel: r3(rel), ...(vn === 'board' ? {} : { d: r3(d), t: Math.round(t * 100) / 100 }) };
  }
  const board = res.board, pass = Object.entries(res).filter(([k, v]) => k !== 'board' && v.t >= 2 && v.rel >= board.rel - 0.02).sort((a, b) => b[1].r - a[1].r);
  out.stats[name] = { board: board, variants: res, pass: pass.map(x => x[0]) };
}
return out;
}
// picked on the first division set, kept only when it also passes on the second (so the pick is not the luck of one sample)
const A1 = run(DIVS), A2 = run(CONFIRM);
const out = { asof: new Date().toISOString(), rule: 't >= 2 against the board stat on both division sets, odd / even reliability no more than .02 lower', pick: A1, confirm: A2, ship: {} };
for (const [k, v] of Object.entries(A1.stats)) {
  const ok = v.pass.filter(n => A2.stats[k].pass.includes(n)).sort((a, b) => (v.variants[b].r + A2.stats[k].variants[b].r) - (v.variants[a].r + A2.stats[k].variants[a].r));
  out.ship[k] = ok[0] || null;
}
fs.writeFileSync(path.join(ROOT, 'research', 'plus_nov30.json'), JSON.stringify(out, null, 1) + '\n');
for (const [k, v] of Object.entries(A1.stats)) { const n = out.ship[k], x = n && v.variants[n], y = n && A2.stats[k].variants[n];
  console.log(k.padEnd(8), 'board r', v.board.r, '/', A2.stats[k].board.r, '| ship:', n ? `${n}: r ${x.r} (t ${x.t}) / ${y.r} (t ${y.t})` : 'nothing passed'); }
