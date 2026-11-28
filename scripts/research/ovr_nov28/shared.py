# Copyright (c) 2025-2026 Noah Dengler. All rights reserved. See LICENSE.
"""OVR shared scale (Nov 28 2026, Noah: "fix NHL/soccer running hot and make sure all sports have a generally shared overall
scale"). Every league's line runs through two ranks set by its number of teams: the 4th-best player on an average team
(rank 4 x teams) is 80 and rank 0.8 x teams (NBA 24, the all-stars) is 86, with the soft cap above 90. Before, the points were
each league's median starter (80) and its season best (97, slope 22), which put NHL and soccer players several points above
NBA players of the same rank. Scored as topend.py (leave one season out, NBA and NHL): next-season value r and team R2, paired
t against the k22 line it replaces.
python3 scripts/research/ovr_nov28/shared.py -> research/ovr_research.json 'shared'"""
import json, math, os, sys
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(os.path.join(HERE, '..', '..', '..'))
sys.path.insert(0, HERE)
import topend as TE
import spread as SP


def shared(z, Kx):
    g = 80 + 6 * (z - Kx['s']) / (Kx['a'] - Kx['s'])
    if g > 90: g = 90 + 9 * (1 - math.exp(-(g - 90) / 9))
    return max(20.0, min(99.0, g))


if __name__ == '__main__':
    out = {}
    for sp in ('nba', 'nhl'):
        TE.maps = lambda Kx, pool: {'piece': (lambda z: SP.soft(22, 90)(z, Kx)), 'shared': (lambda z: shared(z, Kx))}
        out[sp] = TE.run(sp)
    A = json.load(open(TE.RES)); A['shared'] = out; json.dump(A, open(TE.RES, 'w'), indent=1)
    print(json.dumps(out, indent=1))
