"""A portal entrant's own chance of playing for his old school again, against the flat rate (prereg.md, test registered first).
Needs the ESPN boxes: python3 scripts/cfb_roster_hist.py 2020 2025
  python3 scripts/research/audit_jan02/cfb/portal_back.py     # writes portal_back.json"""
import collections, datetime, gzip, json, math, os, re, sys
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(os.path.join(HERE, '..', '..', '..', '..'))
sys.path.insert(0, os.path.join(ROOT, 'scripts'))
import cfb_optout as O, names as NM
norm = lambda s: re.sub(r'[^a-z0-9 ]', '', NM.fold(s).lower()).strip()
gz = lambda f: json.load(gzip.open(os.path.join(ROOT, 'scripts', 'data', f)))
P = collections.defaultdict(list)
for n, pos, fr, to, d, cls in gz('cfb_portal_hist.json.gz'): P[(cls, NM.key(n))].append((norm(fr or ''), pos, d))
RT = {(y, NM.key(n), norm(t or '')): r for n, pos, t, y, st, r in gz('cfb_portal_ratings.json.gz') if r}
G = {'QB': 'QB', 'RB': 'RB', 'FB': 'RB', 'APB': 'RB', 'WR': 'WR', 'TE': 'TE', 'OT': 'OL', 'OG': 'OL', 'IOL': 'OL', 'OC': 'OL', 'OL': 'OL', 'DL': 'DL', 'DT': 'DL',
     'EDGE': 'DL', 'SDE': 'DL', 'WDE': 'DL', 'DE': 'DL', 'LB': 'LB', 'ILB': 'LB', 'OLB': 'LB', 'CB': 'DB', 'S': 'DB', 'DB': 'DB'}
P4 = {'1', '4', '5', '8', '9'}        # ACC, Big 12, Big Ten, SEC, Pac-12 (ESPN conference ids; the Pac-12 to 2023)
play = {}
for S in range(2020, 2026):
    A = collections.defaultdict(lambda: collections.defaultdict(lambda: [0, 0])); N, T, C = {}, {}, {}
    for g in O.board(S):
        T[g['h']] = norm(g['hn']); T[g['a']] = norm(g['an']); C[g['h']] = str(g.get('hcf') or ''); C[g['a']] = str(g.get('acf') or '')
        for t, Q in ((O.box(g['id']) or {}) if g['done'] and g['st'] == 2 else {}).items():
            for a, r in Q.items(): A[a][t][0] += O.yds(r); A[a][t][1] += 1; N[a] = r.get('n')
    play[S] = (A, N, T, C)
rows = []
for S in range(2020, 2025):
    A, N, T, C = play[S]; B = play[S + 1][0]; tot = collections.Counter(); mates = collections.Counter(); R = []
    for a in A:
        for t, (y, g) in A[a].items(): tot[t] += max(0, y)
    for a, ts in A.items():
        t = max(ts, key=lambda k: ts[k][1])
        hit = [x for x in P.get((S + 1, NM.key(N[a] or '')), []) if x[0] and (T.get(t, '') + ' ').startswith(x[0] + ' ') and x[2] and x[2] < f'{S + 1}-02-15']
        if not hit: continue
        mates[t] += 1; fr, pos, d = hit[0]; rt = RT.get((S + 1, NM.key(N[a]), fr))
        days = (datetime.date.fromisoformat(d[:10]) - datetime.date(S, 12, 1)).days
        R.append([a, t, G.get(pos, 'ST'), C.get(t) in P4, C.get(t), max(0, ts[t][0]) / max(1, tot[t]), ts[t][1], max(-60, min(75, days)), rt, int(bool(B.get(a) and t in B[a]))])
    rows += [(S, *r, mates[r[1]]) for r in R]
pos = sorted({r[3] for r in rows})[1:]
X = np.array([[*(r[3] == p for p in pos), r[4], r[6], math.sqrt(r[6]), r[7], r[8], r[8] > 40, r[9] is not None, (r[9] or .83) - .83, math.log(r[11])] for r in rows], float)
names = [*('pos_' + p for p in pos), 'P4', 'yards share', 'sqrt share', 'games', 'days', 'after Jan 10', 'rated', 'rating', 'ln teammates']
y = np.array([r[10] for r in rows], float); ses = np.array([r[0] for r in rows]); cl = [(r[0], r[2]) for r in rows]
def fit(X, y, lam=5.0):
    mu, sd = X.mean(0), X.std(0) + 1e-9; Z = np.c_[np.ones(len(X)), (X - mu) / sd]; b = np.zeros(Z.shape[1]); L = lam * np.eye(len(b)); L[0, 0] = 0
    for _ in range(40):
        p = 1 / (1 + np.exp(-Z @ b)); s = np.linalg.solve((Z * (p * (1 - p))[:, None]).T @ Z + L, Z.T @ (y - p) - L @ b); b += s
        if abs(s).max() < 1e-9: break
    return lambda Q: 1 / (1 + np.exp(-np.c_[np.ones(len(Q)), (Q - mu) / sd] @ b)), b[1:]
ll = lambda p, y: -(y * np.log(p) + (1 - y) * np.log(1 - p))
def read(train, X=X):
    d, k = [], []; by = {}
    for S in sorted(set(ses)):
        tr, te = train(S), ses == S
        if not tr.any() or y[tr].sum() < 10: continue
        f, _ = fit(X[tr], y[tr]); a, b = ll(f(X[te]), y[te]), ll(np.full(te.sum(), y[tr].mean()), y[te])
        by[int(S)] = [round(b.mean(), 4), round(a.mean(), 4)]; d += list(a - b); k += [c for c, t in zip(cl, te) if t]
    d = np.array(d); m = d.mean(); g = collections.defaultdict(float)
    for c, v in zip(k, d): g[c] += v - m
    return {'n': len(d), 'd': round(m, 5), 't': round(m / (math.sqrt(sum(v * v for v in g.values())) / len(d)), 2), 'bySeason': by}
res = {'rows': len(rows), 'back': round(float(y.mean()), 4), 'loso': read(lambda S: ses != S), 'forward': read(lambda S: ses < S),
       'coef': dict(zip(names, (round(float(v), 3) for v in fit(X, y)[1])))}
# a check after the registered read: whether he has a 247 rating carries the gain, and the file was pulled after each cycle had
# ended, so a player who went back may simply never have been rated. Without the two rating inputs:
keep = [i for i, n in enumerate(names) if n not in ('rated', 'rating')]
res['noRating'] = {'loso': read(lambda S: ses != S, X[:, keep]), 'forward': read(lambda S: ses < S, X[:, keep])}
rt = np.array([r[9] is not None for r in rows]); res['backRated'], res['backUnrated'] = round(float(y[rt].mean()), 4), round(float(y[~rt].mean()), 4)
json.dump(res, open(os.path.join(HERE, 'portal_back.json'), 'w'), indent=1); print(json.dumps(res, indent=1))
