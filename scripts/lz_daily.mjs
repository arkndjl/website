#!/usr/bin/env node
// Copyright (c) 2025-2026 Noah Dengler. All rights reserved. See LICENSE.
// LAURSEN_111 daily recap: data/lz_daily.json, cut from data/esea.json (nothing fetched; esea.yml reruns it after
// scripts/fetch_esea.mjs). His PUGs (FACEIT, Premier, competitive) and the ESEA League maps he played, grouped by
// ET day (a day runs to 6 AM, so a late session stays on the evening it started), last DAYS days with a game.
//
// Per day:
//   games  one line a map: the box score line plus 3K / 4K / ace rounds, opening duels won-lost, clutches won
//   avg    K, D, A, HS%, ARKRWA and Rating as plain means a game; ADR and KPR by rounds; K/D from the totals
//   base   the same numbers over the BASE_N games before the day's first one (point in time; under BASE_MIN = none)
//   vs     day minus base, and z = the gap over the base's game-to-game SD / sqrt(games that day)
//   plus   Entry+, Duel+, Multi+, Clutch+, Util+ and Surv+ on the day's rounds against the league baseline
//          (plusBase.B and .S in data/esea.json, the same formulas as plus() in fetch_esea.mjs; Clutch+ needs clutch kills, which pug rows lack), and role = his role's own
//          plus stat against the players in that role (roleBase). Games with no opening-duel data (Premier) are left out.
//   elo    FACEIT elo at the last reading before the day and at the last reading of the day (pugs.trend; a reading is
//          kept each run the number moves), on days with a FACEIT game; pr = Premier rating the same way
//   lg     his league maps of the day against his league maps before, and each series as one result (opponent, W/L, score)
//   pug    his PUGs of the day against his PUGs before
//   maps   the day by map, with his ARKRWA on that map over the games before the day (3 or more)
//   hl     counts for the chips: aces, 4Ks, 3Ks, clutches, opening duels, team MVPs (best ARK Rating on his five), best game
//
// node scripts/lz_daily.mjs          writes data/lz_daily.json
// node scripts/lz_daily.mjs --test   checks the rules on fixed games
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const ROOT = path.join(path.dirname(fileURLToPath(import.meta.url)), '..');
const DAYS = 14, BASE_N = 20, BASE_MIN = 5, MAP_MIN = 3;
const r1 = x => (x == null ? null : Math.round(x * 10) / 10), r2 = x => (x == null ? null : Math.round(x * 100) / 100);
const fmt = new Intl.DateTimeFormat('en-CA', { timeZone: 'America/New_York', year: 'numeric', month: '2-digit', day: '2-digit' });
const tfmt = new Intl.DateTimeFormat('en-US', { timeZone: 'America/New_York', hour: 'numeric', minute: '2-digit' });
export const dayOf = t => fmt.format(new Date(t - 6 * 36e5));

// one game line from a box score line
function game(p, at, src, map, win, rf, ra, extra) {
  const R = p.rounds || (rf + ra) || null, has = p.entries != null;
  return { at, time: tfmt.format(new Date(at)), src, map, win: !!win, score: `${rf}-${ra}`, rounds: R,
    k: p.k ?? null, d: p.d ?? null, a: p.a ?? null, adr: p.adr ?? null, hs: p.hs ?? null, rwa: p.rwa ?? null, rating: p.rating ?? null,
    kpr: R && p.k != null ? r2(p.k / R) : null, mvp: !!p.mapMvp,
    k3: p.k3 ?? 0, k4: p.k4 ?? 0, k5: p.k5 ?? 0,
    ow: has ? (p.entryWins ?? 0) : null, ol: has ? Math.max(0, p.entries - (p.entryWins ?? 0)) : null,
    cl: p.c11 != null || p.c12 != null ? (p.c11 || 0) + (p.c12 || 0) : (p.clutch ?? null),
    ...extra,
    // raw counts for the day's plus stats (dropped before the file is written)
    _q: has ? { rounds: R, k: p.k || 0, d: p.d || 0, snip: p.snip || 0, entries: p.entries || 0, entryWins: p.entryWins || 0, setups: p.setups || 0, c11: p.c11 || 0, c12: p.c12 || 0,
      util: p.util || 0, flashed: p.flashed || 0, flashes: p.flashes || 0, k2: p.k2 || 0, k3: p.k3 || 0, k4: p.k4 || 0, k5: p.k5 || 0,
      fsucc: p.fsucc || 0, usucc: p.usucc || 0, ck: p.clutchK ?? null, lost: p.rw != null ? Math.max(0, R - p.rw) : null } : null };
}

