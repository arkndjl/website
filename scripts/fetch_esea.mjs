#!/usr/bin/env node
// Copyright (c) 2025-2026 Noah Dengler. All rights reserved. See LICENSE.
// 1NT's current ESEA season from the FACEIT Data API (https://docs.faceit.com/docs/data-api/data),
// written to data/esea.json for the LAURSEN_111 page: record, every match (maps, scores, each
// player's line), map pool and the roster's season stats. Needs a server-side API key in
// FACEIT_API_KEY (developers.faceit.com, free). .github/workflows/esea.yml runs it every 20 minutes
// and commits only when something changed.
//
//   FACEIT_API_KEY=... node scripts/fetch_esea.mjs            # season from data/esea.json (moves on by itself) or ESEA_SEASON
//   FACEIT_API_KEY=... ESEA_SEASON=60 node scripts/fetch_esea.mjs
import fs from 'node:fs';
import { seriesMvp, seriesMvpCounts, halves } from './series_mvp.mjs';
import zlib from 'node:zlib';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { stakes as playoffStakes } from './esea_playoffs.mjs';
import { PELO, PELO_DIV, FIVE_V, archiveGames, replayElo, teamHistory, fiveWeights, restrict, wmean, leagueMapDevs } from './esea_five.mjs';
import { teamFlag } from './team_flag.mjs';
import { price, readLog, writeLog, merge as mergeLog, settle, advKey, isAdvanced, inSeason, pickSeason } from './esea_league_log.mjs';

const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const OUT = path.join(ROOT, 'data', 'esea.json');
const KEY = process.env.FACEIT_API_KEY;
const API = 'https://open.faceit.com/data/v4';
const TEAM_ID = 'a6e9c61b-de50-47d4-9fc8-3f03a13c4d4a';   // 1NT
const PLAYER = 'LAURSEN_111';
const prev = fs.existsSync(OUT) ? JSON.parse(fs.readFileSync(OUT, 'utf8')) : {};
const BASE = +(process.env.ESEA_SEASON || prev.season || 59);

if (!KEY) { console.log('FACEIT_API_KEY not set: nothing fetched'); process.exit(0); }

async function api(p) {
  for (let a = 0; a < 4; a++) {
    const r = await fetch(API + p, { headers: { Authorization: `Bearer ${KEY}`, Accept: 'application/json' } });
    if (r.status === 429 || r.status >= 500) { await new Promise(s => setTimeout(s, 2000 * (a + 1))); continue; }
    if (r.status === 404) return null;
    if (!r.ok) throw new Error(`${p}: HTTP ${r.status}`);
    return r.json();
  }
  throw new Error(`${p}: gave up after retries`);
}
async function pages(p, max = 400) {
  const out = [];
  for (let off = 0; off < max; off += 100) {
    const j = await api(`${p}${p.includes('?') ? '&' : '?'}offset=${off}&limit=100`);
    const items = j?.items || [];
    out.push(...items);
    if (items.length < 100) break;
  }
  return out;
}
// the season moves on by itself (ESEA_SEASON pins it): to N+1 once 1NT's season N is over, or once FACEIT lists an
// S<N+1> championship for 1NT (its leagues, the player's latest matches) with nothing of N left to play
// (pickSeason in esea_league_log.mjs). A season with no championship found yet never replaces the one on file.
let SEASON = await (async () => {
  if (process.env.ESEA_SEASON) return BASE;
  const names = [];
  for (const t of await pages(`/teams/${TEAM_ID}/tournaments`, 200).catch(() => [])) names.push(t.name);
  const pl = await api(`/players?nickname=${encodeURIComponent(PLAYER)}`).catch(() => null);
  if (pl?.player_id) for (const m of (await api(`/players/${pl.player_id}/history?game=cs2&limit=100`).catch(() => null))?.items || []) names.push(m.competition_name);
  const sn = pickSeason(BASE, prev, names.filter(Boolean));
  if (sn !== BASE) console.log(`ESEA: S${BASE} is over or S${sn} is listed: following S${sn}`);
  return sn;
})();
// ESEA_DEBUG=1: print what the API returns for 1NT (public data only), to see how a season is named
if (process.env.ESEA_DEBUG) {
  const sa = p => api(p).catch(e => ({ error: e.message }));
  const show = (k, v) => console.log(`--- ${k}\n${JSON.stringify(v, null, 1).slice(0, 4000)}`);
  const t = await sa(`/teams/${TEAM_ID}`); show('team', t && { name: t.name, game: t.game, members: (t.members || []).map(m => m.nickname) });
  const p = await sa(`/players?nickname=${encodeURIComponent(PLAYER)}`); show('player', p && { id: p.player_id, games: Object.keys(p.games || {}) });
  if (p?.player_id) {
    const h = await sa(`/players/${p.player_id}/history?game=cs2&limit=40`);
    show('history', (h?.items || []).map(m => ({ type: m.competition_type, name: m.competition_name, cid: m.competition_id, at: m.started_at, f1: m.teams?.faction1?.nickname, f2: m.teams?.faction2?.nickname, f1id: m.teams?.faction1?.team_id })));
  }
  show('team tournaments', (await sa(`/teams/${TEAM_ID}/tournaments?limit=20`))?.items?.map(x => ({ name: x.name, id: x.tournament_id || x.championship_id, type: x.type })));
  show('team stats keys', Object.keys((await sa(`/teams/${TEAM_ID}/stats/cs2`)) || {}));
  show('ESEA league', await sa('/leagues/a14b8616-45b9-4581-8637-4dfd0b5f6af8'));
  if (p?.player_id) {
    const st = await sa(`/players/${p.player_id}/stats/cs2`); show('player stats lifetime', st?.lifetime); show('player stats segment[0]', st?.segments?.[0]);
    const g = await sa(`/players/${p.player_id}/games/cs2/stats?limit=2`); show('games stats item[0]', g?.items?.[0]);
  }
  show('team members[0]', t?.members?.[0]);
  const tst = await sa(`/teams/${TEAM_ID}/stats/cs2`); show('team stats lifetime', tst?.lifetime); show('team stats segment[0]', tst?.segments?.[0]);
  for (const q of ['ESEA', `Season ${BASE}`, `S${BASE}`]) show(`search championships "${q}"`, (await sa(`/search/championships?name=${encodeURIComponent(q)}&game=cs2&type=ongoing&limit=20`))?.items?.map(x => ({ name: x.name, id: x.competition_id || x.championship_id, region: x.region, status: x.status })));
  process.exit(0);
}
// ---- FACEIT profile data (independent of the league season) -------------------------------------
// keys in FACEIT's stats objects are display labels ("Average K/D Ratio", "Win Rate %"); pick the
// first one present so a renamed label blanks a number instead of breaking the run
const pick = (o, ...ks) => { for (const k of ks) if (o && o[k] != null && o[k] !== '') return o[k]; return null; };
const n = v => (v == null || v === '' || isNaN(+String(v).replace(/[%,]/g, '')) ? null : +String(v).replace(/[%,]/g, ''));
// ---- role from a player's recent FACEIT matches -------------------------------------------------
// Official maps only (Noah, Nov 30): the maps he played under a real team name (league, cups, qualifiers) among his last
// ROLE_MAPS FACEIT maps of the past ROLE_DAYS days; pugs and scrims are kept in their own buckets for the LAURSEN_111
// page and never read for a role or a rating. Read from each match's box score (sniper kills, opening duels, flashes and utility
// thrown, 1v1/1v2 setups). Box scores are cached between runs in .cache/esea/matches.json (the
// workflow keeps it with actions/cache), so a match is fetched once for everyone who played in it.
// Shares and rates against typical level-10 values: sniper kills as a share of kills (AWPer at 25%+,
// hybrid at 15%+), opening duels per round (entry), flashes and utility per round minus entry
// (support), 1v1/1v2 setups per round minus entry (lurker: the one left alive late). The highest
// standardized score names the role; nothing a half-SD above normal reads "rifler".
const ROLE_MAPS = 100, ROLE_DAYS = 90, ROLE_MIN_R = 100, CACHE = path.join(ROOT, '.cache', 'esea', 'matches.json');
const mcache = (() => { try { return JSON.parse(fs.readFileSync(CACHE, 'utf8')); } catch { return {}; } })();
function saveCache() {
  const cut = Date.now() - 150 * 864e5;
  for (const [k, v] of Object.entries(mcache)) if ((v.at || 0) < cut) delete mcache[k];
  fs.mkdirSync(path.dirname(CACHE), { recursive: true }); fs.writeFileSync(CACHE, JSON.stringify(mcache));
}
// cached line: [k, sniper, entries, flashCount, utilCount, clutchSetups, d, a, adr, k2, k3, k4, k5, entryWins, 1v1W, 1v2W, utilDmg, flashed,
//               roundMVPs, flashSuccesses, utilSuccesses, clutchKills, pistolKills, headshots, 1v1Count, 1v2Count]
async function boxLines(mid, at, names = false) {
  if (mcache[mid]?.v === 5 && (!names || mcache[mid].N)) return mcache[mid];
  const st = await api(`/matches/${mid}/stats`).catch(() => null);
  const N = {};   // player id -> nickname, team names per map (PUG box scores)
  const maps = (st?.rounds || []).map(r => {
    const R = n(r.round_stats?.Rounds) || (r.teams || []).reduce((a, t) => a + (n(t.team_stats?.['Final Score']) || 0), 0);
    const L = {}, T = (r.teams || []).map(t => (t.players || []).map(p => p.player_id)), S = (r.teams || []).map(t => n(t.team_stats?.['Final Score']) ?? 0);
    for (const t of r.teams || []) for (const p of t.players || []) {
      const x = p.player_stats || {};
      N[p.player_id] = p.nickname;
      L[p.player_id] = [n(x.Kills) || 0, n(x['Sniper Kills']) || 0, n(x['Entry Count']) || 0, n(x['Flash Count']) || 0, n(x['Utility Count']) || 0, (n(x['1v1Count']) || 0) + (n(x['1v2Count']) || 0),
        n(x.Deaths) || 0, n(x.Assists) || 0, n(x.ADR) || 0, n(x['Double Kills']) || 0, n(x['Triple Kills']) || 0, n(x['Quadro Kills']) || 0, n(x['Penta Kills']) || 0,
        n(x['Entry Wins']) || 0, n(x['1v1Wins']) || 0, n(x['1v2Wins']) || 0, n(x['Utility Damage']) || 0, n(x['Enemies Flashed']) || 0,
        n(x.MVPs) || 0, n(x['Flash Successes']) || 0, n(x['Utility Successes']) || 0, n(x['Clutch Kills']) || 0, n(x['Pistol Kills']) || 0,
        n(x.Headshots) || 0, n(x['1v1Count']) || 0, n(x['1v2Count']) || 0];
    }
    return { R, L, T, S, TN: (r.teams || []).map(t => t.team_stats?.Team || null), map: String(r.round_stats?.Map || '').replace(/^de_/, '') };
  });
  return (mcache[mid] = { v: 5, at, maps, ...(maps.length ? { N } : {}) });
}
const MEMBER_IDS = new Set();   // 1NT's FACEIT members, for spotting scrims in the rolling window
async function rollingRole(pid, maxMaps = ROLE_MAPS) {
  const j = await api(`/players/${pid}/games/cs2/stats?limit=100`).catch(() => null);
  const cut = Date.now() - ROLE_DAYS * 864e5, ids = [];
  // official = played under a real team name (league, cups, qualifiers); queue teams are "team_<captain>"
  for (const i of j?.items || []) { const s = i.stats || {}, at = n(s['Match Finished At']) || 0; if (at >= cut && !ids.some(x => x.id === s['Match Id'])) ids.push({ id: s['Match Id'], at, official: !/^team_/i.test(String(s.Team || 'team_')) }); }
  const t = { maps: 0, R: 0, k: 0, snip: 0, entry: 0, flash: 0, util: 0, clutch: 0 };
  // the same maps as one ARK-ready stat line (rated later, once the league baseline is known)
  const blankT = () => ({ maps: 0, w: 0, k: 0, d: 0, a: 0, adrSum: 0, rounds: 0, k2: 0, k3: 0, k4: 0, k5: 0, entries: 0, entryWins: 0, c11: 0, c12: 0, util: 0, flashed: 0, snip: 0, flashes: 0, utilN: 0, setups: 0 });
  const tot = blankT(), tot20 = blankT(), B = { official: blankT(), pug: blankT(), scrim: blankT() };
  let seen = 0;
  for (const { id, at, official } of ids) {
    if (seen >= maxMaps) break;
    const m = await boxLines(id, at);
    for (const mp of m.maps) {
      const l = mp.L[pid]; if (!l || !mp.R) continue;
      seen++;
      if (official) { t.maps++; t.R += mp.R; t.k += l[0]; t.snip += l[1]; t.entry += l[2]; t.flash += l[3]; t.util += l[4]; t.clutch += l[5]; }   // the role reads official maps only
      const side = (mp.T || []).find(t => t.includes(pid)) || [];

      const bucket = official ? 'official' : side.filter(x => MEMBER_IDS.has(x)).length >= 5 ? 'scrim' : 'pug';
      for (const q of tot.maps < 20 ? [tot, tot20, B[bucket]] : [tot, B[bucket]]) {
        q.maps++; q.k += l[0]; q.d += l[6]; q.a += l[7]; q.adrSum += l[8] * mp.R; q.rounds += mp.R; q.k2 += l[9]; q.k3 += l[10]; q.k4 += l[11]; q.k5 += l[12];
        q.entries += l[2]; q.entryWins += l[13]; q.c11 += l[14]; q.c12 += l[15]; q.util += l[16]; q.flashed += l[17];
        q.snip += l[1]; q.flashes += l[3]; q.utilN += l[4]; q.setups += l[5];
        q.fsucc = (q.fsucc || 0) + (l[19] ?? 0); q.usucc = (q.usucc || 0) + (l[20] ?? 0); q.ck = (q.ck || 0) + (l[21] ?? 0); q.pid = pid; (q.refs ||= []).push([id, m.maps.indexOf(mp)]);   // team credit added later (residOf)
        const si = (mp.T || []).findIndex(tm => tm.includes(pid)); if (si >= 0 && mp.S) q.rw = (q.rw || 0) + mp.S[si];
      }
    }
  }
  if (!tot.maps) return null;
  const rf = t.R >= ROLE_MIN_R ? roleFrom(t) : null;   // under 100 official rounds: no role, never one read off pugs
  const out = { ...(rf?.rates || {}), mix: rf?.mix || null, maps: t.maps, days: ROLE_DAYS, tot, tot20, buckets: B, ids };
  return { role: rf?.role || null, ...out };
}
// One role rule for every page (roster, 1NTERLYTICS, caster): AWPer at 25% of kills with the sniper, else the highest of
// the entry, support and lurker scores when it clears half a standard deviation, else rifler. `mix` is how the five jobs
// split for him (shares that sum to 100), so a hybrid reads as one. t = { k, snip, entry, flash, util, clutch, R }.
function roleFrom(t) {
  const snip = t.k ? t.snip / t.k : 0, entry = t.entry / t.R, flash = t.flash / t.R, util = t.util / t.R, clutch = t.clutch / t.R;
  const z = { entry: (entry - 0.22) / 0.035, flash: (flash - 0.55) / 0.15, util: (util - 0.5) / 0.12, clutch: (clutch - 0.055) / 0.012 };
  const sc = { entry: z.entry, support: (z.flash + z.util) / 2 - 0.5 * z.entry, lurker: z.clutch - 0.5 * z.entry };
  const top = Object.entries(sc).sort((a, b) => b[1] - a[1])[0];
  const r2 = x => Math.round(x * 100) / 100;
  const main = top[1] >= 0.5 ? top[0] : 'rifler';
  // shares: each score through a logistic (0.5 = the cut), the AWP share from the sniper share of kills, rifler takes what no job claims
  const lg = x => 1 / (1 + Math.exp(-(x - 0.5) * 1.5));
  const raw = { awp: Math.min(1, snip / 0.25) ** 2, entry: lg(sc.entry), support: lg(sc.support), lurker: lg(sc.lurker) };
  raw.rifler = Math.max(0.05, 1 - Math.max(raw.awp, raw.entry, raw.support, raw.lurker));
  const tot = Object.values(raw).reduce((a, x) => a + x, 0), mix = Object.fromEntries(Object.entries(raw).map(([k, v]) => [k, Math.round(v / tot * 100)]));
  return { role: snip >= 0.25 ? 'AWPer' : snip >= 0.15 ? `hybrid AWP / ${main}` : main, mix,
    rates: { sniper: r2(snip), entry: r2(entry), flash: r2(flash), util: r2(util), clutch: Math.round(clutch * 1000) / 1000 } };
}
// the role's own plus stat: what the job is graded on
const ROLE_KEY = r => (/AWP/.test(r || '') ? 'awpPlus' : /entry/.test(r || '') ? 'entryPlus' : /support/.test(r || '') ? 'utilPlus' : /lurker/.test(r || '') ? 'clutchPlus' : 'duelPlus');
async function profile() {
  const out = { me: null, roster: [], teamMaps: [], recent: [] };
  const p = await api(`/players?nickname=${encodeURIComponent(PLAYER)}`).catch(() => null);
  if (p?.player_id) {
    const cs = p.games?.cs2 || {};
    const st = await api(`/players/${p.player_id}/stats/cs2`).catch(() => null), L = st?.lifetime || {};
    out.me = { id: p.player_id, steam: cs.game_player_id || null, nickname: p.nickname, avatar: p.avatar || null, country: p.country || null, level: cs.skill_level ?? null, elo: cs.faceit_elo ?? null,
      matches: n(pick(L, 'Matches', 'Total Matches')), wins: n(pick(L, 'Wins')), winRate: n(pick(L, 'Win Rate %', 'Win Rate')),
      kd: n(pick(L, 'Average K/D Ratio', 'K/D Ratio')), hs: n(pick(L, 'Average Headshots %', 'Headshots %')), adr: n(pick(L, 'ADR', 'Average ADR')),
      longestStreak: n(pick(L, 'Longest Win Streak')), currentStreak: n(pick(L, 'Current Win Streak')),
      recentResults: (pick(L, 'Recent Results') || []).map(x => (String(x) === '1' ? 'W' : 'L')),
      maps: (st?.segments || []).filter(x => /map/i.test(x.type || '') && /5v5/i.test(x.mode || '5v5')).map(x => ({
        map: String(x.label || '').toLowerCase().replace(/^de_/, ''), matches: n(pick(x.stats, 'Matches')), winRate: n(pick(x.stats, 'Win Rate %')),
        kd: n(pick(x.stats, 'Average K/D Ratio', 'K/D Ratio')), adr: n(pick(x.stats, 'ADR', 'Average ADR')), hs: n(pick(x.stats, 'Average Headshots %')) }))
        .filter(x => x.matches).sort((a, b) => b.matches - a.matches) };
    // the last 20 FACEIT matches, one line each (K, D, K/D, ADR, result, map)
    const g = await api(`/players/${p.player_id}/games/cs2/stats?limit=20`).catch(() => null);
    out.recent = (g?.items || []).map(i => i.stats || {}).map(s => ({
      at: n(pick(s, 'Match Finished At', 'Updated At', 'Created At')), map: String(pick(s, 'Map') || '').replace(/^de_/, ''),
      result: String(pick(s, 'Result')) === '1' ? 'W' : String(pick(s, 'Result')) === '0' ? 'L' : null, score: pick(s, 'Score'),
      k: n(pick(s, 'Kills')), d: n(pick(s, 'Deaths')), kd: n(pick(s, 'K/D Ratio')), adr: n(pick(s, 'ADR')), hs: n(pick(s, 'Headshots %')),
      comp: pick(s, 'Competition Name', 'Game Mode') })).filter(x => x.k != null);
  }
  if (p?.player_id) out.split = await split(p.player_id).catch(e => (console.log('split:', e.message), null));
  const t = await api(`/teams/${TEAM_ID}`).catch(() => null);
  for (const m of t?.members || []) MEMBER_IDS.add(m.user_id);
  for (const m of t?.members || []) {
    const q = await api(`/players/${m.user_id}`).catch(() => null);
    const rl = await rollingRole(m.user_id).catch(() => null);
    out.roster.push({ nickname: q?.nickname || m.nickname, id: m.user_id, country: q?.country || m.country || null, level: q?.games?.cs2?.skill_level ?? m.skill_level ?? null, elo: q?.games?.cs2?.faceit_elo ?? null, avatar: q?.avatar || m.avatar || null, role: rl });
  }
  const ts = await api(`/teams/${TEAM_ID}/stats/cs2`).catch(() => null);
  out.team = ts?.lifetime ? { matches: n(pick(ts.lifetime, 'Matches')), winRate: n(pick(ts.lifetime, 'Win Rate %')), longestStreak: n(pick(ts.lifetime, 'Longest Win Streak')),
    recentResults: (pick(ts.lifetime, 'Recent Results') || []).map(x => (String(x) === '1' ? 'W' : 'L')) } : null;
  out.teamMaps = (ts?.segments || []).filter(x => /map/i.test(x.type || '')).map(x => ({ map: String(x.label || '').toLowerCase().replace(/^de_/, ''),
    matches: n(pick(x.stats, 'Matches')), winRate: n(pick(x.stats, 'Win Rate %')) })).filter(x => x.matches).sort((a, b) => b.matches - a.matches);
  return out;
}
// ---- PUGs vs league matches -------------------------------------------------------------------
// The player's per-match stats (up to the last 1,000) split by what kind of competition each match
// was: FACEIT's match history labels it "matchmaking" (queue PUGs; hubs count as PUGs too) or
// "championship" (ESEA and other leagues/cups: "1NT matches"). Queue/hub matches with five 1NT members
// on his side are scrims. Matches missing from the history fall back on the team name: queue teams are
// named "team_<captain>".
const PUG_LIST = [];            // his PUG match ids, newest first (filled by split(), box scores built after the ARK fit)
const COMP_NAMES = new Map();   // competition id -> name, from LAURSEN_111's history (filled by split())
async function split(pid) {
  const kind = new Map(), compKind = new Map(), compName = COMP_NAMES, stack = new Map();
  // 1NT members: the FACEIT team's members plus the page's roster (data/cs.json starters and subs)
  const team = await api(`/teams/${TEAM_ID}`).catch(() => null);
  const ids = new Set((team?.members || []).map(m => m.user_id));
  let cs = {}; try { cs = JSON.parse(fs.readFileSync(path.join(ROOT, 'data', 'cs.json'), 'utf8')); } catch {}
  const nicks = new Set([...(team?.members || []).map(m => m.nickname), ...(cs.roster?.starters || []), ...(cs.roster?.subs || [])]
    .map(x => String(Array.isArray(x) ? x[0] : typeof x === 'string' ? x : x?.nickname || x?.name || '').toLowerCase()).filter(Boolean));
  for (const h of await pages(`/players/${pid}/history?game=cs2&from=1500000000`, 1000)) {
    const league = h.competition_type === 'championship';
    kind.set(h.match_id, league); compKind.set(h.competition_id, league); compName.set(h.competition_id, h.competition_name || null);
    // how many 1NT members were on his side
    for (const f of Object.values(h.teams || {})) {
      const pl = f.players || [];
      if (!pl.some(x => x.player_id === pid)) continue;
      stack.set(h.match_id, pl.filter(x => ids.has(x.player_id) || nicks.has(String(x.nickname || '').toLowerCase())).length);
    }
  }
  // the endpoint stops paging by offset after a few hundred, so walk back by date instead
  const items = [], seenM = new Set();
  let to = null, unit = 1;   // "to" in ms; falls back to seconds if ms brings nothing new
  for (let req = 0; req < 16; req++) {
    const j = await api(`/players/${pid}/games/cs2/stats?limit=100${to ? `&to=${Math.floor(to / unit)}` : ''}`).catch(() => null);
    const got = (j?.items || []).map(i => i.stats || {}).filter(x => !seenM.has(x['Match Id'] + x['Match Round']));
    if (!got.length && to && unit === 1) { unit = 1000; continue; }
    got.forEach(x => seenM.add(x['Match Id'] + x['Match Round'])); items.push(...got);
    const oldest = Math.min(...got.map(x => n(x['Match Finished At']) || Infinity));
    if (got.length < 50 || !isFinite(oldest)) break;
    to = oldest - 1;
  }
  const blank = () => ({ n: 0, w: 0, l: 0, k: 0, d: 0, a: 0, rounds: 0, dmg: 0, hsK: 0, k2: 0, k3: 0, k4: 0, k5: 0, mvp: 0, from: null, to: null, form: [] });
  const add = (q, g) => {
    q.n++; g.win ? q.w++ : q.l++; q.k += g.k; q.d += g.d; q.a += g.a; q.rounds += g.rounds; q.dmg += g.dmg; q.hsK += g.hsK;
    q.k2 += g.k2; q.k3 += g.k3; q.k4 += g.k4; q.k5 += g.k5; q.mvp += g.mvp;
    q.from = Math.min(q.from ?? g.at, g.at); q.to = Math.max(q.to ?? g.at, g.at); if (q.form.length < 10) q.form.push(g.win ? 'W' : 'L');
  };
  const fin = q => q.n ? { matches: q.n, w: q.w, l: q.l, winRate: Math.round(q.w / q.n * 100), k: q.k, d: q.d, a: q.a,
    kd: q.d ? Math.round(q.k / q.d * 100) / 100 : null, kpr: q.rounds ? Math.round(q.k / q.rounds * 100) / 100 : null,
    adr: q.rounds ? Math.round(q.dmg / q.rounds * 10) / 10 : null, hs: q.k ? Math.round(q.hsK / q.k * 100) : null,
    kpm: Math.round(q.k / q.n * 10) / 10, multiPM: Math.round((q.k3 + q.k4 + q.k5) / q.n * 100) / 100, aces: q.k5, mvpPM: Math.round(q.mvp / q.n * 10) / 10,
    hltv: rate(q, q.rounds).rating, impact: rate(q, q.rounds).impact, from: q.from, to: q.to, form: q.form.join('') } : null;
  const B = { pug: blank(), scrim: blank(), league: blank() }, M = { pug: {}, scrim: {}, league: {} }, S = {}, D30 = { pug: blank(), scrim: blank(), league: blank() };
  const now = Date.now(), CUPS = {};
  for (const s of items) {   // newest first
    const g = { at: n(pick(s, 'Match Finished At')) || Date.parse(pick(s, 'Created At')) || 0, win: String(pick(s, 'Result')) === '1',
      k: n(s.Kills) ?? 0, d: n(s.Deaths) ?? 0, a: n(s.Assists) ?? 0, rounds: n(s.Rounds) ?? 0, mvp: n(s.MVPs) ?? 0,
      k2: n(s['Double Kills']) ?? 0, k3: n(s['Triple Kills']) ?? 0, k4: n(s['Quadro Kills']) ?? 0, k5: n(s['Penta Kills']) ?? 0,
      map: String(pick(s, 'Map') || '').replace(/^de_/, '') };
    if (!g.rounds) continue;
    g.dmg = n(s.Damage) ?? (n(s.ADR) ?? 0) * g.rounds; g.hsK = n(s.Headshots) ?? Math.round((n(s['Headshots %']) ?? 0) * g.k / 100);
    const cid = s['Competition Id'], mid = s['Match Id'];
    const league = kind.has(mid) ? kind.get(mid) : compKind.has(cid) ? compKind.get(cid) : !/^team_/i.test(String(s.Team || 'team_'));
    // scrims: queue/hub matches with 5 1NT members on his side
    const b = league ? 'league' : (stack.get(mid) ?? 0) >= 5 ? 'scrim' : 'pug';
    add(B[b], g); if (now - g.at < 30 * 864e5) add(D30[b], g);
    // PUG box scores: every queue/hub match, 1NT five-stacks included (they are still matchmaking)
    if (b !== 'league' && mid && !PUG_LIST.some(x => x.id === mid)) PUG_LIST.push({ id: mid, at: g.at });
    if (g.map) add(M[b][g.map] ||= blank(), g);
    if (league) {
      const name = compName.get(cid) || 'league match', sn = /(?:^|\b)S(?:eason\s*)?(\d{2,3})\b/i.exec(name);
      const esea = sn && !/CCT|Liquid|Lockdown|Clash/i.test(name), key = esea ? `S${sn[1]}` : 'other';
      add((S[key] ||= { ...blank(), name: esea ? `ESEA ${key}` : 'other cups & qualifiers' }), g);
      // every non-ESEA competition on its own, for the results log
      if (!esea && !/^normal/i.test(name)) add((CUPS[name] ||= { ...blank(), name, team: String(s.Team || '') }), g);
    }
  }
  const maps = [...new Set([...Object.keys(M.pug), ...Object.keys(M.scrim), ...Object.keys(M.league)])]
    .map(m => ({ map: m, pug: fin(M.pug[m] || blank()), scrim: fin(M.scrim[m] || blank()), league: fin(M.league[m] || blank()) }))
    .sort((x, y) => ((y.pug?.matches || 0) + (y.scrim?.matches || 0) + (y.league?.matches || 0)) - ((x.pug?.matches || 0) + (x.scrim?.matches || 0) + (x.league?.matches || 0)));
  return { sample: items.length, classified: kind.size, pug: fin(B.pug), scrim: fin(B.scrim), league: fin(B.league), last30: { pug: fin(D30.pug), scrim: fin(D30.scrim), league: fin(D30.league) }, maps,
    cups: Object.values(CUPS).map(q => ({ name: q.name, team: q.team, w: q.w, l: q.l, at: q.to, kd: q.d ? Math.round(q.k / q.d * 100) / 100 : null })).sort((x, y) => y.at - x.at),
    seasons: Object.entries(S).map(([k, q]) => ({ key: k, name: q.name, ...fin(q) })).sort((x, y) => (x.key === 'other') - (y.key === 'other') || (y.to || 0) - (x.to || 0)) };
}
const prof = await profile();
// ---- plus stats: 100 = average, every 10 = one standard deviation (like OPS+) -------------------
// League maps only (Noah, Nov 30). Baselines: every Main player with 200+ rounds over the archive's last three seasons
// (research/esea_matches.json.gz). A player's own line is his official maps (rollingRole's official bucket). The formulas
// are the variants that passed held out on Main and again on Advanced + Intermediate (scripts/research/plus_nov30/test.mjs
// -> research/plus_nov30.json: first half of a player's league maps predicting the stat's target in his second half):
//   Entry+   opening duels: net round value a round (.5), success rate shrunk by 25 duels (.25), opening kills a round
//            (.25), the whole shrunk toward average by 150 rounds
//   Duel+    the fights after the opening one: share won (shrunk by 80) and kills per round
//   Multi+   multi-kill rounds a round weighted by size (2k 1, 3k 2, 4k 3, ace 4) and kills a round, shrunk by 150 rounds
//   Clutch+  kills in clutch situations a round (the 1v1 / 1v2 conversion rate did not repeat: split-half r -.02)
//   Util+    utility damage and enemies flashed a round (.35 each), flash and utility successes a round (.15 each),
//            shrunk by 150 rounds
//   AWP+     sniper kills per round (.6) and share of kills with the sniper (.4), against everyone (nothing beat it)
//   Surv+    deaths per round against the rounds his team lost, inverted, shrunk by 150 rounds
const PLUS = (() => {
  const blank = () => ({ maps: 0, rounds: 0, k: 0, d: 0, snip: 0, entries: 0, entryWins: 0, setups: 0, c11: 0, c12: 0, util: 0, flashed: 0, flashes: 0, utilN: 0, k2: 0, k3: 0, k4: 0, k5: 0, fsucc: 0, usucc: 0, ck: 0, lost: 0 });
  const add = (q, l, R, lost) => { q.utilN += l[4]; q.maps++; q.rounds += R; q.k += l[0]; q.d += l[6]; q.snip += l[1]; q.entries += l[2]; q.entryWins += l[13];
    q.setups += l[5]; q.c11 += l[14]; q.c12 += l[15]; q.util += l[16]; q.flashed += l[17]; q.flashes += l[3]; q.k2 += l[9]; q.k3 += l[10]; q.k4 += l[11]; q.k5 += l[12];
    q.fsucc += l[19] || 0; q.usucc += l[20] || 0; q.ck += l[21] || 0; q.lost += lost; };
  const P = {};
  // the league baseline: Main, the archive's last three seasons (research/esea_matches.json.gz)
  try {
    const arch = JSON.parse(zlib.gunzipSync(fs.readFileSync(path.join(ROOT, 'research', 'esea_matches.json.gz'))).toString());
    for (const m of arch.matches) { if (m.div !== 'Main' || m.season < arch.to - 2) continue;
      for (const mp of m.maps || []) { const R = (mp.s1 || 0) + (mp.s2 || 0); if (!R) continue;
        for (const [side, lost] of [[mp.p1, mp.s2], [mp.p2, mp.s1]]) for (const p of side || []) if (p[5]?.length >= 22) add((P[p[0]] ||= blank()), p[5], R, lost); } }
  } catch (e) { console.log('plus baseline: no league archive (' + e.message + '), official maps in the cache instead'); }
  if (!Object.keys(P).length) for (const m of Object.values(mcache)) for (const mp of m.maps || []) {
    if (!mp.R || !(mp.TN || []).length || mp.TN.some(x => !x || /^team_/i.test(String(x)))) continue;
    for (const [pid, l] of Object.entries(mp.L || {})) if (l.length >= 22) { const si = (mp.T || []).findIndex(t => t.includes(pid)); add((P[pid] ||= blank()), l, mp.R, si >= 0 && mp.S ? mp.S[1 - si] || 0 : mp.R / 2); }
  }
  const rows = Object.values(P).filter(q => q.rounds >= 200);
  const sum = k => rows.reduce((a, q) => a + q[k], 0);
  const lgEntry = sum('entryWins') / Math.max(1, sum('entries')) || 0.5;
  const lgClutch = (sum('c11') + sum('c12')) / Math.max(1, sum('setups')) || 0.3;
  const lgDuel = (sum('k') - sum('entryWins')) / Math.max(1, sum('k') - sum('entryWins') + sum('d') - (sum('entries') - sum('entryWins'))) || 0.5;
  const lgLoss = sum('lost') / Math.max(1, sum('rounds')) || 0.5;
  const lostOf = q => (q.lost != null ? q.lost : q.rw != null ? q.rounds - q.rw : q.rounds * lgLoss) / q.rounds;
  const feats = q => {
    const el = Math.max(0, (q.entries || 0) - (q.entryWins || 0)), dk = Math.max(0, q.k - (q.entryWins || 0)), dd = Math.max(0, (q.d || 0) - el);
    return {
      entryPct: ((q.entryWins || 0) + 25 * lgEntry) / ((q.entries || 0) + 25), entryVal: 0.2 * ((q.entryWins || 0) - el) / q.rounds, entryWinsR: (q.entryWins || 0) / q.rounds,
      duelPct: (dk + 80 * lgDuel) / (dk + dd + 80), kpr: q.k / q.rounds,
      multi: ((q.k2 || 0) + 2 * (q.k3 || 0) + 3 * (q.k4 || 0) + 4 * (q.k5 || 0)) / q.rounds,
      ckr: (q.ck || 0) / q.rounds,
      udr: (q.util || 0) / q.rounds, flR: (q.flashed || 0) / q.rounds, fsR: (q.fsucc || 0) / q.rounds, usR: (q.usucc || 0) / q.rounds,
      snipKpr: (q.snip || 0) / q.rounds, snipShare: q.k ? (q.snip || 0) / q.k : 0, dpr: (q.d || 0) / q.rounds, loss: lostOf(q) };
  };
  const F = rows.map(feats);
  const ms = v => { const m = v.reduce((a, x) => a + x, 0) / (v.length || 1); const sd = Math.sqrt(v.reduce((a, x) => a + (x - m) ** 2, 0) / Math.max(1, v.length - 1)) || 1; return [m, sd]; };
  const B = {}; for (const k of Object.keys(F[0] || {})) B[k] = ms(F.map(f => f[k]));
  // deaths a round against the rounds his team lost: the slope across the baseline
  const survB = (() => { const [mx] = B.loss || [0.5], [my] = B.dpr || [0.7]; let a = 0, b = 0; for (const f of F) { a += (f.loss - mx) * (f.dpr - my); b += (f.loss - mx) ** 2; } return b ? a / b : 0; })();
  // the seven as raw scores (each already shrunk toward the average player by 150 rounds where that passed)
  const z = (f, k) => (f[k] - B[k][0]) / B[k][1], shr = (x, R) => x * R / (R + 150);
  const raw = (q, f = feats(q)) => ({
    entryPlus: shr(0.5 * z(f, 'entryVal') + 0.25 * z(f, 'entryPct') + 0.25 * z(f, 'entryWinsR'), q.rounds),
    duelPlus: 0.5 * z(f, 'duelPct') + 0.5 * z(f, 'kpr'),
    multiPlus: shr(0.5 * z(f, 'multi') + 0.5 * z(f, 'kpr'), q.rounds),
    clutchPlus: z(f, 'ckr'),
    utilPlus: shr(0.35 * z(f, 'udr') + 0.35 * z(f, 'flR') + 0.15 * z(f, 'fsR') + 0.15 * z(f, 'usR'), q.rounds),
    awpPlus: 0.6 * z(f, 'snipKpr') + 0.4 * z(f, 'snipShare'),
    survPlus: shr(-((f.dpr - survB * (f.loss - lgLoss)) - B.dpr[0]) / B.dpr[1], q.rounds) });
  // each raw score against its own spread across the baseline, so 10 points are one standard deviation of the stat itself
  const R0 = rows.map(q => raw(q)), S = {}; for (const k of Object.keys(R0[0] || {})) S[k] = ms(R0.map(r => r[k]));
  return { rows, feats, raw, S, B, survB, lgLoss, players: rows.length, awpers: F.filter(f => f.snipShare >= 0.25).length, lgEntry: Math.round(lgEntry * 1000) / 1000, lgClutch: Math.round(lgClutch * 1000) / 1000, lgDuel: Math.round(lgDuel * 1000) / 1000 };
})();
function plus(q) {
  if (!q?.rounds || q.rounds < ROLE_MIN_R || !PLUS.players) return {};   // under 100 official rounds: no line
  const r = PLUS.raw(q), P = k => Math.round(100 + 10 * (r[k] - PLUS.S[k][0]) / PLUS.S[k][1]);
  return { entryPlus: q.entries ? P('entryPlus') : null, duelPlus: P('duelPlus'), multiPlus: P('multiPlus'), clutchPlus: P('clutchPlus'), utilPlus: P('utilPlus'),
    awpPlus: P('awpPlus'), survPlus: P('survPlus'), entryPct: q.entries ? Math.round(q.entryWins / q.entries * 100) : null };
}
// ---- Role+: a player's own job against the others who do it ------------------------------------
// Every baseline player (Main, 200+ league rounds) gets the role rule above; within a role the job's plus stat
// (AWP+ for AWPers, Entry+ for entries, Util+ for supports, Clutch+ for lurkers, Duel+ for riflers) has its own mean and
// spread, and Role+ = 100 + 10 standard deviations from that mean. So a 100 lurker is an average lurker, where his
// Clutch+ alone compares him with everyone. Hybrids are graded with the AWPers. A role with under 8 players gives none.
const roleGroup = r => (/AWP/.test(r || '') ? 'AWPer' : r || 'rifler');
const ROLE_BASE = (() => {
  const g = {};
  for (const q of PLUS.rows) {
    if (q.rounds < 200) continue;
    const role = roleGroup(roleFrom({ k: q.k, snip: q.snip, entry: q.entries, flash: q.flashes, util: q.utilN, clutch: q.setups, R: q.rounds }).role);   // q = a Main player's league line
    (g[role] ||= []).push(plus(q));
  }
  const out = {}, KS = ['entryPlus', 'duelPlus', 'multiPlus', 'clutchPlus', 'utilPlus', 'awpPlus', 'survPlus'];
  for (const [role, ps] of Object.entries(g)) {
    const key = ROLE_KEY(role), v = ps.map(p => p[key]).filter(x => x != null), m = v.reduce((a, x) => a + x, 0) / (v.length || 1);
    const sd = Math.sqrt(v.reduce((a, x) => a + (x - m) ** 2, 0) / Math.max(1, v.length - 1)) || 10;
    const avg = Object.fromEntries(KS.map(k => { const w = ps.map(p => p[k]).filter(x => x != null); return [k, w.length ? Math.round(w.reduce((a, x) => a + x, 0) / w.length) : null]; }));
    out[role] = { n: ps.length, key, mean: Math.round(m * 10) / 10, sd: Math.round(sd * 10) / 10, avg };
  }
  return out;
})();
function rolePlus(role, p) {
  if (!role) return null;
  const b = ROLE_BASE[roleGroup(role)];
  return b && b.n >= 8 && p?.[b.key] != null ? Math.round(100 + 10 * (p[b.key] - b.mean) / b.sd) : null;
}
// demo access probe (logs only): can this key reach match demos? (positions/economy need demos)
if (process.env.ESEA_DEMO_PROBE) {
  // where is the other Main group? (search + organizer listings)
  for (const q of [`S${SEASON} NA Main`, `S${SEASON} NA Main B`, 'NA Main B', `Season ${SEASON} Main`]) for (const type of ['all', 'ongoing', 'upcoming', 'past']) {
    const r = await api(`/search/championships?name=${encodeURIComponent(q)}&game=cs2&type=${type}&limit=20`).catch(e => ({ error: e.message }));
    console.log('search', JSON.stringify(q), type, r?.error || (r?.items || []).map(x => `${x.name} [${x.competition_id || x.championship_id}] ${x.organizer_id || ''}`).join(' | ').slice(0, 900));
  }
  const anyM = prev.matches?.find(m => m.id)?.id, room0 = anyM && await api(`/matches/${anyM}`).catch(() => null);
  console.log("organizer of our match:", room0?.organizer_id, room0?.competition_id, room0?.competition_name);
  if (room0?.organizer_id) for (const type of ["ongoing", "upcoming", "past"]) {
    const r = await api(`/organizers/${room0.organizer_id}/championships?type=${type}&limit=100`).catch(e => ({ error: e.message }));
    console.log('organizer champs', type, r?.error || (r?.items || []).filter(x => inSeason(x.name, SEASON)).map(x => x.name).join(' | ').slice(0, 1500), 'total', (r?.items || []).length);
  }
  const any = prev.matches?.find(m => m.result)?.id;
  const room = any && await api(`/matches/${any}`).catch(e => ({ error: e.message }));
  const url = room?.demo_url?.[0];
  console.log('demo_url:', url || JSON.stringify(room)?.slice(0, 300));
  if (url) {
    const { execSync } = await import('node:child_process');
    const sh = c => { try { return execSync(c, { encoding: 'utf8', timeout: 30000 }).slice(0, 400); } catch (e) { return 'ERR ' + String(e.stderr || e.message).slice(0, 300); } };
    console.log('curl -I:', sh(`curl -sS -I '${url}'`));
    console.log('curl range:', sh(`curl -sS -r 0-99 -o /dev/null -w '%{http_code} %{size_download}' '${url}'`));
    console.log('dns:', sh(`getent hosts demos-us-east.backblaze.faceit-cdn.net || true`));
    for (const ep of ['https://open.faceit.com/download/v2/demos/download-url', 'https://open.faceit.com/download/v1/demos/download-url']) {
      const r = await fetch(ep, { method: 'POST', headers: { Authorization: `Bearer ${KEY}`, 'Content-Type': 'application/json', Accept: 'application/json' }, body: JSON.stringify({ resource_url: url }) }).catch(e => ({ status: e.message, text: async () => '' }));
      console.log('download API', ep, r.status, (await r.text()).slice(0, 300));
    }
    const h = await fetch(url, { method: 'HEAD' }).catch(e => ({ status: e.message + ' ' + (e.cause?.code || '') }));
    console.log('direct HEAD:', h.status, h.headers?.get?.('content-length'));
    const d = await fetch('https://open.faceit.com/download/v2/demos/download-url', { method: 'POST', headers: { Authorization: `Bearer ${KEY}`, 'Content-Type': 'application/json' }, body: JSON.stringify({ resource_url: url }) }).catch(e => ({ status: e.message }));
    console.log('download API:', d.status, (await d.text?.().catch(() => ''))?.slice(0, 300));
  }
  process.exit(0);
}
const writeOut = o => {
  const strip = x => JSON.stringify({ ...x, asof: null });
  if (fs.existsSync(OUT) && strip(prev) === strip(o)) { console.log('ESEA: no change'); return; }
  fs.writeFileSync(OUT, JSON.stringify(o, null, 1) + '\n');
  console.log(`wrote ${path.relative(ROOT, OUT)}: ${o.record ? `${o.record.w}-${o.record.l}` : 'no season yet'}, profile ${o.profile?.me ? `${o.profile.me.elo} elo` : 'none'}, roster ${o.profile?.roster?.length ?? 0}`);
};

