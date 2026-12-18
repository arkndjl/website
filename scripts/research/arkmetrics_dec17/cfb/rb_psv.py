#!/usr/bin/env python3
"""B1 (prereg.md): rushing pARKSV for CFB running backs, the shipped QB form on the RB rows alone, leave one target season out.

    python3 scripts/research/arkmetrics_dec17/cfb/rb_psv.py            -> res_rb_psv.json
Rows: scripts/data/sv_hist.json.gz (RB, runs only through 2024). The 2025 row there counts targets too, so 2025 is read
on its run-only fields (rt, rp: python3 scripts/sv_history.py cfbruns, one pull of the cfbfastR release); without them
2025 is left out as a target season and the result says so. No 2026 row is read."""
import gzip, json, math, os
from collections import defaultdict
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(os.path.join(HERE, '..', '..', '..', '..'))
rows = [r for r in json.load(gzip.open(os.path.join(ROOT, 'scripts/data/sv_hist.json.gz')))['cfb'] if r.get('g') == 'RB' and r['pl'] > 0 and r['y'] <= 2025]
have25 = any('rp' in r for r in rows if r['y'] == 2025)      # run-only fields (python3 scripts/sv_history.py cfbruns)
D = defaultdict(dict)
for r in rows:
    if r['y'] == 2025:
        if r.get('rp'): D[2025][str(r['id'])] = dict(tot=r['rt'], pl=r['rp'])
        continue
    D[r['y']][str(r['id'])] = dict(tot=r['tot'], pl=r['pl'])
YS = sorted(D); KS = (50, 100, 200, 300, 450, 650, 900, 1300, 1800, 2600, 3600); W = (1, .7, .5); MIN_NEXT = 100
rate = lambda r: r['tot'] / r['pl']


def pairs(ys):
    for y in ys:
        for pid, r in D[y].items():
            n = D.get(y + 1, {}).get(pid)
            if n and n['pl'] >= MIN_NEXT: yield y, pid, rate(n), n['pl']


def mean_of(ys):
    a = b = 0.0
    for y in ys:
        for r in D[y].values(): a += r['tot']; b += r['pl']
    return a / b


def pred(y, pid, form, K, m):
    if form == 'raw': return rate(D[y][pid])
    P = S = 0.0
    for i, w in enumerate(W if form == 'marcel' else (1,)):
        h = D.get(y - i, {}).get(pid)
        if h: P += w * h['tot']; S += w * h['pl']
    return (P + K * m) / (S + K)


def sse(ys, form, K, m):
    s = w = 0.0
    for y, pid, t, n in pairs(ys):
        e = pred(y, pid, form, K, m) - t; s += n * e * e; w += n
    return s / w


targets = [y for y in YS if y + 1 in D and y >= 2015]
err = {f: [] for f in ('raw', 'shrink1', 'marcel')}; by = {f: {} for f in err}; chosen = {}
for ty in targets:
    tr = [y for y in targets if y != ty]; m = mean_of(tr)
    for f in err:
        K = 0 if f == 'raw' else min(KS, key=lambda k: sse(tr, f, k, m))
        chosen.setdefault(ty + 1, {})[f] = K
        s = w = 0.0
        for y, pid, t, n in pairs([ty]):
            p = pred(y, pid, f, K, m); e = p - t; err[f].append((n, e * e, p, t, ty + 1)); s += n * e * e; w += n
        by[f][ty + 1] = s / w


def paired(f, g):
    d = [(a[0], a[1] - b[1]) for a, b in zip(err[f], err[g])]
    Wt = sum(x for x, _ in d); mu = sum(x * v for x, v in d) / Wt
    var = sum(x * (v - mu) ** 2 for x, v in d) / Wt; neff = Wt ** 2 / sum(x * x for x, _ in d)
    return round(mu / math.sqrt(var / neff), 2), sum(1 for y in by[f] if by[f][y] < by[g][y]), len(by[f])


def wcorr(P):
    Wt = sum(p[0] for p in P); mx = sum(p[0] * p[2] for p in P) / Wt; my = sum(p[0] * p[3] for p in P) / Wt
    sxy = sum(p[0] * (p[2] - mx) * (p[3] - my) for p in P); sx = sum(p[0] * (p[2] - mx) ** 2 for p in P); sy = sum(p[0] * (p[3] - my) ** 2 for p in P)
    return sxy / math.sqrt(sx * sy), sxy / sx


rM, slope = wcorr(err['marcel']); rR, _ = wcorr(err['raw'])
# K on every season (the value a live build would carry)
mall = mean_of(targets + [targets[-1] + 1]); Kall = min(KS, key=lambda k: sse(targets, 'marcel', k, mall))
wm = lambda f: round(sum(a * b for a, b, *_ in err[f]) / sum(a for a, *_ in err[f]), 6)
tM = paired('marcel', 'raw'); tS = paired('shrink1', 'raw'); tMS = paired('marcel', 'shrink1')
out = {'rows': 'RB, runs only', 'has2025runs': have25, 'targets': [t + 1 for t in targets], 'n': len(err['raw']), 'minNextCarries': MIN_NEXT,
       'wmse': {f: wm(f) for f in err}, 'marcelVsRaw': {'t': tM[0], 'seasons': f'{tM[1]}/{tM[2]}'},
       'shrink1VsRaw': {'t': tS[0], 'seasons': f'{tS[1]}/{tS[2]}'}, 'marcelVsShrink1': {'t': tMS[0], 'seasons': f'{tMS[1]}/{tMS[2]}'},
       'slope': round(slope, 3), 'rRawNext': round(rR, 3), 'rMarcelNext': round(rM, 3), 'Kby': chosen, 'K': Kall, 'mean': round(mall, 5),
       'by': {f: {str(k): round(v, 6) for k, v in b.items()} for f, b in by.items()}}
out['pass'] = bool(tM[0] <= -2 and tM[1] >= 7 and .8 <= slope <= 1.2)
json.dump(out, open(os.path.join(HERE, 'res_rb_psv.json'), 'w'), indent=1)
print(json.dumps({k: v for k, v in out.items() if k not in ('by', 'Kby')}, indent=1))
