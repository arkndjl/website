"""Diagnostic 5: the class strength input and the draft-year NHLe level by class, 2008-26 (is a strong class a strong
class, or a higher-scoring junior season). Also the outcome drift on each outcome column."""
import json, os, sys
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *
W, rows, sc, tr, y, cls = load()
A = FITD['abs']; out = {'by_class': []}
Fa = [H.feats(r) for r in rows]; ya = [r['year'] for r in rows]
S = H.class_strength(Fa, ya, A['coef'])
print(f"{'class':<6}{'cs':>6}{'top32 NHLe':>11}{'33+ NHLe':>9}{'CHL 33+ ppg':>12}{'top32 age':>10}{'top32 ht':>9}{'top32 CHL':>10}{'no line':>8}")
for c in sorted(S):
    rr = [r for r in rows if r['year'] == c and not r['G']]
    nh = lambda q: [r['d0']['nhle'] for r in q if r.get('d0') and r['d0'].get('nhle') is not None]
    t32 = [r for r in rr if r['pick'] <= 32]; rest = [r for r in rr if r['pick'] > 32]
    chl = [r['d0']['ppg'] for r in rest if r.get('d0') and r['d0'].get('grp') == 'chl']
    row = {'class': c, 'cs': round(S[c] - A['mean'], 2), 'top32_nhle': round(float(np.mean(nh(t32))), 1), 'rest_nhle': round(float(np.mean(nh(rest))), 1),
           'chl_rest_ppg': round(float(np.mean(chl)), 3), 'top32_age': round(float(np.mean([r['age'] for r in t32 if r.get('age')])), 2),
           'top32_ht': round(float(np.mean([r['ht'] for r in t32 if r.get('ht')])), 1), 'top32_chl': sum(1 for r in t32 if (r.get('d0') or {}).get('grp') == 'chl'),
           'no_line': sum(1 for r in rr if not r.get('d0') or r['d0'].get('nhle') is None)}
    out['by_class'].append(row)
    print(f"{c:<6}{row['cs']:>6.2f}{row['top32_nhle']:>11.1f}{row['rest_nhle']:>9.1f}{row['chl_rest_ppg']:>12.3f}{row['top32_age']:>10.2f}{row['top32_ht']:>9.1f}{row['top32_chl']:>10}{row['no_line']:>8}")
b = out['by_class']
for a_, z_ in (('2008-19', lambda r: r['class'] <= 2019), ('2020-26', lambda r: r['class'] >= 2020)):
    q = [r for r in b if z_(r)]
    print(a_, 'mean cs', round(float(np.mean([r['cs'] for r in q])), 2), 'top32 NHLe', round(float(np.mean([r['top32_nhle'] for r in q])), 1), 'rest NHLe', round(float(np.mean([r['rest_nhle'] for r in q])), 1),
          'CHL rest ppg', round(float(np.mean([r['chl_rest_ppg'] for r in q])), 3))
print('ABS coef', dict(zip(['const'] + A['cols'], A['coef'])), 'cs coef in the draft model', FITD['coef']['cs'])
# realized top-32 outcome against cs, 2008-19
F, p0 = draft_oof(tr, y, cls)
re = [float(y[(cls == c) & np.array([r['pick'] <= 32 for r in tr])].mean()) for c in range(2008, 2020)]
print('r(cs, realized top-32 outcome) 2008-19', round(float(np.corrcoef([S[c] for c in range(2008, 2020)], re)[0, 1]), 2))
out['r_cs_realized'] = round(float(np.corrcoef([S[c] for c in range(2008, 2020)], re)[0, 1]), 2)
# drift of the class-out residual on each outcome column
for nm, val in (('pw0', None), ('pwar', 'pwar'), ('war', 'war')):
    W2, rows2, sc2, tr2, y2, cls2 = load(val); F2, p2 = draft_oof(tr2, y2, cls2)
    cm = np.array([(y2 - p2)[cls2 == c].mean() for c in sorted(set(cls2))])
    e = lambda lo, hi: round(float((y2 - p2)[(cls2 >= lo) & (cls2 <= hi)].mean()), 2)
    print(nm, 'residual by era', e(2008, 2011), e(2012, 2015), e(2016, 2019), 'slope a class', round(float(np.polyfit(np.arange(12.0), cm, 1)[0]), 3),
          '| D residual', round(float((y2 - p2)[np.array([bool(r['D']) for r in tr2])].mean()), 2), 'mean outcome', round(float(y2.mean()), 2))
    out['drift_' + nm] = [e(2008, 2011), e(2012, 2015), e(2016, 2019)]
json.dump(out, open(os.path.join(HERE, 'diag_cs.json'), 'w'), indent=1)