// FACEIT names a season's competitions "S59 NA Main A - Regular Season", "S59 NA Main A - Playoffs", ...
const isSeason = name => inSeason(name, SEASON);
const stageOf = name => (String(name || '').split(' - ')[1] || null);

// ---- which championship is this season's ------------------------------------------------------
const team = await api(`/teams/${TEAM_ID}`);
const me = await api(`/players?nickname=${encodeURIComponent(PLAYER)}`);
// every championship of the season: the regular season, then playoffs once they start (each is its
// own FACEIT competition). Found in the player's match history; remembered between runs.
const champs = new Map((prev.season === SEASON ? prev.championships || [] : []).map(c => [c.id, c]));
if (process.env.ESEA_CHAMPIONSHIP) champs.set(process.env.ESEA_CHAMPIONSHIP, { id: process.env.ESEA_CHAMPIONSHIP });
// a FACEIT match room link in data/cs.json "eseaPlayoffs" names its championship (playoffs FACEIT has not published)
const csCfg = (() => { try { return JSON.parse(fs.readFileSync(path.join(ROOT, 'data', 'cs.json'), 'utf8')); } catch { return {}; } })();
const ROOM = /room\/(1-[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12})/i;
for (const g of [].concat(csCfg.eseaPlayoffs || [], process.env.ESEA_PLAYOFFS || [])) {
  const mid = (ROOM.exec(g) || [])[1]; if (!mid) continue;
  const m = await api(`/matches/${mid}`).catch(() => null);
  if (m?.competition_id && isSeason(m.competition_name)) champs.set(m.competition_id, { id: m.competition_id, name: m.competition_name });
  console.log('room', mid, '->', m?.competition_name || 'not found');
}
if (me?.player_id) {
  const hist = await pages(`/players/${me.player_id}/history?game=cs2`, 300);
  for (const m of hist) if (m.competition_type === 'championship' && isSeason(m.competition_name)) champs.set(m.competition_id, { id: m.competition_id, name: m.competition_name });
}
let champId = [...champs.values()].find(c => /regular/i.test(c.name || ''))?.id || [...champs.keys()][0] || null;
if (!champId) {
  // nothing played yet: the team's championships
  const list = await pages(`/teams/${TEAM_ID}/tournaments`, 200).catch(() => []);
  champId = list.find(t => isSeason(t.name))?.championship_id || list.find(t => isSeason(t.name))?.tournament_id || null;
}
if (champId && !champs.has(champId)) champs.set(champId, { id: champId });
// between seasons (the next one has no championship yet) the season on file is run again in full, so the profile keeps
// its PUG box scores, the rolling official lines, plus stats and roles: the short path below writes the profile as
// profile() returns it, without anything the rest of this script adds (players_rolling.exe and the PUG tabs were empty
// from the end of S59 until Dec 23 2026)
if (!champId && !process.env.ESEA_SEASON && prev.season && prev.season < SEASON && prev.championships?.length) {
  console.log(`ESEA S${SEASON}: no championship found for 1NT yet, so S${prev.season} on file is refreshed in full`);
  SEASON = prev.season;
  champs.clear();
  for (const c of prev.championships) champs.set(c.id, c);
  champId = [...champs.values()].find(c => /regular/i.test(c.name || ''))?.id || [...champs.keys()][0];
}
if (!champId) {
  console.log(`ESEA S${SEASON}: no championship found for 1NT yet`);
  // never an empty season over one on file (a finished season stays until the next one has a championship)
  // once 1NT is out of the playoffs the finish is fixed (Dec 5): the stakes are read again from the bracket on file, so a
  // season that ended before the next one is listed still shows its place, not the last sim's spread
  try {
    const all = (prev.bracket?.groups || []).flatMap(x => x.rounds.flatMap(r => r.m));
    const tiers_ = JSON.parse(fs.readFileSync(path.join(ROOT, 'data', 'cs.json'), 'utf8')).eseaRewards?.tiers || [];
    const po = all.length && prev.bracket.odds ? playoffStakes(all, TEAM_ID, () => 0.5, { N: 2000, tiers: tiers_ }) : null;
    if (po && po.out && po.place) prev.bracket.odds = { ...prev.bracket.odds, po, title: 0, top4: 0, top2: 0 };
  } catch (e) { console.log('playoff stakes:', e.message); }
  if (prev.season && prev.matches?.length) writeOut({ ...prev, asof: new Date().toISOString(), profile: prof });
  else writeOut({ season: SEASON, asof: new Date().toISOString(), matches: [], profile: prof });
  process.exit(0);
}
const champ = await api(`/championships/${champId}`);

// ---- 1NT's matches, across the season's championships ------------------------------------------
const ours = [], seen = new Set(), allM = [];
for (const c of champs.values()) {
  const info = c.name ? c : { ...c, name: (await api(`/championships/${c.id}`))?.name || null };
  champs.set(c.id, info);
  for (const m of await pages(`/championships/${c.id}/matches?type=all`, 2000)) {
    allM.push(m);
    if (seen.has(m.match_id) || ![m.teams?.faction1?.faction_id, m.teams?.faction2?.faction_id].includes(TEAM_ID)) continue;
    seen.add(m.match_id); ours.push({ ...m, _stage: stageOf(info.name) });
  }
}
// ---- standings: every leaderboard (group) of the season's championships -------------------------
// FACEIT returns a group's table unranked (position 0, team under "player"). Ranked here by points
// (3 a win), win rate, wins, then round differential, rounds won and the team's average FACEIT elo
// (each team's map scores come from its finished matches' box scores, cached in .cache/esea/rounds.json;
// elo is only looked up for teams still level). Teams level on everything share a rank ("T-#12").
// Main A and Main B are seeded on the overall table, so the regular-season championships of every
// group in the division are pooled ("S59 NA Main A/B - Regular Season", found by FACEIT's search).
const divOf = nm => String(nm || '').replace(/\s+[A-Z]\s*-\s*Regular Season.*$/i, '').trim().toLowerCase();
const regular = new Map([...champs.values()].filter(c => /regular/i.test(c.name || '')).map(c => [c.id, c]));
const myDiv = divOf([...regular.values()][0]?.name);
// FACEIT's search is fuzzy, so ask for each sibling's exact name ("... Main B - Regular Season")
const mine = [...regular.values()][0]?.name || '';
const sibNames = 'ABCD'.split('').map(L => mine.replace(/(\s)[A-Z](\s*-\s*Regular Season)/i, `$1${L}$2`)).filter(x => x !== mine);
if (myDiv) for (const q of sibNames) for (const type of ['all', 'ongoing']) {
  const r = await api(`/search/championships?name=${encodeURIComponent(q)}&game=cs2&type=${type}&limit=50`).catch(() => null);
  for (const x of r?.items || []) { const id = x.competition_id || x.championship_id; if (id && /regular/i.test(x.name || '') && divOf(x.name) === myDiv) regular.set(id, { id, name: x.name }); }
}
// fallback: the organizer's championship list (ESEA's id from any match)
if (regular.size < 2 && myDiv) {
  const org = allM.find(m => m.organizer_id)?.organizer_id;
  if (org) for (const type of ['ongoing', 'upcoming', 'past']) {
    for (let off = 0; off < 3000; off += 100) {
      const r = await api(`/organizers/${org}/championships?type=${type}&offset=${off}&limit=100`).catch(() => null);
      for (const x of r?.items || []) { const id = x.championship_id || x.competition_id; if (id && /regular/i.test(x.name || '') && divOf(x.name) === myDiv) regular.set(id, { id, name: x.name }); }
      if ((r?.items || []).length < 100) break;
    }
    if (regular.size >= 2) break;
  }
}
// manual: data/cs.json "eseaGroups": ["<championship id or faceit.com championship link>", ...]
try {
  const cs = JSON.parse(fs.readFileSync(path.join(ROOT, 'data', 'cs.json'), 'utf8'));
  for (const g of cs.eseaGroups || []) {
    const id = (/([0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12})/i.exec(g) || [])[1];
    if (id && !regular.has(id)) regular.set(id, { id, name: (await api(`/championships/${id}`).catch(() => null))?.name || `group ${regular.size + 1}` });
  }
} catch {}
console.log('regular-season groups:', [...regular.values()].map(c => c.name).join(' | '));
for (const c of regular.values()) if (!champs.has(c.id)) for (const m of await pages(`/championships/${c.id}/matches?type=all`, 2000)) allM.push(m);
// ---- playoffs: the division's double-elimination bracket ----------------------------------------
// FACEIT's playoff championship is its own competition ("S59 NA Main A - Playoffs") that neither search nor the
// organizer list returns, and a player's history only lists finished matches. Found, in order: data/cs.json
// "eseaPlayoffs" (championship id or link), 1NT's own history (champs above), and once the regular season is over the
// histories of the group's top teams (one player each, until one has a finished playoff match). Remembered between runs.
// Matches carry group (1 upper, 2 lower, 3 grand final) and round; no seed or slot, so a column is a (group, round).
const isPo = nm => isSeason(nm) && /playoff/i.test(nm || '') && /\bNA\b/i.test(nm || '') && /\bmain\b/i.test(nm || '');
const poC = new Map((prev.season === SEASON ? prev.bracket?.champs || [] : []).map(c => [c.id, c]));
for (const c of champs.values()) if (isPo(c.name)) poC.set(c.id, { id: c.id, name: c.name });
try {
  const cs = JSON.parse(fs.readFileSync(path.join(ROOT, 'data', 'cs.json'), 'utf8'));
  for (const g of [].concat(cs.eseaPlayoffs || [], process.env.ESEA_PLAYOFFS || [])) {
    if (ROOM.test(g)) continue;   // room links were resolved to their championship above
    const id = (/([0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12})/i.exec(g) || [])[1];
    if (id && !poC.has(id)) poC.set(id, { id, name: null });
  }
} catch {}
const regDone = allM.length && allM.filter(m => regular.has(m.competition_id)).every(m => ['FINISHED', 'CANCELLED', 'ABORTED'].includes(m.status));
if (!poC.size && regDone) {
  const tops = Object.entries(standingsSeed()).sort((a, b) => a[1] - b[1]).slice(0, 24).map(x => x[0]);
  const pid = {};
  for (const m of allM) for (const f of ['faction1', 'faction2']) { const t = m.teams?.[f]; const r = (t?.roster || [])[0]; if (t?.faction_id && r && !pid[t.faction_id]) pid[t.faction_id] = r.player_id || r; }
  for (const tid of tops) {
    if (!pid[tid]) continue;
    const h = await api(`/players/${pid[tid]}/history?game=cs2&limit=20`).catch(() => null);
    for (const x of h?.items || []) if (x.competition_type === 'championship' && isPo(x.competition_name)) poC.set(x.competition_id, { id: x.competition_id, name: x.competition_name });
    if (poC.size) break;
  }
}
function standingsSeed() {   // regular-season order before the leaderboards are read: wins in the group's finished matches
  const w = {};
  for (const m of allM) if (regular.has(m.competition_id) && m.status === 'FINISHED') {
    for (const f of ['faction1', 'faction2']) { const id = m.teams?.[f]?.faction_id; if (id) w[id] = (w[id] || 0) + (m.results?.winner === f ? 1 : 0); }
  }
  return Object.fromEntries(Object.entries(w).map(([k, v]) => [k, -v]));
}
const poM = [];
for (const c of poC.values()) {
  const ms = await pages(`/championships/${c.id}/matches?type=all`, 1000).catch(() => []);
  if (!c.name) c.name = ms.find(m => m.competition_name)?.competition_name || null;
  c.n = ms.length; c.mine = ms.some(m => [m.teams?.faction1?.faction_id, m.teams?.faction2?.faction_id].includes(TEAM_ID));
  for (const m of ms) poM.push(m);
}
console.log('playoffs:', [...poC.values()].map(c => `${c.name} (${c.n} matches)`).join(' | ') || 'none found');
const RCACHE = path.join(ROOT, '.cache', 'esea', 'rounds.json');
const rcache = (() => { try { return JSON.parse(fs.readFileSync(RCACHE, 'utf8')); } catch { return {}; } })();
rcache.m ||= {}; rcache.elo ||= {}; rcache.P ||= {}; rcache.MP ||= {}; delete rcache.L;   // MP: match -> each map's name, in the order of P's lines (the league-only map splits)
const mapNames = st => (st?.rounds || []).map(r => String(r.round_stats?.Map || '').toLowerCase().replace(/^de_/, '') || null);
let mpFill = 0;   // P: match -> team -> per-map player lines (rankings)
const teamRounds = {};   // team id -> [rounds for, rounds against]
for (const m of allM) {
  if (m.status !== 'FINISHED') continue;
  let e = rcache.m[m.match_id];
  if (!e || !rcache.P[m.match_id]) {
    const st = await api(`/matches/${m.match_id}/stats`).catch(() => null); if (!st) continue;
    e = {}; const L = {};
    for (const r of st.rounds || []) {
      const T = r.teams || [];
      for (const t of T) {
        const o = T.find(x => x !== t); const a = n(t.team_stats?.['Final Score']) || 0, b = n(o?.team_stats?.['Final Score']) || 0; const q = (e[t.team_id] ||= [0, 0]); q[0] += a; q[1] += b;
        // compact lines: [k, d, a, adr, k2, k3, k4, k5, entries, entryWins, 1v1W, 1v2W, utilDmg, flashed, flashSucc, utilSucc, MVPs, rf, ra, nickname, id, country]
        (L[t.team_id] ||= []).push((t.players || []).map(p => { const x = p.player_stats || {}; return [n(x.Kills), n(x.Deaths), n(x.Assists), n(x.ADR), n(x['Double Kills']), n(x['Triple Kills']), n(x['Quadro Kills']), n(x['Penta Kills']),
          n(x['Entry Count']), n(x['Entry Wins']), n(x['1v1Wins']), n(x['1v2Wins']), n(x['Utility Damage']), n(x['Enemies Flashed']), n(x['Flash Successes']), n(x['Utility Successes']), n(x.MVPs), a, b].map(v => v || 0).concat([p.nickname, p.player_id]); }));
      }
    }
    rcache.m[m.match_id] = e; rcache.P[m.match_id] = L; rcache.MP[m.match_id] = mapNames(st);
  } else if (!rcache.MP[m.match_id] && mpFill < 60) {   // matches cached before Nov 30 2026 get their map names 60 a run
    mpFill++; const st = await api(`/matches/${m.match_id}/stats`).catch(() => null); if (st) rcache.MP[m.match_id] = mapNames(st);
  }
  for (const [tid, [a, b]] of Object.entries(e)) { const q = (teamRounds[tid] ||= [0, 0]); q[0] += a; q[1] += b; }
}
async function teamElo(tid) {
  const c = rcache.elo[tid]; if (c && Date.now() - c.at < 864e5) return c.elo;
  const t = await api(`/teams/${tid}`).catch(() => null), es = [];
  for (const mb of t?.members || []) { const q = await api(`/players/${mb.user_id}`).catch(() => null); if (q?.games?.cs2?.faceit_elo) es.push(q.games.cs2.faceit_elo); }
  es.sort((a, b) => b - a); const elo = es.length ? Math.round(es.slice(0, 5).reduce((a, x) => a + x, 0) / Math.min(5, es.length)) : 0;
  rcache.elo[tid] = { elo, at: Date.now() }; return elo;
}
const standings = {}, lbSeen = [];
{
  const rows = [], groupOf = {};
  for (const c of regular.values()) {
    const letter = (/\s([A-Z])\s*-\s*Regular/i.exec(c.name || '') || [])[1] || '';
    const lbs = await api(`/leaderboards/championships/${c.id}?limit=50`).catch(e => ({ error: e.message }));
    for (const lb of lbs?.items || []) {
      let nRows = 0;
      for (let off = 0; off < 1000; off += 50) {
        const j = await api(`/leaderboards/${lb.leaderboard_id}?offset=${off}&limit=50`).catch(() => null);
        for (const r of j?.items || []) { rows.push(r); groupOf[r.player?.user_id || r.team?.team_id] = letter ? `Main ${letter}` : (lb.leaderboard_name || null); nRows++; }
        if ((j?.items || []).length < 50) break;
      }
      lbSeen.push({ id: c.id, name: c.name || null, board: lb.leaderboard_name, teams: nRows });
    }
  }
  const lb = { leaderboard_name: [...regular.values()].length > 1 ? 'Main (A + B overall)' : 'Main', group: null };
  {
    const tidOf = r => r.player?.user_id || r.team?.team_id;
    const base = r => { const rr = teamRounds[tidOf(r)] || [0, 0]; return [r.points ?? 0, r.win_rate ?? 0, r.won ?? 0, rr[0] - rr[1], rr[0]]; };
    // elo only for teams still level after the first five keys
    const groups = {}; for (const r of rows) (groups[base(r).join()] ||= []).push(r);
    const elo = {}; for (const g of Object.values(groups)) if (g.length > 1) for (const r of g) elo[tidOf(r)] = await teamElo(tidOf(r));
    const key = r => [...base(r), elo[tidOf(r)] ?? 0];
    const cmp = (a, b) => { const x = key(a), y = key(b); for (let i = 0; i < x.length; i++) if (y[i] !== x[i]) return y[i] - x[i]; return 0; };
    const sorted = [...rows].sort(cmp);
    for (const r of sorted) {
      const tid = tidOf(r); if (!tid) continue;
      const above = sorted.filter(o => cmp(o, r) < 0).length, tied = sorted.filter(o => cmp(o, r) === 0).length > 1;
      const rr = teamRounds[tid] || [0, 0];
      standings[tid] = { name: r.player?.nickname || r.team?.name || null, avatar: r.player?.avatar || r.team?.avatar || null, rank: above + 1, tied, of: sorted.length, points: r.points ?? null, w: r.won ?? null, l: r.lost ?? null, played: r.played ?? null,
        rf: rr[0], ra: rr[1], rd: rr[0] - rr[1], elo: elo[tid] ?? null, streak: r.current_streak ?? null, group: groupOf[tid] ?? null, board: lb.leaderboard_name };
    }
  }
}
fs.mkdirSync(path.dirname(RCACHE), { recursive: true }); fs.writeFileSync(RCACHE, JSON.stringify(rcache));

