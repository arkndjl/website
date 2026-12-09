// CFB: the history walk (2015-2025, the committed ESPN history) with the ranking's own parts for every FBS team each
// week and each season's walk-forward weights, for cfb.py (prereg.md).
//   node scripts/research/rank_vs_public_dec09/cfb.mjs     -> scripts/.cache/vs_public/cfb/walk.json.gz
// The history file ends at 2025, so the walk runs with 2025 as its last season; liveInput only asks that the season's
// scoreboard cache exists, and an empty marker stands in for it on a fresh clone.
import zlib from 'node:zlib'; import fs from 'node:fs'; import path from 'node:path'; import { fileURLToPath } from 'node:url';
const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..', '..', '..') + '/';
const SEASON = 2025, mark = ROOT + `scripts/.cache/cfb/espn_hist/games${SEASON}.json`;
if (!fs.existsSync(mark)) { fs.mkdirSync(path.dirname(mark), { recursive: true }); fs.writeFileSync(mark, '[{}]'); }
const { liveInput } = await import(ROOT + 'scripts/cfb_espn_md.mjs');
const { runModel, HIST_FIT, _internals: I } = await import(ROOT + 'scripts/cfb_model.mjs');
const data = liveInput(SEASON);
data.roster = JSON.parse(fs.readFileSync(ROOT + 'scripts/data/cfb_roster_feats.json', 'utf8')).feats;
const rw = ROOT + 'scripts/.cache/cfb/ret_war.json';
data.pfnRet = fs.existsSync(rw) ? JSON.parse(fs.readFileSync(rw, 'utf8')) : {}; data.weather = {};
data.fpi = JSON.parse(zlib.gunzipSync(fs.readFileSync(ROOT + 'scripts/data/public_ratings/cfb_fpi.json.gz')));
const snaps = {}, betas = {}; let feats = null;
I.setHook({ week: (S, w, st, fbs) => { (snaps[S] ||= {})[w] = Object.fromEntries([...fbs].map(t => [t, I.teamX(st, t, S).map(v => Math.round(v * 1e4) / 1e4)])); },
  fit: (S, beta, F) => { betas[S] = beta; feats = F; } });
const mdl = await runModel(data, SEASON, { hist: { ...HIST_FIT, wf: true }, sim: false });
I.setHook(null);
const games = mdl.wf.map(q => ({ id: q.r.id, S: q.r.S, w: q.r.w, date: q.r.date, h: q.r.h, a: q.r.a, hn: q.r.hn, an: q.r.an, n: q.r.n ? 1 : 0, y: q.r.m, line: q.r.close ?? null,
  m: q.m, m0: q.m0, fold: q.fold, fcs: !(snaps[q.r.S]?.[q.r.w]?.[q.r.h] && snaps[q.r.S]?.[q.r.w]?.[q.r.a]) }));
const out = ROOT + 'scripts/.cache/vs_public/cfb/walk.json.gz'; fs.mkdirSync(path.dirname(out), { recursive: true });
fs.writeFileSync(out, zlib.gzipSync(JSON.stringify({ feats, betas, snaps, games })));
console.log(games.length, 'games', Object.keys(betas).join(' '), feats.join(' '), JSON.stringify(games.at(-1)));
