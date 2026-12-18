#!/usr/bin/env node
// Copyright (c) 2025-2026 Noah Dengler. All rights reserved. See LICENSE.
// 1NT > next events (/1nt/#next-events): upcoming North American CS2 events 1NT can enter, cash prizes only.
//
//   FACEIT_API_KEY=... node scripts/next_events.mjs           # -> data/next_events.json (kept 3 hours; --force pulls anyway)
//   node scripts/next_events.mjs --test                         # parser and eligibility checks, nothing fetched
//
// Sources, in order:
//   1. FACEIT Data API /championships?type=upcoming (every region, paged; kept: region NA, a 5v5 team event, a public join
//      policy, a cash amount in the organiser's description). FACEIT's own points cups pay FACEIT points, not money, so they
//      never show. The web championship call adds the match format and the region and verification checks.
//   2. ESEA League (FACEIT team-leagues web API): next season's registration window and prize pool.
//   3. bo3.gg upcoming tournaments in North America: open qualifiers (open to any team) and the ESEA Season Finals while 1NT
//      still has a path there (bracket.odds.po in data/esea.json); invite and closed events are left out.
//   4. data/next_events_manual.json: events no source lists (`events`), and `registered` ids for anything 1NT signed up for
//      that FACEIT does not expose. FACEIT registration is read from each championship's subscriptions (the 1NT team, or a
//      team holding three of 1NT's members).
// Eligibility is read for 1NT's current five (most official maps this season): FACEIT skill level caps against each
// player's level from his FACEIT elo, elo caps in the description, team size, country whitelists, invite-only status.
// An event 1NT cannot enter is dropped; one with a note it may not meet is kept with the note. Events that have started
// drop here and on the page (the window hides a row past its start in the browser).
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const OUT = path.join(ROOT, 'data', 'next_events.json');
const MANUAL = path.join(ROOT, 'data', 'next_events_manual.json');
const API = 'https://open.faceit.com/data/v4';
const TEAM_ID = 'a6e9c61b-de50-47d4-9fc8-3f03a13c4d4a';
const ESEA_LEAGUE = 'a14b8616-45b9-4581-8637-4dfd0b5f6af8';
const WEB = { Accept: 'application/json', 'User-Agent': 'Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126 Safari/537.36' };
const KEEP_MS = 3 * 3600e3;

// FACEIT CS2 skill level from elo (FACEIT's published bands)
export const levelOf = e => (e == null ? null : e > 2000 ? 10 : e > 1750 ? 9 : e > 1530 ? 8 : e > 1350 ? 7 : e > 1200 ? 6 : e > 1050 ? 5 : e > 900 ? 4 : e > 750 ? 3 : e > 500 ? 2 : 1);

const num = s => +String(s).replace(/,/g, '');
// cash amounts in an organiser's text: "$1,000", "$1k", "1000 USD", "$ Призовой фонд: $1000"
function amounts(line) {
  const out = [];
  for (const m of line.matchAll(/\$\s?(\d[\d,]*(?:\.\d+)?)\s*(k\b)?|(\d[\d,]*(?:\.\d+)?)\s*(k\s*)?(?:usd|dollars)\b/gi)) {
    const v = num(m[1] ?? m[3]) * ((m[2] || m[4]) ? 1000 : 1);
    if (v > 0 && isFinite(v)) out.push(v);
  }
  return out;
}
// prize pool, entry fee, signup link and an elo cap read from a description
export function readDesc(desc = '') {
  const lines = String(desc).split(/\n+/);
  let prize = 0, fee = null, signup = null, eloCap = null, eloMin = null;
  for (const l of lines) {
    const a = amounts(l);
    if (/entry|buy[- ]?in|registration fee|per team/i.test(l) && !/prize|pool/i.test(l)) { if (a.length) fee = Math.max(fee ?? 0, ...a); continue; }
    if (/prize|pool|призов/i.test(l) && a.length) prize = Math.max(prize, ...a);
  }
  // no "prize" line: the placings add up to the pool
  if (!prize) {
    const pl = lines.filter(l => /\b(1st|2nd|3rd|4th|first|second|third)\b|место/i.test(l)).flatMap(amounts);
    if (pl.length) prize = pl.reduce((s, x) => s + x, 0);
  }
  // a title-style "$1,000 CS2 Tournament" line
  if (!prize) { const t = lines.find(l => /tournament|cup|cash/i.test(l) && amounts(l).length); if (t) prize = Math.max(...amounts(t)); }
  if (fee == null && /free (entry|to enter|registration)|no entry fee|entry(?: fee)?:\s*free/i.test(desc)) fee = 0;
  const sm = /(?:sign[ -]?up|register|registration)[^\n]*?(https?:\/\/[^\s)\]]+)/i.exec(desc);
  if (sm) signup = sm[1].replace(/[.,;]+$/, '');
  const cap = /(?:max(?:imum)?|under|below|cap(?:ped)?(?: at)?|up to|<)\s*(\d{3,4})\s*(?:faceit\s*)?elo|elo\s*(?:cap|max(?:imum)?|limit)[^\d\n]{0,12}(\d{3,4})/i.exec(desc);
  if (cap) eloCap = +(cap[1] || cap[2]);
  const mn = /(?:min(?:imum)?|at least|over|above)\s*(\d{3,4})\s*(?:faceit\s*)?elo/i.exec(desc);
  if (mn) eloMin = +mn[1];
  return { prize: Math.round(prize), fee, signup, eloCap, eloMin };
}