const side = m => (m.teams.faction1.faction_id === TEAM_ID ? 'faction1' : 'faction2');
const other = s => (s === 'faction1' ? 'faction2' : 'faction1');
const num = v => (v == null || v === '' ? null : +String(v).replace('%', ''));

const matches = [], statKeys = new Set(), allLines = [];
// FACEIT's own Rating and Swing aren't in the public Data API, so: HLTV's published Rating 1.0
// (kills, survival and multi-kill rounds, each against its average), and the common Rating 2.0
// impact approximation (2.13 KPR + 0.42 APR - 0.41). Computed from the box score, rounds = map rounds.
function rate(p, rounds) {
  if (!rounds || p.k == null) return { rating: null, impact: null };
  const k2 = p.k2 ?? 0, k3 = p.k3 ?? 0, k4 = p.k4 ?? 0, k5 = p.k5 ?? 0;
  const k1 = Math.max(0, p.k - 2 * k2 - 3 * k3 - 4 * k4 - 5 * k5);
  const kill = p.k / rounds / 0.679, surv = (rounds - (p.d ?? 0)) / rounds / 0.317;
  const multi = (k1 + 4 * k2 + 9 * k3 + 16 * k4 + 25 * k5) / rounds / 1.277;
  return { rating: Math.round((kill + 0.7 * surv + multi) / 2.7 * 100) / 100,
    impact: Math.round((2.13 * p.k / rounds + 0.42 * (p.a ?? 0) / rounds - 0.41) * 100) / 100 };
}
for (const m of ours.sort((a, b) => (a.scheduled_at || a.started_at || 0) - (b.scheduled_at || b.started_at || 0))) {
  const us = side(m), them = other(us), opp = m.teams[them] || {};
  const row = {
    id: m.match_id, url: (m.faceit_url || '').replace('{lang}', 'en'), round: m.round ?? null, group: m.group ?? null, stage: m._stage || null,
    status: m.status, at: (m.started_at || m.scheduled_at || 0) * 1000 || null,
    opp: { id: opp.faction_id, name: opp.name || opp.nickname || 'TBD', avatar: opp.avatar || null, rank: standings[opp.faction_id]?.rank ?? null, tied: standings[opp.faction_id]?.tied ?? false, rec: standings[opp.faction_id] ? `${standings[opp.faction_id].w}-${standings[opp.faction_id].l}` : null },
    rank: standings[TEAM_ID]?.rank ?? null,
    best_of: m.best_of ?? 1, maps: [], result: null, score: null,
  };
  if (m.status === 'FINISHED') {
    row.result = m.results?.winner === us ? 'W' : m.results?.winner === them ? 'L' : null;
    row.score = [m.results?.score?.[us] ?? null, m.results?.score?.[them] ?? null];
    const st = await api(`/matches/${m.match_id}/stats`);
    for (const r of st?.rounds || []) {
      const T = r.teams || [], mine = T.find(t => t.team_id === TEAM_ID) || T.find(t => (t.players || []).some(p => p.nickname === PLAYER)), theirs = T.find(t => t !== mine);
      if (!mine) continue;
      const ts = mine.team_stats || {}, os = theirs?.team_stats || {};
      const rounds = num(ts['Final Score']) + num(os['Final Score']);
      const lines = team => (team?.players || []).map(p => {
        const s = p.player_stats || {};
        for (const k of Object.keys(s)) statKeys.add(k);
        const ln = { name: p.nickname, pid: p.player_id, k: num(s.Kills), d: num(s.Deaths), a: num(s.Assists), adr: num(s.ADR), hs: num(s['Headshots %']),
          kd: num(s['K/D Ratio']), mvp: num(s.MVPs), k2: num(s['Double Kills']), k3: num(s['Triple Kills']), k4: num(s['Quadro Kills']), k5: num(s['Penta Kills']),
          entries: num(s['Entry Count']), entryWins: num(s['Entry Wins']), c11: num(s['1v1Wins']) ?? 0, c12: num(s['1v2Wins']) ?? 0, setups: (num(s['1v1Count']) ?? 0) + (num(s['1v2Count']) ?? 0),
          snip: num(s['Sniper Kills']) ?? 0, flashes: num(s['Flash Count']) ?? 0, fsucc: num(s['Flash Successes']) ?? 0, usucc: num(s['Utility Successes']) ?? 0,
          clutchK: num(s['Clutch Kills']) ?? 0, pistolK: num(s['Pistol Kills']) ?? 0,
          util: num(s['Utility Damage']), utilN: num(s['Utility Count']) ?? 0, flashed: num(s['Enemies Flashed']), rounds, rw: num(team?.team_stats?.['Final Score']) ?? null };
        ln.clutch = ln.c11 + ln.c12;
        allLines.push(ln);
        return { ...ln, hltv: rate(ln, rounds).rating, impact: rate(ln, rounds).impact };
      });
      row.maps.push({
        map: (r.round_stats?.Map || '').replace(/^de_/, ''), rf: num(ts['Final Score']), ra: num(os['Final Score']),
        win: ts['Team Win'] === '1' || num(ts['Final Score']) > num(os['Final Score']),
        ...(halves(ts, os) ? { h: halves(ts, os) } : {}),   // first half, second half, overtime: all the round detail FACEIT gives
        players: lines(mine), opp: lines(theirs),
      });
    }
  } else if (m.voting?.map?.pick?.length) {
    row.maps = m.voting.map.pick.map(x => ({ map: String(x).replace(/^de_/, '') }));
  }
  matches.push(row);
}

// ---- ARK Rating 2: weights fitted on round outcomes ----------------------------------------------
// HLTV Rating 3.0 blends an eco-adjusted 2.1 base (kills, damage, survival, KAST, multi-kills) with Round
// Swing, on hand-set weights (60/40 output vs cost). ARK fits its weights instead, sabermetric-style:
// over every cached map (both teams' full box scores, last 90 days, mostly level-10 NA), each team's
// round share is regressed on its players' per-round stats minus the other team's. Each coefficient
// is then "rounds won per unit" (like wOBA weights from run values) and a player's value is the rounds
// he adds per round over an average player. Inputs: kills, deaths, damage, multi-kill rounds, opening
// duels (Entry +/-), clutches won, assists, enemies flashed, utility damage, flash and utility
// successes. Ridge-regularised, signs constrained (deaths can only hurt, the rest only help).
// Outcome credit (KAST-style): a share of the team's round share over .500 goes to its five, half
// equally and half by round MVPs, so a quiet 9-9 in a 13-3 win reads as a solid game. Weights are
// shrunk toward priors (an opening duel = half a kill on top of the kill; clutches capped, since they
// only happen in won rounds).
// Scale: 1.00 = the average player line in our matches; spread matched to HLTV Rating 1.0's.
const ARK_FEATS = ['kpr', 'dpr', 'adr', 'mks', 'entry', 'clutch', 'apr', 'fpr', 'udr', 'fsr', 'usr'];
const ARK_SIGN = { kpr: 1, dpr: -1, adr: 1, mks: 1, entry: 1, clutch: 1, apr: 1, fpr: 1, udr: 1, fsr: 1, usr: 1 };
// prior weights (rounds per unit, in this fit's scale): the fit is shrunk toward these rather than toward
// zero, so stats the data can't separate keep sensible value. An opening duel is worth half a kill on
// top of the kill itself (HLTV's ~20-point swing); clutches are capped because they only happen in won
// rounds (partly the outcome itself).
const ARK_PRIOR = { kpr: 0.12, dpr: -0.12, adr: 0.05, mks: 0.04, entry: 0.06, clutch: 0.12, apr: 0.02, fpr: 0.005, udr: 0.03, fsr: 0.02, usr: 0.01 };
const ARK_CAP = { clutch: 0.20 };
const ARK_FALLBACK = ARK_PRIOR;
// per-round features of a line (single map or totals); totals of 3+ maps use shrunk entry/clutch rates
function arkFeats(l) {
  const R = l.rounds || 0; if (!R || l.k == null) return null;
  const agg = (l.maps ?? 1) >= 3;
  let ew = l.entryWins ?? 0, el = Math.max(0, (l.entries ?? 0) - ew), c11 = l.c11 ?? 0, c12 = l.c12 ?? 0;
  if (agg && l.entries) { const p = (ew + 10 * PLUS.lgEntry) / (l.entries + 10); ew = l.entries * p; el = l.entries * (1 - p); }
  if (agg && l.setups) { const won = c11 + c12, p = (won + 10 * PLUS.lgClutch) / (l.setups + 10), f = won ? p * l.setups / won : 1; c11 *= f; c12 *= f; }
  const f = { kpr: l.k / R, dpr: (l.d ?? 0) / R, adr: (l.adr ?? 0) / 100, mks: ((l.k2 ?? 0) + 2 * (l.k3 ?? 0) + 3 * (l.k4 ?? 0) + 4 * (l.k5 ?? 0)) / R,
    entry: (ew - el) / R, clutch: (c11 + 1.5 * c12) / R, apr: (l.a ?? 0) / R, fpr: (l.flashed ?? 0) / R, udr: (l.util ?? 0) / 100 / R,
    fsr: (l.fsucc ?? 0) / R, usr: (l.usucc ?? 0) / R };
  for (const k of l.miss || []) f[k] = ARK_MODEL.mu[k];   // a stat the source doesn't carry counts as average
  return f;
}
const lineFromCache = (q, R, rw) => ({ k: q[0], d: q[6], a: q[7], adr: q[8], k2: q[9], k3: q[10], k4: q[11], k5: q[12], entries: q[2], entryWins: q[13],
  c11: q[14], c12: q[15], util: q[16], flashed: q[17], flashes: q[3], snip: q[1], mvp: q[18] ?? 0, fsucc: q[19] ?? 0, usucc: q[20] ?? 0,
  setups: (q[24] ?? 0) + (q[25] ?? 0) || q[5], rounds: R, rw });
// tiny linear algebra for the fit
function solve(A, b) {
  const n = b.length, M = A.map((r, i) => [...r, b[i]]);
  for (let c = 0; c < n; c++) {
    let p = c; for (let r = c + 1; r < n; r++) if (Math.abs(M[r][c]) > Math.abs(M[p][c])) p = r;
    [M[c], M[p]] = [M[p], M[c]]; if (Math.abs(M[c][c]) < 1e-12) return null;
    for (let r = 0; r < n; r++) if (r !== c) { const f = M[r][c] / M[c][c]; for (let k = c; k <= n; k++) M[r][k] -= f * M[c][k]; }
  }
  return M.map((r, i) => r[n] / r[i]);
}
// one observation per team-map: y = round share - .5, X = (sum of its five's features - the other five's)/2
const ARK_MAPS = [];
for (const m of Object.values(mcache)) for (const mp of m.maps || []) {
  if (!mp.R || (mp.T || []).length !== 2 || (mp.S || []).length !== 2) continue;
  const sides = mp.T.map((t, i) => t.map(pid => (mp.L[pid] && mp.L[pid].length >= 26 ? { pid, ...lineFromCache(mp.L[pid], mp.R, mp.S[i]) } : null)));
  if (sides.some(t => t.length !== 5 || t.some(x => !x))) continue;
  ARK_MAPS.push({ R: mp.R, S: mp.S, sides });
}
const ARK_MODEL = (() => {
  const F = ARK_FEATS, pop = ARK_MAPS.flatMap(m => m.sides.flat().map(arkFeats)).filter(Boolean);
  const mu = Object.fromEntries(F.map(k => [k, pop.length ? pop.reduce((a, f) => a + f[k], 0) / pop.length : 0]));
  if (ARK_MAPS.length < 150) return { beta: ARK_FALLBACK, mu, n: ARK_MAPS.length, r2: null, fitted: false };
  const X = [], y = [];
  for (const m of ARK_MAPS) for (let t = 0; t < 2; t++) {
    const sum = side => F.map(k => side.reduce((a, l) => a + arkFeats(l)[k], 0));
    const a = sum(m.sides[t]), b = sum(m.sides[1 - t]);
    X.push(F.map((_, i) => (a[i] - b[i]) / 2)); y.push((m.S[t] - m.S[1 - t]) / (2 * m.R));
  }
  const sd = F.map((_, i) => Math.sqrt(X.reduce((a, r) => a + r[i] ** 2, 0) / X.length) || 1);
  let on = F.map((_, i) => i), beta = null;
  // ridge toward the prior on standardised columns: solve for the deviation from the prior; any weight
  // with the wrong sign is pinned to 0 and the rest refit; caps applied last
  const pinned = new Set();
  for (let it = 0; it < F.length; it++) {
    on = F.map((_, i) => i).filter(i => !pinned.has(i));
    const yp = y.map((v, n) => v - on.reduce((a, i) => a + ARK_PRIOR[F[i]] * X[n][i], 0));   // pinned weights are 0
    const Z = X.map(r => on.map(i => r[i] / sd[i])), lam = 0.15 * X.length;
    const A = on.map((_, a) => on.map((_, b) => Z.reduce((s, r) => s + r[a] * r[b], 0) + (a === b ? lam : 0)));
    const bb = on.map((_, a) => Z.reduce((s, r, n) => s + r[a] * yp[n], 0));
    const w = solve(A, bb); if (!w) break;
    beta = Object.fromEntries(F.map(k => [k, 0])); on.forEach((i, a) => { beta[F[i]] = ARK_PRIOR[F[i]] + w[a] / sd[i]; });
    const bad = on.filter(i => Math.sign(beta[F[i]]) !== ARK_SIGN[F[i]] && beta[F[i]] !== 0);
    if (!bad.length) break;
    bad.forEach(i => pinned.add(i));
  }
  if (beta) for (const [k, c] of Object.entries(ARK_CAP)) beta[k] = Math.min(beta[k], c);
  if (!beta) return { beta: ARK_FALLBACK, mu, n: ARK_MAPS.length, r2: null, fitted: false };
  const pred = X.map(r => F.reduce((a, k, i) => a + beta[k] * r[i], 0)), my = y.reduce((a, v) => a + v, 0) / y.length;
  const r2 = 1 - pred.reduce((a, p, i) => a + (y[i] - p) ** 2, 0) / y.reduce((a, v) => a + (v - my) ** 2, 0);
  return { beta, mu, n: ARK_MAPS.length, r2: Math.round(r2 * 1000) / 1000, fitted: true };
})();
// a line's stat value: rounds added per round over the average player
const arkValue = l => { const f = arkFeats(l); return f ? ARK_FEATS.reduce((a, k) => a + ARK_MODEL.beta[k] * (f[k] - ARK_MODEL.mu[k]), 0) : null; };
// team-result credit for one map: lines of both teams (each with rounds/rw), returns per-line credit
// (rounds per round) for team t's lines
// KAST-style outcome credit: half the team's round share over .500 is shared by its five, half equally
// and half by round MVPs (the losing side takes the mirror share); OUT_W sets its weight
const OUT_W = 0.5;
function mapCredit(team, opp, R, rf, ra) {
  if (!R || !team.length) return team.map(() => 0);
  const e = OUT_W * (rf - ra) / (2 * R), mv = team.reduce((a, l) => a + (l.mvp ?? 0), 0);
  return team.map(l => e * (0.5 / team.length + 0.5 * ((l.mvp ?? 0) + 0.5) / (mv + 0.5 * team.length)));
}
// rolling totals carry [match id, map index] refs into the cache; their team-result credit is summed here
function residOf(q) {
  if (!q || q.residR != null || !q.refs) return q;
  let r = 0;
  for (const [mid, mi] of q.refs) {
    const mp = mcache[mid]?.maps?.[mi]; if (!mp || mp.T?.length !== 2 || mp.S?.length !== 2) continue;
    if (!mp.T.every(t => t.length === 5 && t.every(x => mp.L[x]?.length >= 26))) continue;
    const ti = mp.T.findIndex(t => t.includes(q.pid)); if (ti < 0) continue;
    const mk = t => mp.T[t].map(x => lineFromCache(mp.L[x], mp.R, mp.S[t]));
    r += (mapCredit(mk(ti), mk(1 - ti), mp.R, mp.S[ti], mp.S[1 - ti])[mp.T[ti].indexOf(q.pid)] || 0) * mp.R;
  }
  q.residR = r; return q;
}
// a line's rating: stat value + team-result credit (resid: per round on a single map, residR summed
// over a total's rounds), centred and stretched
function arkTotal(l) {
  const v = arkValue(l); if (v == null) return null;
  return v + (l.residR != null ? l.residR / (l.rounds || 1) : (l.resid ?? 0));
}
// Totals (2+ maps) are talent estimates: each stat is regressed to the league mean by its own stability, the
// rounds at which it is half signal (split-half, odd vs even maps, 1,700 S58-S59 league maps:
// scripts/esea_ark_research.py), so a hot 3-map clutch run doesn't read as skill while ADR and flash work,
// which settle fast, carry. Next-map log loss .638 vs .654 for the raw totals, paired t -2.58.
const ARK_STAB = { kpr: 145, dpr: 279, adr: 118, mks: 171, entry: 535, clutch: 916, apr: 371, fpr: 57, udr: 196, fsr: 46, usr: 113 }, ARK_STAB_TEAM = 486;
function arkStable(l) {
  const f = arkFeats(l); if (!f) return null;
  const R = l.rounds || 0, w = k => R / (R + (ARK_STAB[k] ?? 0));
  const v = ARK_FEATS.reduce((a, k) => a + ARK_MODEL.beta[k] * w(k) * (f[k] - ARK_MODEL.mu[k]), 0);
  const team = (l.residR != null ? l.residR / (R || 1) : (l.resid ?? 0)) * R / (R + ARK_STAB_TEAM);
  return { v, team, f, w };
}
let ARK_MU = 0, ARK_K = 10;
function ark(l) {
  if ((l.maps ?? 1) >= 2) {
    const s = arkStable(l); if (!s) return null;
    const t = s.v + s.team, parts = Object.fromEntries(ARK_FEATS.map(k => [k, Math.round(ARK_MODEL.beta[k] * s.w(k) * (s.f[k] - ARK_MODEL.mu[k]) * 1000) / 10]));
    parts.team = Math.round(s.team * 1000) / 10;
    return { rating: Math.round((1 + ARK_K * (t - ARK_MU)) * 100) / 100, swing: Math.round((t - ARK_MU) * 1000) / 10, parts, stable: true };
  }
  const t = arkTotal(l); if (t == null) return null;
  const f = arkFeats(l), parts = Object.fromEntries(ARK_FEATS.map(k => [k, Math.round(ARK_MODEL.beta[k] * (f[k] - ARK_MODEL.mu[k]) * 1000) / 10]));
  parts.team = Math.round((t - arkValue(l)) * 1000) / 10;
  return { rating: Math.round((1 + ARK_K * (t - ARK_MU)) * 100) / 100, swing: Math.round((t - ARK_MU) * 1000) / 10, parts };   // swing / parts: % of a round per round
}
// team-result credit on our box scores, then the scale: centre on the average line in our matches
// (round-weighted, shrunk to the population's 0 by 600 rounds) and stretch to HLTV Rating 1.0's spread
// over every cached player-map
for (const m of matches) for (const x of m.maps) if (x.players?.length && x.opp?.length) {
  const R = (x.rf ?? 0) + (x.ra ?? 0), ct = mapCredit(x.players, x.opp, R, x.rf, x.ra), co = mapCredit(x.opp, x.players, R, x.ra, x.rf);
  x.players.forEach((p, i) => { p.resid = ct[i]; }); x.opp.forEach((p, i) => { p.resid = co[i]; });
}
{
  const ts = [], hs = [];
  for (const mp of ARK_MAPS) for (let t = 0; t < 2; t++) {
    const cr = mapCredit(mp.sides[t], mp.sides[1 - t], mp.R, mp.S[t], mp.S[1 - t]);
    mp.sides[t].forEach((l, i) => { const v = arkValue(l); if (v != null) { ts.push(v + cr[i]); hs.push(rate(l, mp.R).rating); } });
  }
  const sd = v => { const m = v.reduce((a, x) => a + x, 0) / v.length; return Math.sqrt(v.reduce((a, x) => a + (x - m) ** 2, 0) / Math.max(1, v.length - 1)); };
  if (ts.length >= 200) ARK_K = sd(hs) / sd(ts);
  const ours = matches.flatMap(m => m.maps.flatMap(x => [...(x.players || []), ...(x.opp || [])])).map(l => [arkTotal(l), l.rounds || 0]).filter(([t, w]) => t != null && w), W = ours.reduce((a, [, w]) => a + w, 0);
  ARK_MU = ours.reduce((a, [t, w]) => a + t * w, 0) / (W + 600);
  console.log(`ARK 2: ${ARK_MODEL.fitted ? `fitted on ${ARK_MODEL.n} maps, R² ${ARK_MODEL.r2}` : `fallback weights (${ARK_MODEL.n} maps)`}; centre ${ARK_MU.toFixed(4)}, stretch ${ARK_K.toFixed(2)}`);
  console.log('ARK 2 weights (rounds per unit):', JSON.stringify(Object.fromEntries(Object.entries(ARK_MODEL.beta).map(([k, v]) => [k, Math.round(v * 1000) / 1000]))));
}
// ---- S59 rankings: every team in the division ------------------------------------------------
// Standing (points, win rate, wins, round diff, rounds won, elo), round differential, team ARK
// (round-weighted mean of its players' ARK on every finished map, team-result credit included), FACEIT
// elo (top-5 average, cached a day) and talent stars (the five's mean star, from team ARK and elo the
// way player stars are: 3 + .7 z(ARK) + .3 z(elo)). Power rank blends, across teams, z of round
// differential per map (.20), team ARK (.20) and elo (.60): refit Oct 26 on 149 S59 matches against the
// power inputs as they stood before each one (scripts/esea_research.py, leave-one-day-out log loss .583
// vs .613 for the old .40/.35/.25, paired t -2.06); FACEIT elo alone was the strongest single input.
const POWER_W = { rd: 0.20, ark: 0.20, elo: 0.60 };
// a team-elo gap as a match win chance: the elo formula on a 600-point scale (fitted on S59: .39 log-odds
// per 100 elo, flatter than FACEIT's 400, since a top-5 average isn't the five that plays)
const ELO_SCALE = 600;
const pEloGap = d => 1 / (1 + 10 ** (-d / ELO_SCALE));
const TEAM_MAPS = {};   // team id -> [[player id, league maps this season]] (team flags)
async function rankings() {
  const ids = Object.keys(standings); if (!ids.length) return null;
  const toLine = (q, R) => ({ k: q[0], d: q[1], a: q[2], adr: q[3], k2: q[4], k3: q[5], k4: q[6], k5: q[7], entries: q[8], entryWins: q[9], c11: q[10], c12: q[11],
    util: q[12], flashed: q[13], fsucc: q[14], usucc: q[15], mvp: q[16], rounds: R, rw: q[17] });
  const tark = {};
  const pl = {};   // player id -> season totals across every finished map in the division
  for (const [mid, L] of Object.entries(rcache.P || {})) {
    const tids = Object.keys(L); if (tids.length !== 2) continue;
    const [A, B] = tids;
    for (let mi = 0; mi < (L[A] || []).length; mi++) {
      const la = L[A][mi], lb = L[B]?.[mi]; if (!la?.length || !lb?.length) continue;
      const R = la[0][17] + la[0][18]; if (!R) continue;
      const ta = la.map(q => toLine(q, R)), tb = lb.map(q => toLine(q, R));
      for (const [tid, mine, theirs, rf, ra] of [[A, ta, tb, la[0][17], la[0][18]], [B, tb, ta, lb[0][17], lb[0][18]]]) {
        const cr = mapCredit(mine, theirs, R, rf, ra);
        const q = (tark[tid] ||= { sum: 0, w: 0, maps: 0 }); q.maps++;
        mine.forEach((l, i) => {
          const v = arkValue(l); if (v == null) return;
          const r = 1 + ARK_K * (v + cr[i] - ARK_MU); q.sum += r * R; q.w += R;
          const src = (tid === A ? la : lb)[i], pid = src[20] || src[19];
          const P = (pl[pid] ||= { id: src[20], name: src[19], tid, maps: 0, rounds: 0, k: 0, d: 0, a: 0, dmg: 0, ew: 0, en: 0, cl: 0, mvp: 0, rsum: 0, games: [] });
          P.tid = tid; P.name = src[19] || P.name; P.maps++; P.rounds += R; P.k += l.k; P.d += l.d; P.a += l.a; P.dmg += l.adr * R; P.ew += l.entryWins; P.en += l.entries;
          P.cl += l.c11 + l.c12; P.mvp += l.mvp; P.rsum += r * R; P.games.push(Math.round(r * 100) / 100);
          // season totals for the stabilised (talent) ARK
          const T = (P.tot ||= { maps: 0, rounds: 0, k: 0, d: 0, a: 0, adrSum: 0, k2: 0, k3: 0, k4: 0, k5: 0, entries: 0, entryWins: 0, c11: 0, c12: 0, util: 0, flashed: 0, fsucc: 0, usucc: 0, mvp: 0, residR: 0 });
          T.maps++; T.rounds += R; T.adrSum += l.adr * R; T.residR += cr[i] * R;
          for (const k of ['k', 'd', 'a', 'k2', 'k3', 'k4', 'k5', 'entries', 'entryWins', 'c11', 'c12', 'util', 'flashed', 'fsucc', 'usucc', 'mvp']) T[k] += l[k] || 0;
        });
      }
    }
  }
  for (const P of Object.values(pl)) if (P.id) (TEAM_MAPS[P.tid] ||= []).push([P.id, P.maps]);
  const rows = [];
  for (const tid of ids) {
    const st = standings[tid], a = tark[tid];
    const elo = st.elo ?? await teamElo(tid);
    rows.push({ id: tid, name: st.name || null, avatar: st.avatar || null, rank: st.rank, tied: st.tied, group: st.group, w: st.w ?? 0, l: st.l ?? 0, pts: st.points ?? 0,
      rd: st.rd ?? 0, maps: a?.maps || 0, ark: a?.w ? Math.round(a.sum / a.w * 100) / 100 : null, elo: elo || null });
  }
  const zs = k => { const v = rows.map(r => r[k]).filter(x => x != null); const m = v.reduce((s, x) => s + x, 0) / (v.length || 1); const sd = Math.sqrt(v.reduce((s, x) => s + (x - m) ** 2, 0) / Math.max(1, v.length - 1)) || 1; return r => (r[k] == null ? 0 : (r[k] - m) / sd); };
  // team ARK shrunk toward 1.00 by 4 maps before it feeds talent and power (a 13-1 opener isn't a 5-star team)
  for (const r of rows) { r.rdpm = r.maps ? r.rd / r.maps : 0; r.arkS = r.ark != null ? 1 + (r.ark - 1) * r.maps / (r.maps + 4) : null; }
  const zr = zs('rdpm'), za = zs('arkS'), ze = zs('elo');
  for (const r of rows) {
    const st = 3 + 0.7 * (r.arkS != null ? (r.arkS - 1) / 0.15 : 0) + 0.3 * (r.elo ? (r.elo - 2400) / 350 : 0);
    r.talent = { exact: Math.round(Math.max(1, Math.min(5, st)) * 100) / 100, stars: Math.round(Math.max(1, Math.min(5, st)) * 2) / 2 };
    r.power = Math.round((POWER_W.rd * zr(r) + POWER_W.ark * za(r) + POWER_W.elo * ze(r)) * 100) / 100; delete r.arkS;
  }
  [...rows].sort((a, b) => b.power - a.power).forEach((r, i) => { r.powerRank = i + 1; });
  // player rankings: qualified = 80% of the most maps any team has played (rounded up)
  const maxMaps = Math.max(0, ...rows.map(r => r.maps)), need = Math.max(1, Math.ceil(0.8 * maxMaps));
  const teamName = Object.fromEntries(rows.map(r => [r.id, r.name]));
  const players = Object.values(pl).filter(p => p.maps >= need).map(p => ({ id: p.id, name: p.name, team: teamName[p.tid] || null, tid: p.tid,
    maps: p.maps, ark: (p.tot && ark({ ...p.tot, adr: p.tot.adrSum / p.tot.rounds })?.rating) ?? Math.round(p.rsum / p.rounds * 100) / 100, arkRaw: Math.round(p.rsum / p.rounds * 100) / 100, kd: p.d ? Math.round(p.k / p.d * 100) / 100 : null, adr: Math.round(p.dmg / p.rounds * 10) / 10,
    kpr: Math.round(p.k / p.rounds * 100) / 100, entryPM: p.ew - (p.en - p.ew), clutch: p.cl, mvpPR: Math.round(p.mvp / p.rounds * 100) / 100, games: p.games }))
    .sort((a, b) => b.ark - a.ark);
  players.forEach((p, i) => { p.rank = i + 1; });
  return { teams: rows.sort((a, b) => a.rank - b.rank || b.power - a.power), players, need, maxMaps, pool: Object.keys(pl).length };
}
const RANKINGS = await rankings().catch(e => (console.log('rankings:', e.message), null));
// the power rank is the page's primary rank: attach it to the standings and the match rows
for (const r of RANKINGS?.teams || []) if (standings[r.id]) standings[r.id].power = r.powerRank;
for (const m of matches) { m.prank = standings[TEAM_ID]?.power ?? null; m.opp.prank = standings[m.opp.id]?.power ?? null; }
fs.writeFileSync(RCACHE, JSON.stringify(rcache));   // elo lookups made for the rankings

