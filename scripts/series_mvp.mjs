// Series MVP and half scores for 1NT's league matches (Noah, Nov 30). Pure functions, read by scripts/fetch_esea.mjs.
//
// Series MVP: one a series of two or more played maps, beside each map's MVP. A player's series ARK Rating is his map
// rating weighted by each map's rounds, over the maps he played; the MVP is the best series rating on 1NT among the
// players in at least half of the series' rounds (a one-map stand-in can't take it). His series ARKRWA is carried beside
// it and stands in when no map has a rating; ties go to more kills. Descriptive (Noah, Nov 30: ARK Rating picks every
// award), the same rule as the map MVP, no gate.
//
// Half scores: FACEIT's Data API has no round-by-round score, only each map's first half, second half and overtime
// totals a team. halves() keeps them when they add up to the final score, else nothing (the chart then draws the map whole).
//
//   node scripts/series_mvp.mjs --test
//   node scripts/series_mvp.mjs --apply     # write smvp (and the season counts) into data/esea.json from the rows on file
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const r1 = v => Math.round(v * 10) / 10;

export function seriesLines(maps, side = 'players') {
  const by = new Map();
  let total = 0;
  for (const x of maps || []) {
    const R = (x.rf ?? 0) + (x.ra ?? 0); if (!R || !x[side]?.length) continue;
    total += R;
    for (const p of x[side]) {
      const q = by.get(p.name) || { name: p.name, maps: 0, rounds: 0, k: 0, d: 0, a: 0, adrR: 0, rwaR: 0, rwaN: 0, ratR: 0, ratN: 0, mapMvps: 0 };
      const r = p.rounds || R;
      q.maps++; q.rounds += r; q.k += p.k ?? 0; q.d += p.d ?? 0; q.a += p.a ?? 0; q.adrR += (p.adr ?? 0) * r;
      if (p.rwa != null) { q.rwaR += p.rwa * r; q.rwaN += r; }
      if (p.rating != null) { q.ratR += p.rating * r; q.ratN += r; }
      if (p.mapMvp) q.mapMvps++;
      by.set(p.name, q);
    }
  }
  return { total, lines: [...by.values()] };
}

export function seriesMvp(m) {
  const played = (m?.maps || []).filter(x => x.players?.length && (x.rf ?? 0) + (x.ra ?? 0) > 0);
  if (played.length < 2) return null;
  const { total, lines } = seriesLines(played);
  const useRat = lines.some(q => q.ratN > 0);   // ARK Rating picks the award (Noah, Nov 30); ARKRWA stands in when no map has a rating
  const val = q => (useRat ? (q.ratN ? q.ratR / q.ratN : null) : (q.rwaN ? q.rwaR / q.rwaN : null));
  const ok = lines.filter(q => q.rounds * 2 >= total && val(q) != null).sort((a, b) => val(b) - val(a) || b.k - a.k);
  const t = ok[0]; if (!t) return null;
  return { name: t.name, ...(t.rwaN ? { rwa: r1(t.rwaR / t.rwaN) } : {}), ...(t.ratN ? { rating: Math.round(t.ratR / t.ratN * 100) / 100 } : {}),
    maps: t.maps, rounds: t.rounds, k: t.k, d: t.d, a: t.a, adr: r1(t.adrR / t.rounds), mapMvps: t.mapMvps };
}

// [[first half us, them], [second half us, them], [overtime us, them]?] from the two teams' FACEIT team_stats
export function halves(ts, os) {
  const n = v => (v == null || v === '' || isNaN(+v) ? null : +v);
  const g = (s, k) => n(s?.[k]);
  const h1 = [g(ts, 'First Half Score'), g(os, 'First Half Score')], h2 = [g(ts, 'Second Half Score'), g(os, 'Second Half Score')];
  const ot = [g(ts, 'Overtime score') ?? 0, g(os, 'Overtime score') ?? 0], fin = [g(ts, 'Final Score'), g(os, 'Final Score')];
  if ([...h1, ...h2, ...fin].some(v => v == null)) return null;
  if (h1[0] + h2[0] + ot[0] !== fin[0] || h1[1] + h2[1] + ot[1] !== fin[1]) return null;
  return ot[0] + ot[1] > 0 ? [h1, h2, ot] : [h1, h2];
}

// series MVPs a player over a list of match rows: name -> count
export function seriesMvpCounts(matches) {
  const c = {};
  for (const m of matches || []) if (m.smvp?.name) c[m.smvp.name] = (c[m.smvp.name] || 0) + 1;
  return c;
}

