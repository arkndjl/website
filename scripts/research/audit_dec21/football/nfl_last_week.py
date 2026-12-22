"""Test B of prereg.md: the NFL's last week, clubs whose playoff seed is fixed and clubs that are out.
  python3 scripts/research/audit_dec21/football/nfl_last_week.py <games.csv>     # nflverse games.csv; prints and writes b.json
Reads nothing past the 2025 season."""
import collections, csv, gzip, json, math, os, random, sys
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(os.path.join(HERE, '..', '..', '..', '..'))
sys.path.insert(0, os.path.join(ROOT, 'scripts'))
import nfl_games as N
LAST = 2025
G = [g for g in csv.DictReader(open(sys.argv[1])) if int(g['season']) <= LAST]
WF = {r['id']: r for r in json.load(gzip.open(os.path.join(ROOT, 'scripts', 'data', 'games_wf', 'nfl.json.gz'))) if r['S'] <= LAST}


def flags(y, n=400):
    sg, res = N.season_results(G, y)
    wk = max(int(g['week']) for g in sg)
    lg = N.League([(g['home_team'], g['away_team']) for g in sg], 3 if y >= 2020 else 2)
    base = [None if int(g['week']) == wk else r for g, r in zip(sg, res)]
    k = [i for i, g in enumerate(sg) if int(g['week']) == wk]
    rng = random.Random(y); seen = collections.defaultdict(set)
    for _ in range(n):
        r = list(base)
        for i in k: r[i] = float(rng.random() < .5)
        s, _w = lg.seeds(r, rng); pos = {t: j for c in s.values() for j, t in enumerate(c)}
        for t in lg.T: seen[t].add(pos.get(t))
    f = {t: ('out' if v == {None} else 'lock' if len(v) == 1 else None) for t, v in seen.items()}
    qb = {}                                                    # most starts before the last week, and who started it
    for t in lg.T:
        c = collections.Counter(); last = None
        for g in sg:
            for sd in ('home', 'away'):
                if N.team(g[f'{sd}_team']) == t:
                    if int(g['week']) < wk: c[g[f'{sd}_qb_id']] += 1
                    else: last = g[f'{sd}_qb_id']
        qb[t] = int(c.most_common(1)[0][0] == last)
    return f, [sg[i] for i in k], qb


rows, starts = [], collections.defaultdict(list)
for y in range(2015, LAST + 1):
    f, gs, qb = flags(y)
    print(y, 'locked', sorted(t for t in f if f[t] == 'lock'), 'out', sum(v == 'out' for v in f.values()))
    for t in f: starts[f[t] or 'live'].append(qb[t])
    for g in gs:
        r = WF.get(g['game_id'])
        if not r or r['L'] is None: continue
        h, a = N.team(g['home_team']), N.team(g['away_team'])
        rows.append((y, r['m'], r['L'], r['res'], *[(f[a] == k) - (f[h] == k) for k in ('lock', 'out')]))
R = np.array(rows, float)


def walk(cols, ys):
    d, e, B = [], [], {}
    for y in ys:
        tr, te = R[R[:, 0] < y], R[R[:, 0] == y]
        X = tr[:, cols]; b = np.linalg.solve(X.T @ X + 4 * np.eye(len(cols)), X.T @ (tr[:, 2] - tr[:, 1]))
        m = te[:, 1] + te[:, cols] @ b; B[int(y)] = b.round(2).tolist()
        d += list(np.abs(m - te[:, 2]) - np.abs(te[:, 1] - te[:, 2])); e += list(np.abs(m - te[:, 3]) - np.abs(te[:, 1] - te[:, 3]))
    t = lambda x: float(np.mean(x) / (np.std(x, ddof=1) / math.sqrt(len(x))))
    return dict(n=len(d), dClose=round(float(np.mean(d)), 3), tClose=round(t(d), 2), dRes=round(float(np.mean(e)), 3), tRes=round(t(e), 2), b=B)


out = {'rows': len(R), 'qbStarts': {k: [len(v), round(sum(v) / len(v), 3)] for k, v in starts.items()}}
for nm, c in (('both', [4, 5]), ('lock', [4]), ('out', [5])):
    out[nm] = {'tune': walk(c, range(2017, 2021)), 'held': walk(c, range(2021, LAST + 1))}
json.dump(out, open(os.path.join(HERE, 'b.json'), 'w'), indent=1); print(json.dumps(out, indent=1))
