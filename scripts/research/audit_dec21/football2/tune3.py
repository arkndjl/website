#!/usr/bin/env python3
# Copyright (c) 2025-2026 Noah Dengler. All rights reserved. See LICENSE.
"""Tune seasons only (2018-2021), third sheet: the conference-tier weight following the last W seasons.
    python3 tune3.py <dump.json.gz>"""
import sys
import core as C

T = C.TUNE
p = lambda name, s: print(f"{name:<40} n {s['n']} base {s['a']:.4f} cand {s['b']:.4f} d {s['d']:+.4f} t {s['t']:+.2f}")


def tier(R, F, W, key='c', src='m'):
    """m + d_S x p4, d_S = the slope of the served margin's miss on the p4 column over the W seasons before S"""
    j = F.index('p4')
    for S in sorted({r['S'] for r in R}):
        tr = [r for r in R if S - W <= r['S'] < S and r['x'][j] != 0 and src in r]
        a = sum(r['x'][j] * (r['y'] - r[src]) for r in tr); b = sum(r['x'][j] ** 2 for r in tr)
        d = a / b if len(tr) >= 100 else 0.0
        for r in R:
            if r['S'] == S:
                r[key] = r[src] + d * r['x'][j]; r['td'] = d


if __name__ == '__main__':
    rows, F, betas = C.load(sys.argv[1], last=T[1]); R = C.base(rows, betas); C.mdis(R)
    for W in (1, 2, 3):
        tier(R, F, W); p(f'window {W}', C.score(R, 'm', 'c', T)); p('    P4-G5', C.score(R, 'm', 'c', T, lambda r: r['x'][F.index('p4')] != 0 and not r['fcs']))
        print('    d by season', {S: round(next(r['td'] for r in R if r['S'] == S), 2) for S in range(T[0], T[1] + 1)})