// North American countries (FACEIT's NA region), for server flags and the signed-up field
const NA = new Set(['US', 'CA', 'MX', 'PR', 'VI', 'BS', 'BB', 'JM', 'TT', 'DO', 'CR', 'PA', 'GT', 'HN', 'ARKSV', 'NI', 'BZ', 'HT', 'CU', 'KY', 'BM']);
// the countries of the game server locations an event offers (each location carries its flag image)
export function servers(web) {
  const v = web?.matchConfiguration?.tree?.location?.values?.value;
  return (Array.isArray(v) ? v : v ? [v] : []).map(x => (/flags\/v1\/([a-z]{2})\./.exec(x.image_sm || '') || [])[1]).filter(Boolean).map(x => x.toUpperCase());
}
// share of the signed-up players from North America (null under 5 players)
export function naField(cs) {
  const c = cs.filter(Boolean).map(x => x.toUpperCase());
  return c.length < 5 ? null : c.filter(x => NA.has(x)).length / c.length;
}

const FMT = { bracket: 'single elim', doubleElimination: 'double elim', swiss: 'swiss', roundRobin: 'round robin' };
// can 1NT's five enter this championship? -> { ok, notes[] } (ok false = drop)
export function eligible(c, web, five) {
  const jc = c.join_checks || {};
  const notes = [];
  const types = jc.allowed_team_types || [];
  if (types.length && !types.includes('premade')) return { ok: false, why: 'solo or mix only' };
  const size = web?.matchConfiguration?.overview?.team_size;
  if (size != null && size !== 5) return { ok: false, why: `${size}v${size}` };
  if (jc.join_policy && jc.join_policy !== 'public') return { ok: false, why: 'invite only' };
  const lv = five.map(p => p.level).filter(x => x != null);
  const lo = jc.min_skill_level || 1, hi = jc.max_skill_level || 10;
  if (lv.length) {
    const over = lv.filter(x => x > hi).length, under = lv.filter(x => x < lo).length;
    if (over || under) return { ok: false, why: `skill ${lo}-${hi}` };
  }
  if (lo > 1 || hi < 10) notes.push(`skill level ${lo}-${hi}`);
  const geo = jc.whitelist_geo_countries || [];
  if (geo.length) {
    const cs = five.map(p => (p.country || '').toUpperCase()).filter(Boolean);
    const out = cs.filter(x => !geo.includes(x)).length;
    const need = jc.whitelist_geo_countries_min_players || cs.length;
    if (cs.length - out < Math.min(need, cs.length)) notes.push(`${out} of 5 outside the listed countries`);
  }
  if ((jc.blacklist_geo_countries || []).some(x => five.some(p => (p.country || '').toUpperCase() === x))) return { ok: false, why: 'country blocked' };
  if (jc.membership_type) notes.push(`${jc.membership_type} membership`);
  if (web?.joinChecks?.minVerificationLevel) notes.push(`verification ${web.joinChecks.minVerificationLevel}`);
  if (web?.joinChecks?.checkRegion) notes.push('NA region accounts');
  const d = readDesc(c.description);
  const elos = five.map(p => p.elo).filter(x => x != null);
  if (d.eloCap && elos.length) {
    const over = elos.filter(x => x > d.eloCap).length;
    if (over) return { ok: false, why: `elo cap ${d.eloCap}` };
    notes.push(`elo cap ${d.eloCap}`);
  }
  if (d.eloMin && elos.length && elos.some(x => x < d.eloMin)) notes.push(`elo ${d.eloMin}+ (${elos.filter(x => x < d.eloMin).length} under)`);
  if (c.anticheat_required) notes.push('anti-cheat');
  return { ok: true, notes };
}

