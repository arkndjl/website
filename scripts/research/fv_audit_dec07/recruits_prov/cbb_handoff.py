"""CBB hand-off (diagnostic): recruit FV at signing (the shipped model, fit 2009-16) against the season-end board grade
of the freshman season (cbb_y1fv_rows), by class era and rank band. No NBA outcome is read for 2019-25."""
import sys, os, json, gzip, collections
sys.argv.append('--offline')
from common import ROOT, HERE
import numpy as np
import cbb_recruit_fit as C
H = C.history(); smap = C.slug_map(H); teams = H['teams']
for r in H['recruits']:
    if (r.get('x') or {}).get('hs'): C.HS_BY[r['cls']][r['x']['hs']] += 1
allr = [r for r in H['recruits'] if 2009 <= r['cls'] <= 2025]
trn = [r for r in allr if r['cls'] in C.TRAIN]
for r in trn: r['ts'] = float(r['rfv'] - 20)
Ft, ref = C.frame(trn, smap, teams); M = C.Hurdle(['lrk', 'old'], ['lrk']).fit(Ft, np.array([r['ts'] for r in trn]))
Fa, _ = C.frame(allr, smap, teams, ref); p = 20 + M.ets(Fa)
y1 = {(c, k): v for c, k, v in json.load(gzip.open(os.path.join(ROOT, 'scripts', 'data', 'cbb_y1fv_rows.json.gz'), 'rt'))['rows']}
def band(k): k = k or 999; return '001-5' if k <= 5 else '006-10' if k <= 10 else '011-25' if k <= 25 else '026-50' if k <= 50 else '051-100' if k <= 100 else '101+'
era = lambda c: '2009-16 (fit, in sample)' if c <= 2016 else '2017-20' if c <= 2020 else '2021-25 (portal era)'
g = collections.defaultdict(list)
for r, v in zip(allr, p):
    b = y1.get((r['cls'], r.get('key'))); g[(era(r['cls']), band(r['rk']))].append((float(v), b))
out = {}
for k in sorted(g):
    v = g[k]; w = [x for x in v if x[1] is not None]
    out['|'.join(k)] = o = {'n': len(v), 'playedY1': round(len(w) / len(v), 3), 'recruitFV': round(float(np.mean([x[0] for x in w])), 1), 'y1board': round(float(np.mean([x[1] for x in w])), 1)}
    o['jump'] = round(o['y1board'] - o['recruitFV'], 1)
    print(k, o)
json.dump(out, open(os.path.join(HERE, 'cbb_handoff.json'), 'w'), indent=1)