// countries for the box-score flags: one /players lookup per new player, cached in data/esea.json
// FACEIT elo for the box-score GFX: read once a player, the first time a box score names him (so near the match), kept in `elos`
const countries = { ...(prev.countries || {}) }, elos = { ...(prev.elos || {}) };
for (const m of matches) for (const x of m.maps) for (const side of ['players', 'opp']) for (const p of x[side] || []) {
  if (p.pid && (!(p.pid in countries) || !(p.pid in elos))) {
    const q = await api(`/players/${p.pid}`).catch(() => null);
    if (!(p.pid in countries)) countries[p.pid] = q?.country?.toLowerCase() || null;
    if (q && !(p.pid in elos)) elos[p.pid] = q.games?.cs2?.faceit_elo ?? null;
  }
}
// ARKRWA ratings from the previous run's build step (scripts/esea_rwa.py)
const ARKRWA = (() => { try { return JSON.parse(fs.readFileSync(path.join(ROOT, 'data', 'esea_rwa.json'), 'utf8')); } catch { return null; } })();
// map ARKRWA: the line's round win % added (ARK swing) + the opposing five's mean ARKRWA (opponent credit, data/esea_rwa.json)
const rwaOf = q => (ARKRWA?.p?.[q] ? ARKRWA.p[q][0] : (ARKRWA?.new ?? 0));
for (const m of matches) for (const x of m.maps) {
  const oppMean = {};
  for (const [side, other] of [['players', 'opp'], ['opp', 'players']]) { const o = (x[other] || []).map(p => p.pid).filter(Boolean); oppMean[side] = ARKRWA?.p && o.length ? o.reduce((a, q) => a + rwaOf(q), 0) / o.length : null; }
  for (const side of ['players', 'opp']) if (x[side]) {
    x[side] = x[side].map(({ pid, ...p }) => { const a = ark(p) || {}; return { ...p, country: countries[pid] || null, ...(elos[pid] ? { elo: elos[pid] } : {}), ...a, rwa: a.swing != null && oppMean[side] != null ? Math.round((a.swing + oppMean[side]) * 10) / 10 : null }; })
      .sort((a, b) => (b.rating ?? -9) - (a.rating ?? -9) || (b.rwa ?? -99) - (a.rwa ?? -99) || (b.k ?? 0) - (a.k ?? 0));
  }
}
// map MVP: the best map ARK Rating on 1NT's side (Noah, Nov 30: an award describes, so ARK Rating picks it and ARKRWA sits
// beside it; ARKRWA when a map has no rating; ties: more kills)
for (const m of matches) for (const x of m.maps) {
  const all = [...(x.players || [])].filter(p => (p.rating ?? p.rwa) != null).sort((a, b) => (b.rating ?? -9) - (a.rating ?? -9) || (b.rwa ?? -99) - (a.rwa ?? -99) || (b.k ?? 0) - (a.k ?? 0));
  if (all[0]) { all[0].mapMvp = true; x.mvp = all[0].name; }
}
// series MVP: one a series of two or more played maps, the best round-weighted series ARK Rating on 1NT (scripts/series_mvp.mjs)
for (const m of matches) { const s = seriesMvp(m); if (s) m.smvp = s; }

// ---- PUG box scores (FACEIT matchmaking + Premier) -------------------------------------------------
// FACEIT: his last PUG_N queue/hub matches (split() labels them; league matches excluded), both
// fives from the cached box scores. Premier / competitive matchmaking: Leetify's public API (no key) by his
// Steam id, when he has a Leetify profile. Each line gets ARK Rating and ARKRWA the same way as the ESEA box
// scores (ARK swing + team-result credit + the opposing five's mean ARKRWA; unknown players at data/esea_rwa.json
// 'new'). Leetify carries no opening duels, clutches or utility successes: those count as average there.
const PUG_N = 30, LEET_N = 30, LEET_MISS = ['entry', 'clutch', 'fsr', 'usr', 'udr'];
const LEET = 'https://api-public.cs-prod.leetify.com', PUG_ME = new Set();
function pugMap(sides, R, S, mineIdx, names) {
  const [us, them] = [sides[mineIdx], sides[1 - mineIdx]], [rf, ra] = [S[mineIdx], S[1 - mineIdx]];
  const ct = mapCredit(us, them, R, rf, ra), co = mapCredit(them, us, R, ra, rf);
  us.forEach((p, i) => { p.resid = ct[i]; }); them.forEach((p, i) => { p.resid = co[i]; });
  const om = t => t.reduce((a, p) => a + rwaOf(p.pid), 0) / (t.length || 1);
  const fin = (t, oppMean) => t.map(({ miss, refs, ...p }) => { const pid = p.pid, a = ark({ ...p, miss }) || {};
    return { ...p, ...(PUG_ME.has(pid) ? { isMe: true } : {}), country: countries[pid] || countries['s:' + pid] || null, rating: a.rating ?? null, swing: a.swing ?? null, rwa: a.swing != null && ARKRWA?.p ? Math.round((a.swing + oppMean) * 10) / 10 : null }; })
    .sort((a, b) => (b.rating ?? -9) - (a.rating ?? -9) || (b.rwa ?? -99) - (a.rwa ?? -99) || (b.k ?? 0) - (a.k ?? 0));
  const players = fin(us, om(them)), opp = fin(them, om(us));
  const top = players.filter(p => (p.rating ?? p.rwa) != null)[0]; if (top) top.mapMvp = true;
  return { rf, ra, win: rf > ra, players, opp, names: names || null };
}
async function faceitPugs(pid) {
  const rows = [];
  for (const { id, at } of PUG_LIST.slice(0, PUG_N)) {
    const c = await boxLines(id, at, true).catch(() => null);
    for (const mp of c?.maps || []) {
      const mi = (mp.T || []).findIndex(t => t.includes(pid)); if (mi < 0 || !mp.R || mp.T.length !== 2) continue;
      const sides = mp.T.map((t, i) => t.filter(q => mp.L[q]).map(q => {
        const L = mp.L[q], ln = lineFromCache(L, mp.R, mp.S[i]);
        return { name: c.N?.[q] || q.slice(0, 8), pid: q, ...ln, hs: L[0] && L[23] != null ? Math.round(L[23] / L[0] * 100) : null, clutch: (L[14] || 0) + (L[15] || 0) };
      }));
      rows.push({ src: 'faceit', id, url: `https://www.faceit.com/en/cs2/room/${id}`, at: (c.at || at) || null, map: mp.map, rounds: mp.R,
        ...pugMap(sides, mp.R, mp.S, mi, mp.TN ? [mp.TN[mi], mp.TN[1 - mi]] : null) });
    }
  }
  return rows;
}
async function leetifyPugs(steam) {
  const get = async u => { for (let a = 0; a < 3; a++) { const r = await fetch(LEET + u, { headers: { Accept: 'application/json', 'User-Agent': 'arkndjl.net' } }).catch(() => null);
    if (r?.status === 429 || (r && r.status >= 500)) { await new Promise(s => setTimeout(s, 3000 * (a + 1))); continue; } return r; } return null; };
  const rp = await get(`/v3/profile?steam64_id=${steam}`), prof = rp?.ok ? await rp.json().catch(() => null) : null;
  const rm = await get(`/v3/profile/matches?steam64_id=${steam}`), list = rm?.ok ? await rm.json().catch(() => null) : null;
  const status = rm ? rm.status : 'no response';
  const rows = [];
  // the list carries only his own line: the full ten come from /v2/matches/{id}, cached (.cache/esea/leetify.json)
  const LC = path.join(ROOT, '.cache', 'esea', 'leetify.json');
  const lc = (() => { try { return JSON.parse(fs.readFileSync(LC, 'utf8')); } catch { return {}; } })(), keep = {}, dstat = {};
  const L0 = Array.isArray(list) ? list : [];
  console.log(`leetify list: ${L0.length} (${[...new Set(L0.map(x => x.data_source))].join(',')})`);
  for (const m0 of (Array.isArray(list) ? list : []).filter(x => /^matchmaking(_competitive)?$/.test(x.data_source || '')).slice(0, LEET_N)) {
    let m = lc[m0.id];
    if (!m) { await new Promise(s => setTimeout(s, 400)); const r = await get(`/v2/matches/${m0.id}`); m = r?.ok ? await r.json().catch(() => null) : null; dstat[r ? r.status : 'none'] = (dstat[r ? r.status : 'none'] || 0) + 1; }
    if (!m?.stats) continue;
    keep[m0.id] = m;
    const st = m.stats || [], me = st.find(x => x.steam64_id === steam); if (!me || st.length < 8) continue;
    const score = t => (m.team_scores || []).find(x => x.team_number === t)?.score ?? 0;
    const mt = me.initial_team_number, ot = (m.team_scores || []).map(x => x.team_number).find(t => t !== mt) ?? (mt === 2 ? 3 : 2);
    const R = score(mt) + score(ot); if (!R) continue;
    const line = x => { const k = x.total_kills ?? 0;
      return { name: x.name, pid: x.steam64_id, k, d: x.total_deaths ?? 0, a: x.total_assists ?? 0, adr: x.dpr != null ? Math.round(x.dpr * 10) / 10 : null,
        hs: k ? Math.round((x.total_hs_kills ?? 0) / k * 100) : null, kd: x.kd_ratio ?? null, mvp: x.mvps ?? 0,
        k2: x.multi2k ?? 0, k3: x.multi3k ?? 0, k4: x.multi4k ?? 0, k5: x.multi5k ?? 0, flashed: x.flashbang_hit_foe ?? 0,
        util: Math.round((x.he_foes_damage_avg ?? 0) * (x.he_thrown ?? 0)), entries: null, entryWins: null, clutch: null,
        rounds: R, rw: score(x.initial_team_number), miss: LEET_MISS }; };
    const sides = [st.filter(x => x.initial_team_number === mt).map(line), st.filter(x => x.initial_team_number !== mt).map(line)];
    rows.push({ src: m.data_source === 'matchmaking' ? 'premier' : 'comp', id: m.id, url: `https://leetify.com/app/match-details/${m.id}`,
      at: Date.parse(m.finished_at) || null, map: String(m.map_name || '').replace(/^de_/, ''), rounds: R, ...pugMap(sides, R, [score(mt), score(ot)], 0, null) });
  }
  console.log('leetify match detail:', JSON.stringify(dstat), 'cached', Object.keys(keep).length);
  fs.mkdirSync(path.dirname(LC), { recursive: true }); fs.writeFileSync(LC, JSON.stringify(keep));
  return { status, rows, premier: prof?.ranks?.premier ?? null, leetify: prof?.ranks?.leetify ?? null };
}
// PUG form: last 10, streak, every match oldest -> newest with a rolling 5-match ARKRWA, per-map and per-source splits
function pugForm(rows) {
  const r1 = x => Math.round(x * 10) / 10, r2 = x => Math.round(x * 100) / 100;
  const sum = rs => { const m = rs.map(r => r.me).filter(Boolean), k = m.reduce((a, x) => a + (x.k || 0), 0), d = m.reduce((a, x) => a + (x.d || 0), 0);
    const avg = f => { const v = m.map(f).filter(x => x != null); return v.length ? v.reduce((a, x) => a + x, 0) / v.length : null; };
    const rw = avg(x => x.rwa), rt = avg(x => x.rating), adr = avg(x => x.adr);
    return { n: rs.length, w: rs.filter(r => r.win).length, l: rs.filter(r => !r.win).length, rwa: rw == null ? null : r1(rw), rating: rt == null ? null : r2(rt),
      kd: d ? r2(k / d) : null, adr: adr == null ? null : r1(adr) }; };
  const newest = rows.filter(r => r.me);
  let st = 0; for (const r of newest) { if (!st || Math.sign(st) === (r.win ? 1 : -1)) st += r.win ? 1 : -1; else break; }
  const old = [...newest].reverse(), series = old.map((r, i) => { const win = old.slice(Math.max(0, i - 4), i + 1).map(x => x.me.rwa).filter(x => x != null);
    return { at: r.at, src: r.src, map: r.map, win: r.win, score: `${r.rf}-${r.ra}`, rwa: r.me.rwa, rating: r.me.rating, kd: r.me.d ? r2(r.me.k / r.me.d) : null, adr: r.me.adr,
      roll: win.length ? r1(win.reduce((a, x) => a + x, 0) / win.length) : null }; });
  const maps = {}; for (const r of newest) (maps[r.map] ||= []).push(r);
  return { last10: sum(newest.slice(0, 10)), all: sum(newest), streak: st ? `${st > 0 ? 'W' : 'L'}${Math.abs(st)}` : null, form: newest.slice(0, 10).map(r => (r.win ? 'W' : 'L')).join(''),
    series, maps: Object.entries(maps).map(([map, rs]) => ({ map, ...sum(rs) })).sort((a, b) => b.n - a.n || (b.rwa ?? -99) - (a.rwa ?? -99)),
    src: ['faceit', 'premier', 'comp'].map(k => ({ src: k, ...sum(newest.filter(r => r.src === k)) })).filter(x => x.n) };
}
// daily report: his PUGs grouped by ET day, a day running to 6 AM (late sessions stay on the evening they started),
// each game's line plus the day's averages (per game; ARKRWA and Rating as plain means)
function pugDays(rows, nDays = 14) {
  // ESEA League maps he played (1NT's own matches, same ARKRWA/Rating lines) join the day, tagged src 'esea' with the opponent
  const fmt = new Intl.DateTimeFormat('en-CA', { timeZone: 'America/New_York', year: 'numeric', month: '2-digit', day: '2-digit' });
  const tfmt = new Intl.DateTimeFormat('en-US', { timeZone: 'America/New_York', hour: 'numeric', minute: '2-digit' });
  const D = new Map();
  for (const r of rows) { const p = r.players.find(x => x.isMe); if (!p || !r.at) continue;
    const day = fmt.format(new Date(r.at - 6 * 36e5));
    (D.get(day) || D.set(day, []).get(day)).push({ at: r.at, time: tfmt.format(new Date(r.at)), src: r.src, map: r.map, win: r.win, score: `${r.rf}-${r.ra}`,
      k: p.k, d: p.d, a: p.a, adr: p.adr, hs: p.hs, rwa: p.rwa, rating: p.rating, mvp: !!p.mapMvp }); }
  const me = String(prof?.me?.nickname || '').toLowerCase();
  for (const m of matches) { if (!m.at || m.status === 'SCHEDULED' || !m.maps) continue;
    for (const mp of m.maps) { const p = (mp.players || []).find(x => String(x.name).toLowerCase() === me); if (!p) continue;
      const day = fmt.format(new Date(m.at - 6 * 36e5));
      (D.get(day) || D.set(day, []).get(day)).push({ at: m.at, time: tfmt.format(new Date(m.at)), src: 'esea', opp: m.opp?.name || null, map: mp.map, win: mp.win, score: `${mp.rf}-${mp.ra}`,
        k: p.k, d: p.d, a: p.a, adr: p.adr, hs: p.hs, rwa: p.rwa, rating: p.rating, mvp: !!mp.players.find(x => x.mapMvp && x === p) }); } }
  const avg = (gs, f, dp) => { const v = gs.map(f).filter(x => x != null); return v.length ? Math.round(v.reduce((a, x) => a + x, 0) / v.length * 10 ** dp) / 10 ** dp : null; };
  return [...D.entries()].sort((a, b) => (a[0] < b[0] ? 1 : -1)).slice(0, nDays).map(([day, gs]) => {
    gs.sort((a, b) => a.at - b.at);
    const k = gs.reduce((a, g) => a + (g.k || 0), 0), d = gs.reduce((a, g) => a + (g.d || 0), 0);
    return { day, n: gs.length, lw: gs.filter(g => g.src === 'esea' && g.win).length, ll: gs.filter(g => g.src === 'esea' && !g.win).length, w: gs.filter(g => g.win).length, l: gs.filter(g => !g.win).length, mvps: gs.filter(g => g.mvp).length,
      avg: { k: avg(gs, g => g.k, 1), d: avg(gs, g => g.d, 1), a: avg(gs, g => g.a, 1), adr: avg(gs, g => g.adr, 1), hs: avg(gs, g => g.hs, 0),
        rwa: avg(gs, g => g.rwa, 1), rating: avg(gs, g => g.rating, 2), kd: d ? Math.round(k / d * 100) / 100 : null }, games: gs };
  });
}
if (prof?.me?.id) {
  PUG_ME.add(prof.me.id); if (prof.me.steam) PUG_ME.add(prof.me.steam);
  const fr = await faceitPugs(prof.me.id).catch(e => (console.log('faceit pugs:', e.message), []));
  const lr = prof.me.steam ? await leetifyPugs(prof.me.steam).catch(e => (console.log('leetify:', e.message), { status: 'error', rows: [] })) : { status: 'no steam id', rows: [] };
  console.log(`PUG box scores: FACEIT ${fr.length}, Leetify ${lr.rows.length} (status ${lr.status})`);
  const rows = [...fr, ...lr.rows].sort((a, b) => (b.at || 0) - (a.at || 0));
  // flags for every PUG player (FACEIT id, or a Steam id on Leetify rows): one lookup per new player, cached in `countries`;
  // a failed lookup is not cached, so the next run retries it
  let looked = 0;
  for (const r of rows) for (const p of [...r.players, ...r.opp]) {
    if (p.country || !p.pid) continue;
    const key = String(p.pid), steam = /^\d{15,}$/.test(key), ck = steam ? 's:' + key : key;
    if (!(ck in countries) && looked < 250) {
      looked++;
      const j = await api(steam ? `/players?game=cs2&game_player_id=${key}` : `/players/${key}`).catch(() => undefined);
      if (j !== undefined) countries[ck] = j?.country?.toLowerCase() || null;
    }
    p.country = countries[ck] || (PUG_ME.has(key) ? prof.me.country?.toLowerCase() : null) || null;
  }
  for (const r of rows) for (const p of [...r.players, ...r.opp]) delete p.pid;
  const meLine = r => r.players.find(p => p.isMe);
  for (const r of rows) { const m = meLine(r); r.me = m ? { k: m.k, d: m.d, adr: m.adr, rwa: m.rwa, rating: m.rating } : null; }
  const n = s => rows.filter(r => r.src === s).length;
  prof.pugs = { rows, w: rows.filter(r => r.win).length, l: rows.filter(r => !r.win).length, faceit: n('faceit'), premier: n('premier'), comp: n('comp'),
    leetify: { status: lr.status, premier: lr.premier, rating: lr.leetify }, ...pugForm(rows), days: pugDays(rows) };
  // rating trend: one reading per run, kept when FACEIT Elo or Premier rating moved (neither API has a history)
  const tr = [...(prev.profile?.pugs?.trend || [])], last = tr[tr.length - 1], elo = prof.me.elo ?? null, pr = lr.premier ?? null;
  if ((elo != null || pr != null) && (!last || last.elo !== elo || last.pr !== pr)) tr.push({ t: Date.now(), elo, pr });
  prof.pugs.trend = tr.slice(-1500);
}