// every game he played, oldest first: PUG rows (his own line is flagged isMe) and 1NT's ESEA maps (by nickname)
export function collect(d) {
  const out = [], me = String(d.profile?.me?.nickname || '').toLowerCase();
  for (const r of d.profile?.pugs?.rows || []) { const p = (r.players || []).find(x => x.isMe); if (!p || !r.at) continue;
    out.push(game(p, r.at, r.src, r.map, r.win, r.rf, r.ra, {})); }
  for (const m of d.matches || []) { if (!m.at || m.status === 'SCHEDULED' || !m.maps) continue;
    m.maps.forEach((mp, i) => { const p = (mp.players || []).find(x => String(x.name).toLowerCase() === me); if (!p) return;
      out.push(game(p, m.at + i, 'esea', mp.map, mp.win, mp.rf, mp.ra, { opp: m.opp?.name || null, mid: m.id })); }); }
  return out.sort((a, b) => a.at - b.at);
}

// the summary line of a set of games
export function line(gs) {
  const mean = (f, dp) => { const v = gs.map(f).filter(x => x != null); return v.length ? Math.round(v.reduce((a, x) => a + x, 0) / v.length * 10 ** dp) / 10 ** dp : null; };
  const sum = f => gs.reduce((a, g) => a + (f(g) || 0), 0);
  const wr = gs.filter(g => g.rounds && g.adr != null), R = sum(g => g.rounds), Ra = wr.reduce((a, g) => a + g.rounds, 0), k = sum(g => g.k), dd = sum(g => g.d);
  return { k: mean(g => g.k, 1), d: mean(g => g.d, 1), a: mean(g => g.a, 1), hs: mean(g => g.hs, 0), rwa: mean(g => g.rwa, 1), rating: mean(g => g.rating, 2),
    adr: Ra ? r1(wr.reduce((a, g) => a + g.adr * g.rounds, 0) / Ra) : mean(g => g.adr, 1), kpr: R ? r2(k / R) : null, kd: dd ? r2(k / dd) : null };
}
const KEYS = ['rwa', 'rating', 'kd', 'adr', 'hs', 'kpr'], PER = { rwa: g => g.rwa, rating: g => g.rating, kd: g => (g.d ? g.k / g.d : null), adr: g => g.adr, hs: g => g.hs, kpr: g => g.kpr };
const sd = v => { if (v.length < 2) return null; const m = v.reduce((a, x) => a + x, 0) / v.length; return Math.sqrt(v.reduce((a, x) => a + (x - m) ** 2, 0) / (v.length - 1)); };

