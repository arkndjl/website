#!/usr/bin/env python3
# Copyright (c) 2025-2026 Noah Dengler. All rights reserved. See LICENSE.
"""Test D of prereg.md: the official-only forms of the two inputs that read pugs. -> data/esea_game_research.json "official"
    python3 scripts/research/esea_game_nov30/test_d.py"""
import json
import math
import os
import pickle
import sys
from collections import defaultdict

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))
sys.path.insert(0, os.path.join(ROOT, 'scripts'))
sys.path.insert(0, HERE)
import esea_standin_research as SR  # noqa: E402
import harness  # noqa: E402
import test_b as B  # noqa: E402

KS = (5, 10, 20, 50)
lgt = lambda p: math.log(p / (1 - p))


def map_cols():
    """match id -> {'life': lifetime split gap on the played map (pugs in, later league maps taken out),
    'lgK': league-only gap at shrink K}; Bo1 on a known map"""
    d, ms = SR.load()
    SR.predicted_fives(ms)
    PM = d['playerMaps']
    fut = defaultdict(lambda: defaultdict(lambda: [0, 0]))
    for m in ms:
        for mp in m['maps']:
            for ps, won in ((mp['p1'], mp['s1'] > mp['s2']), (mp['p2'], mp['s2'] > mp['s1'])):
                for p in ps:
                    for k in (mp.get('map'), '*'):
                        fut[p[0]][k][0] += 1
                        fut[p[0]][k][1] += won
    past = defaultdict(lambda: defaultdict(lambda: [0, 0]))

    def life(q, mp):
        pm = PM.get(q)
        if not pm or not pm.get('life') or pm['life'][1] is None:
            return 0.0
        ln = pm['life'][0] - fut[q]['*'][0]
        lw = pm['life'][0] * pm['life'][1] / 100 - fut[q]['*'][1]
        x = pm['maps'].get(mp)
        if not x or x[1] is None or ln <= 0:
            return 0.0
        n = x[0] - fut[q][mp][0]
        w = x[0] * x[1] / 100 - fut[q][mp][1]
        lr = lw / ln
        if n <= 0 or not 0 < lr < 1:
            return 0.0
        return (lgt(min(0.99, max(0.01, w / n))) - lgt(lr)) * n / (n + 50)

    def league(q, mp, K):
        a, x = past[q]['*'], past[q][mp]
        if x[0] <= 0 or a[0] < 5:
            return 0.0
        lr = min(0.95, max(0.05, a[1] / a[0]))
        return (lgt(min(0.99, max(0.01, x[1] / x[0]))) - lgt(lr)) * x[0] / (x[0] + K)
    out = {}
    for m in ms:
        if m.get('bo', 1) == 1 and len(m['maps']) == 1 and m['maps'][0].get('map'):
            mp = m['maps'][0]['map']
            gap = lambda f: sum(w * f(q) for q, w in m['pf']['sharp'][0]) - sum(w * f(q) for q, w in m['pf']['sharp'][1])
            out[m['id']] = {'life': gap(lambda q: life(q, mp)), **{f'lg{K}': gap(lambda q: league(q, mp, K)) for K in KS}}
        for mp in m['maps']:
            for ps, won in ((mp['p1'], mp['s1'] > mp['s2']), (mp['p2'], mp['s2'] > mp['s1'])):
                for p in ps:
                    for k in (mp.get('map'), '*'):
                        fut[p[0]][k][0] -= 1
                        fut[p[0]][k][1] -= won
                        past[p[0]][k][0] += 1
                        past[p[0]][k][1] += won
    return out


def grade():
    """D2 on the forward log: the logged line against the same line with the grade term dropped"""
    sig = lambda z: 1 / (1 + math.exp(-z))
    cl = lambda p: min(.97, max(.03, p))
    L = [json.loads(l) for l in open(os.path.join(ROOT, 'scripts', 'data', 'esea_league_log.jsonl')) if l.strip()]
    L = [x for x in L if x.get('res') and not x.get('void') and x['in'].get('rw') is not None and x['in']['elo'][0] and x['in']['elo'][1]]
    a, b, days = [], [], []
    for x in L:
        i, y = x['in'], x['res']['w']
        ser = (x['res'].get('score') and max(x['res']['score']) == 2) or (x['res'].get('maps') or 1) >= 2
        f = B.bo3 if ser else (lambda p: p)
        pe = 1 / (1 + 10 ** (-(i['elo'][0] - i['elo'][1]) / 600))
        a.append(SR.ll(f(sig(.316 * i['lf'] + 14.2 * i['rw'])), y))
        b.append(SR.ll(f(sig(.316 * lgt(cl(pe)) + 14.2 * i['rw'])), y))
        days.append(x['at'] // 86400)
    t = harness.paired(b, a, cluster=np.array(days))
    return {'n': len(L), 'with_grade': round(float(np.mean(a)), 4), 'elo_only': round(float(np.mean(b)), 4), 'd': round(t['d'], 5), 't': round(t['t'], 2),
            'neutral': bool(t['d'] <= 0 or t['t'] < 1)}


def main():
    mc = map_cols()
    D = pickle.load(open(B.CACHE, 'rb'))
    full = json.load(open(B.OUT))
    R = [r for r in D['rows'] if r['id'] in mc]
    B.prep(R, full['inputs']['telo_K'])
    for r in R:
        r.update(mc[r['id']])
    base = ['rwa', 'lv']
    # K on the tune seasons (56-57 from the two before each)
    tune = {}
    for K in KS:
        p, _ = B.walk(R, base + [f'lg{K}'], held=(56, 57))
        q = [r for r in R if r['id'] in p]
        tune[K] = round(float(B.ll(np.array([p[r['id']] for r in q]), np.array([r['y'] for r in q], float)).mean()), 5)
    K = min(tune, key=tune.get)
    H = [r for r in R if r['season'] >= 58]
    HM = [r for r in H if r['div'] == 'Main']
    pb, _ = B.walk(R, base)
    pl, cl_ = B.walk(R, base + ['life'])
    pg, cg = B.walk(R, base + [f'lg{K}'])
    res = {'map': {'K_tune': tune, 'K': K, 'coef_life': cl_, 'coef_league': cg,
                   'life_vs_base': {'all': B.judge(pl, pb, H), 'Main': B.judge(pl, pb, HM)},
                   'league_vs_base': {'all': B.judge(pg, pb, H), 'Main': B.judge(pg, pb, HM)},
                   'league_vs_life': {'all': B.judge(pg, pl, H), 'Main': B.judge(pg, pl, HM)}},
           'grade': grade()}
    # the page's coefficient: the same line fit on the last two seasons in the archive
    q = [r for r in R if r['season'] >= 58]
    bn = B.fit(np.array([[r[c] for c in base + [f'lg{K}']] for r in q], float), np.array([r['y'] for r in q], float))
    res['map']['coef_now'] = round(float(bn[-1]), 3)
    v = res['map']['league_vs_life']['all']
    res['map']['neutral'] = bool(v['d'] <= 0 or v['t'] < 1)
    full['official'] = res
    json.dump(full, open(B.OUT, 'w'), indent=1)
    print(json.dumps(res, indent=1))


if __name__ == '__main__':
    main()