// ---- season summary ---------------------------------------------------------------------------
const done = matches.filter(m => m.result);
const maps = done.flatMap(m => m.maps.filter(x => x.rf != null));
const pool = {};
for (const x of maps) { const p = (pool[x.map] ||= { map: x.map, w: 0, l: 0, rf: 0, ra: 0 }); x.win ? p.w++ : p.l++; p.rf += x.rf; p.ra += x.ra; }
// one row per player over a set of maps (this season's league maps; past seasons below)
function seasonRows(maps) {
// keyed by FACEIT id, so a mid-season rename (mf_plug -> mf_goat -> mf_) stays one row, named by the current nickname
const ppl = {}, nowNick = new Map((team?.members || []).map(m => [m.user_id, m.nickname])), seen = {};
for (const x of maps) for (const p of x.players) {
  const key = p.pid || p.name; (seen[key] ||= {})[p.name] = (seen[key][p.name] || 0) + 1;
  const q = (ppl[key] ||= { id: p.pid || null, country: p.country || null, name: p.name, maps: 0, k: 0, d: 0, a: 0, adrSum: 0, hsSum: 0, rounds: 0, k2: 0, k3: 0, k4: 0, k5: 0, mvp: 0, entries: 0, entryWins: 0, clutch: 0, util: 0, flashed: 0, mapMvps: 0, games: [] });
  q.c11 = (q.c11 || 0) + (p.c11 ?? 0); q.c12 = (q.c12 || 0) + (p.c12 ?? 0); q.rw = (q.rw || 0) + (p.rw ?? 0);
  q.residR = (q.residR || 0) + (p.resid ?? 0) * ((x.rf ?? 0) + (x.ra ?? 0)); q.fsucc = (q.fsucc || 0) + (p.fsucc ?? 0); q.usucc = (q.usucc || 0) + (p.usucc ?? 0); q.mvpR = (q.mvpR || 0) + (p.mvp ?? 0); q.setups = (q.setups || 0) + (p.setups ?? 0); q.snip = (q.snip || 0) + (p.snip ?? 0); q.flashes = (q.flashes || 0) + (p.flashes ?? 0);
  q.utilN = (q.utilN || 0) + (p.utilN ?? 0); q.ck = (q.ck || 0) + (p.clutchK ?? 0);
  q.k2 += p.k2 ?? 0; q.entries += p.entries ?? 0; q.entryWins += p.entryWins ?? 0; q.clutch += p.clutch ?? 0; q.util += p.util ?? 0; q.flashed += p.flashed ?? 0; if (p.mapMvp) q.mapMvps++;
  q.games.push({ map: x.map, rf: x.rf, ra: x.ra, win: x.win, k: p.k, d: p.d, adr: p.adr, rating: p.rating });
  const rounds = (x.rf ?? 0) + (x.ra ?? 0);
  q.maps++; q.k += p.k ?? 0; q.d += p.d ?? 0; q.a += p.a ?? 0; q.adrSum += (p.adr ?? 0) * rounds; q.rounds += rounds;
  q.hsSum += (p.hs ?? 0) * (p.k ?? 0); q.k3 += p.k3 ?? 0; q.k4 += p.k4 ?? 0; q.k5 += p.k5 ?? 0; q.mvp += p.mvp ?? 0;
}
const r2 = x => Math.round(x * 100) / 100, r1 = x => Math.round(x * 10) / 10;
for (const [key, q] of Object.entries(ppl)) q.name = nowNick.get(q.id) || Object.entries(seen[key]).sort((a, b) => b[1] - a[1])[0][0];
return Object.values(ppl).map(q => ({ ...(q.id ? { id: q.id } : {}), name: q.name, country: q.country, maps: q.maps, k: q.k, d: q.d, a: q.a, kd: q.d ? r2(q.k / q.d) : null,
  adr: q.rounds ? r1(q.adrSum / q.rounds) : null, hs: q.k ? Math.round(q.hsSum / q.k) : null, kpr: q.rounds ? r2(q.k / q.rounds) : null,
  multi: q.k3 + q.k4 + q.k5, aces: q.k5, mvp: q.mvp, mapMvps: q.mapMvps, hltv: rate(q, q.rounds).rating, impact: rate(q, q.rounds).impact,
  ...ark({ ...q, adr: q.rounds ? q.adrSum / q.rounds : 0 }),
  entryPM: q.entryWins - (q.entries - q.entryWins), entries: q.entries, clutch: q.clutch, utilPR: q.rounds ? r1(q.util / q.rounds) : null, flashPR: q.rounds ? r2(q.flashed / q.rounds) : null,
  best: [...q.games].sort((a, b) => (b.rating ?? 0) - (a.rating ?? 0))[0] || null, games: q.games.map(g => g.rating), ...plus(q), ...seasonRole(q) }))
  .sort((a, b) => (b.rating ?? 0) - (a.rating ?? 0));
}
// role from the season's own maps (the FACEIT role rule: sniper share, opening duels, flashes, utility, clutch setups; 200+ rounds)
function seasonRole(q) {
  const R = q.rounds || 0; if (R < 200 || !q.k) return {};
  const snip = q.snip / q.k, z = { entry: (q.entries / R - 0.22) / 0.035, flash: ((q.flashes || 0) / R - 0.55) / 0.15, util: ((q.utilN || 0) / R - 0.5) / 0.12, clutch: ((q.setups || 0) / R - 0.055) / 0.012 };
  const sc = { entry: z.entry, support: (z.flash + z.util) / 2 - 0.5 * z.entry, lurker: z.clutch - 0.5 * z.entry };
  const top = Object.entries(sc).sort((a, b) => b[1] - a[1])[0], main = top[1] >= 0.5 ? top[0] : 'rifler';
  return { role: snip >= 0.25 ? 'AWPer' : snip >= 0.15 ? `hybrid AWP / ${main}` : main };
}
const smvpN = seriesMvpCounts(matches);
const players = seasonRows(maps).map(p => ({ ...p, seriesMvps: smvpN[p.name] || 0 }));
const r2 = x => Math.round(x * 100) / 100, r1 = x => Math.round(x * 10) / 10;
// past league seasons: 1NT's own league history (research/esea_1nt_history.json.gz, scripts/esea_1nt_history.mjs),
// box lines in cache order, rated like a PUG map (ARK + team-result credit); playoffs count in their season
const pastSeasons = (() => {
  let H; try { H = JSON.parse(zlib.gunzipSync(fs.readFileSync(path.join(ROOT, 'research', 'esea_1nt_history.json.gz')))); } catch { return {}; }
  const by = {};
  for (const m of H.matches || []) {
    const sm = /\bS(\d{2})\b/.exec(m.compName || ''); if (!sm || /Qualifier/i.test(m.compName)) continue;
    const sn = +sm[1]; if (sn >= SEASON) continue;
    for (const mp of m.maps || []) {
      const R = (mp.rf ?? 0) + (mp.ra ?? 0); if (!R || !(mp.us || []).length || !(mp.them || []).length) continue;
      const S = [mp.rf, mp.ra];
      const sides = [mp.us, mp.them].map((t, i) => t.filter(x => Array.isArray(x[2]) && x[2].length >= 26).map(([pid, name, q]) => ({ pid, name, ...lineFromCache(q, R, S[i]),
        hs: q[0] ? Math.round(q[23] / q[0] * 100) : 0, kd: q[6] ? r2(q[0] / q[6]) : null, utilN: q[4], clutch: (q[14] ?? 0) + (q[15] ?? 0) })));
      if (!sides[0].length || !sides[1].length) continue;
      const x = pugMap(sides, R, S, 0);
      (by[sn] ||= []).push({ map: mp.map, rf: mp.rf, ra: mp.ra, win: mp.rf > mp.ra, players: x.players.map(p => ({ ...p, country: p.country || countries[p.pid] || null })) });
    }
  }
  return Object.fromEntries(Object.entries(by).map(([sn, ms]) => [sn, seasonRows(ms)]));
})();
// ---- map log (1NT > MVP tracker and player charts): every official 1NT map, newest first ------------------
// Past seasons, cups and qualifiers from the history file (no "Normal Competitive" queue rooms: pugs never count), this
// season from its matches. Each map: score, the map MVP (best ARK Rating on 1NT's side, the same rule as the box scores) and
// every 1NT player's [name, ARKRWA, ARK Rating, rounds]. A series of 2+ maps carries its series MVP when series_mvp.mjs
// is on file (same rule the box scores use; Bo1 rows have none).
let seriesMvpFn = null;
try { seriesMvpFn = (await import('./series_mvp.mjs')).seriesMvp || null; } catch {}
const mapLog = (() => { try {
  let H; try { H = JSON.parse(zlib.gunzipSync(fs.readFileSync(path.join(ROOT, 'research', 'esea_1nt_history.json.gz')))); } catch { H = {}; }
  const nowNick = new Map((team?.members || []).map(m => [m.user_id, m.nickname]));
  const evOf = nm => { const sm = /\bS(\d{2})\b/.exec(nm || ''); const q = /Qualifier/i.test(nm || '');
    return { s: sm && !q && !/CCT|Liquid|Lockdown|Clash/i.test(nm) ? +sm[1] : null, po: /Playoff/i.test(nm || ''), ev: String(nm || '').replace(/\s*(?:[-|]\s*\d+)$/, '').replace(/^ESEA\s+/, '') }; };
  const pl = ps => ps.filter(p => p.rwa != null || p.rating != null).map(p => [p.name, p.rwa ?? null, p.rating ?? null, p.rounds ?? null]);
  const smvp = m => { if (!seriesMvpFn || (m.maps || []).filter(x => x.rf != null).length < 2) return null;
    try { const r = seriesMvpFn(m); return r ? { name: r.name, rwa: r.rwa ?? null, rating: r.rating ?? null, maps: r.maps ?? null } : null; } catch { return null; } };
  const out = [];
  for (const m of H.matches || []) {
    if (/^Normal/i.test(m.compName || '') || !(m.maps || []).length) continue;
    const e = evOf(m.compName); if (e.s != null && e.s >= SEASON) continue;
    const mm = { id: m.id, at: m.at, maps: [] };
    for (const mp of m.maps || []) {
      const R = (mp.rf ?? 0) + (mp.ra ?? 0); if (!R || !(mp.us || []).length || !(mp.them || []).length) continue;
      const S = [mp.rf, mp.ra];
      const sides = [mp.us, mp.them].map((t, i) => t.filter(x => Array.isArray(x[2]) && x[2].length >= 26).map(([pid, name, q]) => ({ pid, name: (i === 0 && nowNick.get(pid)) || name, ...lineFromCache(q, R, S[i]), rounds: R })));
      if (!sides[0].length || !sides[1].length) continue;
      const x = pugMap(sides, R, S, 0);
      mm.maps.push({ map: mp.map, rf: mp.rf, ra: mp.ra, win: mp.rf > mp.ra, players: x.players });
    }
    if (!mm.maps.length) continue;
    const w = mm.maps.filter(x => x.win).length, l = mm.maps.length - w;
    out.push({ id: m.id, at: m.at, s: e.s, ev: e.ev, po: e.po, bo: m.bo || 1, opp: m.opp?.name || null,
      res: m.winner ? (m.winner === 'us' ? 'W' : 'L') : (w > l ? 'W' : 'L'), smvp: smvp(mm),
      maps: mm.maps.map(x => ({ map: x.map, rf: x.rf, ra: x.ra, mvp: x.players.find(p => p.mapMvp)?.name || null, p: pl(x.players) })) });
  }
  for (const m of matches) {
    if (!m.result || !(m.maps || []).some(x => x.rf != null)) continue;
    out.push({ id: m.id, at: m.at, s: SEASON, ev: m.stage || null, po: /playoff/i.test(m.stage || '') || (m.best_of || 1) > 1, bo: m.best_of || 1,
      opp: m.opp?.name || null, res: m.result, smvp: m.smvp ? { name: m.smvp.name, rwa: m.smvp.rwa ?? null, rating: m.smvp.rating ?? null, maps: m.smvp.maps ?? null } : smvp(m),
      maps: m.maps.filter(x => x.rf != null).map(x => ({ map: x.map, rf: x.rf, ra: x.ra, mvp: x.mvp || (x.players || []).find(p => p.mapMvp)?.name || null, p: pl(x.players || []) })) });
  }
  return out.sort((a, b) => (b.at || 0) - (a.at || 0));
} catch (e) { console.log('mapLog:', e.message); return null; } })();
let streak = null;
for (const m of [...done].reverse()) { if (!streak) streak = { t: m.result, n: 1 }; else if (m.result === streak.t) streak.n++; else break; }
const next = matches.find(m => !m.result && m.status !== 'CANCELLED' && m.at && m.at > Date.now() - 3 * 3600e3) || null;
// the preview (and its frozen calibration line) moves on to the night's next match once this one has
// started: in a doubleheader the second match otherwise kicks off before it is ever previewed
const pvNext = next && Date.now() >= next.at && matches.find(m => !m.result && m.status !== 'CANCELLED' && m.at > Date.now() && m.at - next.at < 6 * 3600e3) || next;

// ---- match preview: the next opponent, and a map veto ------------------------------------------
// Map strength comes from the players, not the team, and from league maps alone (Noah, Nov 30 2026: nothing on 1NT reads
// pugs): each likely starter's league win rate on the map against his league win rate (the ESEA archive, seasons 53 on,
// plus this season's maps), a log-odds deviation shrunk by n/(n+K), averaged over each five (`leagueMapDevs` in
// scripts/esea_five.mjs). Map win chance = the match win chance moved by MAP_COEF x (our five's deviation - theirs); K and
// the coefficient are read from data/esea_game_research.json (official.map, scripts/research/esea_game_nov30/test_d.py).
// Held out on the map played the league-only splits tied the lifetime FACEIT ones they replace (t .82, ahead in Main) and
// neither beat no map term, so the coefficient is small and the edges are too (retest `esea_official_maps`). Bo1 veto
// (regular season): six alternating
// bans, the last map is played; every ban is a minimax (each side bans the map that leaves the decider
// best for it, assuming the other does the same), shown for both orders. Standing bans, if any, come from
// data/cs.json "fixedBans" (none by default: every ban is spent on the biggest advantage).
const POOL_DEFAULT = ['ancient', 'anubis', 'dust2', 'inferno', 'mirage', 'nuke', 'overpass'];
const MAPFIT = (() => { try { const m = JSON.parse(fs.readFileSync(path.join(ROOT, 'data', 'esea_game_research.json'), 'utf8')).official?.map; return m && m.K > 0 && m.coef_now >= 0 ? m : null; } catch { return null; } })();
const MAP_K = MAPFIT?.K ?? 50, MAP_COEF = MAPFIT?.coef_now ?? 0.105;
// one player's league map deviations: map -> { n, wr, dev } (dev in shrunk log-odds vs his league win rate)
let lmdMemo = null;
async function mapDevs(pid) {
  if (!lmdMemo) { try { lmdMemo = leagueMapDevs(playerElo().games || [], MAP_K); } catch (e) { console.log('league map splits:', e.message); lmdMemo = new Map(); } }
  return (pid && lmdMemo.get(pid)) || {};
}
function veto(pool, edge, weStart, fixedBans = []) {
  // returns the ban order and the decider; edge(m) > 0 favours 1NT
  const fixed = [...fixedBans].filter(m => pool.includes(m));
  const order = []; for (let i = 0; i < pool.length - 1; i++) order.push((i % 2 === 0) === weStart ? 'us' : 'them');
  const best = (left, turn, fx) => {   // value = edge of the decider under best play
    if (left.length === 1) return { v: edge(left[0]), seq: [] };
    const who = order[turn];
    if (who === 'us' && fx.length) { const m = fx[0]; const r = best(left.filter(x => x !== m), turn + 1, fx.slice(1)); return { v: r.v, seq: [{ by: 'us', map: m, fixed: true }, ...r.seq] }; }
    let out = null;
    for (const m of left) {
      if (who === 'them' && fx.includes(m)) continue;   // they won't spend a ban on a map 1NT bans anyway
      const r = best(left.filter(x => x !== m), turn + 1, fx);
      if (!out || (who === 'us' ? r.v > out.v : r.v < out.v)) out = { v: r.v, seq: [{ by: who, map: m }, ...r.seq] };
    }
    if (!out) { const m = left[0]; const r = best(left.slice(1), turn + 1, fx); out = { v: r.v, seq: [{ by: who, map: m }, ...r.seq] }; }
    return out;
  };
  const r = best(pool, 0, fixed);
  const decider = pool.find(m => !r.seq.some(x => x.map === m));
  return { weStart, bans: r.seq, decider, edge: Math.round(r.v * 10) / 10 };
}
// Bo3 (playoffs): ban, ban, pick, pick, then bans until one map is left (the decider); minimax on the series
// win chance with each map at its own win chance pm(m). Map 1 = the first pick, map 2 = the second, map 3 = decider.
const series3 = (a, b, c) => a * b + (a * (1 - b) + (1 - a) * b) * c;
// Series shrink (Noah's call, Nov 30 2026; scripts/research/esea_game_nov30/test_a2.py): compounding the map chance over a
// Bo3 runs hot at the top (held Main series said at 80%+ won 79% of 70), so the series logit is scaled by c, the fit on
// seasons 58-59 (data/esea_game_research.json temperature.bo3.c_now). The out-of-sample fits missed the gate in Main
// (t -0.34; every division t -2.36): retest `esea_series_shrink`.
const SERIES_T = (() => { try { const c = JSON.parse(fs.readFileSync(path.join(ROOT, 'data', 'esea_game_research.json'), 'utf8')).temperature?.bo3?.c_now; return c > 0.2 && c <= 1 ? c : 1; } catch { return 1; } })();
const seriesT = p => (p > 0 && p < 1 ? 1 / (1 + Math.exp(-SERIES_T * Math.log(p / (1 - p)))) : p);
// the same shrink on a score split: wins and losses rescaled to the new series chance
const scoreT = (sc, p) => { const q = seriesT(p), kw = p > 0 ? q / p : 1, kl = p < 1 ? (1 - q) / (1 - p) : 1; return { '2-0': sc['2-0'] * kw, '2-1': sc['2-1'] * kw, '1-2': sc['1-2'] * kl, '0-2': sc['0-2'] * kl }; };
function veto3(pool, pm, weStart, fixedBans = []) {
  const n = pool.length, acts = [];
  for (let i = 0; i < n - 1; i++) acts.push({ act: i === 2 || i === 3 ? 'pick' : 'ban', by: (i % 2 === 0) === weStart ? 'us' : 'them' });
  const best = (left, turn, fx, picks) => {
    if (left.length === 1) { const ps = [...picks.map(x => pm(x.map)), pm(left[0])]; return { v: ps.length >= 3 ? series3(ps[0], ps[1], ps[2]) : ps[ps.length - 1], seq: [] }; }
    const { act, by } = acts[turn];
    const go = m => { const r = best(left.filter(x => x !== m), turn + 1, act === 'ban' && by === 'us' && fx[0] === m ? fx.slice(1) : fx, act === 'pick' ? [...picks, { map: m, by }] : picks);
      return { v: r.v, seq: [{ act, by, map: m, ...(act === 'ban' && by === 'us' && fx[0] === m ? { fixed: true } : {}) }, ...r.seq] }; };
    if (act === 'ban' && by === 'us' && fx.length && left.includes(fx[0])) return go(fx[0]);
    let out = null;
    for (const m of left) { if (by === 'them' && act === 'ban' && fx.includes(m)) continue; const r = go(m); if (!out || (by === 'us' ? r.v > out.v : r.v < out.v)) out = r; }
    return out || go(left[0]);
  };
  const r = best(pool, 0, fixedBans.filter(m => pool.includes(m)), []);
  const decider = pool.find(m => !r.seq.some(x => x.map === m));
  const maps = [...r.seq.filter(x => x.act === 'pick').map(x => ({ map: x.map, by: x.by })), { map: decider, by: 'decider' }].map(x => ({ ...x, p: Math.round(pm(x.map) * 100) }));
  const [p1, p2, p3] = maps.map(x => pm(x.map));
  const score = { '2-0': p1 * p2, '2-1': (p1 * (1 - p2) + (1 - p1) * p2) * p3, '1-2': (p1 * (1 - p2) + (1 - p1) * p2) * (1 - p3), '0-2': (1 - p1) * (1 - p2) };
  return { weStart, seq: r.seq, decider, maps, p: r.v, score };
}
// ---- round spread: a CS2 map is a race to 13 (MR12), 12-12 goes to MR3 overtime (first to 4 of 6,
// repeated). race(q) gives, for a per-round win chance q, the chance of winning the map, the expected
// round differential and the most likely final score; spread() inverts it from a map win chance.
function race(q) {
  const memo = new Map(), dist = new Map();   // dist: "a-b" final score -> probability
  const add = (k, p) => dist.set(k, (dist.get(k) || 0) + p);
  // overtime: each MR3 period is first to 4 of 6; 3-3 starts another (geometric), scores +3 per tie
  const ot = (p0, base) => {
    let carry = p0;
    for (let n = 0; n < 6 && carry > 1e-9; n++) {
      const pa = []; // final score within a period
      const f = (a, b, pr) => { if (a === 4) return add(`${base + n * 3 + 4}-${base + n * 3 + b}`, pr * carry); if (b === 4) return add(`${base + n * 3 + a}-${base + n * 3 + 4}`, pr * carry); if (a === 3 && b === 3) { pa.push(pr); return; } f(a + 1, b, pr * q); f(a, b + 1, pr * (1 - q)); };
      f(0, 0, 1); carry *= pa.reduce((x, y) => x + y, 0);
    }
  };
  const go = (a, b, pr) => {
    if (pr < 1e-12) return;
    if (a === 13) return add(`13-${b}`, pr); if (b === 13) return add(`${a}-13`, pr);
    if (a === 12 && b === 12) return ot(pr, 12);
    const k = `${a},${b}`; memo.set(k, (memo.get(k) || 0) + pr);
  };
  // walk the regulation grid in order of rounds played, so each cell is complete before it moves on
  memo.set('0,0', 1);
  for (let t = 0; t < 24; t++) for (let a = 0; a <= t; a++) {
    const b = t - a, k = `${a},${b}`, pr = memo.get(k); if (!pr) continue; memo.delete(k);
    go(a + 1, b, pr * q); go(a, b + 1, pr * (1 - q));
  }
  return summarize(dist);
}
// map win chance, expected margin, most likely score and the line from a final-score distribution
function summarize(dist) {
  let pWin = 0, ed = 0, best = null;
  for (const [k, p] of dist) { const [a, b] = k.split('-').map(Number); if (a > b) pWin += p; ed += p * (a - b); if (!best || p > best[1]) best = [k, p]; }
  // most likely score on the favoured side
  let fav = null;
  for (const [k, p] of dist) { const [a, b] = k.split('-').map(Number); if ((a > b) === (pWin >= 0.5) && (!fav || p > fav[1])) fav = [k, p]; }
  // the line: the half-point hook where the favourite covers closest to 50% (like a market line)
  const diffs = [...dist].map(([k, p]) => { const [a, b] = k.split('-').map(Number); return [a - b, p]; });
  const side = ed >= 0 ? 1 : -1;
  let line = side * 0.5, cover = 0.5, gap = 1;
  for (let L = 0.5; L <= 13.5; L += 1) {
    const c = diffs.reduce((acc, [d, p]) => acc + (d * side > L ? p : 0), 0);
    if (Math.abs(c - 0.5) < gap) { gap = Math.abs(c - 0.5); line = side * L; cover = c; }
  }
  return { pWin, ed, score: fav?.[0] || best?.[0], line, cover, dist };
}
// the spread on streaky rounds (mixture(), below): scripts/esea_spread_research.py, 1,719 S58-S59 maps
// leave-one-day-out, beats coin-flip rounds on the exact margin (log score t -10.1 on round-share Elo, t -2.1
// on S59 FACEIT elo) and on cover at the old line (t -2.15; S59 elo t +0.67, n 154); coin-flip favourites
// covered their own line 56% of the time, the mixture's 52%. q shown = the median per-round chance.
function spread(pMap) {
  const { q0, parts } = mixture(pMap), dist = new Map();
  for (const [w, r] of parts) for (const [k, p] of r.dist) dist.set(k, (dist.get(k) || 0) + w * p);
  const r = summarize(dist);
  return { q: Math.round(q0 * 1000) / 1000, rounds: Math.round(r.ed * 10) / 10, line: r.line, cover: Math.round(r.cover * 100), score: r.score };
}
// ---- total rounds over/under: race() with the per-round chance varying map to map. Rounds are not coin
// flips at one q (economy streaks, form, side swings): logit(q) = logit(q0) + tau z, z ~ N(0, 1), on 9-point
// Gauss-Hermite. scripts/esea_totals_research.py, 1,719 S58-S59 league maps, leave-one-day-out: tau .55
// matches the league at every hook (over 20.5 pred 52.2% / actual 53.3%, OT 9.7% / 9.7%; flat coin-flip
// rounds give 16% OT) and beats the league's own empirical totals on MAE (t -6.95). A strength gap does not
// shorten maps: round-share Elo (t +3.99 log score vs no gap) and FACEIT elo (S59, t +1.49) both lose, so
// GAP is 0 and every match gets the same line; a map's own totals and each team's round-share spread fail too.
const TOTALS = { tau: 0.55, gap: 0 };
const GH9 = [[-4.512745863, 2.234584e-05], [-3.205429002, 2.789141e-03], [-2.076847979, 4.991640e-02], [-1.023255664, 2.440975e-01], [0, 4.063492e-01],
  [1.023255664, 2.440975e-01], [2.076847979, 4.991640e-02], [3.205429002, 2.789141e-03], [4.512745863, 2.234584e-05]];
