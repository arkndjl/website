# Copyright (c) 2025-2026 Noah Dengler. All rights reserved. See LICENSE.
"""OVR for NHL first-year players (Nov 28 2026, Noah: "can we use/show overall on the first-year section"). Rows: NHL skaters in
their first season (under 300 minutes before it, the Calder line in minutes), one season left out at a time.
  pwar   the rookie board's lead today: pWAR a 60 alone
  ovr    the live OVR inputs (round 3: shrink, role, tmq) on the same rows
  ovr+fv OVR plus his draft-year FV (and a flag when he has none)
Scored through the engine's gate on next season's rate, value r and team R2.
python3 scripts/research/ovr_nov28/firstyear.py -> research/ovr_research.json 'firstyear'"""
import json, math, os, sys, statistics as st
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(os.path.join(HERE, '..', '..', '..'))
sys.path.insert(0, HERE)
import suite, round2, round3
from engine import Engine, passes

OUT = os.path.join(ROOT, 'research', 'ovr_research.json')


def go(key):
    rows, kw, _ = round2.load(key)
    G = round2.games(key)
    for r in rows:
        gp = G.get((r['s'], r['id'])) or r.get('games'); r['_pg'] = r['n'] / gp if gp else None
    round3.prep(rows, G, key)
    rk = [r for r in rows if r['car'] < 300]
    E = Engine(rk, kw['cap'], kw['repl']); R = E.rows
    B, _ = suite.builders(R, 27.0)
    pgs = sorted(r['_pg'] for r in R if r['_pg']); mpg = pgs[len(pgs) // 2] if pgs else 1.0
    tqm = st.median([r['_tq'] for r in R if r['_tq'] is not None] or [0.0])
    fvm = st.median([r['fv'] for r in R if r.get('fv') is not None] or [40.0])
    B.update({'conv': lambda r: [r['P'] * abs(r['P'])], 'role': lambda r: [math.log((r['_pg'] or mpg) / mpg)], 'tmq': lambda r: [r['_tq'] if r['_tq'] is not None else tqm],
              'fv': lambda r: [r['fv'] - fvm if r.get('fv') is not None else 0.0, 1.0 if r.get('fv') is not None else 0.0]})
    live = json.load(open(OUT))['round3'][key]['feats']
    base = E.score(lambda tr: suite.feats(B, []), 'pwar')
    ovr = E.score(lambda tr: suite.feats(B, live), 'ovr')
    ofv = E.score(lambda tr: suite.feats(B, live + ['fv']), 'ovr+fv')
    c1 = Engine.compare(ovr, base); c1['pass'] = passes(c1)
    c2 = Engine.compare(ofv, ovr); c2['pass'] = passes(c2)
    X = [[1.0] + suite.feats(B, live + ['fv'])(r) for r in R]
    beta = suite.wls(X, [r['Y'] for r in R], [E.w(r) for r in R])
    return {'n': len(R), 'seasons': len(E.seasons), 'ovr_vs_pwar': c1, 'fv_on_ovr': c2,
            'fv': {'b': round(beta[-2], 6), 'flag': round(beta[-1], 6), 'fvm': fvm, 'car': 300,
                   'share': round(sum(E.w(r) for r in R if r.get('fv') is not None) / sum(E.w(r) for r in R), 4)}}


if __name__ == '__main__':
    A = json.load(open(OUT)); A.setdefault('firstyear', {})
    for k in sys.argv[1:] or ['nhlF', 'nhlD']:
        A['firstyear'][k] = go(k); c1, c2 = A['firstyear'][k]['ovr_vs_pwar'], A['firstyear'][k]['fv_on_ovr']
        print(k, A['firstyear'][k]['n'], 'ovr vs pwar', c1['t'], c1['r'], c1['rBase'], c1['tR'], c1['tTeam'], c1['pass'], '| fv', c2['t'], c2['r'], c2['rBase'], c2['tR'], c2['pass'], flush=True)
    json.dump(A, open(OUT, 'w'), indent=1)
