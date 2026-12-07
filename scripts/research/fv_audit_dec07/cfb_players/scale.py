"""Diagnostic: the Dec 7 board's summed tier odds at the seven fit positions against the players a draft class
really sends to each tier (all-time rows, last seasons), in all and by source. Writes scale.json and scale_by_source.json."""
import collections, json, os, sys
import numpy as np
sys.path.insert(0, os.path.dirname(__file__))
from calib import load, ROOT
HERE = os.path.dirname(os.path.abspath(__file__))
A = json.load(open(os.path.join(ROOT, 'static/data/cfb-all.json'))); c = {k: i for i, k in enumerate(A['cols'])}
D = json.load(open(os.path.join(ROOT, 'static/data/cfb-detail.json'))); dc = {k: i for i, k in enumerate(D['cols'])}
G7 = ['QB', 'RB', 'WR', 'TE', 'EDGE', 'DL', 'LB']
R = [r for r in load() if r['final']]
out = {}
for g in G7 + ['all']:
    L = [(a, d) for a, d in zip(A['rows'], D['rows']) if d[dc['fvd']] and (a[c['pos']] == g or (g == 'all' and a[c['pos']] in G7))]
    S = [r for r in R if (r['g'] == g or g == 'all')]
    re = lambda lo, hi: [round(float(np.mean([sum(1 for r in S if r['cls'] == k and r['out'] >= t) for k in range(lo, hi + 1)])), 1) for t in (30, 40, 50, 60)]
    out[g] = {'boardOddsSumOver4': [round(sum(sum(d[dc['fvd']][i:5]) for a, d in L) / 4, 1) for i in (1, 2, 3, 4)], 'real2020_23': re(2020, 2023), 'real2015_19': re(2015, 2019), 'rows': len(L)}
    print(g, out[g])
json.dump(out, open(os.path.join(HERE, 'scale.json'), 'w'), indent=1)
agg = collections.defaultdict(lambda: [0, 0, 0, 0, 0])
for a, d in zip(A['rows'], D['rows']):
    f = d[dc['fvd']]
    if not f or a[c['pos']] not in G7: continue
    src = 'espn backup' if a[c['src']] == 'espn' else 'carried' if a[c['carried']] else 'model'
    band = '20-24' if a[c['fvg']] < 25 else '25-29' if a[c['fvg']] < 30 else '30-39' if a[c['fvg']] < 40 else '40+'
    for k in ((a[c['div']], src, 'all'), (a[c['div']], src, band)):
        v = agg[k]; v[0] += 1; v[1] += sum(f[1:5]); v[2] += sum(f[2:5]); v[3] += sum(f[3:5]); v[4] += f[4]
o2 = {' | '.join(k): {'rows': v[0], 'exp30': round(v[1], 1), 'exp40': round(v[2], 1), 'exp50': round(v[3], 1), 'exp60': round(v[4], 1)} for k, v in sorted(agg.items())}
json.dump(o2, open(os.path.join(HERE, 'scale_by_source.json'), 'w'), indent=1)
for k, v in o2.items():
    if k.endswith('all'): print(k, v)
