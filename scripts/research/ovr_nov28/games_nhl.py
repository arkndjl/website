# Copyright (c) 2025-2026 Noah Dengler. All rights reserved. See LICENSE.
"""OVR in the NHL game model (Nov 28 2026, Noah: "And yes run it", the NHL roster-value lead from the payroll test). The game
model's lineup value (rv in scripts/nhl_games.py) prices each dressed skater at last season's projected ARKHPM. Here each
returning skater's ARKHPM is replaced by a line in his rate from last season's file, the line fit on that season's skaters only
(TOI-weighted, so the scale and the newcomer level stay the game model's):
  ovr    OVR's rate (scripts/ovr.py zof: pWAR a 60 plus the shipped extra terms)
  pwar   the plain pWAR a 60 OVR is read from (to see whether any gain is OVR's own terms or pWAR's)
Scored on nhl_games' own walk and gate (fv_games_research.nhl_games_test: log loss, tune t >= 1.5, held > -1, lined and all).
python3 scripts/research/ovr_nov28/games_nhl.py -> research/ovr_research.json 'games_nhl'"""
import json, os, sys
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(os.path.join(HERE, '..', '..', '..'))
sys.path.insert(0, HERE); sys.path.insert(0, os.path.join(ROOT, 'scripts'))
import ovr as O
import fv_games_research as FR
import nhl_games as G

RES = os.path.join(ROOT, 'research', 'ovr_research.json')
FIT = json.load(open(os.path.join(ROOT, 'data', 'ovr_fit.json')))


def offsets(raw):
    F = O.nhl_files(); par = FIT['par']['nhl']; off = {}
    for S in sorted(F):
        w = G._war(S + 1)
        if w is None: continue
        ps = w[0]
        rows = [r for r in O.nhl_rows(S, F) if r['grp'] in ('F', 'D')]
        z = {str(r['id']): (r['P'] if raw else O.zof(par[r['grp']], r)) for r in rows}
        pairs = [(z[i], p['hpm'], p['toi']) for i, p in ps.items() if str(i) in z and z[str(i)] is not None and p.get('toi')]
        if len(pairs) < 200: continue
        x, y, t = (np.array(v, float) for v in zip(*pairs))
        A = np.column_stack([np.ones(len(x)), x]); b = np.linalg.solve(A.T @ (A * t[:, None]) + 1e-9 * np.eye(2), A.T @ (t * y))
        off[S + 1] = {i: float(b[0] + b[1] * z[str(i)] - p['hpm']) for i, p in ps.items() if z.get(str(i)) is not None}
    return off


if __name__ == '__main__':
    R = json.load(open(RES)); out = R.setdefault('games_nhl', {})
    for lab in sys.argv[1:] or ['ovr', 'pwar']:
        out[lab] = FR.nhl_games_test(offsets(lab == 'pwar'), lab)
        json.dump(R, open(RES, 'w'), indent=1)
