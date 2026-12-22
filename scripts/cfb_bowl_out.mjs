// Copyright (c) 2025-2026 Noah Dengler. All rights reserved. See LICENSE.
// Who sits a CFB bowl, live: each offensive regular's chance to sit from what is known today (scripts/cfb_optout.py has the
// rates, data/cfb_optout.json). The fit reads a player's transfer as a fact, so a player in the portal is one here too, and
// his Transfer% is not used in its place (Dec 21 2026: LSU's quarterback, in the portal with 39% of the yards, was read at
// his Transfer% of .08). Test: node scripts/cfb_bowl_out.mjs --test
import { pathToFileURL } from 'url';
import { compact } from './names.mjs';

// athlete id -> display name, from the season's box scores (a regular the board has no row for is still a person)
export function boxNames(boxes) {
  const out = {};
  for (const b of Object.values(boxes || {})) for (const P of Object.values(b?.teams || {})) for (const [aid, r] of Object.entries(P)) if (r.n) out[aid] = r.n;
  return out;
}

// the declare ledger (static/data/cfb-declare.json by: "name|team" -> [D declared, R returning, P portal, U held]) by name key
// The declare file lists draft-eligible players only, so an underclassman in the portal is read from the portal tracker
// (data/cfb_portal_track.json players: st open or done; back = he withdrew). The declare file's status wins where it has one
export function ledger(by, portal) {
  const out = {};
  for (const x of portal || []) if (x?.name && x.from && (x.st === 'open' || x.st === 'done')) out[`${compact(x.name)}|${x.from}`] = 'P';
  for (const [k, v] of Object.entries(by || {})) { const i = k.lastIndexOf('|'); out[`${compact(k.slice(0, i))}|${k.slice(i + 1)}`] = v[0]; }
  return out;
}
export const leaveStatus = (led, team, ...names) => { for (const n of names) { const s = n && led?.[`${compact(n)}|${team}`]; if (s) return s; } return null; };

// his chance to sit and why. st: his ledger status; p: his board row (or null); F: data/cfb_optout.json
export function sitChance(p, st, F) {
  const R = F.rates, c = k => R.cell[k] ?? R.tier[k.split('|')[0]] ?? R.base;
  const rk = p?.draft27 && p?.consRk ? p.consRk : null, tier = rk == null ? 0 : 1 + R.tiers.slice(1).filter(x => rk > x).length;
  if (st === 'P') return { P: R.cell[`${tier}|1`] ?? c('0|1'), why: 'transfer' };
  if (st === 'R') return { P: c('0|0'), why: null };
  const dp = st === 'D' ? 1 : rk ? (p.draftP ?? 1) : 0;
  return { P: dp * c(`${st === 'D' && !tier ? 4 : tier}|0`) + (1 - dp) * c('0|0'), why: dp ? 'draft' : null };
}

// market spread from the home side: "ALA -1.5" (favorite's abbreviation, then the points); an abbreviation the board
// spells another way ("AFA") falls back to ESPN's own home-side number
export function marketHome(line, h, a, spread = null) {
  if (!line) return null;
  if (/^even|pk|pick/i.test(line)) return 0;
  const m = /^(\S+)\s+(-?[\d.]+)/.exec(line); if (!m) return null;
  const v = +m[2];
  if (h?.abbr && m[1] === h.abbr) return v;
  if (a?.abbr && m[1] === a.abbr) return -v;
  return spread != null && isFinite(spread) && Math.abs(Math.abs(spread) - Math.abs(v)) < 0.01 ? +spread : null;
}

