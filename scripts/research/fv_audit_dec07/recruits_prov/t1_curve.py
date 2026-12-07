"""T1: backup hurdle top-end curve (prereg.md). C = shipped feats + lr400, lr400^2 in both parts."""
import json, math, os, sys, gzip
import numpy as np
from common import ROWS, HERE, ROOT, tstat
import cfb_backup_fit as BF
rows = [r for r in json.load(gzip.open(ROWS, 'rt'))['rows'] if r['g'] in BF.POSS]
years = sorted({r['year'] for r in rows})
def fa(n, r): return BF.feats(n, r['g'], r['ht'], r['wt'], r.get('comp'), r.get('cRank'), r['level'])
def fc(n, r):
    lr = max(0.0, math.log(400) - math.log(r['cRank'])) if r.get('comp') is not None and r.get('cRank') else 0.0
    return fa(n, r) + [lr, lr * lr]
def fit(tr, f):
    n = BF.norms(tr); X = np.array([f(n, r) for r in tr]); on = np.array([r['drafted'] for r in tr], float); y = np.array([r['rfv'] for r in tr])
    a0, a = BF.logit(X, on); d = on == 1; f0, b = BF.ridge(X[d], y[d])
    return n, a0, a, f0, b
def pred(m, f, te):
    n, a0, a, f0, b = m; X = np.array([f(n, r) for r in te]); p = 1 / (1 + np.exp(-(a0 + X @ a))); v = np.maximum(20, f0 + X @ b)
    return p * v + (1 - p) * 20
for r in rows: r['A'] = r['C'] = None
for y in years:
    tr = [r for r in rows if r['year'] != y]; te = [r for r in rows if r['year'] == y]
    for k, f in (('A', fa), ('C', fc)):
        for r, v in zip(te, pred(fit(tr, f), f, te)): r[k] = float(v)
def gain(v): return [float(np.mean([(r['A'] - r['rfv']) ** 2 - (r['C'] - r['rfv']) ** 2 for r in v if r['year'] == y])) for y in years if any(r['year'] == y for r in v)]
g = gain(rows); top = [r for r in rows if r.get('comp') and r.get('cRank') and r['cRank'] <= 41]; gt = gain(top)
res = {'n': len(rows), 'mseA': round(float(np.mean([(r['A'] - r['rfv']) ** 2 for r in rows])), 3), 'mseC': round(float(np.mean([(r['C'] - r['rfv']) ** 2 for r in rows])), 3),
       'perClassGain': [round(x, 3) for x in g], 't': round(tstat(g), 2), 'won': f"{sum(x > 0 for x in g)}/9",
       'top41': {'n': len(top), 'mseA': round(float(np.mean([(r['A'] - r['rfv']) ** 2 for r in top])), 1), 'mseC': round(float(np.mean([(r['C'] - r['rfv']) ** 2 for r in top])), 1), 'gain': round(float(np.mean(gt)), 2), 't': round(tstat(gt), 2), 'won': f"{sum(x > 0 for x in gt)}/9"}}
# forward split
tr = [r for r in rows if r['year'] <= 2016]; te = [r for r in rows if r['year'] >= 2017]
pa = pred(fit(tr, fa), fa, te); pc = pred(fit(tr, fc), fc, te); yy = np.array([r['rfv'] for r in te]); d = (pa - yy) ** 2 - (pc - yy) ** 2
res['forward'] = {'n': len(te), 'mseA': round(float(((pa - yy) ** 2).mean()), 3), 'mseC': round(float(((pc - yy) ** 2).mean()), 3), 'gain': round(float(d.mean()), 3), 't_player': round(tstat(d), 2)}
def band(r):
    c = r.get('cRank')
    if not r.get('comp') or not c: return 'unrated'
    return '0001-3' if c <= 3 else '0004-10' if c <= 10 else '0011-25' if c <= 25 else '0026-60' if c <= 60 else '0061-143' if c <= 143 else '0144-400' if c <= 400 else '0401+'
B = {}
for r in rows: B.setdefault(band(r), []).append(r)
res['bands'] = {k: {'n': len(v), 'reached': round(float(np.mean([r['rfv'] for r in v])), 1), 'A': round(float(np.mean([r['A'] for r in v])), 1), 'C': round(float(np.mean([r['C'] for r in v])), 1)} for k, v in sorted(B.items())}
res['pass'] = bool(res['t'] >= 2 and sum(x > 0 for x in g) >= 6 and res['top41']['gain'] >= 0 and res['forward']['gain'] > 0)
print(json.dumps(res, indent=1))
out = os.path.join(HERE, 'results.json'); R = json.load(open(out)) if os.path.exists(out) else {}
R['T1_backup_curve'] = res; json.dump(R, open(out, 'w'), indent=1)
