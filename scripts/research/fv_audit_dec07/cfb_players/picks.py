"""Diagnostic: what each draft slot became (all-time rows, finals, drafts 2015-23, QB RB WR TE EDGE DL LB), against
what the live board says today for players at the same consensus rank (static/data/cfb-all.json + cfb-detail.json).
A December consensus rank is a noisier read than the pick itself, so the pick bands are an upper bound for the rank bands."""
import json, os, sys
import numpy as np
sys.path.insert(0, os.path.dirname(__file__))
from calib import load, ROOT
R = [r for r in load() if r['final'] and r['pick']]
B = [(1, 5), (6, 10), (11, 20), (21, 32), (33, 64), (65, 100), (101, 150), (151, 200), (201, 262)]
res = {'pick': [], 'live': []}
print('## what picks became (drafts 2015-23, G7 positions)')
for lo, hi in B:
    S = [r for r in R if lo <= r['pick'] <= hi]
    row = {'picks': f'{lo}-{hi}', 'n': len(S), 'became': round(np.mean([r['out'] for r in S]), 1), 'p40': round(np.mean([r['out'] >= 40 for r in S]), 3),
           'p50': round(np.mean([r['out'] >= 50 for r in S]), 3), 'p60': round(np.mean([r['out'] >= 60 for r in S]), 3),
           'pfnEra': round(np.mean([r['out'] for r in S if not r['box']]), 1), 'seasonGrade': round(np.mean([r['fvx'] for r in S]), 1)}
    res['pick'].append(row); print(' ', row)
A = json.load(open(os.path.join(ROOT, 'static/data/cfb-all.json'))); c = {k: i for i, k in enumerate(A['cols'])}
D = json.load(open(os.path.join(ROOT, 'static/data/cfb-detail.json'))); dc = {k: i for i, k in enumerate(D['cols'])}
G7 = {'QB', 'RB', 'WR', 'TE', 'EDGE', 'DL', 'DT', 'LB'}
L = [(a, d) for a, d in zip(A['rows'], D['rows']) if a[c['consRk']] is not None and d[dc['fvd']]]
print('## live board by consensus rank (all positions / G7)', A['asof'], 'ranked', len(L))
for lo, hi in B:
    for name, S in (('all', [x for x in L if lo <= x[0][c['consRk']] <= hi]), ('G7', [x for x in L if lo <= x[0][c['consRk']] <= hi and x[0][c['pos']] in G7])):
        if not S: continue
        f = lambda i: round(float(np.mean([sum(d[dc['fvd']][i:5]) for a, d in S])), 3)
        row = {'rank': f'{lo}-{hi}', 'pos': name, 'n': len(S), 'fv': round(np.mean([a[c['fvx']] for a, d in S]), 1), 'grade': round(np.mean([a[c['fvg']] for a, d in S]), 1),
               'consN': round(np.mean([a[c['consN']] for a, d in S]), 1), 'p40': f(2), 'p50': f(3), 'p60': f(4)}
        res['live'].append(row); print(' ', row)
json.dump(res, open(os.path.join(os.path.dirname(__file__), 'picks.json'), 'w'), indent=1)