// plus stats on a set of raw counts: the formulas of plus() in scripts/fetch_esea.mjs, on its baseline (keep the two equal)
export function plusOf(qs, pb, role, roleBase) {
  if (!pb?.B || !pb?.S || !qs.length) return null;
  const q = {}; for (const x of qs) for (const [k, v] of Object.entries(x)) if (v != null) q[k] = (q[k] || 0) + v;
  if (!q.rounds) return null;
  const hasCk = qs.every(x => x.ck != null), lgE = pb.entry ?? 0.5, lgD = pb.duel ?? 0.5, lgL = pb.loss ?? 0.5, R = q.rounds;
  const el = Math.max(0, q.entries - q.entryWins), dk = Math.max(0, q.k - q.entryWins), dd = Math.max(0, q.d - el);
  // the same forms as plus() in fetch_esea.mjs (held out on league maps, scripts/research/plus_nov30/test.mjs)
  const f = { entryPct: (q.entryWins + 25 * lgE) / (q.entries + 25), entryVal: 0.2 * (q.entryWins - el) / R, entryWinsR: q.entryWins / R, duelPct: (dk + 80 * lgD) / (dk + dd + 80), kpr: q.k / R,
    multi: (q.k2 + 2 * q.k3 + 3 * q.k4 + 4 * q.k5) / R, ckr: (q.ck || 0) / R, udr: q.util / R, flR: q.flashed / R, fsR: (q.fsucc || 0) / R, usR: (q.usucc || 0) / R,
    snipKpr: q.snip / R, snipShare: q.k ? q.snip / q.k : 0, dpr: q.d / R, loss: qs.every(x => x.lost != null) ? q.lost / R : lgL };
  const z = k => (pb.B[k] ? (f[k] - pb.B[k][0]) / (pb.B[k][1] || 1) : 0), shr = x => x * R / (R + 150);
  const raw = { entryPlus: shr(0.5 * z('entryVal') + 0.25 * z('entryPct') + 0.25 * z('entryWinsR')), duelPlus: 0.5 * z('duelPct') + 0.5 * z('kpr'), multiPlus: shr(0.5 * z('multi') + 0.5 * z('kpr')),
    clutchPlus: z('ckr'), utilPlus: shr(0.35 * z('udr') + 0.35 * z('flR') + 0.15 * z('fsR') + 0.15 * z('usR')), awpPlus: 0.6 * z('snipKpr') + 0.4 * z('snipShare'),
    survPlus: shr(-((f.dpr - (pb.survB || 0) * (f.loss - lgL)) - pb.B.dpr[0]) / (pb.B.dpr[1] || 1)) };
  const P = k => (pb.S[k] ? Math.round(100 + 10 * (raw[k] - pb.S[k][0]) / (pb.S[k][1] || 1)) : null);
  const p = { entryPlus: q.entries ? P('entryPlus') : null, duelPlus: P('duelPlus'), multiPlus: P('multiPlus'), clutchPlus: hasCk ? P('clutchPlus') : null, utilPlus: P('utilPlus'), awpPlus: P('awpPlus'), survPlus: P('survPlus') };
  const grp = /AWP/.test(role || '') ? 'AWPer' : role || 'rifler', b = roleBase?.[grp];
  return { rounds: q.rounds, entry: p.entryPlus, duel: p.duelPlus, multi: p.multiPlus, clutch: p.clutchPlus, util: p.utilPlus, surv: p.survPlus,
    role: b && b.n >= 8 && p[b.key] != null ? Math.round(100 + 10 * (p[b.key] - b.mean) / (b.sd || 10)) : null };
}
const ROLE_LAB = { entryPlus: 'Entry+', duelPlus: 'Duel+', utilPlus: 'Util+', clutchPlus: 'Clutch+', awpPlus: 'AWP+' };

// a set of games against the games before it: the baseline line, and each number's gap with its z
function against(gs, avg, bs) {
  const base = bs.length >= BASE_MIN ? { n: bs.length, ...line(bs) } : null, vs = {};
  if (base) for (const k of KEYS) { if (avg[k] == null || base[k] == null) continue;
    const s = sd(bs.map(PER[k]).filter(x => x != null)), n = gs.map(PER[k]).filter(x => x != null).length || 1, dl = avg[k] - base[k];
    vs[k] = { d: k === 'rating' || k === 'kd' || k === 'kpr' ? r2(dl) : r1(dl), z: s ? r1(dl / (s / Math.sqrt(n))) : null }; }
  return { base, vs };
}

