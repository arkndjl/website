// Copyright (c) 2025-2026 Noah Dengler. All rights reserved. See LICENSE.
// QB trades into the top five in the NFL mock against history (QB_TRADE in cfb_teams.mjs; 7 of 26 top-five QBs since 2010
// came by a trade up, 9 of 59 other top-five picks): the mock over simulated draft orders, round 1.
//   node scripts/mock_qb_trade_calib.mjs [orders 40] [mode pred] [ln ...]     (inputs cached in scripts/.cache/mock)
import fs from 'fs';
import { mockDraft, reslotOrder, nflSimOrders, fetchNflOrder, fetchNflNeeds, fetchNflTrades, addCompPicks, applyNflTrades, fetchNflRecentR1, QB_TRADE } from './cfb_teams.mjs';
const C = 'scripts/.cache/mock/', SEASON = 2026;
fs.mkdirSync(C, { recursive: true });
const cached = async (f, fn) => fs.existsSync(C + f) ? JSON.parse(fs.readFileSync(C + f)) : (x => (fs.writeFileSync(C + f, JSON.stringify(x)), x))(await fn());
const d = JSON.parse(fs.readFileSync('static/data/cfb-all.json'));
const rows = d.rows.map(r => Object.fromEntries(d.cols.map((c, i) => [c, r[i]])));
const tank0 = await cached('tank.json', async () => { const o = await fetchNflOrder(SEASON); o.needs = await fetchNflNeeds(o.teams); return o; });
const tr = await cached('tr27.json', () => fetchNflTrades(SEASON + 1)), tr2 = await cached('tr28.json', () => fetchNflTrades(SEASON + 2));
const r1 = await cached('r1.json', () => fetchNflRecentR1(SEASON + 1));
const priors = { ...JSON.parse(fs.readFileSync('data/cfb_draft_priors.json')), combine: null, futureTrades: tr2 || [], draftYear: SEASON + 1, asof: new Date(d.asof) };
const N = +(process.argv[2] || 40), mode = process.argv[3] || 'pred', orders = nflSimOrders(SEASON);
const grid = process.argv.slice(4).map(Number); if (!grid.length) grid.push(QB_TRADE.ln);
for (const ln of grid) {
  QB_TRADE.ln = ln;
  let qb = 0, qbUp = 0, oth = 0, othUp = 0, r1Ups = 0, qb32 = 0;
  for (let s = 0; s < N; s++) {
    const tank = structuredClone(tank0); addCompPicks(tank.order, SEASON + 1, tank.teams); applyNflTrades(tank.order, tr, tank.teams); tank.recentR1 = r1;
    if (orders && s > 0) tank.order = reslotOrder(tank.order, orders[(s * 37) % orders.length]);
    for (const k of mockDraft(rows, tank, 1, priors, mode)) {
      if (k.trade?.up) r1Ups++;
      if (k.pos === 'QB') qb32++;
      if (k.pick > QB_TRADE.top) continue;
      if (k.pos === 'QB') { qb++; if (k.trade?.up) qbUp++; } else { oth++; if (k.trade?.up) othUp++; }
    }
  }
  const f = x => +x.toFixed(3);
  console.log(JSON.stringify({ ln, mode, orders: N, top5Qb: qb, byTrade: qbUp, share: f(qbUp / (qb || 1)), top5Other: oth, otherByTrade: othUp, otherShare: f(othUp / (oth || 1)),
    qbTop5PerDraft: f(qb / N), r1TradesPerDraft: f(r1Ups / N), r1QbsPerDraft: f(qb32 / N), real: { share: 0.269, otherShare: 0.153, qbTop5PerDraft: f(26 / 17) } }));
}
