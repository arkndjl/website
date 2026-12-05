#!/usr/bin/env python3
"""H1 of prereg.md: the live-rank attenuation refit, held out by class (2022-26)."""
import csv, json, math, os, sys, collections, datetime as dt
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(os.path.join(HERE, '..', '..', '..'))
sys.path.insert(0, os.path.join(ROOT, 'scripts')); sys.argv = sys.argv[:1]
import cbb_data as D, names as N, cbb_intl as CI
B = os.environ.get('CBB_BOARDS', '/mnt/project-files/cbb/boards')

def rows(fn):
    return list(csv.DictReader(open(os.path.join(B, fn))))

nc = collections.defaultdict(lambda: collections.defaultdict(list))
for r in rows('noceilings.csv'): nc[int(r['draft_year'])][r['board_date']].append((int(r['rank']), r['name']))
es = collections.defaultdict(list)
for r in rows('espn.csv'):
    if r['rank']: es[int(r['draft_year'])].append((int(r['rank']), r['name']))
nxt = collections.defaultdict(set)       # names on the next class's boards (went back)
for r in rows('all_boards.csv'): nxt[int(r['draft_year'])].add(r['name'])
for f in os.listdir(os.path.join(ROOT, 'scripts', 'data', 'cbb_boards')):
    for r in csv.DictReader(open(os.path.join(ROOT, 'scripts', 'data', 'cbb_boards', f))): nxt[2027].add(r.get('name') or '')
YEARS = [y for y in range(2022, 2027) if y in nc and es.get(y)]

def find(name, pool, matcher):
    if matcher == 'norm':
        k = D.norm(name); return next((rk for rk, n in pool if D.norm(n) == k), None)
    best = [(rk, N.strength(name, n)) for rk, n in pool]
    best = [b for b in best if b[1] >= 2]
    return min(best)[0] if best else None

def went_back(name, y):
    return any(N.strength(name, n) >= 2 for n in nxt.get(y + 1, ()))

def pairs(y, variant):
    """(-ln board rank, -ln June rank) for a class under a map variant"""
    if variant == 'old':
        d = min(nc[y]); matcher, drop = 'norm', False
    else:
        tgt = dt.date(y - 1, 12, 5)
        d = min(nc[y], key=lambda s: abs((dt.date.fromisoformat(s) - tgt).days)); matcher, drop = 'names', True
    dep = max(r for r, _ in es[y]); out = []
    for rk, n in nc[y][d]:
        j = find(n, es[y], matcher)
        if j is None and drop and went_back(n, y): continue
        out.append((-math.log(rk), -math.log(j if j else 1.5 * dep), n, rk))
    return out

def fit(P):
    X = np.array([p[0] for p in P]); Y = np.array([p[1] for p in P])
    b, a = np.polyfit(X, Y, 1); s = float(np.std(Y - (a + b * X), ddof=2))
    return {'a': float(a), 'b': float(b), 'sd': s}

# the evaluation set: each class's December board (top 30), June rank by the shared matcher, returners out
def evalset(y):
    tgt = dt.date(y - 1, 12, 5)
    d = min(nc[y], key=lambda s: abs((dt.date.fromisoformat(s) - tgt).days)); dep = max(r for r, _ in es[y]); out = []
    for rk, n in nc[y][d]:
        if rk > 30: continue
        j = find(n, es[y], 'names')
        if j is None and went_back(n, y): continue
        out.append((y, n, rk, j if j else 1.5 * dep))
    return d, out

fitj = json.load(open(os.path.join(ROOT, 'scripts', 'data', 'cbb_intl_fit.json'))); m = fitj['model']
CI.F.TOP_MEAN = m['topMean']
live = json.load(open(os.path.join(ROOT, 'static', 'data', 'cbb-intl.json')))
lab = {v: k for k, v in CI.LABEL.items()}
jok = {lab.get(p[0], p[0]): p[2] for p in live['rows'][0][23]}
mean = {k: mu for k, mu in zip(m['kept'], m['mean'])}
REFS = {'joksimovic': jok, 'mean': dict(mean)}

def E_at(f, lr):
    g = dict(f); g['lr'] = lr; g['top'] = max(0.0, lr + math.log(10)); return CI.ev_model(m, g)[0]

def E_att(f, lrb, att):
    g = dict(f); g['lr_board'] = lrb; return CI.ev_model(m, g, att)[0]

res = {'years': YEARS, 'folds': {}, 'refs': {}}
ES = {y: evalset(y) for y in YEARS}
for ref, f in REFS.items():
    L = {'old': [], 'new': []}; LL = {'old': [], 'new': []}; cl = []
    for y in YEARS:
        maps = {v: fit([p for z in YEARS if z != y for p in pairs(z, v)]) for v in ('old', 'new')}
        res['folds'][y] = {v: {k: round(x, 3) for k, x in a.items()} for v, a in maps.items()}
        for (_, n, rk, j) in ES[y][1]:
            T = E_at(f, -math.log(j))
            for v, a in maps.items():
                P = E_att(f, -math.log(rk), a); L[v].append(P - T)
                mu = a['a'] + a['b'] * -math.log(rk); z = (-math.log(j) - mu) / a['sd']
                LL[v].append(-0.5 * z * z - math.log(a['sd']))
            cl.append(y)
    eo, en = np.array(L['old']), np.array(L['new']); cl = np.array(cl)
    dsq = en ** 2 - eo ** 2
    # cluster-robust t by class
    g = [dsq[cl == y].sum() for y in YEARS]; n = len(dsq)
    se = math.sqrt(len(YEARS) / (len(YEARS) - 1) * sum((gi - dsq.mean() * (cl == y).sum()) ** 2 for gi, y in zip(g, YEARS))) / n
    tp = float(dsq.mean() / (dsq.std(ddof=1) / math.sqrt(n)))
    dll = np.array(LL['new']) - np.array(LL['old'])
    res['refs'][ref] = {'n': n, 'mse_old': round(float((eo ** 2).mean()), 3), 'mse_new': round(float((en ** 2).mean()), 3),
                        'bias_old': round(float(eo.mean()), 3), 'bias_new': round(float(en.mean()), 3),
                        't_player': round(tp, 2), 't_class': round(float(dsq.mean() / se), 2) if se else None,
                        'll_old': round(float(np.mean(LL['old'])), 4), 'll_new': round(float(np.mean(LL['new'])), 4),
                        'll_t': round(float(dll.mean() / (dll.std(ddof=1) / math.sqrt(n))), 2)}
full = {v: fit([p for z in YEARS for p in pairs(z, v)]) for v in ('old', 'new')}
res['full'] = {v: {k: round(x, 4) for k, x in a.items()} for v, a in full.items()}
res['dates'] = {y: ES[y][0] for y in YEARS}
for v, a in full.items():
    res.setdefault('joksimovic', {})[v] = round(E_att(jok, -math.log(4), a), 2)
json.dump(res, open(os.path.join(HERE, 'att_results.json'), 'w'), indent=1)
print(json.dumps(res, indent=1))
