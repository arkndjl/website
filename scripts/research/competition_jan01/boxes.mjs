// ESPN college box scores, offense and defense, every FBS game 2017-25 (scripts/.cache/cfb/boxall/<id>.json, pulled once).
//   node scripts/research/competition_jan01/boxes.mjs [first last]
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { fetchGames } from '../../cfb_teams.mjs';
const ROOT = path.join(path.dirname(fileURLToPath(import.meta.url)), '..', '..', '..');
const DIR = path.join(ROOT, 'scripts', '.cache', 'cfb', 'boxall'), GD = path.join(ROOT, 'scripts', '.cache', 'av');
fs.mkdirSync(DIR, { recursive: true }); fs.mkdirSync(GD, { recursive: true });
const UA = 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/141.0.0.0 Safari/537.36';
const sleep = ms => new Promise(r => setTimeout(r, ms));
const num = s => { const v = parseFloat(s); return Number.isFinite(v) ? v : 0; };
const KEEP = { passing: ['C/ATT', 'YDS', 'TD', 'INT'], rushing: ['CAR', 'YDS', 'TD'], receiving: ['REC', 'YDS', 'TD'],
  defensive: ['TOT', 'SOLO', 'SACKS', 'TFL', 'PD', 'QB HUR', 'TD'], interceptions: ['INT'] };
function compact(id, d) {
  const teams = {};
  for (const t of d?.boxscore?.players || []) {
    const P = (teams[t.team.id] = {});
    for (const s of t.statistics || []) {
      const keys = KEEP[s.name]; if (!keys) continue; const L = s.labels || [];
      for (const a of s.athletes || []) {
        const aid = a.athlete?.id; if (!aid) continue; const v = a.stats || [], p = (P[aid] ||= { n: a.athlete.displayName });
        const o = (p[s.name] = {});
        for (const k of keys) { const i = L.indexOf(k); if (i < 0) continue;
          if (k === 'C/ATT') { const [c, at] = (v[i] || '0/0').split('/').map(num); o.cmp = c; o.att = at; } else o[k] = num(v[i]); }
      }
    }
  }
  return { id, teams };
}
async function pull(id) {
  for (let i = 0; i < 4; i++) {
    try { const r = await fetch(`https://site.api.espn.com/apis/site/v2/sports/football/college-football/summary?event=${id}`, { headers: { 'user-agent': UA } }); if (r.ok) return await r.json(); } catch {}
    await sleep(1500 * 2 ** i);
  }
  return null;
}
const [a, b] = [+(process.argv[2] || 2017), +(process.argv[3] || 2025)];
for (let y = a; y <= b; y++) {
  const gf = path.join(GD, `games${y}.json`);
  let G = fs.existsSync(gf) ? JSON.parse(fs.readFileSync(gf)) : null;
  if (!G) { G = await fetchGames(y); fs.writeFileSync(gf, JSON.stringify(G)); }
  const todo = G.filter(g => g.done && !fs.existsSync(path.join(DIR, `${g.id}.json`))).map(g => g.id);
  let i = 0, got = 0;
  await Promise.all(Array.from({ length: 8 }, async () => { while (i < todo.length) { const id = todo[i++], d = await pull(id); if (!d) continue;
    const c = compact(id, d); if (Object.keys(c.teams).length < 2) continue; fs.writeFileSync(path.join(DIR, `${id}.json`), JSON.stringify(c)); got++; } }));
  console.log(y, G.length, 'games', got, 'pulled of', todo.length);
}
