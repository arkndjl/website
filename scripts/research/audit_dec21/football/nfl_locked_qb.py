"""Tests C and D of prereg.md: the usual quarterback of a club whose seed is fixed, and that club's last week in its ratings.
  python3 scripts/research/audit_dec21/football/nfl_locked_qb.py     # nflverse files in scripts/.cache/nfl; writes cd.json
Reads nothing past the 2025 season."""
import collections, copy, csv, json, math, os, random, sys
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(os.path.join(HERE, '..', '..', '..', '..'))
sys.path.insert(0, os.path.join(ROOT, 'scripts'))
import nfl_games as N
LAST = 2025
F = json.load(open(N.FIT)); B = F['coef']
games, box, qbs = N.load(LAST); N.index_qbs(qbs, games); N.load_qb_teams(LAST)
games = [g for g in games if int(g['season']) <= LAST]


def locks(y, n=400):
    sg, res = N.season_results(games, y); wk = max(int(g['week']) for g in sg)
    lg = N.League([(g['home_team'], g['away_team']) for g in sg], 3 if y >= 2020 else 2)
    rng = random.Random(y); seen = collections.defaultdict(set)
    for _ in range(n):
        r = [float(rng.random() < .5) if int(g['week']) == wk else x for g, x in zip(sg, res)]
        s, _w = lg.seeds(r, rng); pos = {t: j for c in s.values() for j, t in enumerate(c)}
        for t in lg.T: seen[t].add(pos.get(t))
    return wk, {t for t, v in seen.items() if len(v) == 1 and v != {None}}


L = {y: locks(y) for y in range(2015, LAST + 1)}
rep = collections.defaultdict(dict)
for y in L:
    for r in csv.DictReader(open(os.path.join(N.CACHE, f'injuries_{y}.csv'))):
        if int(r['week']) == L[y][0]: rep[y][r['gsis_id']] = r['report_status']
lastwk = lambda g: g['game_type'] == 'REG' and int(g['season']) in L and int(g['week']) == L[int(g['season'])][0]
mar = lambda x: sum(B.get(f, 0.0) * x[f] for f in N.FEATS)
inj = N.injury_history(games, list(L))
t_ = lambda x: float(np.mean(x) / (np.std(x, ddof=1) / math.sqrt(len(x)))) if len(x) > 2 else None


def feat(m, g):
    x, _ = m.feats(g); r = inj.get(g['game_id'])
    if r: x['inj'] = (r[2] + r[3]) - (r[0] + r[1]); x['ir'] = r[5] - r[4]
    return x


# ---- C
m = N.Model(**F['params']); starts = collections.defaultdict(collections.Counter); plays = collections.defaultdict(collections.Counter)
C, base = [], {}
for g in games:
    y = int(g['season'])
    x = feat(m, g)
    if g['game_type'] == 'REG' and y in L:
        for sd, sgn in (('home', 1), ('away', -1)):
            t = N.team(g[f'{sd}_team'])
            if lastwk(g) and t in L[y][1]:
                u = starts[(y, t)].most_common(1)[0][0]; s = g[f'{sd}_qb_id']; sat = u != s
                if rep[y].get(u) in ('Out', 'Doubtful'): continue
                alt = s if sat else next((q for q, _ in plays[(y, t)].most_common() if q != u), None)
                v = lambda q: m.qbval(q) if q else m.repl
                # margin at the usual starter, and what the next man takes off it
                now = mar(x) + sgn * B['qb'] * 38 * (v(u) - v(s)); d = sgn * B['qb'] * 38 * (v(alt) - v(u))
                C.append(dict(y=y, t=t, sat=sat, m0=now, d=d, L=N.num(g['spread_line'], None), res=N.num(g['result'])))
    m.update(g, box, qbs)
    if g['game_type'] == 'REG' and y in L:
        for sd in ('home', 'away'):
            t = N.team(g[f'{sd}_team']); starts[(y, t)][g[f'{sd}_qb_id']] += 1
            for q, z in N.qbs_for(qbs, g['game_id'], t): plays[(y, t)][q] += z['plays']
dC, dR, by = [], [], collections.defaultdict(list)
for c in C:
    if c['y'] < 2017 or c['L'] is None: continue
    pr = [z for z in C if z['y'] < c['y']]; p = (sum(not z['sat'] for z in pr) + 1) / (len(pr) + 2)
    m1 = c['m0'] + (1 - p) * c['d']
    dC.append(abs(m1 - c['L']) - abs(c['m0'] - c['L'])); dR.append(abs(m1 - c['res']) - abs(c['m0'] - c['res'])); by[c['y']].append(dC[-1])
out = {'C': dict(rows=len(C), sat=sum(c['sat'] for c in C), n=len(dC), dClose=float(np.mean(dC)), tClose=t_(dC), dRes=float(np.mean(dR)), tRes=t_(dR),
       bySeason={k: [len(v), round(float(np.mean(v)), 2)] for k, v in by.items()}, pLive=(sum(not z['sat'] for z in C) + 1) / (len(C) + 2),
       clubs=[(c['y'], c['t'], c['sat'], round(c['m0'], 1), round(c['d'], 1), c['L']) for c in C])}

# ---- D
KEEP = ('elo', 'off', 'dfn', 'pf', 'pa', 'qbt', 'mkt', 'tm')


def walk(hold):
    m = N.Model(**F['params']); r = {}
    for g in games:
        r[g['game_id']] = mar(feat(m, g))
        old = {}
        if hold and lastwk(g):
            for t in {N.team(g['home_team']), N.team(g['away_team'])} & L[int(g['season'])][1]:
                old[t] = {k: copy.copy(getattr(m, k)[t]) for k in KEEP}
        m.update(g, box, qbs)
        for t, v in old.items():
            for k in KEEP: getattr(m, k)[t] = v[k]
    return r


a, b = walk(False), walk(True); D = []
for g in games:
    y = int(g['season'])
    if g['game_type'] == 'REG' or y not in L or not ({N.team(g['home_team']), N.team(g['away_team'])} & L[y][1]): continue
    l, res, i = N.num(g['spread_line'], None), N.num(g['result']), g['game_id']
    if l is not None: D.append((abs(b[i] - l) - abs(a[i] - l), abs(b[i] - res) - abs(a[i] - res), b[i] - a[i]))
D = np.array(D)
out['D'] = dict(n=len(D), dClose=float(D[:, 0].mean()), tClose=t_(D[:, 0]), dRes=float(D[:, 1].mean()), tRes=t_(D[:, 1]), moved=float(np.abs(D[:, 2]).mean()))
json.dump(out, open(os.path.join(HERE, 'cd.json'), 'w'), indent=1); print(json.dumps(out))
