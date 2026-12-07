"""Diagnostic 2: class-out stage grades k1-k4 against the outcome (live kept columns), and where the class drift sits."""
import json, os, sys
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *
W, rows, sc, tr, y, cls = load()
F, p0 = draft_oof(tr, y, cls)
out = {}
band = lambda v: int(min(max(v, 20), 64.99) // 5 * 5)
era = lambda c: '2008-11' if c <= 2011 else '2012-15' if c <= 2015 else '2016-19'
sb = lambda p: '1-32' if p <= 32 else '33-100' if p <= 100 else '101+'
for e in ('2008-11', '2012-15', '2016-19'):
    table('draft grade, slot band, era ' + e, [sb(r['pick']) if era(r['year']) == e else None for r in tr], p0, y, cls, out, order=['1-32', '33-100', '101+'])
# drift by outcome part: NHL games in the window and the sub-40 games ramp
for e in ('2008-11', '2012-15', '2016-19'):
    m = np.array([era(r['year']) == e for r in tr])
    gp = np.array([r['nhl_gp'] for r in tr])[m]
    print(e, 'share any NHL game', round(float((gp > 0).mean()), 3), 'mean gp of 1-199 group', round(float(gp[(gp > 0) & (gp < 200)].mean()), 1),
          'share 200+ gp', round(float((gp >= 200).mean()), 3), 'share out 30-40', round(float(((y[m] >= 30) & (y[m] < 40)).mean()), 3),
          'mean out', round(float(y[m].mean()), 2))
for k in range(1, 5):
    sub, Fk, yk, ck, pk = stage_oof(tr, y, cls, p0, sc, k)
    print('\n==== stage', k, 'n', len(sub), 'mse', round(float(np.mean((pk - yk) ** 2)), 2), 'fit file', FITD['stages'][str(k)]['mse'])
    table(f'k{k} band', [band(v) for v in pk], pk, yk, ck, out)
    table(f'k{k} position', ['G' if r['G'] else 'D' if r['D'] else 'F' for r in sub], pk, yk, ck, out)
    table(f'k{k} era', [era(r['year']) for r in sub], pk, yk, ck, out)
    table(f'k{k} slot', [sb(r['pick']) for r in sub], pk, yk, ck, out, order=['1-32', '33-100', '101+'])
    def lgk(r):
        q = r['post'].get(k)
        if not q: return 'no line'
        l = H.canon(q['lg'])
        if l in ('NHL', 'AHL', 'NCAA', 'SHL', 'Liiga', 'KHL'): return l
        if l in ('OHL', 'WHL', 'QMJHL'): return 'CHL'
        return 'Europe pro other' if H.is_pro(l) else 'other junior'
    table(f'k{k} league that season', [lgk(r) for r in sub], pk, yk, ck, out)
    table(f'k{k} goalies by band', [band(v) if r['G'] else None for v, r in zip(pk, sub)], pk, yk, ck, out, order=[20, 25, 30, 35, 40, 45, 50, 55, 60], minn=5)
    table(f'k{k} wjc / any NHL game', [('wjc' if f['wjc'] else 'no wjc') + (', NHL gp' if f['nany'] else '') for f in Fk], pk, yk, ck, out)
json.dump(out, open(os.path.join(HERE, 'diag_stage.json'), 'w'), indent=1)
