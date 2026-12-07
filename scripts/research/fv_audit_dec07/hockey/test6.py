"""T6 of prereg.md: slot-typical NHLe for skaters with no draft-year line."""
import json, math, os, sys
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *
W, rows, sc, tr, y, cls = load()
F, p0 = draft_oof(tr, y, cls)
KEPT = FITD['kept']
na = np.array([(not r['G']) and (not r.get('d0') or r['d0'].get('nhle') is None) for r in tr])
ls = np.array([f['ls'] for f in F]); nh = np.array([f['nhle'] for f in F]); sk = np.array([not r['G'] for r in tr])
def run(trm, te):
    nb = np.polyfit(ls[trm & sk & ~na], nh[trm & sk & ~na], 1)
    X0 = np.array([[f[c] for c in KEPT] for f in F]); X1 = X0.copy(); j = KEPT.index('nhle')
    X1[na, j] = np.polyval(nb, ls[na])
    g0 = np.clip(H.pred(H.ols(X0[trm], y[trm]), X0[te]), 20, 80); g1 = np.clip(H.pred(H.ols(X1[trm], y[trm]), X1[te]), 20, 80)
    return g0, g1
b0 = np.zeros(len(y)); b1 = np.zeros(len(y))
for c in sorted(set(cls)):
    m = cls == c; b0[m], b1[m] = run(~m, m)
cl = [c for c in sorted(set(cls)) if (na & (cls == c)).sum()]
d = np.array([np.mean((b0[na & (cls == c)] - y[na & (cls == c)]) ** 2) - np.mean((b1[na & (cls == c)] - y[na & (cls == c)]) ** 2) for c in cl])
t = float(d.mean() / (d.std(ddof=1) / math.sqrt(len(d))))
te = cls >= 2016; f0, f1 = run(cls <= 2015, te); fn = na[te]
o = {'n': int(na.sum()), 'na_mse0': round(float(np.mean((b0[na] - y[na]) ** 2)), 2), 'na_mse1': round(float(np.mean((b1[na] - y[na]) ** 2)), 2),
     'na_bias0': round(float((y[na] - b0[na]).mean()), 2), 'na_bias1': round(float((y[na] - b1[na]).mean()), 2), 'mean_move': round(float((b1[na] - b0[na]).mean()), 2),
     't': round(t, 2), 'wins': int((d > 0).sum()), 'of': len(d), 'all_mse0': round(float(np.mean((b0 - y) ** 2)), 3), 'all_mse1': round(float(np.mean((b1 - y) ** 2)), 3),
     'fwd_n': int(fn.sum()), 'fwd_na_mse0': round(float(np.mean((f0[fn] - y[te][fn]) ** 2)), 2), 'fwd_na_mse1': round(float(np.mean((f1[fn] - y[te][fn]) ** 2)), 2)}
o['pass'] = bool(o['t'] >= 2 and o['wins'] >= math.ceil(len(d) * 2 / 3) and o['all_mse1'] <= o['all_mse0'] and o['fwd_na_mse1'] < o['fwd_na_mse0'])
print(o)
R = json.load(open(os.path.join(HERE, 'results.json'))); R['T6'] = o; json.dump(R, open(os.path.join(HERE, 'results.json'), 'w'), indent=1)
# who it would touch today: 2020-26 skaters with no line
late = [(r['year'], r['pick'], r['name'], r.get('league')) for r in rows if r['year'] >= 2022 and not r['G'] and (not r.get('d0') or r['d0'].get('nhle') is None)]
print(len(late), sorted(late)[-16:])
