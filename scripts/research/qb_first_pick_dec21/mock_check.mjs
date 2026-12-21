// Copyright (c) 2025-2026 Noah Dengler. All rights reserved. See LICENSE.
// How often the mock's teams with several first-round picks take their quarterback with the first of them, over simulated orders,
// against the real drafts (results.json: 19 of 22 since 2000).   node scripts/research/qb_first_pick_dec21/mock_check.mjs [orders 40] [mode pred]
import fs from 'fs';
import { mockDraft, reslotOrder, nflSimOrders, addCompPicks, applyNflTrades } from '../../cfb_teams.mjs';
const J = f => JSON.parse(fs.readFileSync(f)), C = 'scripts/.cache/mock/', S = 2026, d = J('static/data/cfb-all.json');
const rows = d.rows.map(r => Object.fromEntries(d.cols.map((c, i) => [c, r[i]]))), by = J('static/data/cfb-declare.json').by || {};
for (const r of rows) { const s = by[`${r.name}|${r.team}`]; if (s === 'R') r.retLock = 1; if (s === 'P') r.portLock = 1; }
const tank0 = J(C + 'tank.json'), tr = J(C + 'tr27.json'), r1 = J(C + 'r1.json');
const priors = { ...J('data/cfb_draft_priors.json'), combine: null, futureTrades: J(C + 'tr28.json') || [], draftYear: S + 1, asof: new Date(d.asof) };
const N = +(process.argv[2] || 40), mode = process.argv[3] || 'pred', orders = nflSimOrders(S), out = { orders: N, mode, first: 0, later: 0, laterBought: 0, none: 0, cases: {} };
for (let s = 0; s < N; s++) {
  const tank = structuredClone(tank0); addCompPicks(tank.order, S + 1, tank.teams); applyNflTrades(tank.order, tr, tank.teams); tank.recentR1 = r1;
  if (s) tank.order = reslotOrder(tank.order, orders[(s * 37) % orders.length]);
  const T = {}; for (const k of mockDraft(rows, tank, 1, priors, mode)) (T[k.team] ||= []).push(k);
  for (const [t, L] of Object.entries(T)) {
    if (L.length < 2 || (tank.needs[t].find(n => n.group === 'QB')?.score ?? 0) < .6) continue;
    const i = L.findIndex(k => k.pos === 'QB'), w = i < 0 ? 'none' : i === 0 ? 'first' : L[i].trade?.up ? 'laterBought' : 'later';
    out[w]++; const c = `${t} ${w}`; (out.cases[c] ||= []).push(L.map(k => `${k.pick}${k.pos === 'QB' ? ' QB' : ''}`).join('/'));
  }
}
fs.writeFileSync(new URL(`mock_check.json`, import.meta.url), JSON.stringify(out, null, 1));
console.log(JSON.stringify({ ...out, cases: Object.fromEntries(Object.entries(out.cases).map(([k, v]) => [k, [v.length, ...v.slice(0, 9)]])) }, null, 1));