const raceMemo = new Map();
const raceC = q => { const k = Math.round(q * 1e4) / 1e4; if (!raceMemo.has(k)) raceMemo.set(k, race(k)); return raceMemo.get(k); };
const lgt = p => Math.log(p / (1 - p)), sig = x => 1 / (1 + Math.exp(-x));
// q0 matched so the mixture keeps the map win chance; parts = [weight, race(q)] per Gauss-Hermite node
function mixture(pMap, tau = TOTALS.tau) {
  const clampQ = q => Math.min(0.97, Math.max(0.03, q));
  const mixAt = q0 => GH9.map(([z, w]) => [w, raceC(clampQ(sig(lgt(q0) + tau * z)))]);
  const p = Math.min(0.97, Math.max(0.03, pMap ?? 0.5));
  let lo = 0.05, hi = 0.95;
  for (let i = 0; i < 24; i++) { const m = (lo + hi) / 2; mixAt(m).reduce((a, [w, r]) => a + w * r.pWin, 0) < p ? (lo = m) : (hi = m); }
  return { q0: (lo + hi) / 2, parts: mixAt((lo + hi) / 2) };
}
function totals(pMap) {
  // the strength input, shrunk by GAP in log-odds
  const { parts } = mixture(sig(TOTALS.gap * lgt(Math.min(0.97, Math.max(0.03, pMap ?? 0.5)))));
  const tot = new Map();
  for (const [w, r] of parts) for (const [k, pr] of r.dist) { const [a, b] = k.split('-').map(Number); tot.set(a + b, (tot.get(a + b) || 0) + w * pr); }
  const over = L => [...tot].reduce((a, [t, pr]) => a + (t > L ? pr : 0), 0);
  // the line: the half-point hook where the over is closest to 50%
  let line = 20.5; for (let L = 13.5; L <= 30.5; L++) if (Math.abs(over(L) - 0.5) < Math.abs(over(line) - 0.5)) line = L;
  const ov = over(line), exp = [...tot].reduce((a, [t, pr]) => a + t * pr, 0);
  return { line, over: Math.round(ov * 100), under: 100 - Math.round(ov * 100), ot: Math.round(over(24.5) * 100), exp: Math.round(exp * 10) / 10 };
}
// role matchups: our five against theirs, same role first (AWPer, entry, support, lurker, rifler), the
// rest by talent order; edge = our stars minus theirs (exact)
const ROLE_ORDER = ['AWP', 'entry', 'support', 'lurker', 'rifler'];
function pairUp(ours, theirs) {
  const rl = r => (typeof r.role === 'string' ? r.role : r.role?.role) || 'rifler';
  const left = [...theirs], out = [];
  const take = (pred) => { const i = left.findIndex(pred); return i < 0 ? null : left.splice(i, 1)[0]; };
  const sorted = [...ours].sort((a, b) => ROLE_ORDER.findIndex(k => rl(a).includes(k)) - ROLE_ORDER.findIndex(k => rl(b).includes(k)));
  for (const u of sorted) out.push([u, take(t => ROLE_ORDER.find(k => rl(t).includes(k)) === ROLE_ORDER.find(k => rl(u).includes(k)))]);
  left.sort((a, b) => (b.talent?.exact ?? 0) - (a.talent?.exact ?? 0));
  for (const m of out) if (!m[1]) m[1] = left.shift() || null;
  const side = r => r && { name: r.nickname, country: r.country ?? null, role: rl(r), elo: r.elo ?? null, form: r.off?.ark ?? null, maps: r.off?.maps ?? null, plus: r.plus || {},
    rolePlus: r.rolePlus ?? null, mix: (typeof r.role === 'string' ? r.mix : r.role?.mix) || null };
  // the stat that matters for the role: AWP+ for AWPers, Entry+ for entries, Util+ for supports, Clutch+ for lurkers
  const key = r => (/AWP/.test(r) ? 'awpPlus' : /entry/.test(r) ? 'entryPlus' : /support/.test(r) ? 'utilPlus' : /lurker/.test(r) ? 'clutchPlus' : null);
  return out.map(([u, t]) => { const k = u && key(rl(u)), a = k && u.plus?.[k], b = k && t?.plus?.[k];
    return { us: side(u), them: side(t), edge: u?.talent && t?.talent ? Math.round((u.talent.exact - t.talent.exact) * 100) / 100 : null, eloEdge: u?.elo && t?.elo ? u.elo - t.elo : null,
      stat: k ? k.replace('Plus', '+').replace('awp', 'AWP').replace(/^./, c => c.toUpperCase()) : null, statUs: a ?? null, statThem: b ?? null, statEdge: a != null && b != null ? a - b : null }; });
}
// ESEA player Elo on round share (scripts/esea_standin_research.py, Nov 3 2026; the pro method of
// scripts/cs2_model.py ported to league maps): a team is the mean of the five who play, every map moves each
// player by K x (score - expected), score = .5 + (round share - .5) / span / 2, K = Kmin + (K - Kmin) e^(-maps/n0),
// new players start at their division's level - 100. Played forward over research/esea_matches.json.gz
// (S53-S59) and this season's cached maps. Held S58-S59 with FACEIT level of the five: log loss .6485 ->
// .6105 (t -9.3, n 1,860); S59 holdout t -4.3; on the page's own S59 inputs (n 154, leave-one-day-out)
// .588 -> .558. Blend: .75 x the elo/talent log-odds + 4.8 x the player Elo gap / 400.
// Stand-in term (C1) failed out of sample: the stand-in's own rating carries his cost.
let peloMemo = null;
function playerElo() {
  if (peloMemo) return peloMemo;
  let arch = null; try { arch = JSON.parse(zlib.gunzipSync(fs.readFileSync(path.join(ROOT, 'research', 'esea_matches.json.gz')))); } catch { arch = null; }
  const games = archiveGames(arch), seen = new Set(games.map(g => g.id));
  // this season's finished league maps from the run's cache (per-map player lines: [.., rf, ra, nick, id])
  const dr = PELO_DIV[String(myDiv || '').split(/\s+/)[0]] ?? 0;
  for (const m of allM) {
    if (m.status !== 'FINISHED' || seen.has(m.match_id)) continue;
    const L = rcache.P?.[m.match_id], A = m.teams?.faction1?.faction_id, B = m.teams?.faction2?.faction_id;
    if (!L || !L[A] || !L[B]) continue;
    const maps = [];
    for (let i = 0; i < Math.min(L[A].length, L[B].length); i++) {
      const la = L[A][i] || [], lb = L[B][i] || [];
      if (!la.length || !lb.length) continue;
      maps.push({ a: la.map(x => x[20]).filter(Boolean), b: lb.map(x => x[20]).filter(Boolean), s1: la[0][17], s2: la[0][18], map: rcache.MP?.[m.match_id]?.[i] ?? null });
    }
    if (maps.length) { seen.add(m.match_id); games.push({ id: m.match_id, at: m.started_at || m.finished_at || 0, season: SEASON, dr, t1: A, t2: B, maps }); }
  }
  const E = replayElo(games);
  peloMemo = { ...E, dr, games, hist: teamHistory(games) };
  return peloMemo;
}
// who a team is priced as: [[player id, weight]] (scripts/esea_five.mjs: same-season league maps, latest x3, top 7
// by share; a short season falls back to the 90-day count). at in seconds.
function teamWeights(tid, at) {
  try { const w = fiveWeights(playerElo().hist.get(tid) || [], at, SEASON); return w.sharp; } catch { return null; }
}
// a five's player Elo (players with no league maps start at the division level - 100)
// ids: player ids (equal weights) or [[id, weight]]
const asW = ids => ids.map(x => (Array.isArray(x) ? x : [x, 1 / ids.length]));
function fiveElo(ids, dr = null) {
  const P = playerElo(); if (!P.maps || !ids.length) return null;
  const ws = asW(ids), of = q => (P.r.has(q) ? P.r.get(q) : PELO.gap * (dr ?? P.dr) + PELO.muNew);
  return { elo: Math.round(wmean(ws, of)), exact: wmean(ws, of), each: Object.fromEntries(ws.map(([q, w]) => [q, { elo: Math.round(of(q)), maps: P.n.get(q) || 0, w }])) };
}
// The elo grade (form ARK over the last 100 maps, pugs included) left the win chance on Nov 30 2026 (Noah: nothing on 1NT reads
// pugs): the forward log scored the line with FACEIT elo alone at .6075 against .6068 with the grade (t .46, 111 matches;
// scripts/research/esea_game_nov30/test_d.py). It is still shown beside the fives.
const PREVIEW_W = { elo: 1, rating: 0, map: 0, matchup: 0 };
// ARKRWA (round win % added per round, scripts/esea_rwa_research.py, Nov 3 2026): ARK 2 weights + outcome credit,
// opponent-credited, division prior, career league maps; data/esea_rwa.json from the previous run's build step.
// Held S58-S59 match log loss .5972 vs player Elo .6205 (t -6.0) and ARK Rating .6532 (t -12.9), 2/2 seasons; on
// the page's S59 inputs (n 154, leave-one-day-out) elo/talent + ARKRWA .516 vs elo/talent + player Elo .558
// (t -1.7). Player Elo adds nothing beside it there (coef < 0), so ARKRWA replaces it in the blend.
// Those numbers price the five who played. Priced as the page has to (a predicted five) the held loss is .6216
// for ARKRWA and .6317 for player Elo (t -3.7); the expected five of scripts/esea_five.mjs gets back .009 of the gap.
// Nov 30 2026 (scripts/research/rwa_ark_nov30): the rating shrinks stat by stat with 32 opponent passes, and the gap is
// shrunk at the match by n / (n + unc), n = the lower of the two fives' mean rated rounds (held log loss .6021 to
// .5886, t -3.76). The slope is carried to the new gaps by ship.py and read from the ARKRWA file; 14.2 stands without it.
const RWA_UNC = ARKRWA?.unc > 0 ? ARKRWA.unc : 0;
const RWA_W = { a: 0.316, b: RWA_UNC && ARKRWA?.slope > 0 ? ARKRWA.slope : 14.2, unc: RWA_UNC };
const rwaUnc = (a, b) => { if (!RWA_UNC || !a || !b) return 1; const n = Math.min(a.n ?? 0, b.n ?? 0); return n / (n + RWA_UNC); };
function fiveRwa(ids, lift = 0) {
  if (!ARKRWA?.p || !ids.length) return null;
  const dflt = (ARKRWA.new ?? -3) + lift;   // no league maps: the division prior
  const ws = asW(ids), of = q => (ARKRWA.p[q] ? ARKRWA.p[q][0] : dflt);
  return { sum: wmean(ws, of) * 5, n: wmean(ws, q => ARKRWA.p[q]?.[1] ?? 0), known: ws.reduce((a, [q, w]) => a + (ARKRWA.p[q] ? w : 0), 0), each: Object.fromEntries(ws.map(([q, w]) => [q, { rwa: of(q), rounds: ARKRWA.p[q]?.[1] ?? 0, w }])) };
}
async function preview(nx) {
  if (!nx?.opp?.id) return null;
  const oid = nx.opp.id;
  const [ot, os] = await Promise.all([api(`/teams/${oid}`).catch(() => null), api(`/teams/${oid}/stats/cs2`).catch(() => null)]);
  // the map pool from a match room's veto, else the active-duty default
  let pool = null;
  for (const m of allM) { const e = m.voting?.map?.entities; if (e?.length) { pool = e.map(x => String(x.game_map_id || x.class_name || x.name || '').toLowerCase().replace(/^de_/, '')).filter(Boolean); break; } }
  if (!pool?.length) { const room = await api(`/matches/${nx.id}`).catch(() => null); const e = room?.voting?.map?.entities; if (e?.length) pool = e.map(x => String(x.game_map_id || x.class_name || x.name || '').toLowerCase().replace(/^de_/, '')); }
  pool = [...new Set(pool?.length ? pool : POOL_DEFAULT)];
  // their roster: level and elo now, and their S59 box-score lines (ARK Rating on the league baseline)
  const roster = [], oppOfficial = new Set(), oppIds = new Set((ot?.members || []).map(m => m.user_id));
  for (const mb of ot?.members || []) {
    const q = await api(`/players/${mb.user_id}`).catch(() => null);
    const rl = await rollingRole(mb.user_id, 60).catch(() => null);
    for (const x of rl?.ids || []) if (x.official) oppOfficial.add(x.id);
    roster.push({ id: mb.user_id, nickname: q?.nickname || mb.nickname, country: q?.country?.toLowerCase() || null, level: q?.games?.cs2?.skill_level ?? null, elo: q?.games?.cs2?.faceit_elo ?? null, role: rl?.role || null, mix: rl?.mix || null, roleMaps: rl?.maps ?? null, form: formARK(rl?.tot), formMaps: rl?.tot?.maps ?? 0, plus: plus(rl?.buckets?.official),
      rolePlus: rolePlus(rl?.role, plus(rl?.buckets?.official)), off: offLine(rl?.buckets?.official, rl?.role, q?.games?.cs2?.faceit_elo ?? null) });
  }
  const theirs = allM.filter(m => [m.teams?.faction1?.faction_id, m.teams?.faction2?.faction_id].includes(oid));
  const res = [], lines = {};
  for (const m of theirs.filter(m => m.status === 'FINISHED')) {
    const f = m.teams.faction1.faction_id === oid ? 'faction1' : 'faction2', o = f === 'faction1' ? 'faction2' : 'faction1';
    res.push({ at: (m.started_at || 0) * 1000, opp: m.teams[o]?.name || '?', result: m.results?.winner === f ? 'W' : 'L', score: [m.results?.score?.[f], m.results?.score?.[o]] });
    const st = await api(`/matches/${m.match_id}/stats`).catch(() => null);
    for (const r of st?.rounds || []) {
      const T = r.teams || [], me = T.find(t => t.team_id === oid), ot2 = T.find(t => t !== me); if (!me) continue;
      const R = (num(me.team_stats?.['Final Score']) || 0) + (num(ot2?.team_stats?.['Final Score']) || 0);
      res[res.length - 1].map = (r.round_stats?.Map || '').replace(/^de_/, ''); res[res.length - 1].rounds = [num(me.team_stats?.['Final Score']), num(ot2?.team_stats?.['Final Score'])];
      // team-result credit on this map, from both teams' box scores
      const sl = (t, rw) => (t?.players || []).map(p => { const x = p.player_stats || {}; return { k: num(x.Kills) || 0, d: num(x.Deaths) || 0, a: num(x.Assists) || 0,
        adr: num(x.ADR) || 0, k2: num(x['Double Kills']) || 0, k3: num(x['Triple Kills']) || 0, k4: num(x['Quadro Kills']) || 0, k5: num(x['Penta Kills']) || 0,
        entries: num(x['Entry Count']) || 0, entryWins: num(x['Entry Wins']) || 0, c11: num(x['1v1Wins']) || 0, c12: num(x['1v2Wins']) || 0,
        util: num(x['Utility Damage']) || 0, flashed: num(x['Enemies Flashed']) || 0, fsucc: num(x['Flash Successes']) || 0, usucc: num(x['Utility Successes']) || 0,
        mvp: num(x.MVPs) || 0, rounds: R, rw }; });
      const rfm = num(me.team_stats?.['Final Score']) || 0, ram = num(ot2?.team_stats?.['Final Score']) || 0;
      const cred = mapCredit(sl(me, rfm), sl(ot2, ram), R, rfm, ram);
      for (const [pi, p] of (me.players || []).entries()) {
        const s2 = p.player_stats || {}, q = (lines[p.nickname] ||= { name: p.nickname, maps: 0, k: 0, d: 0, a: 0, adrSum: 0, rounds: 0, k2: 0, k3: 0, k4: 0, k5: 0, entries: 0, entryWins: 0, c11: 0, c12: 0, util: 0, flashed: 0 });
        q.maps++; q.rounds += R; q.k += num(s2.Kills) || 0; q.d += num(s2.Deaths) || 0; q.a += num(s2.Assists) || 0; q.adrSum += (num(s2.ADR) || 0) * R;
        q.k2 += num(s2['Double Kills']) || 0; q.k3 += num(s2['Triple Kills']) || 0; q.k4 += num(s2['Quadro Kills']) || 0; q.k5 += num(s2['Penta Kills']) || 0;
        q.entries += num(s2['Entry Count']) || 0; q.entryWins += num(s2['Entry Wins']) || 0; q.c11 += num(s2['1v1Wins']) || 0; q.c12 += num(s2['1v2Wins']) || 0;
        q.util += num(s2['Utility Damage']) || 0; q.flashed += num(s2['Enemies Flashed']) || 0; q.rw = (q.rw || 0) + (num(me.team_stats?.['Final Score']) || 0);
        q.fsucc = (q.fsucc || 0) + (num(s2['Flash Successes']) || 0); q.usucc = (q.usucc || 0) + (num(s2['Utility Successes']) || 0); q.residR = (q.residR || 0) + (cred[pi] || 0) * R;
      }
    }
  }
  const watch0 = Object.values(lines).map(q => ({ name: q.name, maps: q.maps, kd: q.d ? Math.round(q.k / q.d * 100) / 100 : null, adr: q.rounds ? Math.round(q.adrSum / q.rounds * 10) / 10 : null,
    ...ark({ ...q, adr: q.rounds ? q.adrSum / q.rounds : 0 }) })).sort((a, b) => (b.rating ?? 0) - (a.rating ?? 0));
  const watch = watch0;
  // their map history: every official map in the cache (league, cups, qualifiers, 90 days) where 3+ of
  // their players shared a side: what they actually play, and how it goes
  const om = {}, apps = {};   // apps: member id -> weighted official maps played (last 30 days count double)
  for (const mid of oppOfficial) for (const mp of mcache[mid]?.maps || []) {
    const i = (mp.T || []).findIndex(t => t.filter(x => oppIds.has(x)).length >= 3); if (i < 0 || !mp.map || (mp.S || []).length < 2) continue;
    const wt = Date.now() - (mcache[mid].at || 0) < 30 * 864e5 ? 2 : 1;
    for (const x of mp.T[i]) if (oppIds.has(x)) apps[x] = (apps[x] || 0) + wt;
    const q = (om[mp.map] ||= { map: mp.map, w: 0, l: 0, rd: 0 }); mp.S[i] > mp.S[1 - i] ? q.w++ : q.l++; q.rd += mp.S[i] - mp.S[1 - i];
  }
  const oppMaps = Object.values(om).sort((a, b) => (b.w + b.l) - (a.w + a.l) || b.w - a.w);

  for (const r of roster) r.talent = grade({ form: r.form, formMaps: r.formMaps, elo: r.elo });
  const avg = a => { const v = a.filter(x => x != null); return v.length ? Math.round(v.reduce((x, y) => x + y, 0) / v.length) : null; };
  const top5 = r => avg([...r].sort((a, b) => (b.elo ?? 0) - (a.elo ?? 0)).slice(0, 5).map(x => x.elo));
  const ourElo = top5(prof.roster || []), theirElo = top5(roster);
  // win probability: FACEIT elo (top-5 average, 600-point elo formula) and team talent; the map and role
  // terms are shown but carry no weight (scripts/esea_research.py: the map term was worse than a coin flip
  // even on the map actually played, S58 and S59)
  const pElo = ourElo && theirElo ? pEloGap(ourElo - theirElo) : 0.5;
  // team talent: the mean star rating of each side's likely five (ours: the page's starting five;
  // theirs: whoever played their S59 maps, else their five highest-elo players). One star of the
  // five-man mean ~ 0.48 log-odds, about what 0.10 of team ARK Rating is worth.
  let cs = {}; try { cs = JSON.parse(fs.readFileSync(path.join(ROOT, 'data', 'cs.json'), 'utf8')); } catch {}
  // a one-match lineup (data/cs.json matchLineups, by match id) beats the regular starting five
  const ml = cs.matchLineups?.[nx.id];
  let five = (ml?.five || (cs.roster?.starters || []).map(x => (Array.isArray(x) ? x[0] : x))).map(x => talentBy[String(x).toLowerCase()]).filter(Boolean);
  // no match lineup and no starters on file: 1NT is priced like any other team, from who has played its league maps
  const atS = Math.floor((nx.at || Date.now()) / 1000);
  let usW = null;
  if (five.length < 4) {
    const own = new Map(Object.values(talentBy).filter(r => r?.id).map(r => [r.id, r]));
    usW = restrict(teamWeights(TEAM_ID, atS), new Set(own.keys()), 5);
    if (usW) five = usW.slice(0, 5).map(([q]) => own.get(q));
  }
  // their five: who actually plays their official maps (90 days, last 30 count double; this season's
  // box scores add 3 a map), not the FACEIT roster order; elo breaks ties and fills gaps
  for (const w of watch) { const r = roster.find(x => x.nickname.toLowerCase() === w.name.toLowerCase()); if (r) apps[r.id] = (apps[r.id] || 0) + 3 * (w.maps || 1); }
  for (const r of roster) r.apps = apps[r.id] || 0;
  const ranked = [...roster].sort((a, b) => b.apps - a.apps || (b.elo ?? 0) - (a.elo ?? 0));
  // priced as an expected five, not a hard top 5: this season's league maps (latest x3), top 7 by share, current
  // roster only (scripts/esea_five.mjs); a team short of season maps uses the counts above the same way
  const byId = new Map(roster.map(r => [r.id, r]));
  let theirW = restrict(teamWeights(oid, atS), new Set(byId.keys()), 5);
  if (!theirW) {
    const top = ranked.filter(r => r.apps > 0).slice(0, 7), tot = top.reduce((a, r) => a + r.apps, 0);
    theirW = top.length >= 5 ? top.map(r => [r.id, r.apps / tot]) : ranked.slice(0, 5).map((r, _, v) => [r.id, 1 / v.length]);
  }
  for (const [q, w] of theirW) byId.get(q).share = Math.round(w * 1000) / 1000;
  // the five shown (matchups, talent, map splits): the five heaviest
  const theirFive = theirW.slice(0, 5).map(([q]) => byId.get(q));
  // FACEIT elo of the side as priced (logged beside the roster top-5 the preview uses, for a later out-of-sample test)
  const wAvg = (ws, of) => { const v = ws.map(([q, w]) => [of(q), w]).filter(x => x[0] != null), t = v.reduce((a, x) => a + x[1], 0); return t ? Math.round(v.reduce((a, x) => a + x[0] * x[1], 0) / t) : null; };
  const usById = new Map(five.map(r => [r.id, r]));
  const ourElo5 = usW ? wAvg(usW, q => usById.get(q)?.elo ?? null) : avg(five.map(x => x.elo)), theirElo5 = wAvg(theirW, q => byId.get(q)?.elo ?? null);
  const tAvg = a => { const v = a.map(r => r.talent?.exact).filter(x => x != null); return v.length ? Math.round(v.reduce((x, y) => x + y, 0) / v.length * 100) / 100 : null; };
  const ourT = tAvg(five), theirT = tAvg(theirFive);
  const lg = p => Math.log(p / (1 - p)), ex = x => 1 / (1 + Math.exp(-x));
  // role matchups: the mean role-stat gap (plus points, 10 = one SD) across the paired roles, at a
  // third of the talent term's weight per SD since it overlaps it
  const mu = pairUp(five, theirFive.length >= 5 ? theirFive : [...new Set([...theirFive, ...roster])].slice(0, 5));
  // bench players in our five get the sub mark (data/cs.json roster subs)
  const subs = new Set((cs.roster?.subs || []).map(x => String(Array.isArray(x) ? x[0] : x).toLowerCase()));
  for (const m of mu) if (m.us) m.us.sub = subs.has(m.us.name.toLowerCase());
  const gaps = mu.map(m => m.statEdge).filter(x => x != null), muZ = gaps.length ? gaps.reduce((a, x) => a + x, 0) / gaps.length / 10 : null;
  // weights refit Oct 26 on S59 (elo .80 + talent .20: log loss .575 vs .595 for the old elo .25 / map .25 /
  // talent .35 / matchup .15 on team-level proxies, paired t -1.81); matchups untestable, overlap talent
  const parts = [{ k: 'elo', w: PREVIEW_W.elo, p: pElo }];
  if (ourT != null && theirT != null) parts.push({ k: 'rating', w: PREVIEW_W.rating, p: ex((ourT - theirT) * 0.48) });
  if (muZ != null) parts.push({ k: 'matchup', w: PREVIEW_W.matchup, p: ex(muZ * 0.3) });
  const W = parts.reduce((a, x) => a + x.w, 0) || 1, pFace = ex(parts.reduce((a, x) => a + x.w * lg(Math.min(0.97, Math.max(0.03, x.p))), 0) / W);
  // ESEA player Elo of the two fives (ours: the match lineup or starters; theirs: who plays their maps)
  let peUs = null, peThem = null;
  try { peUs = fiveElo(usW || five.map(r => r.id).filter(Boolean)); peThem = fiveElo(theirW); } catch (e) { console.log('player elo:', e.message); }
  const peGap = peUs && peThem && five.length >= 4 && theirFive.length >= 4 ? peUs.elo - peThem.elo : null;
  const pPelo = peGap != null ? ex(PELO.b * peGap / 400) : null;
  let rwUs = null, rwThem = null;
  try { rwUs = fiveRwa(usW || five.map(r => r.id).filter(Boolean)); rwThem = fiveRwa(theirW); } catch (e) { console.log('rwa:', e.message); }
  const rwGap = rwUs && rwThem && five.length >= 4 && theirFive.length >= 4 ? (rwUs.sum - rwThem.sum) / 100 * rwaUnc(rwUs, rwThem) : null;
  const pRwa = rwGap != null ? ex(RWA_W.b * rwGap) : null;
  const lf = lg(Math.min(0.97, Math.max(0.03, pFace)));
  const pAll = pRwa != null ? ex(RWA_W.a * lf + RWA_W.b * rwGap) : pPelo != null ? ex(PELO.a * lf + PELO.b * peGap / 400) : pFace;
  const wA = pRwa != null ? RWA_W.a : pPelo != null ? PELO.a : 1;
  // ---- maps: each five's league map deviations (see mapDevs), the map win chance around pAll
  const devsOf = async rs => Promise.all(rs.map(r => mapDevs(r.id)));
  const [dUs, dThem] = await Promise.all([devsOf(five), devsOf(theirFive)]);
  const side = (ds, m) => { const v = ds.map(d => d[m]).filter(Boolean);
    return { n: v.reduce((a, x) => a + x.n, 0), wr: v.length ? Math.round(v.reduce((a, x) => a + x.wr, 0) / v.length) : null, players: v.length,
      dev: ds.length ? ds.reduce((a, d) => a + (d[m]?.dev ?? 0), 0) / ds.length : 0 }; };
  const maps = pool.map(m => {
    const u = side(dUs, m), t = side(dThem, m), pm = ex(lg(Math.min(0.97, Math.max(0.03, pAll))) + MAP_COEF * (u.dev - t.dev));
    return { map: m, us: { n: u.n, wr: u.wr, dev: Math.round(u.dev * 100) / 100 }, them: { n: t.n, wr: t.wr, dev: Math.round(t.dev * 100) / 100 },
      edge: Math.round((pm - pAll) * 1000) / 10, p: Math.round(pm * 100) };
  }).sort((a, b) => b.edge - a.edge);
  const E = Object.fromEntries(maps.map(x => [x.map, x.edge]));
  const fixedBans = (Array.isArray(cs.fixedBans) ? cs.fixedBans : []).map(x => String(x).toLowerCase()).filter(m => pool.includes(m));
  const vetoes = [veto(pool, m => E[m] ?? 0, true, fixedBans), veto(pool, m => E[m] ?? 0, false, fixedBans)];
  const dec = maps.find(x => x.map === vetoes[0].decider), pMap = dec ? dec.p / 100 : pAll;
  // Bo3: the series chance over both pick orders (who bans first is not known in advance)
  const boN = matches.find(m => m.id === nx.id)?.best_of ?? 1;
  let ser = null;
  if (boN >= 3 && pool.length >= 5) {
    const pmOf = m => (maps.find(x => x.map === m)?.p ?? Math.round(pAll * 100)) / 100;
    const orders = [veto3(pool, pmOf, true, fixedBans), veto3(pool, pmOf, false, fixedBans)];
    for (const o of orders) for (const x of o.maps) { const sp = spread(pmOf(x.map)); x.score = sp.score; x.fav = sp.line >= 0 ? 'us' : 'them'; }   // each map's projected score
    for (const o of orders) { const ps = o.score['2-0'] + o.score['2-1']; o.score = scoreT(o.score, ps); o.p = seriesT(o.p); }   // the series shrink (SERIES_T)
    const avg = k => (orders[0].score[k] + orders[1].score[k]) / 2, sc = Object.fromEntries(['2-0', '2-1', '1-2', '0-2'].map(k => [k, Math.round(avg(k) * 100)]));
    const likely = Object.entries(sc).sort((x, y) => y[1] - x[1])[0][0];
    ser = { bo: boN, shrink: SERIES_T, p: (orders[0].p + orders[1].p) / 2, mapP: Math.round(pAll * 100), score: sc, likely, three: Math.round((avg('2-1') + avg('1-2')) * 100),
      maps: (avg('2-0') + avg('0-2')) * 2 + (avg('2-1') + avg('1-2')) * 3,
      orders: orders.map(o => ({ weStart: o.weStart, seq: o.seq, decider: o.decider, maps: o.maps, p: Math.round(o.p * 100) })) };
    ser.maps = Math.round(ser.maps * 100) / 100;
  }
  const sp = spread(pAll), tot = totals(pAll);
  // ---- game plan: plain notes from the numbers above (no round-level data here, see the demo probe)
  const plan = [];
  if (oppMaps.length) plan.push(`opp official maps (90 days): ${oppMaps.slice(0, 4).map(m => `${m.map} ${m.w}-${m.l}`).join(', ')}.`);
  const byRole = (rs, rl) => rs.filter(r => (typeof r.role === 'string' ? r.role : r.role?.role || '').includes(rl));
  const nm = r => r.nickname, tg = r => (r.elo ? r.elo + ' elo' : '—');
  const ourAwp = byRole(five, 'AWP')[0], theirAwp = byRole(theirFive, 'AWP')[0] || byRole(roster, 'AWP')[0];
  if (ourAwp && theirAwp) plan.push(`AWP: ${nm(ourAwp)} (${tg(ourAwp)}) vs ${nm(theirAwp)} (${tg(theirAwp)}); ${(ourAwp.elo ?? 0) >= (theirAwp.elo ?? 0) ? 'edge 1NT: take long fights' : 'edge opp: no dry peeks, flash or trade'}.`);
  else if (theirAwp) plan.push(`opp AWP: ${nm(theirAwp)} (${tg(theirAwp)}).`);
  const theirStar = [...(theirFive.length ? theirFive : roster)].sort((a, b) => (b.elo ?? 0) - (a.elo ?? 0))[0];
  if (theirStar) plan.push(`opp top elo: ${nm(theirStar)} (${tg(theirStar)}, ${typeof theirStar.role === 'string' ? theirStar.role : 'rifler'}${theirStar.off?.ark != null ? `, ${theirStar.off.ark.toFixed(2)} ARK on ${theirStar.off.maps} official maps` : ''}); stack/util that position.`);
  const theirEntry = byRole(theirFive.length ? theirFive : roster, 'entry')[0];
  if (theirEntry) plan.push(`opp entry: ${nm(theirEntry)}; CT: play for the trade, no free opening kill.`);
  { const a = top5(five), b = top5(theirFive.length ? theirFive : roster); if (a && b) plan.push(`FACEIT elo: 1NT five ${a} vs opp ${b} (Δ ${a >= b ? '+' : ''}${a - b}).`); }
  const ourBans = vetoes[0].bans.filter(b => b.by === 'us').map(b => b.map);
  plan.push(`veto: ban ${ourBans.join(', ')}; likely decider ${vetoes[0].decider} (1NT ${maps.find(m => m.map === vetoes[0].decider)?.p}%, ${maps[0].map} is the biggest edge at ${maps[0].edge >= 0 ? '+' : ''}${maps[0].edge}).`);
  if (res.length) { const rd = res.reduce((a, r) => a + ((r.rounds?.[0] ?? 0) - (r.rounds?.[1] ?? 0)), 0); plan.push(`opp S${SEASON}: ${res.filter(r => r.result === 'W').length}-${res.filter(r => r.result === 'L').length}, ${rd >= 0 ? '+' : ''}${rd} rounds.`); }
  const ts = os?.lifetime || {};
  const room = matches.find(m => m.id === nx.id);
  return { id: nx.id, at: nx.at, url: nx.url, bestOf: room?.best_of ?? 1, stage: room?.stage || null, opp: { ...nx.opp, prank: standings[oid]?.power ?? null, avatar: ot?.avatar || nx.opp.avatar, matches: n(pick(ts, 'Matches')), winRate: n(pick(ts, 'Win Rate %')),
      streak: standings[oid]?.streak ?? null, points: standings[oid]?.points ?? null, roster, elo: theirElo, elo5: theirElo5, results: res.sort((a, b) => b.at - a.at), watch },
    us: { elo: ourElo, elo5: ourElo5, prank: standings[TEAM_ID]?.power ?? null, rank: standings[TEAM_ID]?.rank ?? null, tied: standings[TEAM_ID]?.tied ?? false, rec: standings[TEAM_ID] ? `${standings[TEAM_ID].w}-${standings[TEAM_ID].l}` : null },
    pool, fixedBans, maps, vetoes, p: { elo: Math.round(pElo * 100), map: Math.round(pMap * 100), pelo: pPelo != null ? Math.round(pPelo * 100) : null, rwa: pRwa != null ? Math.round(pRwa * 100) : null, rating: parts.find(x => x.k === 'rating') ? Math.round(parts.find(x => x.k === 'rating').p * 100) : null, matchup: parts.find(x => x.k === 'matchup') ? Math.round(parts.find(x => x.k === 'matchup').p * 100) : null, win: Math.round((ser ? ser.p : pAll) * 100), ...(ser ? { mapWin: ser.mapP } : {}) },
    series: ser,
    w: { ...Object.fromEntries(Object.entries(PREVIEW_W).map(([k, v]) => [k, Math.round(v * 100 * wA)])), pelo: pRwa == null && pPelo != null ? 100 : 0, rwa: pRwa != null ? 100 : 0 },
    rwa: rwGap != null ? { us: Math.round(rwUs.sum * 10) / 10, them: Math.round(rwThem.sum * 10) / 10, five: five.map(r => [r.nickname, rwUs.each[r.id]?.rwa ?? null, rwUs.each[r.id]?.rounds ?? 0]),
      theirFive: theirW.map(([q, w]) => [byId.get(q).nickname, rwThem.each[q]?.rwa ?? null, rwThem.each[q]?.rounds ?? 0, Math.round(w * 1000) / 1000]) } : null,
    pelo: peGap != null ? { us: peUs.elo, them: peThem.elo, gap: peGap, five: five.map(r => [r.nickname, peUs.each[r.id]?.elo ?? null, peUs.each[r.id]?.maps ?? 0]),
      theirFive: theirW.map(([q, w]) => [byId.get(q).nickname, peThem.each[q]?.elo ?? null, peThem.each[q]?.maps ?? 0, Math.round(w * 1000) / 1000]) } : null,
    lineupNote: ml?.note || null, plan, oppMaps, matchups: mu, talent: { us: ourT, them: theirT, five: five.map(r => r.nickname), theirFive: theirFive.map(r => r.nickname) }, spread: sp, total: tot, mapK: MAP_K, mapCoef: MAP_COEF, fiveV: FIVE_V };
}

// ---- all-time with 1NT: every player's maps for the team -------------------------------------
// Each player's FACEIT match stats name the team they played for ("Team": "1NT"), so a player's
// maps for 1NT are his stats filtered to that team. Totals are cached in data/esea.json and only
// newer matches are fetched on later runs (the first run walks back up to 1,500 maps per player).
// a player's 1NT events: ESEA seasons as "S58", other cups by name, newest season first
function events(comps) {
  const seasons = new Set(), other = new Set();
  for (const cid of Object.keys(comps || {})) {
    const nm = COMP_NAMES.get(cid); if (!nm) continue;
    const sn = /(?:^|\b)S(?:eason\s*)?(\d{2,3})\b/i.exec(nm);
    if (sn && !/CCT|Liquid|Lockdown|Clash/i.test(nm)) seasons.add(+sn[1]); else if (!/^normal/i.test(nm)) other.add(nm.replace(/\s*[-|]\s*\d+$/, ''));
  }
  return { seasons: [...seasons].sort((a, b) => b - a), other: [...other] };
}
async function allTime() {
  const cache = prev.allTime?.cache || {};
  const tname = team?.name || '1NT';
  let cs = {}; try { cs = JSON.parse(fs.readFileSync(path.join(ROOT, 'data', 'cs.json'), 'utf8')); } catch {}
  const who = new Map((team?.members || []).map(m => [m.user_id, m.nickname]));
  for (const x of [...(cs.roster?.starters || []), ...(cs.roster?.subs || [])]) {
    const nk = Array.isArray(x) ? x[0] : x;
    if ([...who.values()].some(v => v.toLowerCase() === String(nk).toLowerCase())) continue;
    const q = await api(`/players?nickname=${encodeURIComponent(nk)}`).catch(() => null);
    if (q?.player_id) who.set(q.player_id, q.nickname);
  }
  for (const [pid, nick] of who) {
    const c = (cache[pid] ||= { nick, last: 0, seen: [], t: { maps: 0, w: 0, l: 0, k: 0, d: 0, a: 0, rounds: 0, dmg: 0, hsK: 0, k2: 0, k3: 0, k4: 0, k5: 0, mvp: 0, first: null } });
    c.nick = nick; c.t.comps ||= {};
    let to = null, unit = 1, newest = c.last;
    for (let req = 0; req < (c.last ? 3 : 15); req++) {
      const j = await api(`/players/${pid}/games/cs2/stats?limit=100${to ? `&to=${Math.floor(to / unit)}` : ''}`).catch(() => null);
      const got = (j?.items || []).map(i => i.stats || {});
      if (!got.length && to && unit === 1) { unit = 1000; continue; }
      let done = false;
      for (const st of got) {
        const at = n(st['Match Finished At']) || 0, key = st['Match Id'] + '/' + st['Match Round'];
        if (at <= c.last) { done = true; break; }
        newest = Math.max(newest, at);
        if (String(st.Team || '') !== tname || c.seen.includes(key)) continue;
        const R = n(st.Rounds) || 0; if (!R) continue;
        const t = c.t, k = n(st.Kills) || 0;
        t.maps++; String(st.Result) === '1' ? t.w++ : t.l++; t.k += k; t.d += n(st.Deaths) || 0; t.a += n(st.Assists) || 0; t.rounds += R;
        t.dmg += n(st.Damage) ?? (n(st.ADR) || 0) * R; t.hsK += n(st.Headshots) ?? Math.round((n(st['Headshots %']) || 0) * k / 100);
        t.k2 += n(st['Double Kills']) || 0; t.k3 += n(st['Triple Kills']) || 0; t.k4 += n(st['Quadro Kills']) || 0; t.k5 += n(st['Penta Kills']) || 0; t.mvp += n(st.MVPs) || 0;
        t.first = Math.min(t.first ?? at, at); t.lastAt = Math.max(t.lastAt ?? at, at); c.seen.push(key);
        const cid = st['Competition Id']; if (cid) t.comps[cid] = (t.comps[cid] || 0) + 1;
      }
      const oldest = Math.min(...got.map(x => n(x['Match Finished At']) || Infinity));
      if (done || got.length < 50 || !isFinite(oldest)) break;
      to = oldest - 1;
    }
    c.last = newest; c.seen = c.seen.slice(-60);   // only the newest keys are needed to skip repeats
  }
  const rows = Object.entries(cache).filter(([, c]) => c.t.maps).map(([pid, c]) => { const t = c.t; return {
    name: c.nick, country: countries[pid] || null, maps: t.maps, w: t.w, l: t.l, winRate: Math.round(t.w / t.maps * 100),
    k: t.k, d: t.d, kd: t.d ? Math.round(t.k / t.d * 100) / 100 : null, kpr: Math.round(t.k / t.rounds * 100) / 100,
    adr: Math.round(t.dmg / t.rounds * 10) / 10, hs: t.k ? Math.round(t.hsK / t.k * 100) : null, multi: t.k3 + t.k4 + t.k5, aces: t.k5,
    hltv: rate(t, t.rounds).rating, since: t.first, lastAt: t.lastAt ?? null, events: events(t.comps) }; }).sort((a, b) => b.maps - a.maps);
  return { team: tname, rows, cache };
}
// countries for everyone on the team page (roster, all-time), same cache as the box scores
for (const m of team?.members || []) if (!(m.user_id in countries)) countries[m.user_id] = (await api(`/players/${m.user_id}`).catch(() => null))?.country?.toLowerCase() || null;
const allT = await allTime().catch(e => (console.log('all-time:', e.message), null));

