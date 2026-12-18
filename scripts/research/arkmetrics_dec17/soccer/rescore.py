#!/usr/bin/env python3
# Copyright (c) 2025-2026 Noah Dengler. All rights reserved. See LICENSE.
"""The context map's numbers on the season files as they stand after the keeper change (Dec 17 2026), on the public
comparison harness (scripts/soccer_public_research.py: a rate x minute shares x 11 by club against the club's goal
difference a match, same season = describe, next season = predict; finished seasons only) and player by player
(900+ minutes in both seasons, r against next season's ARKSV a 90).
    python3 scripts/research/arkmetrics_dec17/soccer/rescore.py -> results.json 'map'"""
import json, math, os, sys
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(os.path.join(HERE, '..', '..', '..', '..'))
sys.path.insert(0, os.path.join(ROOT, 'scripts'))
import soccer_public_research as R
from common import put

M = dict(R.M)
M.update({'p/90': lambda p: p.get('pg90'), 'xMV': lambda p: math.log(p['xmv']) if p.get('xmv') and p['xmv'] > 0 else None,
          'aGAR/90': lambda p: p['gar90'] - .0032 * (p['age'] - 21) if p.get('gar90') is not None and p.get('age') is not None else None})


def player_r(f, tgt, pos=None):
    a = []
    for n in R.PAIRS:
        nx = {}
        for p in R.S[n + 1]:
            if p.get('min', 0) >= 900 and tgt(p) is not None and (p['p'] not in nx or p['min'] > nx[p['p']]['min']):
                nx[p['p']] = p
        seen = set()
        for p in sorted(R.S[n], key=lambda p: -(p.get('min') or 0)):
            if p.get('min', 0) >= 900 and p['p'] in nx and p['p'] not in seen and f(p) is not None and (not pos or p.get('pos') == pos):
                seen.add(p['p']); a.append((f(p), tgt(nx[p['p']])))
    a = np.array(a)
    return round(float(np.corrcoef(a.T)[0, 1]), 3), len(a)


def main():
    out = {'pairs': [R.PAIRS[0], R.PAIRS[-1]], 'metrics': {}}
    sv = lambda p: p.get('sv')
    for m, f in M.items():
        ok = [n for n in R.PAIRS if sum(1 for p in R.S[n] if f(p) is not None) > 500]
        o = {'describe': round(R.r2(sum((R.rows(n, f, 0) for n in ok), [])), 4), 'predictClub': round(R.r2(sum((R.rows(n, f) for n in ok), [])), 4), 'pairs': len(ok)}
        o['rNextSV'], o['n'] = player_r(f, sv)
        o['rOwnNext'], _ = player_r(f, f)
        out['metrics'][m] = o; print(m, o, flush=True)
    out['keepers'] = {m: dict(zip(('rNextSV', 'n'), player_r(M[m], sv, 'GK'))) for m in ('p/90', 'ARKSV', 'GAR/90')}
    print(out['keepers'])
    put('map', out)


if __name__ == '__main__':
    main()
