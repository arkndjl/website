#!/usr/bin/env python3
# Copyright (c) 2025-2026 Noah Dengler. All rights reserved. See LICENSE.
"""Test C of prereg.md: the match-level value of the likely maps. -> data/esea_game_research.json "maps"
    python3 scripts/research/esea_game_nov30/test_c.py
Each pool map's term is the page's (five-man mean lifetime FACEIT split deviation, shrunk n / (n + 50), league maps
at or after the match taken back out), weighted by the product of the two teams' shares of their league maps over
the year before, the three most likely maps."""
import json
import math
import os
import pickle
import sys
from collections import defaultdict, Counter

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))
sys.path.insert(0, os.path.join(ROOT, 'scripts'))
sys.path.insert(0, HERE)
import esea_standin_research as SR  # noqa: E402
import test_b as B  # noqa: E402

MAP_K, EPS = 50, 0.02
lgt = lambda p: math.log(p / (1 - p))


def mapv():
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
    cnt = defaultdict(Counter)
    for m in ms:
        for mp in m['maps']:
            if mp.get('map'):
                cnt[m['season']][mp['map']] += 1
    pools = {s: sorted(k for k, v in c.items() if v / sum(c.values()) >= 0.02) for s, c in cnt.items()}

    def dev(q, mp):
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
        return (lgt(min(0.99, max(0.01, w / n))) - lgt(lr)) * n / (n + MAP_K)
    hist, out = defaultdict(list), {}
    for m in ms:
        t, pool = m['at'], pools.get(m['season'], [])
        S = []
        for side in ('f1', 'f2'):
            c = Counter(mp for tt, mp in hist[m[side]['id']] if t - tt <= 365 * SR.DAY)
            n = sum(c.values())
            S.append({mp: (c.get(mp, 0) / n if n else 1 / max(1, len(pool))) for mp in pool})
        w = sorted(((S[0][mp] + EPS) * (S[1][mp] + EPS), mp) for mp in pool)[-3:]
        tot = sum(x[0] for x in w)
        if pool and tot > 0:
            out[m['id']] = sum(x / tot * (sum(ww * dev(q, mp) for q, ww in m['pf']['sharp'][0]) - sum(ww * dev(q, mp) for q, ww in m['pf']['sharp'][1])) for x, mp in w)
        for mp in m['maps']:
            if mp.get('map'):
                hist[m['f1']['id']].append((t, mp['map']))
                hist[m['f2']['id']].append((t, mp['map']))
            for ps, won in ((mp['p1'], mp['s1'] > mp['s2']), (mp['p2'], mp['s2'] > mp['s1'])):
                for p in ps:
                    for k in (mp.get('map'), '*'):
                        fut[p[0]][k][0] -= 1
                        fut[p[0]][k][1] -= won
    return out


def main():
    mv = mapv()
    D = pickle.load(open(B.CACHE, 'rb'))
    R = [r for r in D['rows'] if r['bo'] in (1, 3)]
    full = json.load(open(B.OUT))
    B.prep(R, full['inputs']['telo_K'])
    for r in R:
        r['mapv'] = mv.get(r['id'], 0.0)
    H = [r for r in R if B.HELD[0] <= r['season'] <= B.HELD[1]]
    HM = [r for r in H if r['div'] == 'Main']
    pb, _ = B.walk(R, B.BASE)
    pn, cn = B.walk(R, B.BASE + ['mapv'])
    ship = {r['id']: (B.bo3(float(B.sig(B.SHIPPED * r['rwa']))) if r['bo'] >= 3 else float(B.sig(B.SHIPPED * r['rwa']))) for r in H}
    c = {'coef': cn, 'all': B.judge(pn, pb, H), 'Main': B.judge(pn, pb, HM), 'Main_vs_shipped': B.judge(pn, ship, HM)}
    a, m, s = c['all'], c['Main'], c['Main_vs_shipped']
    c['pass_base'] = bool(a['d'] < 0 and a['t'] <= -2 and a['months'][0] * 2 > a['months'][1] and m['t'] < 1)
    c['pass'] = bool(c['pass_base'] and s['d'] < 0 and s['t'] <= -2 and s['months'][0] * 2 > s['months'][1])
    full['maps'] = c
    json.dump(full, open(B.OUT, 'w'), indent=1)
    print(json.dumps(c, indent=1))


if __name__ == '__main__':
    main()