// ---- talent: 1-5 stars (halves) per player, on the same rolling window as form ARK -------------
// 3 stars = an average player in our league's matches; one star = one standard deviation. A weighted
// mean of z-scores: form ARK over the last 100 maps in 90 days (.70 x maps/(maps+20), sd 0.12) and
// current FACEIT elo (.30, (elo-2400)/350). Rounded to the half star; the exact value rides along.
const formARK = tot => (tot?.rounds ? ark({ ...residOf(tot), adr: tot.adrSum / tot.rounds })?.rating ?? null : null);
function grade({ form, formMaps, elo }) {
  const parts = [];
  if (form != null) parts.push([0.70 * formMaps / (formMaps + 20), (form - 1) / 0.12]);
  if (elo != null) parts.push([0.30, (elo - 2400) / 350]);
  const W = parts.reduce((a, [w]) => a + w, 0); if (!W) return null;
  const st = Math.max(1, Math.min(5, 3 + parts.reduce((a, [w, z]) => a + w * z, 0) / W));
  return { exact: Math.round(st * 100) / 100, stars: Math.round(st * 2) / 2 };
}
// the official maps alone (league, cups and qualifiers under a team name; no pugs, no scrims) as one line: the stat line,
// and Role+ on it. Every 1NT table and the caster hub read only this.
const offLine = (q, role) => { const b = bucketLine(q); return b ? { ...b, rolePlus: rolePlus(role, b) } : null; };
// a rolling bucket as a stat line for the tables (All / Official / PUGs / Scrims)
const bucketLine = q => (q?.maps ? { maps: q.maps, ark: formARK(q), kd: q.d ? Math.round(q.k / q.d * 100) / 100 : null, kpr: Math.round(q.k / q.rounds * 100) / 100,
  adr: Math.round(q.adrSum / q.rounds * 10) / 10, entryPM: q.entryWins - (q.entries - q.entryWins), clutch: q.c11 + q.c12, multi: q.k3 + q.k4 + q.k5,
  udr: Math.round(q.util / q.rounds * 10) / 10, fpr: Math.round(q.flashed / q.rounds * 100) / 100, ...plus(q) } : null);
const OFFICIAL = new Map();   // match id -> official? (from every 1NT player's rolling list)
for (const r of prof.roster || []) {
  const tot = r.role?.tot, bk = r.role?.buckets, t20 = r.role?.tot20;
  for (const x of r.role?.ids || []) OFFICIAL.set(x.id, x.official);
  if (r.role) { delete r.role.tot; delete r.role.buckets; delete r.role.tot20; delete r.role.ids; if (!r.role.role) r.role = null; }   // no official sample: no role
  // form trend: ARK over the last 20 maps vs the last 100 (hot/cold at +/-0.08)
  const a20 = formARK(t20), a100 = formARK(tot);
  r.trend = a20 != null && a100 != null && t20.maps >= 10 ? { last20: a20, last100: a100, delta: Math.round((a20 - a100) * 100) / 100, flag: a20 - a100 >= 0.08 ? 'hot' : a20 - a100 <= -0.08 ? 'cold' : null } : null;
  r.form = formARK(tot); r.formMaps = tot?.maps ?? 0;   // the win model's grade input only (its switch to official maps is a retest); never shown
  r.talent = grade({ form: r.form, formMaps: r.formMaps, elo: r.elo });
  r.rolling = { official: bucketLine(bk?.official) };
  r.plus = plus(bk?.official);
  r.rolePlus = rolePlus(r.role?.role, r.plus);
  r.off = offLine(bk?.official, r.role?.role, r.elo);
}
if ((prof.roster || []).length && !prof.roster.some(r => r.rolling.official)) console.log('WARNING: no 1NT player has an official map in the rolling window (FACEIT /games/cs2/stats came back empty?)');
const talentBy = Object.fromEntries((prof.roster || []).map(r => [r.nickname.toLowerCase(), r]));

// ---- lineup combos: every cached map (90 days) where 4+ 1NT members shared a side, grouped by the
// members on it (five-man groups and pairs), official and scrim separately; stand-ins aren't named
function combos() {
  const nick = new Map((prof.roster || []).map(r => [r.id, r.nickname]));
  const out = { official: { fives: {}, pairs: {} }, scrim: { fives: {}, pairs: {} } };
  for (const [mid, m] of Object.entries(mcache)) {
    const kind = OFFICIAL.has(mid) ? (OFFICIAL.get(mid) ? 'official' : 'scrim') : null; if (!kind) continue;
    for (const mp of m.maps || []) {
      const T = mp.T || [], S = mp.S || [];
      const i = T.findIndex(t => t.filter(x => MEMBER_IDS.has(x)).length >= 4); if (i < 0 || S.length < 2) continue;
      if (kind === 'scrim' && T[i].filter(x => MEMBER_IDS.has(x)).length < 5) continue;
      const names = T[i].filter(x => MEMBER_IDS.has(x)).map(x => nick.get(x) || '?').sort((a, b) => a.localeCompare(b));
      const win = S[i] > S[1 - i], rd = S[i] - S[1 - i], g = out[kind];
      const add = (o, key) => { const q = (o[key] ||= { key, maps: 0, w: 0, l: 0, rd: 0 }); q.maps++; win ? q.w++ : q.l++; q.rd += rd; };
      add(g.fives, names.join(' · ') + (names.length < 5 ? ' + stand-in' : ''));
      for (let a = 0; a < names.length; a++) for (let b = a + 1; b < names.length; b++) add(g.pairs, names[a] + ' + ' + names[b]);
    }
  }
  const fin = (o, min) => Object.values(o).filter(q => q.maps >= min).map(q => ({ ...q, winRate: Math.round(q.w / q.maps * 100) })).sort((a, b) => b.maps - a.maps || b.winRate - a.winRate);
  return { official: { fives: fin(out.official.fives, 1).slice(0, 8), pairs: fin(out.official.pairs, 4).sort((a, b) => b.winRate - a.winRate || b.maps - a.maps).slice(0, 12) },
    scrim: { fives: fin(out.scrim.fives, 2).slice(0, 8), pairs: fin(out.scrim.pairs, 8).sort((a, b) => b.winRate - a.winRate || b.maps - a.maps).slice(0, 12) } };
}
const combo = (() => { try { return combos(); } catch (e) { console.log('combos:', e.message); return null; } })();

const prev_ = await preview(pvNext).catch(e => (console.log('preview:', e.message), null));
// opponents' FACEIT avatars, kept as same-origin copies (the FACEIT CDN sends no CORS header, so a GFX canvas
// can't draw them from there; esea.html finds each by the avatar's file name): the current opponent (fanGFX /
// teamGFX) and every opponent this season (box score GFX); files from other seasons are dropped
const OPP_DIR = path.join(ROOT, 'static', 'img', '1nt', 'opp');
await (async () => {
  const keep = new Set();
  fs.mkdirSync(OPP_DIR, { recursive: true });
  for (const src of [prev_?.opp?.avatar, ...matches.map(m => m.opp?.avatar)]) {
    const id = src && (src.match(/([0-9a-f-]{36})\.(jpe?g|png)$/i) || [])[0]; if (!id || keep.has(id)) continue;
    keep.add(id);
    if (!fs.existsSync(path.join(OPP_DIR, id))) try {
      const r = await fetch(src); if (!r.ok) throw new Error(`avatar ${r.status}`);
      const b = Buffer.from(await r.arrayBuffer()); if (b.length > 1.5e6) throw new Error('avatar over 1.5 MB');
      fs.writeFileSync(path.join(OPP_DIR, id), b);
    } catch (e) { console.log('opp logo:', id, e.message); }
  }
  for (const f of fs.readdirSync(OPP_DIR)) if (!keep.has(f)) fs.rmSync(path.join(OPP_DIR, f));
})().catch(e => console.log('opp logo:', e.message));
for (const r of allT?.rows || []) if (!r.country) { const id = Object.keys(allT.cache).find(k => allT.cache[k].nick === r.name); if (id && !(id in countries)) countries[id] = (await api(`/players/${id}`).catch(() => null))?.country?.toLowerCase() || null; r.country = countries[id] || null; }

// ---- lineup: FACEIT team membership changes, detected run to run --------------------------------
const members = (team?.members || []).map(m => ({ id: m.user_id, nick: m.nickname }));
const memberLog = [...(prev.memberLog || [])];
if (prev.members) {
  const was = new Set(prev.members.map(m => m.id)), now = new Set(members.map(m => m.id));
  for (const m of members) if (!was.has(m.id)) memberLog.push({ at: Date.now(), nick: m.nick, change: 'joined the FACEIT team' });
  for (const m of prev.members) if (!now.has(m.id)) memberLog.push({ at: Date.now(), nick: m.nick, change: 'left the FACEIT team' });
}

// ---- what the season is worth, and where 1NT stands ------------------------------------------
// FACEIT's NA rules (S58 playoff schedule and move-up article; S59 prize breakdown): each Main group
// (A/B) sends its top 48 to a Bo3 double-elimination playoff; the top 4 move up to Advanced and the top
// 2 (upper- and lower-bracket winners) go to the Season Finals, a 16-team bracket for prize money and
// ECL wildcard invites. Fewer than 4 wins drops a team's group status. Odds: 1NT's remaining regular-
// season matches as coin flips weighted by its record so far (shrunk toward .500 by 7 games of .500),
// against a cut line projected from every team in the group finishing at .500 from here.
// regular-season matches: data/cs.json "eseaRegSeason" ({"60": 16}) when set, else the most any team in the group has
// listed (FACEIT only lists the scheduled ones), at least 14 (S57: 5-9, S58: 8-6, S59: 14)
const REG_SEASON = (() => {
  const set = +((csCfg.eseaRegSeason || {})[SEASON] || 0); if (set) return set;
  const per = {};
  for (const m of allM) if (regular.has(m.competition_id)) for (const f of [m.teams?.faction1, m.teams?.faction2]) if (f?.faction_id && f.faction_id !== 'bye') per[f.faction_id] = (per[f.faction_id] || 0) + 1;
  return Math.max(14, ...Object.values(per));
})();
const FORMAT = { playoffSpots: 48 * Math.max(1, regular.size), perGroup: 48, groups: regular.size, safeWins: 4, promote: 4, finals: 2, regSeason: REG_SEASON,
  prizes: [['1st', 15000], ['2nd', 7500], ['3rd–4th', 2000], ['5th–8th', 1000], ['9th–12th', 500], ['13th–16th', 250]],
  // FACEIT support articles: the ids don't follow the season number, so a new season's links are set here by hand
  sources: ['https://support.faceit.com/hc/en-us/articles/29496103330076-ESEA-League-Season-59-Prize-Breakdown',
    'https://support.faceit.com/hc/en-us/articles/19451574692508-How-does-the-move-up-and-move-down-process-work-in-Season-58'] };
const safe = f => { try { return f(); } catch (e) { console.log(`${f.name}:`, e.message); return null; } };
const eloOf = Object.fromEntries((RANKINGS?.teams || []).filter(r => r.elo).map(r => [r.id, r.elo]));
function stakes() {
  const me = standings[TEAM_ID]; if (!me) return null;
  const grp = Object.values(standings).filter(x => x.board === me.board);
  const w = me.w ?? 0, played = me.played ?? (w + (me.l ?? 0)), rem = Math.max(0, REG_SEASON - played);
  const proj = grp.map(x => (x.w ?? 0) + Math.max(0, REG_SEASON - (x.played ?? 0)) * 0.5).sort((a, b) => b - a);
  const cut = proj[Math.min(FORMAT.playoffSpots, proj.length) - 1] ?? null;
  // 1NT's chance per remaining match: its mean elo win chance against the group (see simulate), else the
  // record shrunk toward .500 by 7 games
  const others = Object.entries(standings).filter(([id, x]) => x.board === me.board && id !== TEAM_ID && eloOf[id]).map(([id]) => eloOf[id]), myElo = eloOf[TEAM_ID];
  const p = myElo && others.length ? others.reduce((a, e) => a + pEloGap(myElo - e), 0) / others.length : (w + 3.5) / (played + 7);
  const C = (n, k) => { let r = 1; for (let i = 1; i <= k; i++) r = r * (n - k + i) / i; return r; };
  // locked in once fewer than playoffSpots other teams can still reach 1NT's wins; out once that many are already past its max
  const rivals = grp.filter(x => x !== me), maxW = x => (x.w ?? 0) + Math.max(0, REG_SEASON - (x.played ?? 0));
  const lockIn = rivals.filter(x => maxW(x) >= w).length < FORMAT.playoffSpots, lockOut = rivals.filter(x => (x.w ?? 0) > w + rem).length >= FORMAT.playoffSpots;
  const pct = (x, sure, dead) => (sure ? 100 : dead ? 0 : Math.min(99, Math.max(1, Math.round(x * 100))));
  const atLeast = t => { let s = 0; for (let k = Math.max(0, Math.ceil(t - w)); k <= rem; k++) s += C(rem, k) * p ** k * (1 - p) ** (rem - k); return Math.min(1, s); };
  return { group: me.board, teams: grp.length, rank: me.rank, tied: me.tied, w, l: me.l ?? 0, remaining: rem, pace: Math.round((w + rem * p) * 10) / 10,
    // shown as 99% / 1% until it's actually locked in or out
    cutWins: cut == null ? null : Math.ceil(cut), pSafe: pct(atLeast(FORMAT.safeWins), w >= FORMAT.safeWins, w + rem < FORMAT.safeWins),
    pPlayoffs: cut == null ? null : pct(atLeast(Math.ceil(cut)), lockIn, lockOut || w + rem < Math.ceil(cut)),
    inPlayoffs: me.rank <= FORMAT.playoffSpots, winsToSafe: Math.max(0, FORMAT.safeWins - w) };
}
// ---- season simulation: the rest of the regular season, 10,000 times ---------------------------
// Scheduled matches are played head to head at the elo win chance (pEloGap of the two teams' FACEIT elo,
// one result for both teams); a team's matches not on the schedule yet are at its mean chance against
// the rest of the group. Teams without an elo fall back on their record shrunk toward .500 by 7 games.
// (scripts/esea_research.py, S59: elo log loss .586 per match vs .661 for the shrunk record.) Teams are
// ranked by wins, ties broken at random. Gives 1NT's seed distribution, playoff (top 48) / top 16 / top 4
// odds and the wins the 48th seed ends on.
function simulate(N = 10000) {
  const me = standings[TEAM_ID]; if (!me) return null;
  const grp = Object.entries(standings).filter(([, x]) => x.board === me.board).map(([id, x]) => {
    const w = x.w ?? 0, pl = x.played ?? (w + (x.l ?? 0)); return { id, w, rem: Math.max(0, REG_SEASON - pl), p: (w + 3.5) / (pl + 7), elo: eloOf[id] || null }; });
  const idx = Object.fromEntries(grp.map((t, i) => [t.id, i]));
  const withElo = grp.filter(t => t.elo);
  for (const t of grp) if (t.elo && withElo.length > 1) t.p = withElo.reduce((a, o) => a + (o === t ? 0 : pEloGap(t.elo - o.elo)), 0) / (withElo.length - 1);
  // scheduled, unplayed regular-season matches inside the group
  const sched = [], seenS = new Set();
  for (const m of allM) {
    if (seenS.has(m.match_id) || !regular.has(m.competition_id) || m.status === 'FINISHED' || m.status === 'CANCELLED') continue;
    const a = idx[m.teams?.faction1?.faction_id], b = idx[m.teams?.faction2?.faction_id]; if (a == null || b == null) continue;
    seenS.add(m.match_id);
    const A = grp[a], B = grp[b];
    sched.push([a, b, A.elo && B.elo ? pEloGap(A.elo - B.elo) : A.p * (1 - B.p) / (A.p * (1 - B.p) + B.p * (1 - A.p) || 1)]);
  }
  const free = grp.map(t => t.rem);
  for (const [a, b] of sched) { free[a] = Math.max(0, free[a] - 1); free[b] = Math.max(0, free[b] - 1); }
  const seeds = new Array(grp.length + 1).fill(0), cut = {}; let wins = 0;
  const mi = grp.findIndex(t => t.id === TEAM_ID); if (mi < 0) return null;
  for (let s = 0; s < N; s++) {
    const W = grp.map(t => t.w);
    for (const [a, b, p] of sched) Math.random() < p ? W[a]++ : W[b]++;
    const fin = grp.map((t, i) => { let w = W[i]; for (let k = 0; k < free[i]; k++) if (Math.random() < t.p) w++; return w + Math.random() * 0.01; });
    const mine = fin[mi]; let above = 0; for (let i = 0; i < fin.length; i++) if (fin[i] > mine) above++;
    seeds[above + 1]++; wins += Math.floor(mine);
    const sorted = [...fin].sort((a, b) => b - a), c = Math.floor(sorted[Math.min(FORMAT.playoffSpots, sorted.length) - 1]); cut[c] = (cut[c] || 0) + 1;
  }
  const P = k => Math.round(seeds.slice(1, k + 1).reduce((a, x) => a + x, 0) / N * 1000) / 10;
  const q = f => { let acc = 0; for (let i = 1; i < seeds.length; i++) { acc += seeds[i]; if (acc >= f * N) return i; } return seeds.length - 1; };
  const buckets = [[1, 4], [5, 8], [9, 16], [17, 32], [33, 48], [49, grp.length]].map(([a, b]) => ({ range: b >= grp.length ? `${a}+` : `${a}-${b}`, p: Math.round(seeds.slice(a, b + 1).reduce((x, y) => x + y, 0) / N * 1000) / 10 }));
  const cutMode = Object.entries(cut).sort((a, b) => b[1] - a[1])[0];
  return { runs: N, pPlayoffs: P(FORMAT.playoffSpots), pTop16: P(16), pTop4: P(4), seedMedian: q(0.5), seedP10: q(0.1), seedP90: q(0.9), expWins: Math.round(wins / N * 10) / 10,
    cutWins: cutMode ? +cutMode[0] : null, cutDist: Object.fromEntries(Object.entries(cut).map(([k, v]) => [k, Math.round(v / N * 1000) / 10])), buckets };
}

// ---- league-wide forward log -----------------------------------------------------------------------
// Every division match still ahead is priced with the preview logit on team-level inputs (ranking elo and
// talent, the priced five's ARKRWA) and logged before it starts (scripts/esea_league_log.mjs). Main needs no API
// call beyond what the page already made. Advanced is extra and capped per run: its match list (hourly), box
// scores of finished matches (for who plays) and team elo (daily), all kept in .cache/esea/rounds.json. Ratings
// of Advanced players are only as fresh as the archive, so those lines carry their own version tag.
// Logging only: nothing here reaches the page.
const LEAGUE_W = { a: RWA_W.a, b: RWA_W.b, unc: RWA_W.unc, elo: PREVIEW_W.elo, rating: PREVIEW_W.rating, star: 0.48, eloScale: ELO_SCALE };
const LEAGUE_V = `pv4/rwa${RWA_W.a}-${RWA_W.b}${RWA_W.unc ? '-u' + RWA_W.unc : ''}/${FIVE_V}`;
const LEAGUE_KNOWN = 0.6;   // share of a priced side's weight that must have an ARKRWA rating
const ADV = { calls: 80, stats: 30, elos: 4, listEvery: 55 * 60e3, findEvery: 6 * 3600e3, findV: 2 };
async function advancedFeed() {
  if (process.env.ESEA_LEAGUE_ADV === '0' || !/main/i.test(myDiv || '')) return { list: [], games: [] };
  let left = ADV.calls;
  const call = async p => { if (left <= 0) return undefined; left--; return api(p).catch(() => undefined); };   // null = 404, undefined = not answered
  const A = (rcache.adv && rcache.adv.season === SEASON ? rcache.adv : (rcache.adv = { season: SEASON, champs: [], foundAt: 0, list: [], listAt: 0, box: {} }));
  A.box ||= {}; A.list ||= []; A.champs ||= [];
  if (A.findV !== ADV.findV) { A.findV = ADV.findV; if (!A.champs.length) A.foundAt = 0; }   // a changed lookup asks again
  if (!A.champs.length && Date.now() - (A.foundAt || 0) > ADV.findEvery) {
    A.foundAt = Date.now();
    // FACEIT's search is fuzzy and the group word changes by season (none, a letter, "Central"), so ask a few
    // ways, take whatever names the same season and region's Advanced regular season, and say what came back
    const key = advKey(mine), pre = mine.slice(0, mine.search(/main/i)).trim(), seen = new Map();
    const take = r => { for (const x of r?.items || []) { const id = x.competition_id || x.championship_id; if (!id) continue;
      seen.set(id, String(x.name || ''));
      if (isAdvanced(x.name, key) && !A.champs.some(c => c.id === id)) A.champs.push({ id, name: x.name }); } };
    const names = [...new Set([`${pre} Advanced`, mine.replace(/main/i, 'Advanced').replace(/(\s)[A-Z](\s*-\s*Regular Season)/i, '$2'), `${pre} Advanced Central - Regular Season`, `ESEA ${pre} Advanced`])];
    find: for (const q of names) for (const type of ['ongoing', 'all']) {
      take(await call(`/search/championships?name=${encodeURIComponent(q)}&game=cs2&type=${type}&limit=50`));
      if (A.champs.length) break find;
    }
    // the organizer's own list of running championships (ESEA's id from any of our matches)
    const org = allM.find(m => m.organizer_id)?.organizer_id;
    if (!A.champs.length && org) for (let off = 0; off < 300; off += 100) {
      const r = await call(`/organizers/${org}/championships?type=ongoing&offset=${off}&limit=100`); take(r);
      if (A.champs.length || (r?.items || []).length < 100) break;
    }
    const all = [...seen.values()], near = all.filter(x => /advanced/i.test(x));
    console.log(A.champs.length ? `league log: advanced lookup found ${A.champs.map(c => JSON.stringify(c.name)).join(', ')}`
      : `league log: advanced lookup matched none of ${all.length} names (season ${key?.season}, region ${key?.region}); with "advanced": ${JSON.stringify(near.slice(0, 12))}; others: ${JSON.stringify(all.filter(x => !/advanced/i.test(x)).slice(0, 8))}`);
  }
  if (A.champs.length && Date.now() - (A.listAt || 0) > ADV.listEvery) {
    const list = []; let ok = true;
    for (const c of A.champs) for (let off = 0; off < 2000; off += 100) {
      const j = await call(`/championships/${c.id}/matches?type=all&offset=${off}&limit=100`);
      if (!j) { ok = false; break; }
      for (const m of j.items || []) list.push({ match_id: m.match_id, status: m.status, scheduled_at: m.scheduled_at || null, started_at: m.started_at || null, finished_at: m.finished_at || null,
        results: m.results ? { winner: m.results.winner, score: m.results.score } : null,
        teams: Object.fromEntries(['faction1', 'faction2'].map(f => [f, { faction_id: m.teams?.[f]?.faction_id || null, name: m.teams?.[f]?.name || null, roster: (m.teams?.[f]?.roster || []).map(p => p.player_id).filter(Boolean) }])) });
      if ((j.items || []).length < 100) break;
    }
    if (ok) { A.list = list; A.listAt = Date.now(); }
  }
  // who played: one box score per finished match, kept
  let got = 0;
  for (const m of A.list) {
    if (m.status !== 'FINISHED' || A.box[m.match_id] || got >= ADV.stats) continue;
    const st = await call(`/matches/${m.match_id}/stats`); if (st === undefined) { if (left <= 0) break; continue; }
    if (st === null) { A.box[m.match_id] = { maps: [] }; continue; }
    got++;
    const f1 = m.teams.faction1.faction_id;
    A.box[m.match_id] = { maps: (st.rounds || []).map(r => { const T = r.teams || [], a = T.find(t => t.team_id === f1), b = T.find(t => t !== a);
      return a && b ? { a: (a.players || []).map(p => p.player_id), b: (b.players || []).map(p => p.player_id), s1: n(a.team_stats?.['Final Score']) || 0, s2: n(b.team_stats?.['Final Score']) || 0 } : null; }).filter(Boolean) };
  }
  // team elo for the sides playing soonest (teamElo keeps each for a day)
  const soon = A.list.filter(m => m.status !== 'FINISHED' && (m.scheduled_at || 0) * 1000 > Date.now()).sort((a, b) => a.scheduled_at - b.scheduled_at);
  let asked = 0;
  for (const m of soon) for (const f of ['faction1', 'faction2']) {
    const tid = m.teams[f].faction_id, c = tid && rcache.elo[tid];
    if (!tid || (c && Date.now() - c.at < 864e5) || asked >= ADV.elos || left < 12) continue;
    asked++; left -= 10; await teamElo(tid).catch(() => 0);
  }
  const games = A.list.filter(m => m.status === 'FINISHED' && A.box[m.match_id]?.maps?.length).map(m => ({ id: m.match_id, at: m.started_at || m.finished_at || 0, season: SEASON, dr: 1,
    t1: m.teams.faction1.faction_id, t2: m.teams.faction2.faction_id, maps: A.box[m.match_id].maps }));
  console.log(`league log: advanced ${A.champs.length} championship(s), ${A.list.length} matches, ${games.length} boxed, ${ADV.calls - left} calls`);
  return { list: A.list, games };
}
const LOGP = new Map();   // league log: match id -> faction1's win chance (frozen at start)
let QUOTE = null;   // the league log's pricer, for bracket matchups that don't exist yet (1NT's next opponent)
async function leagueLog() {
  const now = Math.floor(Date.now() / 1000), P = playerElo();
  const adv = await advancedFeed().catch(e => (console.log('league log advanced:', e.message), { list: [], games: [] }));
  const hist = adv.games.length ? teamHistory([...P.games, ...adv.games]) : P.hist;
  const rk = new Map((RANKINGS?.teams || []).map(r => [r.id, r]));
  const mainDr = P.dr, g = ARKRWA?.params?.g ?? 4;
  const seenM = new Set(), feed = [];
  const row = (m, div) => {
    if (!m?.match_id || seenM.has(m.match_id)) return; seenM.add(m.match_id);
    const a = m.teams?.faction1, b = m.teams?.faction2; if (!a?.faction_id || !b?.faction_id || /^bye$/i.test(a.faction_id) || /^bye$/i.test(b.faction_id)) return;
    const box = div === 'main' ? rcache.P?.[m.match_id] : null;
    const maps = m.status !== 'FINISHED' ? null : div === 'main' ? (box ? Math.min(box[a.faction_id]?.length || 0, box[b.faction_id]?.length || 0) : null) : (rcache.adv?.box?.[m.match_id] ? rcache.adv.box[m.match_id].maps.length : null);
    feed.push({ id: m.match_id, div, status: m.status, at: m.scheduled_at || null, started: m.started_at || null, t1: a.faction_id, t2: b.faction_id, n1: a.name || null, n2: b.name || null,
      bo: m.best_of || 1, winner: m.results?.winner || null, score: m.results?.score ? [m.results.score.faction1 ?? null, m.results.score.faction2 ?? null] : null, maps,
      ros: [a, b].map(t => new Set((t.roster || []).map(p => (typeof p === 'string' ? p : p.player_id)).filter(Boolean))) });
  };
  for (const m of allM) if (regular.has(m.competition_id)) row(m, 'main');
  for (const m of adv.list) row(m, 'advanced');
  for (const m of poM) row(m, 'main');
  const quote = m => {
    const dr = m.div === 'advanced' ? 1 : mainDr, sides = [];
    for (const [i, tid] of [m.t1, m.t2].entries()) {
      let ws = fiveWeights(hist.get(tid) || [], m.at, SEASON).sharp; if (!ws) return null;
      // a roster on the match room drops players who have left; too few left = the room's roster is not the team's
      if (m.ros[i].size >= 5) ws = restrict(ws, m.ros[i], 4) || ws;
      if (ws.length < 4) return null;
      const rw = fiveRwa(ws, g * (dr - mainDr)), pe = fiveElo(ws, dr); if (!rw || rw.known < LEAGUE_KNOWN) return null;   // the model is the ARKRWA gap: no rating, no price
      const r = rk.get(tid), elo = r?.elo || rcache.elo[tid]?.elo || null;
      sides.push({ ws, elo, tal: r?.talent?.exact ?? null, rwa: rw.sum, n: rw.n, known: rw.known, pelo: pe?.exact ?? null });
    }
    const q = price(sides[0], sides[1], LEAGUE_W); if (!q) return null;
    const r2 = x => (x == null ? null : Math.round(x * 100) / 100);
    // a Bo3 (playoffs) is priced as the series: per-map p, maps independent, p^2 (3 - 2p)
    const pS = m.bo >= 3 ? seriesT(q.p * q.p * (3 - 2 * q.p)) : q.p;   // then the series shrink (SERIES_T)
    return { f1: sides[0].ws, f2: sides[1].ws, p: pS, ...(m.bo >= 3 ? { bo: m.bo, pMap: q.p } : {}), v: LEAGUE_V + (m.bo >= 3 && SERIES_T < 1 ? `/st${SERIES_T}` : '') + (m.div === 'advanced' ? '/adv' : '') + (q.face ? '' : '/noelo'),
      in: { elo: sides.map(x => x.elo), tal: sides.map(x => x.tal), rwa: sides.map(x => r2(x.rwa)), n: sides.map(x => Math.round(x.n ?? 0)), known: sides.map(x => r2(x.known)), pelo: sides.map(x => (x.pelo == null ? null : Math.round(x.pelo))),
        lf: Math.round(q.lf * 1e4) / 1e4, rw: Math.round(q.rw * 1e5) / 1e5 } };
  };
  QUOTE = quote;
  const before = readLog(), { lines, stats } = mergeLog(before, feed, quote, now);
  writeLog(settle(before, lines));
  for (const l of lines) if (l.p != null) LOGP.set(l.id, l.p);
  console.log(`league log: ${lines.length} lines (${stats.priced} priced, ${stats.frozen} frozen, ${stats.filled} filled, ${stats.dropped} dropped)`);
}
await leagueLog().catch(e => console.log('league log:', e.message));
fs.writeFileSync(RCACHE, JSON.stringify(rcache));

