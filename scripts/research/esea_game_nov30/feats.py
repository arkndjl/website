#!/usr/bin/env python3
# Copyright (c) 2025-2026 Noah Dengler. All rights reserved. See LICENSE.
"""1NT game model, Nov 30 2026: point-in-time features for every ESEA league match in research/esea_matches.json.gz
(NA, seasons 53-59; league matches only). Each feature is read before the match, side 1 minus side 2.

    python3 scripts/research/esea_game_nov30/feats.py   # ~6 min -> scripts/.cache/esea/game_nov30.pkl
"""
import datetime as dt
import gzip
import json
import math
import os
import pickle
import sys
from collections import defaultdict, deque

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))
sys.path.insert(0, os.path.join(ROOT, 'scripts'))
import esea_standin_research as SR  # noqa: E402
import esea_rwa_research as RW  # noqa: E402

CACHE = os.path.join(ROOT, 'scripts', '.cache', 'esea', 'game_nov30.pkl')
FIVE = 'sharp'   # the page's rule (FIVE_V sharp7 in scripts/esea_five.mjs)
DAY = 86400


def world(ms):
    """the ARKRANK world rating (scripts/esea_rate.py at its shipped settings), read before each match: match id ->
    logit of side 1's chance. Joined on the two team ids and the day (Intermediate, Main, Advanced only)."""
    import esea_rate as X
    import esea_tiers_research as R
    E = json.load(gzip.open(R.SRC))
    E['matches'] = [m for m in E['matches'] if m.get('at')]
    fit = json.load(open(X.FIT))
    p = X.P()
    ds = {tuple(k.split(' ', 1)): v for k, v in fit['gapsTune'].items()}   # division levels fit on seasons 53-55 only
    rows = X.rate(E, {}, None, None, p, ds)[0]
    by = {}
    for o in rows:
        if not o['ff']:
            by[(o['a'], o['b'], o['d'])] = math.log(max(1e-6, o['e']) / max(1e-6, 1 - o['e']))
    out = {}
    for m in ms:
        d = dt.datetime.fromtimestamp(m['at'], dt.timezone.utc).date().isoformat()
        v = by.get((m['f1']['id'], m['f2']['id'], d))
        if v is not None:
            out[m['id']] = v
    return out


def team_elo(ms, K, span=.5, gap=100):
    """a team Elo by FACEIT team id (it carries across seasons), each map on round share, a new team at its
    division's level: match id -> (rating 1 - rating 2) / 400"""
    rt, out = {}, {}
    for m in ms:
        a, b = m['f1']['id'], m['f2']['id']
        for t in (a, b):
            rt.setdefault(t, gap * m['div_r'])
        out[m['id']] = (rt[a] - rt[b]) / 400
        for mp in m['maps']:
            rr = mp['s1'] + mp['s2']
            if rr < 13:
                continue
            e = 1 / (1 + 10 ** (-(rt[a] - rt[b]) / 400))
            y = min(1.0, max(0.0, .5 + (mp['s1'] / rr - .5) / span / 2))
            rt[a] += K * (y - e)
            rt[b] -= K * (y - e)
    return out


