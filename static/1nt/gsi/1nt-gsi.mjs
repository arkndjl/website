#!/usr/bin/env node
// Copyright (c) 2025-2026 Noah Dengler. All rights reserved. See LICENSE.
// The caster's local relay for CS2 Game State Integration (1NT > caster). CS2 posts the observed match to this script many
// times a second; it keeps a running count a player (kills, deaths, damage, utility thrown, by half) and serves it to the
// OBS browser sources, which read http://127.0.0.1:3111/state every two seconds. Nothing leaves the machine.
//
//   1. copy gamestate_integration_1nt_cast.cfg into  ...\Counter-Strike Global Offensive\game\csgo\cfg\
//   2. node 1nt-gsi.mjs            (Node 18 or later; no packages)   [--port 3111]
//   3. add &gsi=1 to a scene's URL: https://arkndjl.net/1nt/cast/?s=live&gsi=1
//
//   node 1nt-gsi.mjs --test        # feeds itself a made-up half and checks the counts
//
// Only a spectator or caster client sees all ten players; a player's own client sends his own line only.
import http from 'node:http';

const HALF = 12;                                 // rounds a half (MR12); overtime counts with the second half
export function fresh() { return { map: null, round: 0, phase: null, rphase: null, ct: null, t: null, players: {}, asof: null }; }

const nades = w => Object.values(w || {}).filter(x => x && x.type === 'Grenade').reduce((a, x) => a + (+x.ammo_reserve || 1), 0);
const blank = () => ({ k: 0, dmg: 0, util: 0, rounds: 0 });

// one GSI payload into the running state
export function feed(S, g) {
  const m = g.map; if (!m || !g.allplayers) return S;
  if (S.map !== m.name || (m.round === 0 && S.round > 0) || m.phase === 'warmup') { const keep = S.map === m.name && m.phase === 'warmup'; Object.assign(S, fresh()); if (keep) S.map = m.name; }
  S.map = m.name; S.phase = m.phase; S.rphase = g.round?.phase || null;
  S.ct = { name: m.team_ct?.name || null, score: m.team_ct?.score ?? 0 }; S.t = { name: m.team_t?.name || null, score: m.team_t?.score ?? 0 };
  const done = (m.team_ct?.score ?? 0) + (m.team_t?.score ?? 0);       // rounds finished
  const closing = done > S.round;                                      // a round just ended: bank its damage
  for (const [id, p] of Object.entries(g.allplayers)) {
    const q = S.players[id] || (S.players[id] = { n: p.name, team: p.team, k: 0, d: 0, a: 0, hp: 100, cur: 0, nd: null, k0: 0, h: [blank(), blank()] });
    const st = p.state || {}, ms = p.match_stats || {};
    q.n = p.name; q.team = p.team; q.hp = st.health ?? q.hp; q.k = ms.kills ?? q.k; q.d = ms.deaths ?? q.d; q.a = ms.assists ?? q.a;
    const dmg = st.round_totaldmg ?? 0;
    if (closing) {
      for (let r = S.round; r < done; r++) { const h = q.h[r < HALF ? 0 : 1]; h.rounds++; if (r === S.round) h.dmg += Math.max(q.cur, dmg); }
      q.cur = 0;
      if (S.round < HALF && done >= HALF) q.k0 = q.k;                  // kills at the half
    } else q.cur = dmg < q.cur && S.rphase === 'freezetime' ? 0 : Math.max(q.cur, dmg);
    // a grenade gone from a living player's hands in a live round is a throw (a drop counts too: GSI has no throw event)
    const n = nades(p.weapons);
    if (q.nd != null && n < q.nd && (st.health ?? 0) > 0 && S.rphase === 'live') q.h[done < HALF ? 0 : 1].util += q.nd - n;
    q.nd = n;
    q.h[0].k = done >= HALF ? q.k0 : q.k; q.h[1].k = done >= HALF ? q.k - q.k0 : 0;
  }
  S.round = done; S.asof = new Date().toISOString();
  return S;
}

