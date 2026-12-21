// Copyright (c) 2025-2026 Noah Dengler. All rights reserved. See LICENSE.
// Where in round 1 the NFL mock's projected trade-ups land, over simulated draft orders, beside real ones (2015-26, March and April in).
//   node scripts/mock_trade_bands.mjs [orders 40] [mode pred] [adds e.g. .1,.05,0,-.05]     (inputs cached in scripts/.cache/mock, scripts/mock_qb_trade_calib.mjs)
import fs from 'fs';
import { mockDraft, reslotOrder, nflSimOrders, addCompPicks, applyNflTrades, TRADE_BAND } from './cfb_teams.mjs';
const C = 'scripts/.cache/mock/', SEASON = 2026, J = f => JSON.parse(fs.readFileSync(f));
const d = J('static/data/cfb-all.json'), rows = d.rows.map(r => Object.fromEntries(d.cols.map((c, i) => [c, r[i]])));
const tank0 = J(C + 'tank.json'), priors = { ...J('data/cfb_draft_priors.json'), combine: null, futureTrades: J(C + 'tr28.json') || [], draftYear: SEASON + 1, asof: new Date(d.asof) };
if (process.argv[4]) process.argv[4].split(',').forEach((a, i) => { TRADE_BAND[i].add = +a; });
const N = +(process.argv[2] || 40), mode = process.argv[3] || 'pred', orders = nflSimOrders(SEASON), B = [[1, 5], [6, 10], [11, 20], [21, 32]], n = [0, 0, 0, 0], q = [0, 0, 0, 0];
let qb5 = 0, qb1 = 0, gap = [], reach = [];
for (let s = 0; s < N; s++) {
  const tank = structuredClone(tank0); addCompPicks(tank.order, SEASON + 1, tank.teams); applyNflTrades(tank.order, J(C + 'tr27.json'), tank.teams); tank.recentR1 = J(C + 'r1.json');
  if (orders && s > 0) tank.order = reslotOrder(tank.order, orders[(s * 37) % orders.length]);
  for (const k of mockDraft(rows, tank, 1, priors, mode)) {
    const i = B.findIndex(([a, z]) => k.pick >= a && k.pick <= z);
    if (k.pos === 'QB') { qb1++; if (k.pick <= 5) qb5++; }
    reach.push(Math.abs(Math.log(k.pick / k.xPick)));
    if (k.trade?.up) { n[i]++; gap.push(k.trade.gave[0] - k.pick); if (k.pos === 'QB') q[i]++; }
  }
}
console.log(JSON.stringify({ add: TRADE_BAND.map(b => b.add).join(','), mode, orders: N, bands: B.map((b, i) => [b.join('-'), +(n[i] / N).toFixed(2), 'QB ' + (q[i] / N).toFixed(2)]), all: +(n.reduce((a, b) => a + b) / N).toFixed(2),
  gapMedian: gap.sort((a, b) => a - b)[gap.length >> 1], qbTop5: qb5 / N, qbR1: qb1 / N, lnGap: +(reach.reduce((a, b) => a + b) / reach.length).toFixed(3) }));