def walk(ms, rg, b0):
    """features that need the base chance p0 = sig(b0 x ARKRWA gap) (b0 fit on the tune seasons):
    tres  season-to-date residual (won - p0) of the team, sum / (n + 4)
    form5 the same over its last five matches of any season
    rec   season-to-date wins, (w + 2) / (n + 4)
    h2h   earlier meetings inside a year: sum of (won - p0) for side 1, / (n + 1)
    ten   mean log(1 + earlier maps for this team) over the priced five
    exp   mean log(1 + earlier league maps) over the priced five
    rest  log days since the team's last match (capped 30)"""
    sres, last5, rec, h2h, ten, exp, lastat = defaultdict(lambda: [0.0, 0]), defaultdict(lambda: deque(maxlen=5)), defaultdict(lambda: [0, 0]), defaultdict(list), defaultdict(lambda: defaultdict(int)), defaultdict(int), {}
    out = {}
    for m in ms:
        if m['id'] not in rg:
            continue
        a, b, s = m['f1']['id'], m['f2']['id'], m['season']
        p0 = SR.sig(b0 * rg[m['id']])
        f = {}
        ra, rb = sres[(a, s)], sres[(b, s)]
        f['tres'] = ra[0] / (ra[1] + 4) - rb[0] / (rb[1] + 4)
        f['form5'] = sum(last5[a]) / (len(last5[a]) + 4) - sum(last5[b]) / (len(last5[b]) + 4)
        wa, wb = rec[(a, s)], rec[(b, s)]
        f['rec'] = (wa[0] + 2) / (wa[1] + 4) - (wb[0] + 2) / (wb[1] + 4)
        hh = [(x if k == (a, b) else -x) for k in ((a, b), (b, a)) for t, x in h2h[k] if m['at'] - t < 365 * DAY]
        f['h2h'] = sum(hh) / (len(hh) + 1)
        pa, pb = m['pf'][FIVE]
        f['ten'] = sum(w * math.log1p(ten[a][q]) for q, w in pa) - sum(w * math.log1p(ten[b][q]) for q, w in pb)
        f['exp'] = sum(w * math.log1p(exp[q]) for q, w in pa) - sum(w * math.log1p(exp[q]) for q, w in pb)
        da = min(30.0, (m['at'] - lastat[a]) / DAY) if a in lastat else 30.0
        db = min(30.0, (m['at'] - lastat[b]) / DAY) if b in lastat else 30.0
        f['rest'] = math.log1p(da) - math.log1p(db)
        out[m['id']] = f
        y = m['y']
        for t, sg in ((a, 1), (b, -1)):
            r = sg * (y - p0)
            sres[(t, s)][0] += r
            sres[(t, s)][1] += 1
            last5[t].append(r)
            rec[(t, s)][0] += y if sg == 1 else 1 - y
            rec[(t, s)][1] += 1
            lastat[t] = m['at']
        h2h[(a, b)].append((m['at'], y - p0))
        for mp in m['maps']:
            for t, ps in ((a, mp['p1']), (b, mp['p2'])):
                for p in ps[:5]:
                    ten[t][p[0]] += 1
                    exp[p[0]] += 1
    return out


def build():
    d, ms = SR.load()
    SR.predicted_fives(ms)
    M = RW.Maps(ms)
    cuts = RW.weekly(ms)
    tune_g = (M.gseason >= 53) & (M.gseason <= SR.TUNE[1])
    av = RW.ark_values(M, tune_g)
    p = json.load(open(os.path.join(ROOT, 'data', 'esea_rwa_fit.json')))['params']
    rg = RW.rwa_gaps(ms, M, av, p, cuts, FIVE)
    rga = RW.rwa_gaps(ms, M, av, p, cuts, 'actual')
    rg60 = RW.rwa_gaps(ms, M, av, dict(p, h=60), cuts, FIVE)
    rg180 = RW.rwa_gaps(ms, M, av, dict(p, h=180), cuts, FIVE)
    wr = world(ms)
    rows = []
    month = lambda t: dt.datetime.fromtimestamp(t, dt.timezone.utc).strftime('%Y-%m')
    tr = [m for m in ms if SR.TUNE[0] <= m['season'] <= SR.TUNE[1] and m['id'] in rg]
    b0 = SR.logit_fit([[rg[m['id']]] for m in tr], [m['y'] for m in tr])[0]
    wk = walk(ms, rg, b0)
    te = {K: team_elo(ms, K) for K in (16, 32, 64)}
    for m in ms:
        if m['season'] <= SR.BURN or m['id'] not in rg:
            continue
        i = m['id']
        r = {'id': i, 'y': m['y'], 'season': m['season'], 'div': m['div'], 'day': m['at'] // DAY, 'month': month(m['at']), 'at': m['at'],
             'bo': m.get('bo', 1), 'stage': m.get('stage'), 'f1': m['f1']['id'], 'f2': m['f2']['id'], 'nmaps': len(m['maps']),
             'maps': [(mp.get('map'), mp['s1'], mp['s2']) for mp in m['maps']],
             'rwa': rg[i], 'rwa_act': rga.get(i), 'form60': rg60[i] - rg[i], 'form180': rg180[i] - rg[i], 'lv': m['pflv'][FIVE], 'wr': wr.get(i),
             'one': 1.0, **{f'telo{K}': te[K][i] for K in te}, **wk[i]}
        rows.append(r)
    os.makedirs(os.path.dirname(CACHE), exist_ok=True)
    pickle.dump({'rows': rows, 'b0': b0, 'asof': d.get('asof')}, open(CACHE, 'wb'))
    print('rows', len(rows), 'b0', round(b0, 3), 'world joined', sum(r['wr'] is not None for r in rows), file=sys.stderr)


if __name__ == '__main__':
    build()