// ---- calibration log: each preview's projection, frozen at kickoff, then scored -------------------
const calibration = [...(prev.calibration || [])];
if (prev_ && pvNext && Date.now() < pvNext.at) {
  const snap = { id: pvNext.id, at: pvNext.at, opp: pvNext.opp?.name, win: prev_.p.win, line: prev_.spread?.line ?? null, ou: prev_.total?.line ?? null, over: prev_.total?.over ?? null, score: prev_.spread?.score ?? null, decider: prev_.vetoes?.[0]?.decider ?? null,
    eloGap: prev_.us?.elo != null && prev_.opp?.elo != null ? prev_.us.elo - prev_.opp.elo : null,
    eloGap5: prev_.us?.elo5 != null && prev_.opp?.elo5 != null ? prev_.us.elo5 - prev_.opp.elo5 : null };
  const i = calibration.findIndex(c => c.id === pvNext.id); if (i >= 0) calibration[i] = { ...calibration[i], ...snap }; else calibration.push(snap);
}
// reschedules: an unplayed line follows its match to the new date (and opponent), and a cancelled or vanished
// match drops out; the frozen projection is replaced when the match is next previewed before kickoff
for (let i = calibration.length - 1; i >= 0; i--) {
  const c = calibration[i]; if (c.result) continue;
  const m = matches.find(x => x.id === c.id);
  if (!m || m.status === 'CANCELLED') { calibration.splice(i, 1); continue; }
  if (m.at) c.at = m.at; if (m.opp?.name) c.opp = m.opp.name;
}
for (const c of calibration) {
  if (c.result) continue;
  const m = matches.find(x => x.id === c.id && x.result); if (!m) continue;
  const mp = m.maps.find(x => x.rf != null);
  c.result = m.result; c.map = mp?.map ?? null; c.rounds = mp ? [mp.rf, mp.ra] : null;
  const margin = mp ? mp.rf - mp.ra : null; c.margin = margin;
  c.covered = margin == null || c.line == null ? null : margin > c.line;
  c.total = mp ? mp.rf + mp.ra : null; c.wentOver = c.total == null || c.ou == null ? null : c.total > c.ou;
}
calibration.sort((a, b) => (a.at || 0) - (b.at || 0));
// retro lines (a match the log missed, projected afterwards from the inputs as they stood) are shown, not scored
const scored = calibration.filter(c => c.result && !c.retro);
const calib = scored.length ? { n: scored.length, brier: Math.round(scored.reduce((a, c) => a + (c.win / 100 - (c.result === 'W' ? 1 : 0)) ** 2, 0) / scored.length * 1000) / 1000,
  hits: scored.filter(c => (c.win >= 50) === (c.result === 'W')).length, covers: scored.filter(c => c.covered).length,
  // over/under: lines logged from Oct 26 2026; overs = maps that went over, ouBrier on the over %
  ...(() => { const o = scored.filter(c => c.wentOver != null && c.over != null); return o.length ? { ouN: o.length, overs: o.filter(c => c.wentOver).length,
    ouBrier: Math.round(o.reduce((a, c) => a + (c.over / 100 - (c.wentOver ? 1 : 0)) ** 2, 0) / o.length * 1000) / 1000 } : {}; })() } : null;

// the bracket: the playoff championship with 1NT in it, else the one sharing most teams with 1NT's group
// FACEIT's match list for a team in a championship (web API, public) carries each match's bracket slot
// (bracketPlacement, numbered within the round: UB6 = round 1 slot 6, UB35 = round 2 slot 3 after 32 round-1 slots).
// Slots never change, so they're remembered; each run asks only for matches it hasn't placed yet.
const PLC = new Map(Object.entries(prev.season === SEASON ? prev.bracket?.plc || {} : {}));
async function placeBracket(cid) {
  const ms = poM.filter(m => m.competition_id === cid);
  for (let i = 0; i < 80; i++) {
    const m = ms.find(x => !PLC.has(x.match_id) && !x._asked); if (!m) break; m._asked = true;
    const tid = [m.teams?.faction1?.faction_id, m.teams?.faction2?.faction_id].find(x => x && !/^bye$/i.test(x)); if (!tid) continue;
    try {
      const r = await fetch(`https://www.faceit.com/api/championships/v1/matches?championshipId=${cid}&participantId=${tid}&participantType=TEAM&limit=20&offset=0`, { headers: { 'User-Agent': 'Mozilla/5.0', Accept: 'application/json' } });
      if (!r.ok) { console.log('bracket slots: HTTP', r.status); break; }
      for (const x of (await r.json())?.payload?.items || []) if (x.origin?.id && x.bracketPlacement) PLC.set(x.origin.id, x.bracketPlacement);
    } catch (e) { console.log('bracket slots:', e.message); break; }
  }
}
function poPick() {   // the playoff championship with 1NT in it, else the one sharing most teams with 1NT's group
  if (!poC.size) return null;
  const grp = new Set(Object.keys(standings));
  const score = c => (c.mine ? 1e6 : 0) + poM.filter(m => m.competition_id === c.id).reduce((a, m) => a + [m.teams?.faction1?.faction_id, m.teams?.faction2?.faction_id].filter(x => grp.has(x)).length, 0);
  return [...poC.values()].sort((a, b) => score(b) - score(a))[0];
}
// round dates per bracket (upper/lower/final), from the championship's own schedule (web API); kept between runs
const SCHED = new Map(Object.entries(prev.season === SEASON ? prev.bracket?.sched || {} : {}));
async function schedBracket(cid) {
  try {
    const r = await fetch(`https://www.faceit.com/api/championships/v1/championship/${cid}`, { headers: { 'User-Agent': 'Mozilla/5.0', Accept: 'application/json' } });
    if (!r.ok) { console.log('bracket schedule: HTTP', r.status); return; }
    for (const [g, x] of Object.entries((await r.json())?.payload?.groups || {})) for (const [rd, y] of Object.entries(x.schedule || {})) if (y?.date) SCHED.set(`${g}-${rd}`, y.date);
  } catch (e) { console.log('bracket schedule:', e.message); }
}
if (poPick()) { await placeBracket(poPick().id); await schedBracket(poPick().id); }
function bracket() {
  if (!poC.size) return null;
  const grp = new Set(Object.keys(standings));
  const c = poPick();
  const side = t => (!t || !t.faction_id || /^bye$/i.test(t.faction_id) ? { id: null, name: /^bye$/i.test(t?.faction_id || '') ? 'BYE' : 'TBD' }
    : { id: t.faction_id, name: t.name || t.nickname || 'TBD', avatar: t.avatar || null, seed: standings[t.faction_id]?.rank ?? null });
  const ms = poM.filter(m => m.competition_id === c.id && !['CANCELLED', 'ABORTED'].includes(m.status)).map(m => {
    const a = side(m.teams?.faction1), b = side(m.teams?.faction2), w = m.results?.winner;
    return { id: m.match_id, g: m.group ?? 1, r: m.round ?? 1, at: (m.scheduled_at || m.started_at || 0) * 1000 || null, st: m.status, bo: m.best_of ?? null,
      a, b, w: w === 'faction1' ? 1 : w === 'faction2' ? 2 : null, s: m.results?.score ? [m.results.score.faction1 ?? 0, m.results.score.faction2 ?? 0] : null,
      p: m.match_id === prev_?.id && prev_?.p?.win != null ? (a.id === TEAM_ID ? prev_.p.win : 100 - prev_.p.win) / 100   // 1NT's previewed match: the matchday number
        : LOGP.has(m.match_id) ? Math.round(LOGP.get(m.match_id) * 1000) / 1000 : null, url: (m.faceit_url || '').replace('{lang}', 'en') || null };
  }).sort((x, y) => x.g - y.g || x.r - y.r || (x.at || 0) - (y.at || 0) || (x.id < y.id ? -1 : 1));
  // byes: shown as byes (the team goes through), never priced; slots from FACEIT's bracket placement
  for (const m of ms) { m.bye = m.a.name === 'BYE' || m.b.name === 'BYE'; if (m.bye) { m.p = null; m.s = null; } m.pos = PLC.get(m.id) ?? null; }
  // Double elimination, drawn in full from round 1's slots. Upper: slot k of round r is fed by the winners of slots
  // 2k-1 and 2k. Lower (FACEIT's standard drop order, checked against real lower matches once FACEIT creates them):
  // LB1 slot k = losers of UB1 2k-1 and 2k; LB2i slot k = winner of LB(2i-1) k vs the loser of UB(i+1) k; LB(2i+1) slot
  // k = winners of LB2i 2k-1 and 2k. Grand final = upper winner vs lower winner. A side that is a bye goes through.
  // Rounds FACEIT hasn't created yet are drawn from their feeders ("winner of UB6", "loser of UB35"), dated from
  // data/cs.json eseaRoundDates (upper round number -> ET time).
  const up = ms.filter(m => m.g === 1), n1 = up.filter(m => m.r === 1).length;
  const placed = n1 && up.filter(m => m.r === 1).every(m => m.pos);
  const rDate = (() => { try { return JSON.parse(fs.readFileSync(path.join(ROOT, 'data', 'cs.json'), 'utf8')).eseaRoundDates || {}; } catch { return {}; } })();
  let next = null, odds = null, rewards = null, gfx = null;
  const syn = [];
  if (placed && (n1 & (n1 - 1)) === 0 && n1 >= 2) {
    const R = Math.log2(n1) + 1, LR = 2 * (R - 1);
    const cntU = r => n1 >> (r - 1), cntL = r => n1 >> (Math.ceil(r / 2));
    const offs = (cnt, r) => { let o = 0; for (let q = 1; q < r; q++) o += cnt(q); return o; };
    const P = { 1: 'UB', 2: 'LB', 3: 'GF' };
    const lab = (g, r, k) => (g === 3 ? 'GF' : `${P[g]}${offs(g === 1 ? cntU : cntL, r) + k}`);
    const real = (g, r, k) => ms.find(m => m.g === g && m.r === r && m.pos === k) || (g === 3 ? ms.find(m => m.g === 3) : null);
    const slots = new Map(), key = (g, r, k) => `${g}-${r}-${k}`;
    const BYE = { id: null, name: 'BYE' };
    const isBye = t => t && t.name === 'BYE';
    // sides: {t: team | BYE | null (undecided), src: label text}
    const out = (g, r, k, lose) => {   // the side a slot sends on (winner, or loser if lose)
      const m = slots.get(key(g, r, k)); if (!m) return { id: null, name: 'TBD', tbd: true };
      const a = m.a, b = m.b;
      if (isBye(a) || isBye(b)) { const go = isBye(a) ? b : a; if (lose) return BYE; return go; }
      if (m.w) return (m.w === 1) !== !!lose ? a : b;
      return { id: null, name: `${lose ? 'loser' : 'winner'} of ${m.n}`, tbd: true };
    };
    const put = (g, r, k, a, b, ur) => {
      const n = lab(g, r, k); let m = real(g, r, k);
      if (m) { if (!m.a.id && !isBye(m.a)) m.a = a; if (!m.b.id && !isBye(m.b)) m.b = b; }
      else { m = { id: null, g, r, pos: k, at: SCHED.get(`${g}-${r}`) || (g === 1 && rDate[ur] ? Date.parse(rDate[ur]) : null), st: 'TBD', bo: 3, a, b, w: null, s: null, p: null, url: null }; syn.push(m); }
      m.n = n; m.bye = isBye(m.a) || isBye(m.b); if (m.bye) { m.p = null; m.s = null; } slots.set(key(g, r, k), m); return m;
    };
    for (const m of up.filter(m => m.r === 1)) { m.n = lab(1, 1, m.pos); slots.set(key(1, 1, m.pos), m); }
    // rounds in play order: UB r, then the lower rounds that need UB r's losers
    for (let r = 2; r <= R; r++) {
      for (let k = 1; k <= cntU(r); k++) put(1, r, k, out(1, r - 1, 2 * k - 1), out(1, r - 1, 2 * k), r);
      const l1 = 2 * (r - 1) - 1, l2 = 2 * (r - 1);   // LB rounds unlocked by UB r-1's losers
      for (let k = 1; k <= cntL(l1); k++) put(2, l1, k, l1 === 1 ? out(1, 1, 2 * k - 1, true) : out(2, l1 - 1, 2 * k - 1), l1 === 1 ? out(1, 1, 2 * k, true) : out(2, l1 - 1, 2 * k), null);
      for (let k = 1; k <= cntL(l2); k++) put(2, l2, k, out(2, l1, k), out(1, r, k, true), null);
    }
    put(3, 1, 1, out(1, R, 1), out(2, LR, 1), null);
    // Monte Carlo: each unplayed series at the league model's Bo3 chance (byes go through); 1NT's chance to reach
    // each slot it can play in, and to win it all
    const pc = new Map(), pr = (a, b) => {
      const k = a < b ? a + b : b + a; if (!pc.has(k)) { let q = null; try { q = QUOTE && QUOTE({ t1: a < b ? a : b, t2: a < b ? b : a, at: Math.floor(Date.now() / 1000), div: 'main', bo: 3, ros: [new Set(), new Set()] }); } catch {} pc.set(k, q ? q.p : 0.5); }
      const q = pc.get(k); return a < b ? q : 1 - q;
    };
    const order = []; for (let r = 1; r <= R; r++) { for (let k = 1; k <= cntU(r); k++) order.push([1, r, k]); if (r >= 2) { const l1 = 2 * (r - 1) - 1; for (const l of [l1, l1 + 1]) for (let k = 1; k <= cntL(l); k++) order.push([2, l, k]); } }
    order.push([3, 1, 1]);
    const N = 20000, reach = new Map(), titles = { n: 0 }, top = { 4: 0, 2: 0 };   // top 4 = plays the UB final or LB round LR-1+ (promotion); top 2 = plays the GF (Season Finals)
    for (let it = 0; it < N; it++) {
      const W = new Map(), L = new Map(); let t4 = false, t2 = false;
      const side = (g, r, k, lose) => (lose ? L : W).get(key(g, r, k));
      for (const [g, r, k] of order) {
        const m = slots.get(key(g, r, k)); let a, b;
        if (g === 1 && r === 1) { a = m.a.id || 'BYE'; b = m.b.id || 'BYE'; }
        else if (g === 1) { a = side(1, r - 1, 2 * k - 1); b = side(1, r - 1, 2 * k); }
        else if (g === 3) { a = side(1, R, 1); b = side(2, LR, 1); }
        else if (r === 1) { a = side(1, 1, 2 * k - 1, true); b = side(1, 1, 2 * k, true); }
        else if (r % 2 === 0) { a = side(2, r - 1, k); b = side(1, r / 2 + 1, k, true); }
        else { a = side(2, r - 1, 2 * k - 1); b = side(2, r - 1, 2 * k); }
        if (m.a.id && m.b.id) { a = m.a.id; b = m.b.id; }   // sides FACEIT has set win over the feeding (Dec 5: its drop slots did not always match it)
        if ((a === TEAM_ID || b === TEAM_ID) && a !== 'BYE' && b !== 'BYE') {
          reach.set(m.n, (reach.get(m.n) || 0) + 1);
          if ((g === 1 && r === R) || (g === 2 && r >= LR - 1) || g === 3) t4 = true;
          if (g === 3) t2 = true;
        }
        let w;
        if (a === 'BYE' || b === 'BYE') w = a === 'BYE' ? b : a;
        else if (m.w && m.a.id && m.b.id) w = m.w === 1 ? m.a.id : m.b.id;
        else w = Math.random() < (m.p != null && m.a.id === a && m.b.id === b ? m.p : pr(a, b)) ? a : b;   // a priced real match keeps its own number
        W.set(key(g, r, k), w); L.set(key(g, r, k), w === a ? b : a);
        if (g === 3 && w === TEAM_ID) titles.n++;
      }
      if (t4) top[4]++; if (t2) top[2]++;
    }
    const nOf = new Map([...slots.values()].map(m => [m.n, m])), seq = new Map(order.map(([g, r, k], i) => [lab(g, r, k), i]));
    odds = { title: Math.round(titles.n / N * 10000) / 10000, top4: Math.round(top[4] / N * 10000) / 10000, top2: Math.round(top[2] / N * 10000) / 10000, path: [...reach.entries()].map(([n, c]) => ({ n, p: Math.round(c / N * 1000) / 1000, g: nOf.get(n)?.g, r: nOf.get(n)?.r }))
      .filter(x => x.p >= 0.005).sort((a, b) => seq.get(a.n) - seq.get(b.n)) };
    // playoff stakes (Noah, Nov 30): series wins each target takes from here, odds, the finish split (scripts/esea_playoffs.mjs)
    try { const tiers_ = JSON.parse(fs.readFileSync(path.join(ROOT, 'data', 'cs.json'), 'utf8')).eseaRewards?.tiers || []; odds.po = playoffStakes([...slots.values()], TEAM_ID, pr, { N, tiers: tiers_ }); } catch (e) { console.log('playoff stakes:', e.message); }
    // rewards: the worst finish a slot's winner is sure of (its earliest possible exit afterwards), against the tiers in
    // data/cs.json eseaRewards (S59 move-up table: Main 1st-2nd -> Season Finals, 1st-4th -> Advanced). Shown only on the
    // slot where a tier is first locked in. Places count all 2*n1 slots, so byes never move a late-round finish.
    const csCfg_ = (() => { try { return JSON.parse(fs.readFileSync(path.join(ROOT, 'data', 'cs.json'), 'utf8')); } catch { return {}; } })();
    rewards = csCfg_.eseaRewards?.tiers || null;
    if (rewards) {
      const tot = 2 * n1, cum = [0]; for (let l = 1; l <= LR; l++) cum[l] = cum[l - 1] + cntL(l);
      const exitL = L => tot - cum[L] + cntL(L);
      const worstWin = (g, r) => (g === 3 ? 1 : g === 1 ? (r === R ? 2 : exitL(2 * r)) : (r === LR ? 2 : exitL(r + 1)));
      const worstIn = (g, r) => (g === 3 ? 2 : g === 1 ? (r === 1 ? tot : worstWin(1, r - 1)) : exitL(r));
      const tier = w => rewards.filter(t => w <= t.top).sort((a, b) => a.top - b.top)[0] || null;
      for (const m of slots.values()) { if (m.bye) continue; const a = tier(worstWin(m.g, m.r)); if (a && a !== tier(worstIn(m.g, m.r))) m.rw = { s: a.s, t: a.t, top: a.top, place: worstWin(m.g, m.r) }; }
    }
    // the GFX's cut: 1NT's quarter-block of the upper bracket through round 3, its upper slots after that, and the one lower slot
    // per round 1NT can land in (drops keep FACEIT's order, so a team's lower slot is fixed by its first-round slot)
    const me = [...slots.values()].find(m => m.g === 1 && m.r === 1 && [m.a.id, m.b.id].includes(TEAM_ID));
    if (me) {
      const rch = new Map(odds.path.map(x => [x.n, x.p]));
      const sd = t => ({ n: t.name, id: t.id || null, seed: t.seed ?? null, tbd: !!t.tbd || !t.id });
      const cut = m => ({ n: m.n, at: m.at || null, a: sd(m.a), b: sd(m.b), w: m.w || null, s: m.s || null, bye: !!m.bye, rw: m.rw || null, reach: rch.get(m.n) ?? null,
        p: m.p != null ? m.p : m.a.id && m.b.id && [m.a.id, m.b.id].includes(TEAM_ID) ? Math.round(pr(m.a.id, m.b.id) * 1000) / 1000 : null });
      const ub = []; for (let r = 1; r <= R; r++) {
        const ks = r <= 3 ? Array.from({ length: 4 >> (r - 1) }, (_, i) => (Math.ceil(me.pos / 4) - 1) * (4 >> (r - 1)) + i + 1) : [Math.ceil(me.pos / 2 ** (r - 1))];
        ub.push({ r, m: ks.map(k => slots.get(key(1, r, k))).filter(Boolean).map(cut) });
      }
      const lb = []; let k = Math.ceil(me.pos / 2);
      for (let l = 1; l <= LR; l++) { const m = slots.get(key(2, l, k)); if (m && !m.bye) lb.push({ r: l, ...cut(m) }); if (l % 2 === 0) k = Math.ceil(k / 2); }
      const gfm = slots.get(key(3, 1, 1));
      gfx = { ub, lb, gf: gfm ? cut(gfm) : null };
    }
    // 1NT's next opponent if it wins its current upper match (or, in the lower bracket, its current one)
    const cur = [...slots.values()].filter(m => !m.w && !m.bye && [m.a.id, m.b.id].includes(TEAM_ID)).sort((x, y) => x.g - y.g || x.r - y.r)[0];
    if (cur && cur.g === 1 && cur.r < R) {
      const k2 = Math.ceil(cur.pos / 2), sib = cur.pos % 2 ? cur.pos + 1 : cur.pos - 1, nx = slots.get(key(1, cur.r + 1, k2));
      const opp = out(1, cur.r, sib);
      let p = null; if (opp.id) p = Math.round(pr(TEAM_ID, opp.id) * 1000) / 1000;
      const lo = [...slots.values()].filter(m => m.g === 2 && !m.bye && [m.a.name, m.b.name].includes(`loser of ${cur.n}`)).sort((x, y) => x.r - y.r)[0];
      next = { n: nx?.n, at: nx?.at || null, opp, p, from: cur.n, drop: lo ? { n: lo.n, at: lo.at, opp: lo.a.name === `loser of ${cur.n}` ? lo.b : lo.a } : null };
    }
  } else for (const m of ms) if (m.pos) m.n = `${m.g === 1 ? 'UB' : m.g === 2 ? 'LB' : 'GF'}${m.pos}`;
  const all = ms.concat(syn);
  all.sort((x, y) => x.g - y.g || x.r - y.r || (x.pos ?? 999) - (y.pos ?? 999) || (x.at || 0) - (y.at || 0));
  const groups = [...new Set(all.map(m => m.g))].sort((a, b) => a - b);
  const label = g => (groups.length >= 2 ? { 1: 'upper', 2: 'lower', 3: 'grand final' }[g] || `group ${g}` : 'bracket');
  return { id: c.id, name: c.name, url: `https://www.faceit.com/en/championship/${c.id}`, champs: [...poC.values()].map(x => ({ id: x.id, name: x.name })), next, odds,
    plc: Object.fromEntries(PLC), sched: Object.fromEntries(SCHED), rewards, gfx,
    groups: groups.map(g => ({ g, label: label(g), rounds: [...new Set(all.filter(m => m.g === g).map(m => m.r))].sort((a, b) => a - b).map(r => ({ r, m: all.filter(m => m.g === g && m.r === r) })) })) };
}

// a past season the 1NT history file (scripts/esea_1nt_history.mjs, run by hand) doesn't hold yet keeps the player lines
// it had on file, and the season just finished keeps its own
for (const [sn, v] of Object.entries(prev.seasons || {})) if (+sn < SEASON && !pastSeasons[sn]) pastSeasons[sn] = v;
if (prev.season && prev.season < SEASON && !pastSeasons[prev.season] && prev.players?.length) pastSeasons[prev.season] = prev.players;
// team flags (Noah, Nov 30; scripts/team_flag.mjs): the five who played the most of the team's league maps this season, filled
// from its FACEIT member list when fewer than five have played; every team on the standings, the schedule and the bracket
const tflags = {};
await (async () => {
  const ids = new Set([TEAM_ID, ...Object.keys(standings), ...matches.map(m => m.opp?.id), next?.opp?.id]);
  for (const m of poM) { ids.add(m.teams?.faction1?.faction_id); ids.add(m.teams?.faction2?.faction_id); }
  const ccOf = async pid => { if (!(pid in countries)) countries[pid] = (await api(`/players/${pid}`).catch(() => null))?.country?.toLowerCase() || null; return countries[pid]; };
  for (const tid of ids) {
    if (!tid) continue;
    const five = (TEAM_MAPS[tid] || []).sort((a, b) => b[1] - a[1]).slice(0, 5).map(x => x[0]);
    if (five.length < 5) for (const mb of (await api(`/teams/${tid}`).catch(() => null))?.members || []) {
      if (five.length >= 5) break;
      if (!five.includes(mb.user_id)) { if (mb.country && !(mb.user_id in countries)) countries[mb.user_id] = String(mb.country).toLowerCase(); five.push(mb.user_id); }
    }
    const cc = []; for (const pid of five) cc.push(await ccOf(pid));
    const f = teamFlag(cc); if (f) tflags[tid] = f;
  }
})().catch(e => console.log('team flags:', e.message));
const out = {
  season: SEASON, asof: new Date().toISOString(),
  championship: { id: champId, name: champ?.name || champs.get(champId)?.name || null,
    url: (champ?.faceit_url || '').replace('{lang}', 'en') || `https://www.faceit.com/en/teams/${TEAM_ID}/leagues` },
  championships: [...champs.values()].map(c => ({ id: c.id, name: c.name || null })),
  team: { id: TEAM_ID, name: team?.name || '1NT', avatar: team?.avatar || null },
  record: { w: done.filter(m => m.result === 'W').length, l: done.filter(m => m.result === 'L').length, played: done.length, total: Math.max(matches.length, REG_SEASON),
    mapsW: maps.filter(x => x.win).length, mapsL: maps.filter(x => !x.win).length,
    rf: maps.reduce((a, x) => a + x.rf, 0), ra: maps.reduce((a, x) => a + x.ra, 0),
    streak, form: done.slice(-5).map(m => m.result).join('') },
  next: next && { id: next.id, at: next.at, opp: next.opp, url: next.url, status: next.status },
  bracket: safe(bracket),
  standing: standings[TEAM_ID] || null, leaderboards: lbSeen, format: FORMAT, stakes: safe(stakes), sim: safe(simulate), calibration, calib, ou: safe(() => totals(0.5)), combos: combo, plusBase: { players: PLUS.players, awpers: PLUS.awpers, entry: PLUS.lgEntry, clutch: PLUS.lgClutch, duel: PLUS.lgDuel, loss: PLUS.lgLoss, survB: PLUS.survB, B: PLUS.B, S: PLUS.S /* each feature's and each stat's [mean, SD]: scripts/lz_daily.mjs grades a day on them */ }, roleBase: ROLE_BASE, preview: prev_, countries, elos, tflags, allTime: allT, members, memberLog,
  statKeys: [...statKeys].sort(), mapLog, rankings: RANKINGS, arkModel: { fitted: ARK_MODEL.fitted, maps: ARK_MODEL.n, r2: ARK_MODEL.r2, beta: Object.fromEntries(Object.entries(ARK_MODEL.beta).map(([k, v]) => [k, Math.round(v * 1000) / 1000])), centre: Math.round(ARK_MU * 10000) / 10000, stretch: Math.round(ARK_K * 100) / 100 }, matches, pool: Object.values(pool).sort((a, b) => (b.w + b.l) - (a.w + a.l) || b.w - a.w), players, seasons: pastSeasons, profile: prof,
};
saveCache();
writeOut(out);   // only rewrites when the content changed (the workflow commits on change)