// bo3.gg: which upcoming NA events can a team like 1NT enter?
export function bo3Entry(t, po, season) {
  const n = t.name || '';
  const esea = /ESEA Season (\d+): North American Finals/i.exec(n);
  if (esea) {
    if (+esea[1] !== season || !po || po.out) return null;
    const g = (po.goals || []).find(x => /finals/i.test(x.k));
    return { entry: 'qualify', p: g ? g.p : null, note: 'top 2 of the playoff group' };
  }
  if (/\bopen qualifier|\bopen qual|\bopen cup\b/i.test(n) && !/closed/i.test(n)) return { entry: 'open', p: null, note: 'open qualifier' };
  return null;
}

const iso = ms => (ms ? new Date(ms).toISOString() : null);
const ms = s => (s ? Date.parse(s) : null);

async function main() {
  const prev = fs.existsSync(OUT) ? JSON.parse(fs.readFileSync(OUT, 'utf8')) : null;
  if (prev?.asof && Date.now() - Date.parse(prev.asof) < KEEP_MS && !process.argv.includes('--force')) {
    console.log('next events: pulled under 3 hours ago, kept'); return;
  }
  const KEY = process.env.FACEIT_API_KEY;
  if (!KEY) { console.log('FACEIT_API_KEY not set: nothing fetched'); return; }
  const H = { Authorization: `Bearer ${KEY}`, Accept: 'application/json' };
  async function get(u, h = H) {
    for (let a = 0; a < 3; a++) {
      try {
        const r = await fetch(u, { headers: h });
        if (r.status === 429 || r.status >= 500) { await new Promise(s => setTimeout(s, 1500 * (a + 1))); continue; }
        if (!r.ok) return null;
        return await r.json();
      } catch { await new Promise(s => setTimeout(s, 1000)); }
    }
    return null;
  }
  const esea = JSON.parse(fs.readFileSync(path.join(ROOT, 'data', 'esea.json'), 'utf8'));
  const manual = fs.existsSync(MANUAL) ? JSON.parse(fs.readFileSync(MANUAL, 'utf8')) : { registered: [], events: [] };
  const now = Date.now();

  // 1NT's five: the most official maps this season, their FACEIT elo and country
  const team = await get(`${API}/teams/${TEAM_ID}`);
  const byNick = new Map((team?.members || []).map(m => [m.nickname, m]));
  const idOf = new Map((esea.members || []).map(m => [m.nick, m.id]));
  const five = [...(esea.players || [])].sort((a, b) => (b.maps || 0) - (a.maps || 0)).slice(0, 5).map(p => {
    const id = idOf.get(p.name) || byNick.get(p.name)?.user_id;
    const elo = (esea.elos || {})[id] ?? null;
    return { name: p.name, id, elo, level: levelOf(elo), country: (byNick.get(p.name)?.country || p.country || '').toUpperCase() };
  });
  const memberIds = new Set((team?.members || []).map(m => m.user_id).concat((esea.members || []).map(m => m.id)));
  const reg = new Set(manual.registered || []);
  const events = [];
  const orgs = new Map();
  async function org(id) {
    if (!orgs.has(id)) { const o = await get(`${API}/organizers/${id}`); orgs.set(id, o ? { n: o.name, logo: o.avatar || null } : { n: null, logo: null }); }
    return orgs.get(id);
  }

  // 1. FACEIT championships
  const ups = [];
  for (let off = 0; off < 3000; off += 10) {
    const j = await get(`${API}/championships?game=cs2&type=upcoming&offset=${off}&limit=10`);
    const it = j?.items || [];
    ups.push(...it);
    if (it.length < 10) break;
  }
  let seen = 0, kept = 0;
  const drops = {};
  for (const c of ups) {
    if (c.region !== 'NA') continue;
    seen++;
    const d = readDesc(c.description);
    if (!d.prize) { drops['no cash'] = (drops['no cash'] || 0) + 1; continue; }
    const start = c.championship_start;
    if (!start || start < now) continue;
    const web = (await get(`https://www.faceit.com/api/championships/v1/championship/${c.championship_id}`, WEB))?.payload || null;
    const el = eligible(c, web, five);
    if (!el.ok) { drops[el.why] = (drops[el.why] || 0) + 1; continue; }
    // servers: every game server location FACEIT offers must be in North America
    const srv = servers(web);
    if (srv.length && !srv.every(x => NA.has(x))) { drops['servers outside NA'] = (drops['servers outside NA'] || 0) + 1; continue; }
    // registered (1NT itself, or a team holding three of 1NT's members) and the signed-up field's countries
    let mine = reg.has(`faceit:${c.championship_id}`);
    const field = [];
    for (let off = 0; off < 600 && off < (c.current_subscriptions || 0);) {
      const s = await get(`${API}/championships/${c.championship_id}/subscriptions?offset=${off}&limit=100`);
      const it = s?.items || [];
      if (!it.length) break;
      if (it.some(x => x.team?.team_id === TEAM_ID || (x.roster || []).concat((x.team?.members || []).map(m => m.user_id)).filter(u => memberIds.has(u)).length >= 3)) mine = true;
      for (const x of it) for (const m of x.team?.members || []) field.push(m.country);
      off += it.length;
    }
    // no region lock and a field mostly from outside North America = an NA listing in name only
    const na = naField(field);
    if (!web?.joinChecks?.checkRegion && na != null && na < 0.5) { drops['field outside NA'] = (drops['field outside NA'] || 0) + 1; continue; }
    if (na != null) el.notes.push(`field ${Math.round(na * 100)}% NA`);
    if (srv.length) el.notes.unshift(`${[...new Set(srv)].join('/')} servers`);
    const o = await org(c.organizer_id);
    const bo = web?.matchConfiguration?.overview?.round?.label?.en;
    kept++;
    events.push({
      id: `faceit:${c.championship_id}`, src: 'faceit', name: c.name.trim(), org: o.n, logo: o.logo || c.avatar || null,
      start: iso(start), regOpen: iso(c.subscription_start), regClose: iso(c.subscription_end), checkin: iso(c.checkin_start),
      prize: d.prize, fee: d.fee, where: 'online', format: [FMT[c.type] || c.type, bo].filter(Boolean).join(', '),
      slots: c.slots || null, subs: c.current_subscriptions ?? null, entry: 'open', notes: el.notes,
      url: (c.faceit_url || '').replace('{lang}', 'en'), signup: d.signup || (c.faceit_url || '').replace('{lang}', 'en'), reg: mine,
      status: c.status,
    });
  }
  console.log(`FACEIT: ${ups.length} upcoming, ${seen} NA, ${kept} kept; dropped ${JSON.stringify(drops)}`);

  // 2. ESEA League: the next season's registration
  const seasons = (await get(`https://www.faceit.com/api/team-leagues/v2/leagues/${ESEA_LEAGUE}/seasons`, WEB))?.payload || [];
  const names = [];
  for (let off = 0; off < 200; off += 100) { const j = await get(`${API}/teams/${TEAM_ID}/tournaments?offset=${off}&limit=100`); names.push(...(j?.items || []).map(x => x.name)); if ((j?.items || []).length < 100) break; }
  for (const s of seasons) {
    if (!(s.season_number > (esea.season || 0)) || ms(s.time_start) < now) continue;
    const sn = s.season_number;
    events.push({
      id: `esea:s${sn}`, src: 'esea', name: `ESEA League Season ${sn}`, org: 'ESEA', logo: '/img/1nt/esea-mark.svg',
      start: s.time_start, end: s.time_end, regOpen: s.registration_start, regClose: s.registration_end, rosterLock: s.roster_lock_at,
      prize: s.total_prize_pool || null, fee: null, where: 'online', format: 'league, then playoffs',
      slots: null, subs: s.current_team_count ?? null, entry: 'league',
      notes: [`division from the S${sn - 1} finish`, `roster up to ${s.roster_max_size || 12}`, s.roster_lock_at ? `roster lock ${s.roster_lock_at.slice(0, 10)}` : null].filter(Boolean),
      url: `https://www.faceit.com/en/teams/${TEAM_ID}/leagues`, signup: `https://www.faceit.com/en/teams/${TEAM_ID}/leagues`,
      reg: reg.has(`esea:s${sn}`) || names.some(n => new RegExp(`\\bS${sn}\\b`).test(n || '')), status: s.status,
    });
  }

  // 3. bo3.gg: open qualifiers and the Season Finals path
  const bo = [];
  for (let p = 0; p < 8; p++) {
    const j = await get(`https://api.bo3.gg/api/v1/tournaments?page[offset]=${p * 50}&page[limit]=50&filter[tournaments.status][eq]=upcoming&sort=start_date`, WEB);
    const r = j?.results || []; bo.push(...r); if (r.length < 50) break;
  }
  const po = esea.bracket?.odds?.po || null;
  for (const t of bo) {
    if (t.region_id !== 1 || !(t.prize > 0)) continue;
    const e = bo3Entry(t, po, esea.season);
    if (!e) continue;
    events.push({
      id: `bo3:${t.slug}`, src: 'bo3', name: t.name, org: /^ESEA/.test(t.name) ? 'ESEA' : null,
      logo: /^ESEA/.test(t.name) ? '/img/1nt/esea-mark.svg' : t.image_versions?.['50x50'] || t.image_url || null,
      start: t.start_date, end: t.end_date, regOpen: null, regClose: null, prize: t.prize, fee: null,
      where: t.event_type === 'lan' ? 'LAN' : 'online', format: null, slots: null, subs: null, entry: e.entry, p: e.p,
      notes: [e.note], url: `https://bo3.gg/tournaments/${t.slug}`, signup: null, reg: reg.has(`bo3:${t.slug}`),
    });
  }

  // 4. hand-kept events (organisers no source lists)
  for (const m of manual.events || []) {
    if (ms(m.start) < now) continue;
    events.push({ src: 'manual', entry: 'open', notes: [], fee: null, where: 'online', ...m, reg: !!m.reg || reg.has(m.id) });
  }

  events.sort((a, b) => ms(a.start) - ms(b.start));
  const out = {
    asof: new Date().toISOString(),
    five: five.map(p => ({ n: p.name, elo: p.elo, lv: p.level, c: p.country })),
    scanned: { faceit: ups.length, faceitNA: seen, bo3: bo.length },
    events,
  };
  fs.writeFileSync(OUT, JSON.stringify(out, null, 1) + '\n');
  console.log(`next events: ${events.length} written (${events.filter(e => e.reg).length} registered)`);
}