const self = fileURLToPath(import.meta.url);
if (process.argv[1] && path.resolve(process.argv[1]) === self) {
  if (process.argv.includes('--test')) {
    const A = (await import('node:assert')).default;
    const L = (name, rwa, k, extra = {}) => ({ name, rwa, k, d: 10, a: 2, adr: 80, ...extra });
    const m = { maps: [
      { rf: 13, ra: 7, players: [L('a', 6, 20, { mapMvp: true }), L('b', 2, 15), L('c', 0, 12)] },
      { rf: 14, ra: 16, players: [L('a', -4, 14), L('b', 3, 25, { mapMvp: true }), L('c', 1, 18)] },
      { rf: 13, ra: 11, players: [L('a', 1, 16), L('b', 2, 17), L('d', 9, 24, { mapMvp: true })] }] };
    const s = seriesMvp(m);
    A.equal(s.name, 'b');                                   // steadiest over the three maps, weighted by rounds
    A.equal(s.rwa, r1((2 * 20 + 3 * 30 + 2 * 24) / 74)); A.equal(s.maps, 3); A.equal(s.k, 57); A.equal(s.mapMvps, 1);
    A.equal(seriesMvp({ maps: [m.maps[0], m.maps[2]] }).name, 'd');   // d's one map is 24 of 44 rounds, over half: he counts (in the three maps above his 24 of 74 did not)
    A.equal(seriesMvp({ maps: [m.maps[0]] }), null);        // one map: the map MVP is the only MVP
    A.equal(seriesMvp({ maps: [m.maps[0], { map: 'nuke' }] }), null);   // a forfeited or unplayed second map
    const t = seriesMvp({ maps: [{ rf: 13, ra: 5, players: [L('a', 3, 20), L('b', 3, 22)] }, { rf: 13, ra: 5, players: [L('a', 3, 20), L('b', 3, 22)] }] });
    A.equal(t.name, 'b');                                   // tie: more kills
    const nr = seriesMvp({ maps: [{ rf: 13, ra: 5, players: [{ name: 'a', rating: 1.1, k: 9 }, { name: 'b', rating: 1.3, k: 8 }] }, { rf: 13, ra: 5, players: [{ name: 'a', rating: 1.2, k: 9 }, { name: 'b', rating: 1.2, k: 8 }] }] });
    A.equal(nr.name, 'b'); A.equal(nr.rwa, undefined); A.equal(nr.rating, 1.25);
    const both = seriesMvp({ maps: [{ rf: 13, ra: 5, players: [{ name: 'a', rating: 1.3, rwa: 1, k: 9 }, { name: 'b', rating: 1.1, rwa: 5, k: 8 }] }, { rf: 13, ra: 5, players: [{ name: 'a', rating: 1.3, rwa: 1, k: 9 }, { name: 'b', rating: 1.1, rwa: 5, k: 8 }] }] });
    A.equal(both.name, 'a'); A.equal(both.rating, 1.3); A.equal(both.rwa, 1);   // ARK Rating picks, ARKRWA rides along
    A.deepEqual(halves({ 'First Half Score': '8', 'Second Half Score': '5', 'Overtime score': '0', 'Final Score': '13' }, { 'First Half Score': '4', 'Second Half Score': '3', 'Overtime score': '0', 'Final Score': '7' }), [[8, 4], [5, 3]]);
    A.deepEqual(halves({ 'First Half Score': '6', 'Second Half Score': '6', 'Overtime score': '2', 'Final Score': '14' }, { 'First Half Score': '6', 'Second Half Score': '6', 'Overtime score': '4', 'Final Score': '16' }), [[6, 6], [6, 6], [2, 4]]);
    A.equal(halves({ 'First Half Score': '8', 'Second Half Score': '4', 'Final Score': '13' }, { 'First Half Score': '4', 'Second Half Score': '3', 'Final Score': '7' }), null);   // does not add up
    A.equal(halves({ 'Final Score': '13' }, { 'Final Score': '7' }), null);
    A.deepEqual(seriesMvpCounts([{ smvp: { name: 'a' } }, { smvp: { name: 'a' } }, {}, { smvp: { name: 'b' } }]), { a: 2, b: 1 });
    console.log('series_mvp: ok');
  } else if (process.argv.includes('--apply')) {
    const f = path.join(path.dirname(self), '..', 'data', 'esea.json'), d = JSON.parse(fs.readFileSync(f, 'utf8'));
    for (const m of d.matches || []) { const s = seriesMvp(m); if (s) m.smvp = s; else delete m.smvp; }
    const c = seriesMvpCounts(d.matches);
    for (const p of d.players || []) p.seriesMvps = c[p.name] || 0;
    fs.writeFileSync(f, JSON.stringify(d, null, 1) + '\n');
    console.log('series MVPs:', (d.matches || []).filter(m => m.smvp).map(m => `${m.opp?.name}: ${m.smvp.name} ${m.smvp.rating ?? m.smvp.rwa}`).join(' | ') || 'none');
  }
}