export function build(d) {
  const all = collect(d), byDay = new Map();
  for (const g of all) { const k = dayOf(g.at); (byDay.get(k) || byDay.set(k, []).get(k)).push(g); }
  const trend = d.profile?.pugs?.trend || [], meRow = (d.profile?.roster || []).find(x => x.id && x.id === d.profile?.me?.id), role = meRow?.role?.role || null;
  const grp = /AWP/.test(role || '') ? 'AWPer' : role || 'rifler', rkey = d.roleBase?.[grp]?.key || null;
  // the last reading on or before a day, and the last one before it
  const read = (day, k, strict) => { let v = null; for (const t of trend) { const td = dayOf(t.t); if ((strict ? td < day : td <= day) && t[k] != null) v = t[k]; } return v; };
  const days = [...byDay.entries()].sort((a, b) => (a[0] < b[0] ? 1 : -1)).slice(0, DAYS).map(([day, gs]) => {
    const prior = all.filter(g => g.at < gs[0].at), bs = prior.slice(-BASE_N), avg = line(gs);
    const { base, vs } = against(gs, avg, bs);
    // the day by kind: league maps against his league maps before, PUGs against his PUGs before; a league series reads as one result
    const isL = g => g.src === 'esea', part = (sub, pr) => { if (!sub.length) return null; const a = line(sub);
      return { n: sub.length, w: sub.filter(g => g.win).length, l: sub.filter(g => !g.win).length, avg: a, ...against(sub, a, pr.slice(-BASE_N)) }; };
    const lgs = gs.filter(isL), lg = part(lgs, prior.filter(isL)), pug = part(gs.filter(g => !isL(g)), prior.filter(g => !isL(g)));
    if (lg) lg.series = [...new Set(lgs.map(g => g.mid))].map(id => { const m = (d.matches || []).find(x => x.id === id) || {}, ms = lgs.filter(g => g.mid === id), bo = m.best_of || 1;
      const sw = ms.filter(g => g.win).length, sl = ms.length - sw, sc = Array.isArray(m.score) ? m.score : null;
      return { opp: m.opp?.name || ms[0].opp || null, bo, stage: m.stage || null, win: m.result ? m.result === 'W' : sw > sl,
        score: bo > 1 ? (sc ? `${sc[0]}-${sc[1]}` : `${sw}-${sl}`) : ms[0].score, maps: ms.length }; });
    const maps = {}; for (const g of gs) (maps[g.map] ||= []).push(g);
    const sum = f => gs.reduce((a, g) => a + (f(g) || 0), 0), hasO = gs.some(g => g.ow != null), hasC = gs.some(g => g.cl != null);
    const best = gs.filter(g => g.rating != null).sort((a, b) => b.rating - a.rating || (b.rwa ?? -99) - (a.rwa ?? -99))[0] || gs.filter(g => g.rwa != null).sort((a, b) => b.rwa - a.rwa)[0] || null;   // best game: ARK Rating (the descriptive number, Nov 30 2026)
    const fgame = gs.some(g => g.src === 'faceit'), e0 = fgame ? read(day, 'elo', true) : null, e1 = fgame ? read(day, 'elo', false) : null;
    const pgame = gs.some(g => g.src === 'premier'), p0 = pgame ? read(day, 'pr', true) : null, p1 = pgame ? read(day, 'pr', false) : null;
    return { day, n: gs.length, w: gs.filter(g => g.win).length, l: gs.filter(g => !g.win).length,
      lw: gs.filter(g => g.src === 'esea' && g.win).length, ll: gs.filter(g => g.src === 'esea' && !g.win).length, mvps: gs.filter(g => g.mvp).length,
      rounds: sum(g => g.rounds), avg, base, vs, lg, pug,
      plus: plusOf(gs.map(g => g._q).filter(Boolean), d.plusBase, role, d.roleBase),
      elo: e0 != null && e1 != null ? { from: e0, to: e1, d: e1 - e0 } : null, pr: p0 != null && p1 != null ? { from: p0, to: p1, d: p1 - p0 } : null,
      hl: { k5: sum(g => g.k5), k4: sum(g => g.k4), k3: sum(g => g.k3), cl: hasC ? sum(g => g.cl) : null, ow: hasO ? sum(g => g.ow) : null, ol: hasO ? sum(g => g.ol) : null,
        best: best ? { map: best.map, rating: best.rating ?? null, rwa: best.rwa, score: best.score, win: best.win, src: best.src } : null },
      maps: Object.entries(maps).map(([map, ms]) => { const pm = prior.filter(g => g.map === map && g.rwa != null), l = line(ms);
        return { map, n: ms.length, w: ms.filter(g => g.win).length, l: ms.filter(g => !g.win).length, rating: l.rating, rwa: l.rwa, kd: l.kd, adr: l.adr,
          base: pm.length >= MAP_MIN ? { n: pm.length, rwa: r1(pm.reduce((a, g) => a + g.rwa, 0) / pm.length), rating: (pr => (pr.length ? r2(pr.reduce((a, g) => a + g.rating, 0) / pr.length) : null))(pm.filter(g => g.rating != null)) } : null }; }).sort((a, b) => b.n - a.n || (b.rating ?? -99) - (a.rating ?? -99)),
      games: gs.map(({ _q, mid, ...g }) => g) };
  });
  return { asof: d.asof || null, name: d.profile?.me?.nickname || null, role, roleKey: rkey, roleLabel: ROLE_LAB[rkey] || null, baseN: BASE_N,
    elo: d.profile?.me?.elo ?? null, level: d.profile?.me?.level ?? null, games: all.length, days };
}

