// Copyright (c) 2025-2026 Noah Dengler. All rights reserved. See LICENSE.
// How often the mock's round 1 backs go to a team that already has its back (quality .7 or more, raw need .3 or under), over simulated
// orders, against real drafts (results.json: 1 of 18 in round 1 since 2013).   node scripts/research/rb_room_dec21/mock_check.mjs [orders 40] [mode pred]
import fs from 'fs';
import { mockDraft, reslotOrder, nflSimOrders, addCompPicks, applyNflTrades } from '../../cfb_teams.mjs';
const J = f => JSON.parse(fs.readFileSync(f)), C = 'scripts/.cache/mock/', S = 2026, d = J('static/data/cfb-all.json');
const rows = d.rows.map(r => Object.fromEntries(d.cols.map((c, i) => [c, r[i]]))), by = J('static/data/cfb-declare.json').by || {};
for (const r of rows) { const s = by[`${r.name}|${r.team}`]; if (s === 'R') r.retLock = 1; if (s === 'P') r.portLock = 1; }
const tank0 = J(C + 'tank.json'), tr = J(C + 'tr27.json'), r1 = J(C + 'r1.json');
const priors = { ...J('data/cfb_draft_priors.json'), combine: null, futureTrades: J(C + 'tr28.json') || [], draftYear: S + 1, asof: new Date(d.asof) };
const N = +(process.argv[2] || 40), mode = process.argv[3] || 'pred', orders = nflSimOrders(S), out = { orders: N, mode, backs: 0, atLead: 0, exp: 0, teams: {}, players: {} };
const lead = t => (tank0.needs[t]?.find(n => n.group === 'RB')?.raw ?? 1) <= .3;
out.leadTeams = Object.keys(tank0.needs).filter(lead);
for (let s = 0; s < N; s++) {
  const tank = structuredClone(tank0); addCompPicks(tank.order, S + 1, tank.teams); applyNflTrades(tank.order, tr, tank.teams); tank.recentR1 = r1;
  if (s) tank.order = reslotOrder(tank.order, orders[(s * 37) % orders.length]);
  const L = mockDraft(rows, tank, 1, priors, mode).filter(k => k.round === 1), share = L.filter(k => lead(k.team)).length / L.length;
  for (const k of L) if (k.pos === 'RB') { out.backs++; out.exp += share; const h = lead(k.team); if (h) out.atLead++; const c = `${k.team}${h ? ' *' : ''}`; out.teams[c] = (out.teams[c] || 0) + 1; out.players[k.name] = (out.players[k.name] || 0) + 1; }
}
out.exp = +out.exp.toFixed(1);
if (process.argv.length < 4) fs.writeFileSync(new URL('mock_check.json', import.meta.url), JSON.stringify(out, null, 1));
console.log(JSON.stringify(out));
