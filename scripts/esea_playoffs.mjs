// Copyright (c) 2025-2026 Noah Dengler. All rights reserved. See LICENSE.
// 1NT's playoff stakes (Noah, Nov 30 2026): from the bracket fetch_esea.mjs draws (a double-elimination tree, every slot
// with its two sides, winner and model chance), what each target takes from where 1NT stands and how likely it is.
//   stakes(matches, team, pr, { N, tiers }) -> { cur, sure, goals, ifWin, ifLose, finish } | null
//     matches: [{ g (1 upper, 2 lower, 3 grand final), r, pos, n, a: { id, name }, b, w (1 | 2 | null), p (side a), bye }]
//     pr(a, b): team a's chance to win a Bo3 against b
//   Feeding is FACEIT's (the same rules as the bracket draw): upper r slot k = winners of r-1 slots 2k-1 and 2k; lower 1
//   slot k = losers of upper 1 slots 2k-1 and 2k; lower 2i slot k = winner of lower 2i-1 k against the loser of upper
//   i+1 k; lower 2i+1 slot k = winners of lower 2i slots 2k-1 and 2k; grand final = upper winner against lower winner.
//   node scripts/esea_playoffs.mjs --test
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const ORD = n => (n === 1 ? '1st' : n === 2 ? '2nd' : n === 3 ? '3rd' : `${n}th`);
export const placeLabel = (lo, hi) => (lo === hi ? ORD(lo) : `${ORD(lo)}-${ORD(hi)}`);

