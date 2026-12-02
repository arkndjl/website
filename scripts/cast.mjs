#!/usr/bin/env node
// Copyright (c) 2025-2026 Noah Dengler. All rights reserved. See LICENSE.
// The caster hub's payload (1NT > caster, /1nt/#caster, and the OBS scenes at /1nt/cast/): one small file with the next
// match, both fives, the map pool, the projected veto, the duels, common opponents and the bracket path.
//
//   node scripts/cast.mjs          # data/esea.json (+ data/esea_world.json) -> static/data/cast.json
//   node scripts/cast.mjs --test   # shape checks on the file it would write
//
// Nothing is fetched and nothing is fitted here: every number is one scripts/fetch_esea.mjs already wrote for the preview,
// only cut down to what a caster reads, so the hub and the 1NTERLYTICS preview can never disagree. esea.yml reruns it
// after each pull and holds a finished match for an hour. The live half (veto, map scores, box scores) is live/1nt.json from scripts/nt_live.mjs.
import fs from 'node:fs';
import path from 'node:path';

const ROOT = path.dirname(path.dirname(new URL(import.meta.url).pathname));
const J = f => JSON.parse(fs.readFileSync(path.join(ROOT, f), 'utf8'));
const OUT = path.join(ROOT, 'static', 'data', 'cast.json');
const PLUS = ['entryPlus', 'duelPlus', 'multiPlus', 'clutchPlus', 'utilPlus', 'awpPlus', 'survPlus'];
const r1 = x => (x == null || !isFinite(x) ? null : Math.round(x * 10) / 10);
const r2 = x => (x == null || !isFinite(x) ? null : Math.round(x * 100) / 100);

function logo(avatar) {
  if (!avatar) return null;
  const f = path.basename(avatar);
  return fs.existsSync(path.join(ROOT, 'static', 'img', '1nt', 'opp', f)) ? `/img/1nt/opp/${f}` : avatar;
}
const plus = p => PLUS.map(k => (p && p[k] != null ? p[k] : null));
// a team's flag (data/esea.json tflags: 3 of 5 one country, else 3 of 5 one region, else EU), carried with its pixel
// rects from the site's sprite sheet so an OBS scene needs no sprite file
let SPR = null;
function flag(d, id) {
  const f = (d.tflags || {})[id]; if (!f) return null;
  SPR ??= (() => { try { return fs.readFileSync(path.join(ROOT, 'layouts', 'partials', 'px', 'sprites.html'), 'utf8'); } catch { return ''; } })();
  const m = new RegExp(`<symbol id="px-flag-${f[0]}"[^>]*>(.*?)</symbol>`).exec(SPR);
  return { c: f[0], how: f[1], svg: m ? m[1] : null };
}

// 1NT's bracket slot while its other side is not decided (Dec 1): the slot, its time, the series that feeds it and each
// side that can land there with its share (bracket.odds.po.cur.opps from scripts/esea_playoffs.mjs when it is on file,
// else the feeder's own chance). The same reading as layouts/partials/esea/pending.html.
export function pending(d, world) {
  const br = d.bracket, tid = d.team?.id; if (!br || !tid || d.next) return null;
  const all = (br.groups || []).flatMap(g => g.rounds.flatMap(r => r.m));
  const mine = all.find(m => !m.w && !m.bye && [m.a?.id, m.b?.id].includes(tid)); if (!mine) return null;
  const o = mine.a?.id === tid ? mine.b : mine.a; if (!o || o.id) return null;
  const mm = /^(winner|loser) of (\S+)$/.exec(o.name || ''), f = mm ? all.find(m => m.n === mm[2]) : null, po = br.odds?.po || null;
  const opps = Object.fromEntries((po?.cur?.opps || []).map(x => [x.id, x]));
  const cands = [];
  if (f && f.a?.id && f.b?.id) {
    let pa = f.w ? (f.w === 1 ? 1 : 0) : f.p; if (pa != null && mm[1] === 'loser') pa = 1 - pa;
    for (const [t, p] of [[f.a, pa], [f.b, pa == null ? null : 1 - pa]]) cands.push({ name: t.name, logo: logo(t.avatar), flag: flag(d, t.id), seed: t.seed ?? null,
      world: (world?.teams || {})[t.id]?.w ?? null, p: opps[t.id]?.p ?? (p == null ? null : Math.round(p * 1000) / 1000), pw: opps[t.id]?.pw ?? null });
  }
  return { n: mine.n, g: mine.g, r: mine.r, at: mine.at || null, bo: mine.bo || 3, opp: o.name || null, how: mm ? mm[1] : null,
    from: f ? { n: f.n, at: f.at || null } : null, pWin: po?.pWin ?? null, sure: po?.sure ?? null, top4: po?.ifWin?.top4 ?? null, cands,
    us: { name: d.team?.name || '1NT', logo: '/img/1nt/1nt-logo.webp', flag: flag(d, tid), seed: d.standing?.rank ?? null, rec: d.standing ? `${d.standing.w}-${d.standing.l}` : null, world: world?.now?.vrs ?? null } };
}

