# Copyright (c) 2025-2026 Noah Dengler. All rights reserved. See LICENSE.
"""Portal entrants: On3 transfer ratings as arm E of scripts/research/portal_fv_dec23 (README.md). python3 scripts/research/portal_on3_dec31/test.py; RATINGS=on3_rating.json.gz TAG=on3 for On3's own rating"""
import collections, gzip, json, math, os, sys
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(os.path.join(HERE, '..', '..', '..'))
sys.path.insert(0, os.path.join(ROOT, 'scripts')); sys.path.insert(0, os.path.join(ROOT, 'scripts/research/fv_audit_dec07/cfb_players'))
import names
from calib import fv_from_av

rows = json.load(gzip.open(os.path.join(ROOT, 'scripts/data/cfb_alltime_rows.json.gz')))
hz = {int(k): v for k, v in json.load(open(os.path.join(ROOT, 'data/cfb_horizon.json')))['h'].items()}
P = json.load(gzip.open(os.path.join(ROOT, 'scripts/data/cfb_portal_hist.json.gz')))
by = collections.defaultdict(list)
for n, pos, fr, to, d, cy in P: by[cy, names.key(n)].append((n, fr))
hit = set(); R = []
for r in rows:
    if not 2020 <= r['s'] <= 2023: continue
    c = [x for x in by[r['s'] + 1, names.key(r['name'])] if x[1] and names.same_team(x[1], r['team'])]
    r['e'] = bool(c); hit |= {(r['s'] + 1,) + x for x in c}
    r['cls'] = r['draft'] or r['last'] + 1; R.append(r)
print('rows', len(R), 'entrants', sum(r['e'] for r in R), collections.Counter(r['s'] for r in R if r['e']))

# slot value: outcome FV on log pick, drafts 2015-22
S = [(math.log(r['pick']), fv_from_av(r['av'] / hz[r['draft']])) for r in rows if r['pick'] and r['draft'] <= 2022 and r['final']]
sb, sa = np.polyfit(*zip(*S), 1)
A = [dict(r, out=fv_from_av(r['av'] / hz.get(r['draft'], 1) if r['av'] else 0)) for r in R if r['av'] is not None and r['cls'] <= 2024]
D = [dict(r, out=max(20, sa + sb * math.log(r['pick'])) if r['pick'] else 20.0) for r in R if r['cls'] <= 2026 and r['av'] is not None]

def cl(x, k):
    """mean and t clustered by k"""
    x = np.asarray(x, float); m = x.mean(); g = collections.defaultdict(float)
    for v, i in zip(x, k): g[i] += v - m
    se = math.sqrt(sum(v * v for v in g.values())) / len(x); return m, (m / se if se else 0.0)

def cell(Q):
    if len(Q) < 5: return {'n': len(Q)}
    m, t = cl([r['out'] - r['fvx'] for r in Q], [r['id'] for r in Q])
    return {'n': len(Q), 'given': round(np.mean([r['fvx'] for r in Q]), 1), 'became': round(np.mean([r['out'] for r in Q]), 1), 'gap': round(m, 2), 't': round(t, 2)}
cuts = {'all': lambda r: 1, '20-25': lambda r: r['fvx'] < 25, '25-30': lambda r: 25 <= r['fvx'] < 30, '30-40': lambda r: 30 <= r['fvx'] < 40, '40+': lambda r: r['fvx'] >= 40,
        'years 1-2': lambda r: r['years'] <= 2, 'years 3': lambda r: r['years'] == 3, 'years 4+': lambda r: r['years'] >= 4, 'years 1-2, 25+': lambda r: r['years'] <= 2 and r['fvx'] >= 25,
        '4-5 stars': lambda r: (r['stars'] or 0) >= 4, '4-5 stars, years 1-2': lambda r: (r['stars'] or 0) >= 4 and r['years'] <= 2,
        **{g: (lambda r, g=g: r['g'] == g) for g in ('QB', 'RB', 'WR', 'TE', 'EDGE', 'DL', 'LB')}, 'QB 25+': lambda r: r['g'] == 'QB' and r['fvx'] >= 25}