function test() {
  const checks = [];
  const a = readDesc('SOFLO SLAM 3 | $1,000 CS2 Tournament\n\nSIGN UP HERE: https://sofloesports.com\n\n- Entry Fee: $50 per team\n- Prize Pool: Scaling prize pool, capped at $1,000\n- Team Cap: 64 teams');
  checks.push(['prize, fee and signup from a description', a.prize === 1000 && a.fee === 50 && a.signup === 'https://sofloesports.com']);
  const b = readDesc('$ Призовой фонд: $1000\n\n1 место: $500\n2 место: $300\n3 место: $200');
  checks.push(['prize line beats the placings', b.prize === 1000 && b.fee === null]);
  checks.push(['placings add up when no pool line', readDesc('1st: $300\n2nd: $150\n3rd: $50').prize === 500]);
  checks.push(['k amounts', readDesc('Prize pool: $2.5k').prize === 2500]);
  checks.push(['no cash, no prize', readDesc('Win FACEIT points and glory').prize === 0]);
  checks.push(['elo cap', readDesc('Teams max 2000 elo average').eloCap === 2000 && readDesc('ELO cap: 1800').eloCap === 1800]);
  checks.push(['free entry', readDesc('Free entry\nPrize pool $500').fee === 0]);
  checks.push(['levels', levelOf(2001) === 10 && levelOf(2000) === 9 && levelOf(1201) === 6 && levelOf(400) === 1 && levelOf(null) === null]);
  const five = [2811, 2511, 2459, 2395, 2198].map((elo, i) => ({ name: 'p' + i, elo, level: levelOf(elo), country: i === 2 ? 'DK' : 'US' }));
  const C = (jc, desc = '') => ({ join_checks: { allowed_team_types: ['premade', 'mix'], join_policy: 'public', min_skill_level: 1, max_skill_level: 10, ...jc }, description: desc });
  checks.push(['open 5v5 passes', eligible(C({}), null, five).ok]);
  checks.push(['solo cups drop', !eligible(C({ allowed_team_types: ['user'] }), null, five).ok]);
  checks.push(['skill caps drop a level-10 five', !eligible(C({ max_skill_level: 8 }), null, five).ok]);
  checks.push(['invite only drops', !eligible(C({ join_policy: 'invite' }), null, five).ok]);
  checks.push(['2v2 drops', !eligible(C({}), { matchConfiguration: { overview: { team_size: 2 } } }, five).ok]);
  checks.push(['elo cap drops', !eligible(C({}, 'max 2500 elo'), null, five).ok]);
  const g = eligible(C({ whitelist_geo_countries: ['US', 'CA'], whitelist_geo_countries_min_players: 0 }), null, five);
  checks.push(['country whitelist keeps the row with a note', g.ok && g.notes.some(n => /outside/.test(n))]);
  const po = { out: false, goals: [{ k: 'Season Finals', p: 0.0014 }] };
  checks.push(['ESEA finals while alive', bo3Entry({ name: 'ESEA Season 59: North American Finals' }, po, 59)?.p === 0.0014]);
  checks.push(['ESEA finals once out', bo3Entry({ name: 'ESEA Season 59: North American Finals' }, { ...po, out: true }, 59) === null]);
  checks.push(['invite cups out', bo3Entry({ name: 'ESL Challenger League Season 52: North America - Cup 4' }, po, 59) === null]);
  checks.push(['open qualifiers in', bo3Entry({ name: 'BLAST Open Spring 2027: North America Open Qualifier' }, po, 59)?.entry === 'open']);
  const loc = v => ({ matchConfiguration: { tree: { location: { values: { value: v } } } } });
  checks.push(['server flags', servers(loc([{ image_sm: 'https://x/images/flags/v1/us.jpg?w=1' }, { image_sm: 'https://x/images/flags/v1/de.jpg' }])).join() === 'US,DE' && servers(loc({ image_sm: '/flags/v1/ca.jpg' })).join() === 'CA' && servers(null).length === 0]);
  checks.push(['a mostly foreign field reads under half', naField(['RU', 'RU', 'RU', 'UA', 'US', 'CA', 'JP']) < 0.5 && naField(['US', 'US', 'CA', 'us', 'RU']) === 0.8 && naField(['US']) === null]);
  if (fs.existsSync(OUT)) {
    const d = JSON.parse(fs.readFileSync(OUT, 'utf8'));
    checks.push(['file shape', Array.isArray(d.events) && d.events.every(e => e.id && e.name && e.start && 'reg' in e && (e.prize == null || e.prize > 0))]);
  }
  let bad = 0; for (const [n, ok] of checks) if (!ok) { bad++; console.log('FAIL', n); }
  console.log(bad ? `${bad} failed` : `next_events: ${checks.length} checks ok`);
  process.exit(bad ? 1 : 0);
}

if (process.argv.includes('--test')) test();
else await main();
