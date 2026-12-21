# Copyright (c) 2025-2026 Noah Dengler. All rights reserved. See LICENSE.
"""Scores the pedigree cap arms of prereg.md. Dumps first (each takes about 12 s):
  node scripts/cfb_fv_refit.mjs --hsdump=<dir>/base.json
  node scripts/cfb_fv_refit.mjs --hsdump=<dir>/A.json --hscap=0.45     (B 9, C 0.3,2:0.45, D 0.3,2:9)
  python3 scripts/research/fv_hscap_dec21/test.py <dir>  -> scripts/research/fv_hscap_dec21/results.json"""
import json, math, os, sys

D = sys.argv[1]
G7 = ['QB', 'RB', 'WR', 'TE', 'EDGE', 'DL', 'LB']
ARMS = {'A': 'cap .45 all', 'B': 'no cap all', 'C': 'cap .45 years <= 2', 'D': 'no cap years <= 2'}


def corr(x, y):
    n = len(x); mx = sum(x) / n; my = sum(y) / n
    a = sum((u - mx) * (v - my) for u, v in zip(x, y)); b = sum((u - mx) ** 2 for u in x); c = sum((v - my) ** 2 for v in y)
    return a / math.sqrt(b * c) if b and c else 0.0


def obj(R, t):
    R = [r for r in R if r[t] is not None]
    w = [corr([r['fm'] for r in R if r['g'] == g], [r[t] for r in R if r['g'] == g]) for g in G7]
    return corr([r['avf'] for r in R], [r[t] for r in R]) + sum(w) / len(w)


def tstat(g):
    n = len(g); m = sum(g) / n; sd = math.sqrt(sum((x - m) ** 2 for x in g) / (n - 1))
    return m / (sd / math.sqrt(n)) if sd else float('inf') * (1 if m > 0 else -1 if m < 0 else 0)


key = lambda r: (r['g'], r['s'], r['name'], r['final'])
base = json.load(open(os.path.join(D, 'base.json')))
bind = {key(r) for r in base if r['hs'] * 0.15 > 0.3}
classes = sorted({r['last'] for r in base})
out = {'n': len(base), 'binding': len(bind), 'classes': classes, 'arms': {}}
res = lambda R: (lambda S: round(sum(r['av'] - r['avf'] for r in S) / len(S), 3))([r for r in R if key(r) in bind and r['av'] is not None])
fmb = lambda R: round(sum(r['fm'] for r in R if key(r) in bind) / len(bind), 2)
out['base'] = {'bindResid': res(base), 'bindFv': fmb(base), 'bindAv': round(sum(r['av'] for r in base if key(r) in bind) / len(bind), 3)}
for a, lab in ARMS.items():
    R = json.load(open(os.path.join(D, a + '.json')))
    o = {'arm': lab}
    for t in ('av', 'cap'):
        g = [round(obj([r for r in R if r['last'] == c], t) - obj([r for r in base if r['last'] == c], t), 4) for c in classes]
        o[t] = {'folds': g, 'mean': round(sum(g) / len(g), 4), 't': round(tstat(g), 2), 'won': sum(x > 0 for x in g)}
    o['bindResid'] = res(R); o['bindFv'] = fmb(R)
    out['arms'][a] = o
# Holm over the four arms on the primary t (one-sided normal p, as the other FV gates read t)
p = {a: 0.5 * math.erfc(o['av']['t'] / math.sqrt(2)) for a, o in out['arms'].items()}
run = 0
for i, a in enumerate(sorted(p, key=p.get)):
    run = max(run, min(1, p[a] * (4 - i)))
    o = out['arms'][a]; o['p'] = round(p[a], 4); o['holm'] = round(run, 4)
    o['pass'] = bool(o['holm'] < 0.0228 and o['av']['t'] >= 2 and o['cap']['mean'] >= 0 and abs(o['bindResid']) < abs(out['base']['bindResid']))
json.dump(out, open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'results.json'), 'w'), indent=1)
print(json.dumps(out, indent=1))
