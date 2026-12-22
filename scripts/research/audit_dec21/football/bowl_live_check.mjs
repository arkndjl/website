// The live bowl terms before and after, on the bowls still to play (diagnostic, nothing is fit): node bowl_live_check.mjs <games.json> <boxes.json>
import fs from 'node:fs'; import path from 'node:path'; import { fileURLToPath } from 'node:url';
const R = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '../../../..'), rd = p => JSON.parse(fs.readFileSync(p, 'utf8'));
const { yardShares } = await import(path.join(R, 'scripts/cfb_teams.mjs')), { boxNames, ledger, leaveStatus, sitChance, marketHome } = await import(path.join(R, 'scripts/cfb_bowl_out.mjs'));
const games = rd(process.argv[2]), boxes = rd(process.argv[3]), F = rd(path.join(R, 'data/cfb_optout.json')), all = rd(path.join(R, 'static/data/cfb-all.json'));
const rows = all.rows.map(r => Object.fromEntries(all.cols.map((c, i) => [c, r[i]]))), byId = {}, name = {}, miss = {}, live = Object.fromEntries(rd(path.join(R, 'data/cfb_games.json')).games.map(g => [g.id, g]));
for (const r of rows) { const id = /\/id\/(\d+)/.exec(r.espnl || '')?.[1]; if (id) byId[id] = r; }
for (const g of Object.values(live)) for (const t of [g.home, g.away]) { name[t.id] = t.name; miss[t.id] = Object.fromEntries([...(t.out || []), ...(t.qbOut ? [{ name: t.qbOut.name, miss: 1 }] : [])].map(o => [o.name, o.miss])); }
const share = yardShares(games, boxes, F.minShare), names = boxNames(boxes), led = ledger(rd(path.join(R, 'static/data/cfb-declare.json')).by, rd(path.join(R, 'data/cfb_portal_track.json')).players), q = F.rates;
const c = k => q.cell[k] ?? q.tier[k.split('|')[0]] ?? q.base, tier = rk => rk == null ? 0 : 1 + q.tiers.slice(1).filter(x => rk > x).length;
function side(t) {
  let old = 0, now = 0; const who = [];
  for (const [aid, sh] of Object.entries(share[t] || {})) {
    const p = byId[aid], tp = p?.transferP ?? 0, rk = p?.draft27 && p?.consRk ? p.consRk : null, dp = rk ? (p.draftP ?? 1) : 0;
    old += sh * Math.max(0, tp * c('0|1') + dp * c(`${tier(rk)}|0`) + Math.max(0, 1 - tp - dp) * c('0|0') - q.base);
    const st = leaveStatus(led, name[t], p?.name, names[aid]), x = Math.max(0, sitChance(p, st, F).P - q.base) * (1 - (miss[t]?.[p?.name] ?? 0)); now += sh * x;
    if (st) who.push(`${p?.name || names[aid]} ${st} ${sh.toFixed(2)}`);
  }
  return { old, now, who };
}
for (const g of games.filter(g => g.week === 17 && !g.done && !/CFP|PLAYOFF|NATIONAL CH/i.test(g.note || '') && live[g.id])) {
  const h = side(g.home), a = side(g.away), L = live[g.id], d = F.b.opt * ((a.now - h.now) - (a.old - h.old));
  console.log(`${g.awayName} @ ${g.homeName}: model home ${L.proj?.margin} -> ${(L.proj?.margin + d).toFixed(1)}, market ${L.market == null ? '-' : -L.market} (${g.line}, ${marketHome(g.line, L.home.abbr ? L.home : { abbr: g.homeAbbr }, { abbr: g.awayAbbr }, g.spread)}) | ${h.who.concat(a.who).join('; ')}`);
}
