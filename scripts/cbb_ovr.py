# Copyright (c) 2025-2026 Noah Dengler. All rights reserved. See LICENSE.
"""College OVR (CBB): the 0-99 grade of the college production we expect from a player next season (Noah, Jan 1 2027), the
basketball half of scripts/cfb_ovr.py. FV stays the 20-80 grade of NBA value and is never an input.

Rate = the board's pxn (scripts/cbb_live.py pxn_of): board-form pARKPM after this season for returners, the preseason xARKPM
for newcomers and freshmen, blended by the in-season weight. Held out, the board form beat the core pARKPM on next season's
rARKPM (scripts/research/college_ovr_jan01/cbb.py -> res_cbb.json: weighted squared error 5.17 to 5.04, t -10.37, 18 of 18
seasons, against 11.34 for this season's ARKPM), and the newcomer prior is the one that passed in scripts/research/ctx_nov27/cbb (R1b, t 25.2, 9 of 9).
Scale: scripts/ovr.py's, pooled as NBA OVR is (no position blend), 80 at rank 4 x D-I teams, 86 at .8 x teams, anchored on
this season's rotation players (5+ games, 10+ minutes a game).
    python3 scripts/cbb_ovr.py [--test]      -> static/data/ovr/cbb.json (board column, player cards)"""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
from ovr import grade, gi, PER_TEAM, ASTAR  # noqa: E402

BOARD = os.path.join(ROOT, 'static', 'data', 'cbb-all.json')
OUT = os.path.join(ROOT, 'static', 'data', 'ovr', 'cbb.json')


def build():
    d = json.load(open(BOARD)); cols = d['cols']
    rows = [dict(zip(cols, r)) for r in d['rows']]
    rows = [r for r in rows if r.get('pxn') is not None]
    q = [r for r in rows if r.get('now') and (r['now'].get('gp') or 0) >= 5 and (r['now'].get('mpg') or 0) >= 10]
    T = len({r['team'] for r in q})
    vb = sorted((r['pxn'] for r in q), reverse=True)
    K = {'r': None, 's': vb[PER_TEAM * T - 1], 'a': vb[round(ASTAR * T) - 1], 't': sum(vb[:3]) / 3}
    season = (rows[0].get('now') or {}).get('season') if rows else None
    out = sorted(([r['name'], r['team'], gi(r['pxn'], K), round(r['pxn'], 2), 0 if r.get('now') else 1, grade(r['pxn'], K)] for r in rows),
                 key=lambda p: (-p[2], -p[5]))
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    json.dump({'label': 'next season', 'season': season, 'teams': T, 'unit': 'pARKPM, points per 100 possessions over an average D-I player',
               'K': {k: None if v is None else round(v, 3) for k, v in K.items()}, 'p': [p[:5] for p in out]},
              open(OUT, 'w'), separators=(',', ':'), ensure_ascii=False)
    print('cbb ovr', len(out), 'rotation', len(q), 'teams', T, K)
    print([(p[0], p[2]) for p in out[:12]])


def _test():
    d = json.load(open(OUT)) if os.path.exists(OUT) else None
    if d:
        assert len(d['p']) > 3000 and all(20 <= p[2] <= 99 for p in d['p'])
        assert d['K']['a'] > d['K']['s']
    print('cbb_ovr: tests pass')


if __name__ == '__main__':
    if '--test' in sys.argv: _test()
    else: build()
