# Copyright (c) 2025-2026 Noah Dengler. All rights reserved. See LICENSE.
"""OVR middle spread (Nov 28 2026, Noah: "you can spread the middle more"). The live line (median starter 80, season best 97)
against steeper lines through the median starter with a soft cap at the top, so ranks 10 to 30 spread out and the best stay
under 99:  lin = 80 + k (z - s) / (t - s);  above the knee g = knee + (99 - knee) (1 - exp(-(lin - knee) / (99 - knee))).
Scored as topend.py (leave one season out, NBA and NHL): next-season value r and team R2, paired t against the live line.
python3 scripts/research/ovr_nov28/spread.py -> research/ovr_research.json 'spread'"""
import json, math, os, sys
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(os.path.join(HERE, '..', '..', '..'))
sys.path.insert(0, HERE)
import topend as TE

KS = (17, 22, 27, 32)
KNEES = (88, 90, 92)


def soft(k, knee):
    def f(z, Kx):
        s, t = Kx['s'], Kx['t']; g = 80 + k * (z - s) / (t - s)
        if knee and g > knee: g = knee + (99 - knee) * (1 - math.exp(-(g - knee) / (99 - knee)))
        return max(20.0, min(99.0, g))
    return f


def maps(Kx, pool):
    M = {'live': lambda z: soft(17, None)(z, Kx)}
    for k in KS:
        for kn in KNEES:
            M[f'k{k}_knee{kn}'] = (lambda z, f=soft(k, kn): f(z, Kx))
    return M


if __name__ == '__main__':
    TE.maps = maps
    import statistics as st
    from engine import paired_t
    out = {}
    for sp in ('nba', 'nhl'):
        # topend.run compares against 'piece': alias the live line to it
        orig = TE.maps
        TE.maps = lambda Kx, pool: dict(maps(Kx, pool), piece=maps(Kx, pool)['live'])
        out[sp] = TE.run(sp); TE.maps = orig
    A = json.load(open(TE.RES)); A['spread'] = out; json.dump(A, open(TE.RES, 'w'), indent=1)
    for sp, v in out.items():
        print(sp, 'live', v['live']['val'], v['live']['team'])
        for k, x in v.items():
            if k not in ('live', 'piece'): print('  ', k, x['val'], x['tVal'], x['team'], x['tTeam'])