function test() {
  const assert = (c, m) => { if (!c) { console.error('FAIL', m); process.exitCode = 1; } };
  const at = (s) => Date.parse(s);
  const me = (o) => ({ isMe: true, k: 20, d: 10, a: 5, adr: 100, hs: 50, rwa: 4, rating: 1.3, rounds: 20, k2: 2, k3: 1, k4: 0, k5: 0, entries: 4, entryWins: 3, setups: 1, c11: 1, c12: 0, util: 60, flashed: 6, flashes: 8, snip: 0, ...o });
  const rows = [];
  // eight flat games on Nov 1-8 (2 PM ET), then a day of two: one at 11 PM ET on the 10th and one at 2 AM ET on the 11th
  for (let i = 1; i <= 8; i++) rows.push({ src: 'faceit', at: at(`2026-11-0${i}T19:00:00Z`), map: i % 2 ? 'dust2' : 'nuke', win: true, rf: 13, ra: 7, players: [me({ k: 15, d: 15, adr: 80, rwa: i % 2 ? 1 : -1, rating: 1, k3: 0, entryWins: 2 })] });
  rows.push({ src: 'faceit', at: at('2026-11-11T04:00:00Z'), map: 'dust2', win: true, rf: 13, ra: 7, players: [me({ mapMvp: true, k5: 1 })] });
  rows.push({ src: 'premier', at: at('2026-11-11T07:00:00Z'), map: 'nuke', win: false, rf: 8, ra: 13, players: [me({ k: 10, d: 20, adr: 60, rwa: -4, rating: 0.7, rounds: 21, entries: null, entryWins: null, c11: undefined, c12: undefined, clutch: null, k3: 0 })] });
  const d = { asof: 'x', profile: { me: { id: 'me', nickname: 'LAURSEN_111', elo: 2500, level: 10 }, roster: [{ id: 'me', role: { role: 'entry' } }],
      pugs: { rows, trend: [{ t: at('2026-11-09T19:00:00Z'), elo: 2450, pr: 100 }, { t: at('2026-11-11T05:00:00Z'), elo: 2475, pr: 100 }, { t: at('2026-11-11T08:00:00Z'), elo: 2475, pr: 90 }] } },
    matches: [{ id: 'm1', best_of: 1, result: 'W', score: [13, 3], at: at('2026-11-12T01:00:00Z'), status: 'FINISHED', opp: { name: 'Opp' }, maps: [{ map: 'cache', win: true, rf: 13, ra: 3, players: [{ name: 'laursen_111', ...me({ isMe: undefined }) }] }] }],
    plusBase: { entry: 0.5, clutch: 0.3, duel: 0.5, B: { entryPct: [0.5, 0.05], entryVal: [0, 0.01], duelPct: [0.5, 0.04], kpr: [0.7, 0.1], multi: [0.2, 0.05], entryWinsR: [0.1, 0.03], ckr: [0.03, 0.015], udr: [4, 2], flR: [0.3, 0.15], fsR: [0.2, 0.1], usR: [0.2, 0.1], snipKpr: [0.05, 0.1], snipShare: [0.07, 0.15], dpr: [0.68, 0.06], loss: [0.5, 0.08] },
      loss: 0.5, survB: 0.4, S: { entryPlus: [0, 0.6], duelPlus: [0, 0.9], multiPlus: [0, 0.6], clutchPlus: [0, 1], utilPlus: [0, 0.6], awpPlus: [0, 1], survPlus: [0, 0.6] } },
    roleBase: { entry: { n: 61, key: 'entryPlus', mean: 100, sd: 10 } } };
  const o = build(d), D = Object.fromEntries(o.days.map(x => [x.day, x]));
  assert(o.days[0].day === '2026-11-11' && o.days[1].day === '2026-11-10', 'newest day first');
  const x = D['2026-11-10'];
  assert(x && x.n === 2 && x.w === 1 && x.l === 1, 'a 2 AM game stays on the evening before');
  assert(x.avg.kd === 1 && x.avg.rwa === 0 && x.avg.kpr === r2(30 / 41), 'K/D and KPR from totals, ARKRWA a plain mean');
  assert(x.avg.adr === r1((100 * 20 + 60 * 21) / 41), 'ADR by rounds');
  assert(x.base && x.base.n === 8 && x.base.rwa === 0 && x.base.adr === 80, 'baseline = the games before the day');
  assert(x.vs.adr.d === r1(x.avg.adr - 80) && x.vs.rwa.d === 0 && x.vs.rwa.z === 0, 'day minus baseline');
  assert(x.elo && x.elo.from === 2450 && x.elo.to === 2475 && x.elo.d === 25, 'elo change over the day');
  assert(x.pr && x.pr.d === -10, 'Premier change over the day');
  assert(x.hl.k5 === 1 && x.hl.ow === 3 && x.hl.ol === 1 && x.hl.cl === 1 && x.hl.best.map === 'dust2', 'highlights');
  assert(x.plus && x.plus.rounds === 20 && x.plus.entry > 100 && x.plus.role === x.plus.entry, 'plus stats on the games with opening duels');
  assert(x.games[1].ow === null && x.games[1].cl === null && x.games[0].ow === 3, 'no opening duels on a Premier line');
  assert(x.maps.find(m => m.map === 'dust2').base.rwa === 1 && x.maps.find(m => m.map === 'nuke').base.rwa === -1, 'map baseline');
  assert(D['2026-11-01'].base === null && Object.keys(D['2026-11-01'].vs).length === 0, 'no baseline under five games');
  const e = D['2026-11-11'];
  assert(e.lw === 1 && e.games[0].src === 'esea' && e.games[0].opp === 'Opp' && e.elo === null, 'an ESEA map joins its day; no elo line without a FACEIT game');
  assert(e.lg && e.lg.series.length === 1 && e.lg.series[0].win && e.lg.series[0].score === '13-3' && e.lg.series[0].opp === 'Opp' && e.pug === null, 'a league series reads as one result');
  assert(x.pug && x.pug.n === 2 && x.pug.w === 1 && x.pug.base.n === 8 && x.lg === null, 'PUGs against the PUGs before');
  assert(!JSON.stringify(o).includes('_q') && !JSON.stringify(o).includes('"mid"'), 'raw counts stay out of the file');
  assert(build({ ...d, plusBase: { entry: 0.5 } }).days[1].plus === null, 'no plus stats without the baseline');
  if (!process.exitCode) console.log('lz_daily: tests pass');
}

if (process.argv[1] === fileURLToPath(import.meta.url)) {
  if (process.argv.includes('--test')) test();
  else {
    const d = JSON.parse(fs.readFileSync(path.join(ROOT, 'data', 'esea.json'), 'utf8'));
    const o = build(d);
    if (!o.days.length) { console.log('lz_daily: no games, file left as it is'); process.exit(0); }
    fs.writeFileSync(path.join(ROOT, 'data', 'lz_daily.json'), JSON.stringify(o) + '\n');
    console.log(`lz_daily: ${o.days.length} days from ${o.games} games; plus stats ${o.days.some(x => x.plus) ? 'on' : 'off (no plusBase.S yet)'}`);
  }
}