async function test() {
  const ok = (c, m) => { if (!c) { console.error('FAIL', m); process.exit(1); } };
  const F = { rates: { base: .1, tiers: [0, 32, 100, 250], cell: { '0|0': .12, '0|1': .7, '2|0': .5, '4|0': .3 }, tier: { 1: .6, 3: .4 } } };
  const near = (a, b) => Math.abs(a - b) < 1e-9;
  ok(near(sitChance({ transferP: .08 }, 'P', F).P, .7), 'in the portal is a fact, never his Transfer%');
  ok(near(sitChance(null, 'P', F).P, .7), 'no board row, still in the portal');
  ok(near(sitChance({ transferP: .6 }, 'R', F).P, .12), 'a reported return');
  ok(near(sitChance({ draft27: 1, consRk: 60, draftP: .9 }, 'R', F).P, .12), 'a prospect who said he is back');
  ok(near(sitChance({ draft27: 1, consRk: 60, draftP: .5 }, 'D', F).P, .5), 'declared: the draft is certain');
  ok(near(sitChance({ draft27: 1, consRk: 60, draftP: .5 }, null, F).P, .31), 'undecided prospect');
  ok(near(sitChance({ transferP: .4 }, null, F).P, .12), 'nobody knows he leaves');
  const L = ledger({ 'Sam Leavitt|LSU': ['P', '2026-12-10'], 'A.J. Swann|LSU': ['R', '2026-12-01'] });
  ok(leaveStatus(L, 'LSU', 'Sam Leavitt') === 'P' && leaveStatus(L, 'LSU', 'AJ Swann') === 'R' && leaveStatus(L, 'Ohio', 'Sam Leavitt') === null, 'ledger join');
  const L2 = ledger({ 'A.J. Swann|LSU': ['R', '2026-12-01'] }, [{ name: 'Toa Young', from: 'LSU', st: 'open' }, { name: 'Al Back', from: 'LSU', st: 'back' }, { name: 'AJ Swann', from: 'LSU', st: 'open' }, { name: 'Bo Gone', from: 'LSU', st: 'done' }]);
  ok(leaveStatus(L2, 'LSU', 'Toa Young') === 'P' && leaveStatus(L2, 'LSU', 'Bo Gone') === 'P' && leaveStatus(L2, 'LSU', 'Al Back') === null && leaveStatus(L2, 'LSU', 'AJ Swann') === 'R',
    'an underclassman in the portal is read from the tracker, a withdrawal is not, and the declare file wins');
  ok(marketHome('ALA -1.5', { abbr: 'ALA' }, { abbr: 'LSU' }) === -1.5 && marketHome('LSU -3', { abbr: 'ALA' }, { abbr: 'LSU' }) === 3, 'line');
  ok(marketHome('AFA -10.5', { abbr: 'AF' }, { abbr: 'UTSA' }, -10.5) === -10.5 && marketHome('AFA -10.5', { abbr: 'AF' }, { abbr: 'UTSA' }) === null, 'line under another abbreviation');
  ok(boxNames({ 1: { teams: { 9: { 77: { n: 'X Y' } } } } })[77] === 'X Y', 'box names');
  // next season's odds once his plans are known (scripts/cfb_transfer.mjs knownOdds)
  const { knownOdds } = await import('./cfb_transfer.mjs'), S = { stay: .05, landPlayed: .82, land: .74 }, sum = x => x.transferP + x.stayP + x.exitP;
  const p = knownOdds({ portLock: 1, transferP: .08, draftP: .01 }, false, .03, S, true), d = knownOdds({ decLock: 1, draftP: .4 }, true, .03, S, true),
    k = knownOdds({ retLock: 1, transferP: .5, draftP: .02 }, true, .03, S, true);
  ok(p.stayP === .05 && p.transferP === .82 && d.stayP <= .02 && k.stayP > .9 && k.transferP <= .03, 'known plans');
  ok(knownOdds({ portLock: 1, transferP: .08 }, true, .03, null, true) === null, 'no stay rates on file: a portal entrant keeps the model, never a returner\'s odds');
  ok([p, d, k].every(x => Math.abs(sum(x) - 1) < 1e-9) && knownOdds({ transferP: .5 }, false, .03, S, true) === null, 'odds sum to 1, and the model stands when nothing is known');
  console.log('cfb bowl opt-out and known plans tests ok');
}
if (process.argv[1] && import.meta.url === pathToFileURL(process.argv[1]).href && process.argv.includes('--test')) test();