export function build(d, world) {
  const pv = d.preview && d.next && d.preview.id === d.next.id ? d.preview : null;
  if (!pv) { const pend = pending(d, world); return { asof: d.asof, season: d.season, match: null, ...(pend ? { pending: pend } : {}) }; }
  const o = pv.opp, wt = (world?.teams || {})[o.id] || null;
    const rwaUs = Object.fromEntries((pv.rwa?.five || []).map(x => [x[0], x[1]]));
  const rwaTh = Object.fromEntries((pv.rwa?.theirFive || []).map(x => [x[0], x]));
  const prof = Object.fromEntries((d.profile?.roster || []).map(p => [p.nickname, p]));

  // one row a player, the same columns on both sides, from official maps only (league, cups and qualifiers under a team
  // name in the last 90 days: `off` on each roster row in data/esea.json; no pugs, no scrims). The role is the page's one
  // role (roleFrom in fetch_esea.mjs), `mix` its split, `rp` Role+ on the official line, `elo` his FACEIT elo.
  const row = (t, n, r, off, extra) => ({ n, t, cc: r.country ? String(r.country).toLowerCase() : null, role: (typeof r.role === 'string' ? r.role : r.role?.role) || null,
    mix: (typeof r.role === 'string' ? r.mix : r.role?.mix) || null, rp: off?.rolePlus ?? null,
    ark: r2(off?.ark), kd: r2(off?.kd), adr: r1(off?.adr), maps: off?.maps ?? null, elo: r.elo ?? null, plus: plus(off), ...extra });
  const us = (pv.talent?.five || Object.keys(rwaUs)).map(n => row('us', n, prof[n] || {}, prof[n]?.off, { rwa: r1(rwaUs[n]) }));
  const them = (o.roster || []).filter(p => rwaTh[p.nickname]).map(p => row('them', p.nickname, p, p.off, { rwa: r1(rwaTh[p.nickname][1]), share: rwaTh[p.nickname][3] ?? null }))
    .sort((a, b) => (b.share ?? 0) - (a.share ?? 0) || (b.rwa ?? -99) - (a.rwa ?? -99));
  const byN = Object.fromEntries(us.concat(them).map(p => [p.n, p]));
  const mean = (a, k, n) => { const v = a.slice(0, 5).map(p => p[k]).filter(x => x != null); return v.length ? Math.round(v.reduce((x, y) => x + y, 0) / v.length * 10 ** n) / 10 ** n : null; };

  // maps: each side's official record (ours this season, theirs the last 90 days) and the preview's map chance; no pug splits
  const offUs = Object.fromEntries((d.pool || []).map(m => [m.map, m])), offTh = Object.fromEntries((pv.oppMaps || []).map(m => [m.map, m]));
  const ord = (pv.series?.orders || pv.vetoes || [])[0] || null, step = {};
  if (ord?.seq) { ord.seq.forEach((s, i) => { step[s.map] = { i: i + 1, act: s.act, by: s.by }; }); if (ord.decider) step[ord.decider] = { i: ord.seq.length + 1, act: 'decider', by: null }; }
  else if (ord?.bans) { ord.bans.forEach((s, i) => { step[s.map] = { i: i + 1, act: 'ban', by: s.by }; }); if (ord.decider) step[ord.decider] = { i: ord.bans.length + 1, act: 'decider', by: null }; }
  const maps = (pv.maps || []).map(m => ({ map: m.map, p: m.p, edge: m.edge, us: { w: offUs[m.map]?.w ?? 0, l: offUs[m.map]?.l ?? 0 },
    them: { w: offTh[m.map]?.w ?? 0, l: offTh[m.map]?.l ?? 0 }, veto: step[m.map] || null }));

  // season results, oldest first: [result, rounds for, rounds against, opponent, map, series score]
  const mine = (d.matches || []).filter(m => m.result).sort((a, b) => a.at - b.at).map(m => {
    const mp = m.maps || [], rf = mp.reduce((a, x) => a + (x.rf || 0), 0), ra = mp.reduce((a, x) => a + (x.ra || 0), 0);
    return { r: m.result, rf, ra, opp: m.opp?.name || null, map: mp.length === 1 ? mp[0].map : null, s: m.best_of > 1 ? m.score : null };
  });
  const theirs = (o.results || []).filter(m => m.result && m.opp !== 'bye').sort((a, b) => a.at - b.at).map(m => ({ r: m.result, rf: m.rounds?.[0] ?? null,
    ra: m.rounds?.[1] ?? null, opp: m.opp, map: m.map || null, s: m.rounds && Math.max(m.score?.[0] || 0, m.score?.[1] || 0) <= 3 && (m.score[0] + m.score[1]) > 1 ? m.score : null }));
  const common = [];
  for (const a of mine) for (const b of theirs) if (a.opp && a.opp === b.opp && !common.some(c => c.opp === a.opp)) common.push({ opp: a.opp, us: a, them: b });

  const sr = pv.series || null, br = d.bracket || null;
  return {
    asof: d.asof, season: d.season,
    match: { id: pv.id, at: pv.at, url: pv.url, bo: pv.bestOf || 1, stage: pv.stage || null, event: br?.name || d.championship?.name || null },
    us: { name: d.team?.name || '1NT', logo: '/img/1nt/1nt-logo.webp', flag: flag(d, d.team?.id), seed: pv.us?.rank ?? null, rec: pv.us?.rec || null, world: world?.now?.vrs ?? null,
      tier: world?.now?.tier ?? null, elo: pv.us?.elo5 ?? null, rwa: r1(pv.rwa?.us), ark: mean(us, 'ark', 2), res: mine },
    them: { name: o.name, logo: logo(o.avatar), flag: flag(d, o.id), seed: o.rank ?? null, rec: o.rec || null, world: wt?.w ?? null, tier: wt?.t ?? null, elo: o.elo5 ?? null, rwa: r1(pv.rwa?.them),
      ark: mean(them, 'ark', 2), res: theirs },
    p: { win: pv.p?.win ?? null, map: sr?.mapP ?? pv.p?.mapWin ?? null, score: sr?.score || null, likely: sr?.likely || null, maps: sr?.maps ?? null,
      spread: pv.spread ? { line: pv.spread.line, score: pv.spread.score } : null, total: pv.total ? { line: pv.total.line, exp: pv.total.exp } : null },
    maps, orders: (pv.series?.orders || []).map(x => ({ weStart: x.weStart, seq: x.seq, decider: x.decider, maps: x.maps, p: x.p })),
    players: us.concat(them),
    duels: (pv.matchups || []).map(m => ({ us: m.us.name, them: m.them.name })).filter(m => byN[m.us] && byN[m.them]),
    roles: Object.fromEntries(Object.entries(d.roleBase || {}).map(([k, v]) => [k, { n: v.n, key: PLUS.indexOf(v.key), avg: PLUS.map(q => v.avg?.[q] ?? null) }])),
    common,
    path: br ? { win: br.next ? { n: br.next.n, opp: br.next.opp?.name || null, at: br.next.at || null } : null,
      lose: br.next?.drop ? { n: br.next.drop.n, opp: br.next.drop.opp?.name || null, at: br.next.drop.at || null } : null,
      odds: (br.odds?.path || []).map(x => ({ n: x.n, p: x.p, g: x.g, r: x.r })), top4: br.odds?.top4 ?? null, title: br.odds?.title ?? null,
      reward: (br.rewards || []).map(x => ({ top: x.top, s: x.s })) } : null,
    keys: pv.plan || [],
  };
}