export function stakes(matches, team, pr, { N = 20000, tiers = [], rand = Math.random } = {}) {
  const key = (g, r, k) => `${g}-${r}-${k}`, slots = new Map(matches.filter(m => m.pos || m.g === 3).map(m => [key(m.g, m.r, m.g === 3 ? 1 : m.pos), m]));
  const n1 = matches.filter(m => m.g === 1 && m.r === 1).length;
  if (!n1 || (n1 & (n1 - 1)) !== 0 || n1 < 2) return null;
  const R = Math.log2(n1) + 1, LR = 2 * (R - 1), tot = 2 * n1;
  const cntU = r => n1 >> (r - 1), cntL = r => n1 >> Math.ceil(r / 2);
  const cum = [0]; for (let l = 1; l <= LR; l++) cum[l] = cum[l - 1] + cntL(l);
  const lbPlace = l => [tot - cum[l] + 1, tot - cum[l] + cntL(l)];   // where a loser of lower round l finishes
  const order = [];
  for (let r = 1; r <= R; r++) { for (let k = 1; k <= cntU(r); k++) order.push([1, r, k]); if (r >= 2) { const l1 = 2 * (r - 1) - 1; for (const l of [l1, l1 + 1]) for (let k = 1; k <= cntL(l); k++) order.push([2, l, k]); } }
  order.push([3, 1, 1]);
  for (const [g, r, k] of order) if (!slots.has(key(g, r, k))) return null;
  const idOf = t => (t && t.id ? t.id : t && t.name === 'BYE' ? 'BYE' : null);
  // where 1NT stands: its unplayed slot, else out
  const mine = [...slots.values()].filter(m => !m.w && !m.bye && [m.a?.id, m.b?.id].includes(team)).sort((x, y) => x.g - y.g || x.r - y.r)[0] || null;
  const played = [...slots.values()].some(m => [m.a?.id, m.b?.id].includes(team));
  if (!played) return null;
  // out for real: a finished lower series or grand final lost fixes the finish, whatever the sim feeds later (Dec 5)
  const gone = [...slots.values()].filter(m => m.w && m.a?.id && m.b?.id && m.g >= 2 && (m.w === 1 ? m.b.id : m.a.id) === team)[0] || null;
  const realPlace = gone ? (gone.g === 3 ? [2, 2] : lbPlace(gone.r)) : null;
  const cnt = { top4: 0, top2: 0, title: 0, w: 0, w4: 0, w2: 0, l4: 0, l2: 0 }, fin = new Map();
  // a current slot whose other side is not decided yet (Dec 1): who it can be and how often (`opps` on cur)
  const oppC = new Map(), nameOf = new Map(); for (const m of slots.values()) for (const t of [m.a, m.b]) if (t && t.id) nameOf.set(t.id, t.name);
  for (let it = 0; it < N; it++) {
    const W = new Map(), L = new Map(); let place = null, wonCur = null;
    for (const [g, r, k] of order) {
      const m = slots.get(key(g, r, k)); let a, b;
      if (g === 1 && r === 1) { a = idOf(m.a) || 'BYE'; b = idOf(m.b) || 'BYE'; }
      else if (g === 1) { a = W.get(key(1, r - 1, 2 * k - 1)); b = W.get(key(1, r - 1, 2 * k)); }
      else if (g === 3) { a = W.get(key(1, R, 1)); b = W.get(key(2, LR, 1)); }
      else if (r === 1) { a = L.get(key(1, 1, 2 * k - 1)); b = L.get(key(1, 1, 2 * k)); }
      else if (r % 2 === 0) { a = W.get(key(2, r - 1, k)); b = L.get(key(1, r / 2 + 1, k)); }
      else { a = W.get(key(2, r - 1, 2 * k - 1)); b = W.get(key(2, r - 1, 2 * k)); }
      // a slot whose two sides FACEIT has set is taken as FACEIT has it, and a finished one as it was played (Dec 5: the drop slots FACEIT used did not always
      // match the feeding above, so a real result could land on the wrong team and a team already out kept a finish split)
      if (m.a?.id && m.b?.id) { a = m.a.id; b = m.b.id; }
      let w;
      if (a === 'BYE' || b === 'BYE') w = a === 'BYE' ? b : a;
      else if (m.w && m.a?.id && m.b?.id) w = m.w === 1 ? m.a.id : m.b.id;
      else w = rand() < (m.p != null && m.a?.id === a && m.b?.id === b ? m.p : m.p != null && m.a?.id === b && m.b?.id === a ? 1 - m.p : pr(a, b)) ? a : b;   // a priced real match keeps its own number
      const l = w === a ? b : a;
      W.set(key(g, r, k), w); L.set(key(g, r, k), l);
      if (m === mine) { wonCur = w === team; const o = a === team ? b : a; oppC.set(o, (oppC.get(o) || 0) + 1); }
      if (l === team && g === 2) place = lbPlace(r);
      if (g === 3) { if (w === team) place = [1, 1]; else if (l === team) place = [2, 2]; }
    }
    if (realPlace) place = realPlace;
    if (!place) continue;
    const lab = placeLabel(place[0], place[1]); fin.set(lab, { lo: place[0], hi: place[1], c: (fin.get(lab)?.c || 0) + 1 });
    const t4 = place[1] <= 4, t2 = place[1] <= 2;
    if (t4) cnt.top4++; if (t2) cnt.top2++; if (place[1] === 1) cnt.title++;
    if (wonCur === true) { cnt.w++; if (t4) cnt.w4++; if (t2) cnt.w2++; } else if (wonCur === false) { if (t4) cnt.l4++; if (t2) cnt.l2++; }
  }
  const r4 = x => Math.round(x * 10000) / 10000, P = { top4: cnt.top4 / N, top2: cnt.top2 / N, title: cnt.title / N };
  // series wins a target takes: staying in the upper bracket, and through the lower one (after losing the current upper
  // series, or from the current lower round). A place is reached by playing in the round whose loser still gets it.
  const need = top => {
    const up = r => (top >= 3 ? R - r : top === 2 ? R - r + 1 : R - r + 2);                       // upper final = top 3
    const low = l => (top >= 4 ? LR - 1 - l : top === 3 ? LR - l : top === 2 ? LR - l + 1 : LR - l + 2);   // lower round LR-1 = top 4
    if (!mine) return { up: null, low: null };
    if (mine.g === 1) return { up: Math.max(0, up(mine.r)), low: Math.max(0, low(mine.r === 1 ? 1 : 2 * (mine.r - 1))) };
    if (mine.g === 2) return { up: null, low: Math.max(0, low(mine.r)) };
    return { up: top === 1 ? 1 : 0, low: null };
  };
  const goals = [...tiers].sort((a, b) => b.top - a.top).map(t => ({ k: t.s, top: t.top, p: r4(t.top <= 2 ? P.top2 : P.top4), ...need(t.top) }));
  goals.push({ k: 'Title', top: 1, p: r4(P.title), ...need(1) });
  const sure = !mine ? null : mine.g === 3 ? [2, 2] : mine.g === 2 ? lbPlace(mine.r) : lbPlace(mine.r === 1 ? 1 : 2 * (mine.r - 1));
  const lost = [...fin.values()].length === 1 && !mine ? [...fin.values()][0] : null;
  const pw = cnt.w / N;
  const opps = mine && !(mine.a?.id && mine.b?.id) ? [...oppC.entries()].filter(([id]) => id && id !== 'BYE').map(([id, c]) => ({ id, name: nameOf.get(id) || null, p: r4(c / N), pw: Math.round(pr(team, id) * 1000) / 1000 })).sort((x, y) => y.p - x.p) : null;
  return {
    cur: mine ? { n: mine.n, g: mine.g, r: mine.r, opp: (mine.a?.id === team ? mine.b : mine.a)?.name || null, at: mine.at || null, ...(opps && opps.length ? { opps } : {}) } : null,
    out: !mine, place: lost ? placeLabel(lost.lo, lost.hi) : null,
    sure: sure ? placeLabel(sure[0], sure[1]) : null, rounds: { upper: R, lower: LR }, ...Object.fromEntries(Object.entries(P).map(([k, v]) => [k, r4(v)])),
    goals, pWin: mine ? r4(pw) : null,
    ifWin: mine && cnt.w ? { top4: r4(cnt.w4 / cnt.w), top2: r4(cnt.w2 / cnt.w) } : null,
    ifLose: mine && N - cnt.w ? { top4: r4(cnt.l4 / (N - cnt.w)), top2: r4(cnt.l2 / (N - cnt.w)) } : null,
    finish: [...fin.entries()].map(([place, v]) => ({ place, lo: v.lo, hi: v.hi, p: r4(v.c / N) })).sort((a, b) => a.lo - b.lo),
  };
}

