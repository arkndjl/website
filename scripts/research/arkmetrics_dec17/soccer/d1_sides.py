#!/usr/bin/env python3
# Copyright (c) 2025-2026 Noah Dengler. All rights reserved. See LICENSE.
"""D1 (prereg.md): ARKSV by side against GAR's Off / Def on the same season's club goals for and against a match.
Roster sums by minutes share, centred by league-season, slope fit on the other seasons, squared error by club-season,
paired t by season. Needs the Understat cache (scripts/.cache/soccer/us) for the clubs' goals.
    python3 scripts/research/arkmetrics_dec17/soccer/d1_sides.py -> results.json 'D1'"""
import json, math, os, sys
from collections import defaultdict
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(os.path.join(HERE, '..', '..', '..', '..'))
sys.path.insert(0, os.path.join(ROOT, 'scripts'))
import soccer_data as D, soccer_players as P, soccer_sv as ARKSV
from common import put, tstat

S1 = 2026


def clubs():
    out = {}
    for S in range(P.FIRST, S1 + 1):
        for lg in D.BIG5:
            d = D.us_league(lg, S)
            for tid, t in (d or {}).get('teams', {}).items():
                h = t['history']
                if h:
                    out[(lg, S, tid)] = {'mp': len(h), 'gf': sum(int(x['scored']) for x in h), 'ga': sum(int(x['missed']) for x in h)}
    return out


def parts():
    rows = [r for r in D.load(P.ROWS) if r['S'] <= S1]
    G = json.load(open(P.FIT)); F = json.load(open(ARKSV.FIT))
    sv = ARKSV.sv_rows(rows, F['shrink'], F)
    gr = [dict(r) for r in rows]; P.prep(gr, G['shrink'])
    out = []
    for s, g in zip(sv, gr):
        m90 = max(s['min'], 1) / 90
        w, c = F['w'], F['scale']
        out.append({'k': (s['lg'], s['S'], s['tid']), 'p': s['p'], 'S': s['S'], 'pos': s['pos'], 'min': s['min'],
                    'svo': c * (w['onf'] * s['onf'] + w['npxg'] * s['npxg'] + w['bup'] * s['bup'] + w['orp'] * s['orp']) + s['fin'],
                    'svd': c * (w['ona'] * s['ona'] + w['drp'] * s['drp']) + s['gk0'],
                    'svr': c * w['rel'] * s['rel'], 'sv': ARKSV.value(s, F),
                    'garo': sum(G['w'].get(f_, 0) * g.get(f_, 0.0) for f_ in ('onf', 'npxg', 'xas', 'bup', 'orp') if f_ in G['feats']),
                    'gard': sum(G['w'].get(f_, 0) * g.get(f_, 0.0) for f_ in ('ona', 'gk', 'drp') if f_ in G['feats']),
                    'nx': (s['x'] - s['pen'] + s['xA']) / m90, 'onxa': -s['xa'] / m90, 'onxf': s['xf'] / m90})
    return out


def team(rows, cl, key, tgt):
    X, grp = defaultdict(float), defaultdict(list)
    for r in rows:
        if r['k'] in cl:
            X[r['k']] += r['min'] / (90 * cl[r['k']]['mp']) * r[key]
    ks = sorted(X)
    x = np.array([X[k] for k in ks]); y = np.array([(cl[k]['gf'] if tgt == 'gf' else -cl[k]['ga']) / cl[k]['mp'] for k in ks])
    for i, k in enumerate(ks):
        grp[(k[0], k[1])].append(i)
    for ix in grp.values():
        x[ix] -= x[ix].mean(); y[ix] -= y[ix].mean()
    return ks, x, y


def loso(ks, x, y):
    S = np.array([k[1] for k in ks]); e = np.zeros(len(y))
    for s in sorted(set(S)):
        o = S != s
        b = (x[o] @ y[o]) / (x[o] @ x[o]); e[~o] = (y[~o] - b * x[~o]) ** 2
    return e, S


def yty(rows, key):
    by = {}
    for r in rows:
        if r['min'] >= 900 and (r['p'], r['S']) not in by or r['min'] >= 900 and r['min'] > by[(r['p'], r['S'])]['min']:
            by[(r['p'], r['S'])] = r
    a = [(r[key], by[(p, S + 1)][key]) for (p, S), r in by.items() if (p, S + 1) in by]
    return round(float(np.corrcoef(np.array(a).T)[0, 1]), 3), len(a)


def main():
    cl = clubs(); rows = parts()
    res = {'seasons': [P.FIRST, S1], 'clubSeasons': None, 'sides': {}}
    ident = max(abs(r['svo'] + r['svd'] + r['svr'] - r['sv']) for r in rows)
    res['identityMaxGap'] = round(ident, 6)
    for side, tgt, cand, inc, pub in (('attack', 'gf', 'svo', 'garo', ('nx', 'onxf')), ('defence', 'ga', 'svd', 'gard', ('onxa',))):
        E = {}
        for key in (cand, inc) + pub:
            ks, x, y = team(rows, cl, key, tgt)
            e, S = loso(ks, x, y); E[key] = e
            res['clubSeasons'] = len(ks)
        tot = float(np.sum(y ** 2)); seasons = sorted(set(S))
        d = np.array([np.mean(E[cand][S == s] - E[inc][S == s]) for s in seasons])
        t, p = tstat(d)
        o = {'r2': {k: round(1 - float(E[k].sum()) / tot, 4) for k in E}, 'mse': {k: round(float(E[k].mean()), 5) for k in E},
             't': t, 'p': p, 'better': f'{int((d < 0).sum())}/{len(d)}',
             'yty': {k: yty(rows, k) for k in (cand, inc)}}
        res['sides'][side] = o
        print(side, json.dumps(o), flush=True)
    res['pass'] = all(v['t'] <= -2 and int(v['better'].split('/')[0]) * 2 > int(v['better'].split('/')[1]) for v in res['sides'].values())
    res['p'] = max(v['p'] for v in res['sides'].values())
    put(sys.argv[1] if len(sys.argv) > 1 else 'D1', res)


if __name__ == '__main__':
    main()
