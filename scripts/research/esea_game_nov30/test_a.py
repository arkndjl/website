#!/usr/bin/env python3
# Copyright (c) 2025-2026 Noah Dengler. All rights reserved. See LICENSE.
"""Test A of prereg.md: the ARKRWA map slope. -> data/esea_game_research.json "slope"
    python3 scripts/research/esea_game_nov30/test_a.py"""
import json
import math
import os
import pickle
import sys
from collections import defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))
sys.path.insert(0, os.path.join(ROOT, 'scripts'))
import esea_standin_research as SR  # noqa: E402
import harness  # noqa: E402
import numpy as np  # noqa: E402

OUT = os.path.join(ROOT, 'data', 'esea_game_research.json')
CACHE = os.path.join(ROOT, 'scripts', '.cache', 'esea', 'game_nov30.pkl')
SHIPPED = 14.2
A_FACE = 0.316


def bo3(p):
    return p * p * (3 - 2 * p)


def chance(b, r):
    p = SR.sig(b * r['rwa'])
    return bo3(p) if r['bo'] >= 3 else p


def judge(new, base, rows):
    """new, base: {id: loss}. -> diff, day-clustered t, months ahead"""
    ids = [r['id'] for r in rows]
    t = harness.paired([new[i] for i in ids], [base[i] for i in ids], cluster=np.array([r['day'] for r in rows]))
    mo = defaultdict(list)
    for r in rows:
        mo[r['month']].append(new[r['id']] - base[r['id']])
    mo = {k: v for k, v in mo.items() if len(v) >= 20}
    return {'n': len(ids), 'base': round(sum(base[i] for i in ids) / len(ids), 4), 'new': round(sum(new[i] for i in ids) / len(ids), 4),
            'd': round(t['d'], 5), 't': round(t['t'], 2), 'months': [sum(sum(v) < 0 for v in mo.values()), len(mo)]}


def slopes(rows, upto, div=None):
    q = [r for r in rows if 54 <= r['season'] < upto and r['bo'] == 1 and (div is None or r['div'] == div)]
    return SR.logit_fit([[r['rwa']] for r in q], [r['y'] for r in q])[0], len(q)


def calib(ps, ys, cuts=(.5, .6, .7, .8, .9, 1.01)):
    out = []
    for lo, hi in zip(cuts, cuts[1:]):
        v = [(max(p, 1 - p), y if p >= .5 else 1 - y) for p, y in zip(ps, ys) if lo <= max(p, 1 - p) < hi]
        if v:
            out.append({'lo': lo, 'hi': min(hi, 1.0), 'n': len(v), 'p': round(sum(x[0] for x in v) / len(v), 3), 'won': round(sum(x[1] for x in v) / len(v), 3)})
    return out


def main():
    D = pickle.load(open(CACHE, 'rb'))
    R = [r for r in D['rows'] if r['bo'] in (1, 3)]
    res = {'shipped': SHIPPED, 'tune': [54, 57], 'held': [58, 59]}
    # which candidate: by-division or pooled, walk-forward inside TUNE (seasons 55-57 scored on earlier seasons)
    wf = {'div': {}, 'pool': {}}
    for s in (55, 56, 57):
        for r in (x for x in R if x['season'] == s):
            wf['div'][r['id']] = SR.ll(chance(slopes(R, s, r['div'])[0], r), r['y'])
            wf['pool'][r['id']] = SR.ll(chance(slopes(R, s)[0], r), r['y'])
    tw = [r for r in R if 55 <= r['season'] <= 57]
    res['tune_pick'] = {k: round(sum(v.values()) / len(v), 4) for k, v in wf.items()}
    res['tune_pick']['div_vs_pool'] = judge(wf['div'], wf['pool'], tw)
    pick = 'div' if res['tune_pick']['div'] <= res['tune_pick']['pool'] else 'pool'
    res['picked'] = pick
    H = [r for r in R if r['season'] >= 58]
    L = {'base': {}, 'div': {}, 'pool': {}}
    P = {'base': {}, 'div': {}, 'pool': {}}
    used = {}
    for r in H:
        bd, bp = slopes(R, r['season'], r['div'])[0], slopes(R, r['season'])[0]
        used[(r['season'], r['div'])] = round(bd, 2)
        used[(r['season'], 'all')] = round(bp, 2)
        for k, b in (('base', SHIPPED), ('div', bd), ('pool', bp)):
            P[k][r['id']] = chance(b, r)
            L[k][r['id']] = SR.ll(P[k][r['id']], r['y'])
    res['slopes'] = {f'{k[0]} {k[1]}': v for k, v in sorted(used.items())}
    res['held_by_div'] = {}
    for dv in ('Main', 'Intermediate', 'Open9-10', 'all'):
        q = [r for r in H if dv == 'all' or r['div'] == dv]
        if len(q) < 50:
            continue
        res['held_by_div'][dv] = {k: judge(L[k], L['base'], q) for k in ('div', 'pool')}
    hm = [r for r in H if r['div'] == 'Main']
    res['calibration_main'] = {k: calib([P[k][r['id']] for r in hm], [r['y'] for r in hm]) for k in ('base', pick)}
    res['calibration_main_bo3'] = {k: calib([P[k][r['id']] for r in hm if r['bo'] == 3], [r['y'] for r in hm if r['bo'] == 3]) for k in ('base', pick)}
    # the slope the held seasons themselves would give (descriptive only, never shipped from here)
    q = [r for r in hm if r['bo'] == 1]
    res['held_main_bo1_slope'] = round(SR.logit_fit([[r['rwa']] for r in q], [r['y'] for r in q])[0], 2)
    # the forward log: the page's own inputs, logged before each match
    log = [json.loads(l) for l in open(os.path.join(ROOT, 'scripts', 'data', 'esea_league_log.jsonl')) if l.strip()]
    log = [x for x in log if x.get('res') and not x.get('void') and x.get('in', {}).get('rw') is not None]
    bnow = slopes(D['rows'], 99, 'Main')[0] if pick == 'div' else slopes(D['rows'], 99)[0]
    res['slope_now'] = round(bnow, 2)
    fl = {'n': len(log)}
    if log:
        a, b, days = [], [], []
        series = lambda x: (x['res'].get('maps') or 1) >= 2 or (x['res'].get('score') and max(x['res']['score']) == 2)
        for x in log:
            lf, rw, y = x['in'].get('lf') or 0.0, x['in']['rw'], x['res']['w']
            f = bo3 if series(x) else (lambda p: p)
            a.append(SR.ll(f(SR.sig(A_FACE * lf + bnow * rw)), y))
            b.append(SR.ll(f(SR.sig(A_FACE * lf + SHIPPED * rw)), y))
            days.append(x['at'] // 86400)
        t = harness.paired(a, b, cluster=np.array(days))
        fl.update({'series': sum(1 for x in log if series(x)), 'base': round(sum(b) / len(b), 4), 'new': round(sum(a) / len(a), 4), 't': round(t['t'], 2)})
    res['forward_log'] = fl
    m = res['held_by_div']['Main'][pick]
    res['pass'] = bool(m['d'] < 0 and m['t'] <= -2 and m['months'][0] * 2 > m['months'][1] and not (fl.get('t', 0) >= 2))
    full = json.load(open(OUT)) if os.path.exists(OUT) else {}
    full['slope'] = res
    json.dump(full, open(OUT, 'w'), indent=1)
    print(json.dumps(res, indent=1))


if __name__ == '__main__':
    main()