if (process.argv[1] && path.resolve(process.argv[1]) === fileURLToPath(import.meta.url) && process.argv.includes('--test')) {
  const assert = (c, m) => { if (!c) { console.error('FAIL', m); process.exit(1); } };
  // an 8-team bracket, every series a coin flip, team A alive in upper round 1
  const T = 'ABCDEFGH'.split('').map(x => ({ id: x, name: x })), ms = [];
  for (let k = 1; k <= 4; k++) ms.push({ g: 1, r: 1, pos: k, n: `UB${k}`, a: T[2 * k - 2], b: T[2 * k - 1], w: null, p: null });
  const tb = { id: null, name: 'TBD' };
  for (const [g, r, c] of [[1, 2, 2], [1, 3, 1], [2, 1, 2], [2, 2, 2], [2, 3, 1], [2, 4, 1]]) for (let k = 1; k <= c; k++) ms.push({ g, r, pos: k, n: `${g}-${r}-${k}`, a: tb, b: tb, w: null, p: null });
  ms.push({ g: 3, r: 1, pos: 1, n: 'GF', a: tb, b: tb, w: null, p: null });
  let seed = 7; const rand = () => (seed = (seed * 16807) % 2147483647) / 2147483647;
  const tiers = [{ top: 2, s: 'Season Finals' }, { top: 4, s: 'Advanced' }];
  const s = stakes(ms, 'A', () => 0.5, { N: 40000, tiers, rand });
  assert(Math.abs(s.title - 1 / 8) < 0.01 && Math.abs(s.top2 - 2 / 8) < 0.012 && Math.abs(s.top4 - 4 / 8) < 0.012, `coin flips: ${s.title} ${s.top2} ${s.top4}`);
  assert(Math.abs(s.finish.reduce((a, x) => a + x.p, 0) - 1) < 2e-3, 'finish sums to 1');
  assert(s.finish.map(x => x.place).join() === '1st,2nd,3rd,4th,5th-6th,7th-8th', 'places ' + s.finish.map(x => x.place).join());
  const g = Object.fromEntries(s.goals.map(x => [x.k, x]));
  assert(g.Advanced.up === 2 && g.Advanced.low === 2 && g['Season Finals'].up === 3 && g['Season Finals'].low === 4 && g.Title.up === 4 && g.Title.low === 5, 'wins needed ' + JSON.stringify(s.goals));
  assert(s.sure === '7th-8th' && s.ifWin.top4 > s.ifLose.top4, 'sure / conditional');
  // lost round 1, alive in lower round 1
  ms[0].w = 2; ms.find(m => m.g === 2 && m.r === 1 && m.pos === 1).a = T[0];
  const s2 = stakes(ms, 'A', () => 0.5, { N: 20000, tiers, rand });
  assert(s2.cur.g === 2 && s2.goals[0].up === null && s2.goals[0].low === 2 && Math.abs(s2.top4 - 0.25) < 0.015, 'lower ' + JSON.stringify(s2.goals[0]) + s2.top4);
  // the other side of A's lower slot is the loser of UB2 (C or D, a coin flip each): both are named with their share
  assert(s2.cur.opps && s2.cur.opps.length === 2 && s2.cur.opps.map(o => o.id).sort().join('') === 'CD' && Math.abs(s2.cur.opps[0].p - 0.5) < 0.02 && s2.cur.opps[0].pw === 0.5, 'opps ' + JSON.stringify(s2.cur.opps));
  assert(!s.cur.opps, 'a decided opponent has no opps');
  // the live file, when it holds a bracket
  try {
    const d = JSON.parse(fs.readFileSync(path.join(path.dirname(fileURLToPath(import.meta.url)), '..', 'data', 'esea.json'), 'utf8'));
    const all = (d.bracket?.groups || []).flatMap(x => x.rounds.flatMap(r => r.m));
    if (all.length && d.team?.id) { const live = stakes(all, d.team.id, () => 0.5, { N: 4000, tiers: d.bracket.rewards || tiers }); if (live) { assert(Math.abs(live.finish.reduce((a, x) => a + x.p, 0) - 1) < 2e-3, 'live finish'); console.log('live (coin flips):', JSON.stringify(live)); } }
  } catch (e) { assert(false, 'live: ' + e.message); }
  console.log('esea_playoffs: ok');
}