function test(c) {
  const bad = [];
  const need = (ok, msg) => { if (!ok) bad.push(msg); };
  // between matches the file holds no match; in the playoffs it then holds the bracket slot 1NT waits in
  if (!c.match && c.pending) {
    need(c.pending.n && c.pending.us && Array.isArray(c.pending.cands), 'pending slot');
    need(c.pending.cands.every(x => x.name && (x.p == null || (x.p >= 0 && x.p <= 1))), 'pending sides');
    need(!/NaN|undefined/.test(JSON.stringify(c)), 'NaN or undefined in the payload');
  }
  if (c.match) {
    need(c.players.filter(p => p.t === 'us').length === 5, 'our five is not five');
    need(c.players.filter(p => p.t === 'them').length >= 5, 'their five is short');
    need(c.players.every(p => p.plus.length === 7), 'plus stats are not seven');
    need(c.players.filter(p => p.maps).length >= 8, 'official lines missing: data/esea.json has no `off` rows');
    need(c.maps.length >= 7 && c.maps.every(m => m.p >= 0 && m.p <= 100), 'map chances');
    need(c.p.win >= 0 && c.p.win <= 100, 'win chance');
    need(!/NaN|undefined/.test(JSON.stringify(c)), 'NaN or undefined in the payload');
  }
  if (bad.length) { console.error('cast: ' + bad.join('; ')); process.exit(1); }
  console.log('cast: ok');
}

if (process.argv[1] && path.resolve(process.argv[1]) === path.resolve(new URL(import.meta.url).pathname)) {
  const d = J('data/esea.json');
  let world = null; try { world = J('data/esea_world.json'); } catch { /* no world ranks */ }
  const c = build(d, world);
  if (process.argv.includes('--test')) test(c);
  else {
    const old = fs.existsSync(OUT) ? fs.readFileSync(OUT, 'utf8') : '';
    // the post-game show: the finished match stays up for an hour after its result before the next one takes the hub
    try {
      const was = JSON.parse(old), live = J('live/1nt.json');
      if (was.match && was.match.id !== c.match?.id && live.id === was.match.id && live.winner && Date.now() - Date.parse(live.asof) < 3600e3) { console.log('cast: holding the finished match'); process.exit(0); }
    } catch { /* first run or no live file */ }
    const txt = JSON.stringify(c) + '\n';
    if (txt !== old) { fs.mkdirSync(path.dirname(OUT), { recursive: true }); fs.writeFileSync(OUT, txt); }
    console.log(`cast: ${c.match ? c.us.name + ' v ' + c.them.name : 'no match'} (${txt.length} bytes${txt === old ? ', unchanged' : ''})`);
  }
}
