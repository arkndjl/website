"""T1 (prereg.md): past-season mean with early = 1 for seasons known not to be the last."""
import json, os, sys
import numpy as np
sys.path.insert(0, os.path.dirname(__file__))
from calib import load, ct
from odds import dist
R = [r for r in load() if not r['final']]
def z(r, e): 
    y = max(1, r['years']); return {'under': 1.0 if y <= 2.5 else 0.0, 'early': e, 'walkon': 0.0, 'cons': 0}
res = {}
for era, S in (('pfn', [r for r in R if not r['box']]), ('box', [r for r in R if r['box']])):
    a = np.array([dist(r['fm'], z(r, 0 if max(1, r['years']) >= 4 else 1))['mean'] for r in S])
    b = np.array([dist(r['fm'], z(r, 1))['mean'] for r in S])
    y = np.array([r['out'] for r in S]); cls = np.array([r['cls'] for r in S]); yrs = np.array([r['years'] for r in S]); fm = np.array([r['fm'] for r in S])
    d = (a - y) ** 2 - (b - y) ** 2          # positive = B better
    out = {}
    for name, m in (('all', np.ones(len(S), bool)), ('years >= 4 (changed)', yrs >= 4), ('grade 40+', fm >= 40), ('grade 40+ changed', (fm >= 40) & (yrs >= 4)), ('grade 30+ changed', (fm >= 30) & (yrs >= 4))):
        g, t = ct(d[m], cls[m])
        out[name] = {'n': int(m.sum()), 'mseA': round(float(((a - y)[m] ** 2).mean()), 3), 'mseB': round(float(((b - y)[m] ** 2).mean()), 3), 'gain': round(g, 3), 't': None if t is None else round(t, 2),
                     'givenA': round(float(a[m].mean()), 2), 'givenB': round(float(b[m].mean()), 2), 'became': round(float(y[m].mean()), 2),
                     'byClass': {int(c): round(float(d[m & (cls == c)].mean()), 3) for c in sorted(set(cls[m]))}}
        print(era, name, out[name])
    res[era] = out
json.dump(res, open(os.path.join(os.path.dirname(__file__), 't1.json'), 'w'), indent=1)
