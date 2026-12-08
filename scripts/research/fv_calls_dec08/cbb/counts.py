#!/usr/bin/env python3
"""Dec 8 2026, cbb_nba_rung_two_way: players a class at 30+ / 35+ / 40+ / 50+ by college exit year, career outcome
(xpm_fv) and horizon outcome (horizon_fv), under the tree this is run from. Run it in the old tree and the new one.
    python3 scripts/research/fv_calls_dec08/cbb/counts.py <out.json>"""
import json, os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', '..', '..'))
import cbb_data as D
import cbb_fit as F
cs = json.load(open(os.path.join(D.CACHE, 'careers.json')))
thr = F.xpm_scale(cs)
for c in cs: c['nba']['fvx'] = F.xpm_fv(c, thr)
hsc = F.horizon_fv(cs)
out = {'xpmCuts': thr, 'horizonCuts': hsc[F.HORIZON], 'horizonGames': {str(k): v for k, v in getattr(F, 'HORIZON_G', {}).items()}, 'by_exit': {}}
for y in range(2009, 2024):
    k = [c for c in cs if c['last'] == y]
    row = {'careers': len(k), 'one_game': sum(1 for c in k if c['nba']['games'] >= 1)}
    for t in (30, 35, 40, 50, 60):
        row[f'y{t}'] = sum(1 for c in k if c['nba']['fvx'] >= t)
        row[f'yh{t}'] = sum(1 for c in k if (c['nba']['fvh'] or 0) >= t)
    out['by_exit'][str(y)] = row
for nm, yrs in (('2009-15', range(2009, 2016)), ('2017-20', range(2017, 2021)), ('2021-23', range(2021, 2024))):
    out[nm] = {k: round(sum(out['by_exit'][str(y)][k] for y in yrs) / len(yrs), 2) for k in out['by_exit']['2009']}
json.dump(out, open(sys.argv[1], 'w'), indent=1)
print(json.dumps({k: v for k, v in out.items() if k != 'by_exit'}, indent=1))