// what the browser sources read
export function view(S) {
  const half = S.round >= HALF ? 2 : 1;
  const adr = h => (h.rounds ? Math.round(h.dmg / h.rounds * 10) / 10 : null);
  return { asof: S.asof, map: S.map, phase: S.phase, round: S.round + (S.phase === 'live' && S.rphase !== 'over' ? 1 : 0), done: S.round, half, ct: S.ct, t: S.t,
    players: Object.values(S.players).map(q => {
      const all = { k: q.k, dmg: q.h[0].dmg + q.h[1].dmg, util: q.h[0].util + q.h[1].util, rounds: q.h[0].rounds + q.h[1].rounds };
      return { n: q.n, team: q.team, k: q.k, d: q.d, a: q.a, hp: q.hp, adr: adr(all), util: all.util, rounds: all.rounds,
        h: q.h.map(h => ({ k: h.k, adr: adr(h), util: h.util, rounds: h.rounds })) };
    }) };
}

function test() {
  const S = fresh(), bad = [];
  const pl = (k, dmg, fl, hp = 100) => ({ '1': { name: 'Saintz', team: 'CT', state: { health: hp, round_totaldmg: dmg }, match_stats: { kills: k, deaths: 0, assists: 0 },
    weapons: Object.fromEntries(Array.from({ length: fl }, (_, i) => ['weapon_' + i, { type: 'Grenade', name: 'weapon_flashbang' }])) } });
  const tick = (ct, t, rp, k, dmg, fl, hp) => feed(S, { map: { name: 'de_nuke', phase: 'live', round: ct + t, team_ct: { score: ct, name: '1NT' }, team_t: { score: t, name: 'VOID' } }, round: { phase: rp }, allplayers: pl(k, dmg, fl, hp) });
  let k = 0;
  for (let r = 0; r < 13; r++) {                       // 13 rounds: 100 damage, one kill and two throws in each
    tick(r, 0, 'freezetime', k, 0, 2); tick(r, 0, 'live', k, 0, 2); tick(r, 0, 'live', k, 60, 1); k++; tick(r, 0, 'live', k, 100, 0); tick(r + 1, 0, 'over', k, 100, 0);
  }
  const v = view(S), p = v.players[0];
  const need = (ok, msg) => { if (!ok) bad.push(msg + ' ' + JSON.stringify(p)); };
  need(v.half === 2 && v.done === 13, 'half'); need(p.h[0].rounds === 12 && p.h[1].rounds === 1, 'rounds'); need(p.h[0].adr === 100 && p.adr === 100, 'adr');
  need(p.h[0].k === 12 && p.h[1].k === 1, 'kills by half'); need(p.h[0].util === 24 && p.util === 26, 'utility');
  tick(13, 0, 'live', k, 0, 2); tick(13, 0, 'live', k, 0, 0, 0);                                                    // dies holding two: not throws
  need(view(S).players[0].util === 26, 'death counted as throws');
  if (bad.length) { console.error('gsi: ' + bad.join('; ')); process.exit(1); }
  console.log('gsi: ok');
}

if (process.argv[1] && process.argv[1].endsWith('1nt-gsi.mjs')) {
  if (process.argv.includes('--test')) test();
  else {
    const i = process.argv.indexOf('--port'), port = i > 0 ? +process.argv[i + 1] : 3111, S = fresh();
    let n = 0;
    http.createServer((req, res) => {
      const cors = { 'access-control-allow-origin': '*', 'access-control-allow-private-network': 'true', 'access-control-allow-headers': '*', 'cache-control': 'no-store' };
      if (req.method === 'OPTIONS') { res.writeHead(204, cors); return res.end(); }
      if (req.method === 'POST') {
        let b = ''; req.on('data', c => { b += c; if (b.length > 4e6) req.destroy(); });
        req.on('end', () => { try { feed(S, JSON.parse(b)); if (!n++) console.log('first payload from CS2: ' + (S.map || 'no map yet')); } catch { /* not JSON */ } res.writeHead(200, cors); res.end(); });
        return;
      }
      res.writeHead(200, { ...cors, 'content-type': 'application/json' }); res.end(JSON.stringify(view(S)));
    }).listen(port, '127.0.0.1', () => console.log(`1NT cast relay on http://127.0.0.1:${port}/state  (waiting for CS2; ctrl+c stops it)`));
  }
}
