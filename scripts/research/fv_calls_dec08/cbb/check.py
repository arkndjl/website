#!/usr/bin/env python3
"""Dec 8 2026, cbb_nba_rung_two_way: the audit's calibration cuts (fv_audit_dec07/cbb_players/cuts.py) on one set of
rows.py rows, as numbers to put side by side. Run from the tree whose fit and odds graded the rows.
    python3 scripts/research/fv_calls_dec08/cbb/check.py <rows.pkl.gz> <out.json> [<rows of the other tree, for its outcomes>]
With the third argument the grades stay and each row's outcome is the other tree's (the definition change alone)."""
import gzip, json, math, os, pickle, sys
import numpy as np
from collections import defaultdict
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', '..', '..'))
from fv_dist import fv_dist, cbb_z
R = pickle.load(gzip.open(sys.argv[1], 'rb'))
if len(sys.argv) > 3:
    O = pickle.load(gzip.open(sys.argv[3], 'rb'))
    k = {(r['pid'], r['year']): (r['y'], r['yh']) for r in O['pre']}
    for r in R['pre']: r['y'], r['yh'] = k[(r['pid'], r['year'])]
    kd = {(r['pid'], r['year']): r['y'] for r in O['dd']}
    for r in R['dd']: r['y'] = kd[(r['pid'], r['year'])]
OUT = {}


def ct(res, cl):
    res = np.asarray(res, float); n = len(res)
    if n < 2: return (float(res.mean()) if n else None, None)
    m = res.mean(); g = defaultdict(float)
    for r, c in zip(res - m, cl): g[c] += r
    G = len(g)
    if G < 2: return float(m), None
    se = math.sqrt(sum(v * v for v in g.values()) * G / (G - 1)) / n
    return float(m), (float(m / se) if se > 0 else None)


def cell(v, o, given='h'):
    if len(v) < 5: return {'n': len(v)}
    m, t = ct([r[o] - r[given] for r in v], [r['year'] for r in v])
    return {'n': len(v), 'given': round(float(np.mean([r[given] for r in v])), 2), 'became': round(float(np.mean([r[o] for r in v])), 2), 'diff': round(m, 2), 't': None if t is None else round(t, 2),
            'se2': round(float(np.mean([(r[o] - r[given]) ** 2 for r in v])), 2)}


P = R['pre']
for nm, rs, o in (('pre 2009-16 class out', [r for r in P if r['oof']], 'y'), ('pre 2017-20 forward', [r for r in P if 2017 <= r['year'] <= 2020 and r['yh'] is not None], 'yh')):
    S = {}
    for Y in sorted({r['year'] for r in rs}):
        for k, r in enumerate(sorted([r for r in rs if r['year'] == Y], key=lambda r: -r['h'])): r['rk'] = k + 1
    S['top300'] = cell([r for r in rs if r['rk'] <= 300], o)
    S['top300 by board'] = {str(Y): round(float(np.mean([(r[o] - r['h']) ** 2 for r in rs if r['year'] == Y and r['rk'] <= 300])), 2) for Y in sorted({r['year'] for r in rs})}
    for lab, lo, hi in (('001-010', 1, 10), ('011-025', 11, 25), ('001-025', 1, 25), ('026-050', 26, 50), ('051-100', 51, 100), ('101-300', 101, 300)):
        S['rank ' + lab] = cell([r for r in rs if lo <= r['rk'] <= hi], o)
    for lab, lo, hi in (('30-34', 30, 35), ('35-39', 35, 40), ('40-44', 40, 45), ('45+', 45, 99)):
        S['headline ' + lab] = cell([r for r in rs if lo <= r['h'] < hi], o)
    for lab, T in (('top100', [r for r in rs if r['rk'] <= 100]), ('h30+', [r for r in rs if r['h'] >= 30])):
        for path in ('new', 'ret'):
            for pos in 'GFC':
                S[f'{lab} {path} {pos}'] = cell([r for r in T if r['new'] == (path == 'new') and (r['pos'] if r['new'] else r['ppos']) == pos], o)
    for lab, T in (('top 25', [r for r in rs if r['rk'] <= 25]), ('top 100', [r for r in rs if r['rk'] <= 100]), ('top 300', [r for r in rs if r['rk'] <= 300])):
        Tt = np.array([fv_dist('cbb', r['g'], cbb_z(r['yr'], r['new'], r['pos'], r['g']))['tiers'] for r in T]); y = np.array([r[o] for r in T]); cl = [r['year'] for r in T]
        row = {'n': len(T)}
        for th, p in ((30, 1 - Tt[:, 0]), (40, Tt[:, 2] + Tt[:, 3] + Tt[:, 4]), (50, Tt[:, 3] + Tt[:, 4]), (60, Tt[:, 4])):
            m, t = ct((y >= th) - p, cl); row[str(th)] = {'given': round(float(p.mean()), 3), 'became': round(float((y >= th).mean()), 3), 't': None if t is None else round(t, 2)}
        S['odds ' + lab] = row
    OUT[nm] = S
Dd = [r for r in R['dd'] if r['final'] and r['last'] <= 2020]
for r in Dd: r['h'] = r['fvx']
for nm, rs in (('draft day exits 2009-16 class out', [r for r in Dd if r['oof']]), ('draft day exits 2017-20 forward', [r for r in Dd if not r['oof'] and 2017 <= r['year'] <= 2020])):
    S = {}
    for lab, lo, hi in (('25-29', 25, 30), ('30-39', 30, 40), ('40-49', 40, 50), ('50+', 50, 99), ('30+', 30, 99)):
        S['headline ' + lab] = cell([r for r in rs if lo <= r['h'] < hi], 'y')
    for pos in 'GFC': S['30+ ' + pos] = cell([r for r in rs if r['h'] >= 30 and r['pos'] == pos], 'y')
    OUT[nm] = S
json.dump(OUT, open(sys.argv[2], 'w'), indent=1)
print('wrote', sys.argv[2])