out = {'date': '2026-12-31', 'ratings': os.path.basename(os.path.join(HERE, os.environ.get('RATINGS', 'on3_consensus.json.gz'))), 'calib': {}}
for lab, X in (('av', A), ('slot', D)):
    out['calib'][lab] = {k: {'entrants': cell([r for r in X if r['e'] and f(r)]), 'others': cell([r for r in X if not r['e'] and f(r)])} for k, f in cuts.items()}
    print('\n', lab)
    for k, v in out['calib'][lab].items(): print(f'{k:22}', v['entrants'], '|', v['others'])

# arm E: 247's transfer rating, z inside the cycle's rated entrants
V = json.load(gzip.open(os.path.join(HERE, os.environ.get('RATINGS', 'on3_consensus.json.gz')))); vz = collections.defaultdict(list)
mom = {y: (np.mean([v[5] for v in V if v[3] == y]), np.std([v[5] for v in V if v[3] == y])) for y in {v[3] for v in V}}
for n, pos, fr, y, stars, x in V: vz[y, names.key(n)].append((fr, (x - mom[y][0]) / mom[y][1]))
for r in A:
    c = [z for fr, z in vz[r['s'] + 1, names.key(r['name'])] if names.same_team(fr, r['team'])] if r['e'] else []
    r['z'] = float(c[0]) if c else None
out['rated'] = {int(y): sum(v[3] == y for v in V) for y in sorted(mom)}

E = [r for r in A if r['e']]; classes = sorted({r['cls'] for r in E})
arms = {'A': (lambda r: 1, 'shift'), 'B': (lambda r: 1, 'slope'), 'C': (lambda r: r['years'] <= 2, 'shift'), 'D': (lambda r: r['g'] == 'QB', 'shift'), 'E': (lambda r: r['z'] is not None, 'rating')}
out['arms'] = {}
for a, (f, kind) in arms.items():
    Q = [r for r in E if f(r)]; g = []; fits = {}
    for c in classes:
        tr = [r for r in Q if r['cls'] != c]
        if kind == 'shift': k = np.mean([r['out'] - r['fvx'] for r in tr]); h = lambda r: max(20, r['fvx'] + k)
        elif kind == 'rating':
            k, k0 = np.polyfit([r['z'] for r in tr], [r['out'] - r['fvx'] for r in tr], 1); h = lambda r: max(20, r['fvx'] + k0 + k * r['z'])
        else: k = sum((r['out'] - 20) * (r['fvx'] - 20) for r in tr) / sum((r['fvx'] - 20) ** 2 for r in tr); h = lambda r: 20 + k * (r['fvx'] - 20)
        fits[c] = round(float(k), 3)
        g += [(r, (r['out'] - r['fvx']) ** 2 - (r['out'] - h(r)) ** 2) for r in Q if r['cls'] == c]
    m, t = cl([x for _, x in g], [r['id'] for r, _ in g]); hi = [x for r, x in g if r['fvx'] >= 30]
    cw = {c: round(float(np.mean([x for r, x in g if r['cls'] == c])), 2) for c in classes if any(r['cls'] == c for r, _ in g)}
    out['arms'][a] = {'n': len(Q), 'fit': fits, 'mse': round(float(np.mean([(r['out'] - r['fvx']) ** 2 for r in Q])), 2), 'gain': round(float(m), 3), 't': round(float(t), 2), 'byClass': cw,
                      'gain30': round(float(np.mean(hi)), 2) if hi else None, 'n30': len(hi)}
run = 0
for i, a in enumerate(sorted(out['arms'], key=lambda a: -out['arms'][a]['t'])):
    o = out['arms'][a]; run = max(run, min(1, .5 * math.erfc(o['t'] / 2 ** .5) * (len(arms) - i))); o['holm'] = round(run, 4)
    o['pass'] = bool(run < .0228 and o['t'] >= 2 and sum(v > 0 for v in o['byClass'].values()) >= 3 and (o['gain30'] or 0) >= 0)
    print(a, o)
json.dump(out, open(os.path.join(HERE, 'results_' + os.environ.get('TAG', 'cons') + '.json'), 'w'), indent=1)
