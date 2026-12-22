#!/usr/bin/env python3
# Copyright (c) 2025-2026 Noah Dengler. All rights reserved. See LICENSE.
"""Tune seasons only (2018-2021): the grids behind the picks written into prereg.md. Reads nothing after 2021.
    python3 scripts/research/audit_dec21/football2/tune.py <dump.json.gz>"""
import sys
import core as C

rows, F, betas = C.load(sys.argv[1], last=C.TUNE[1])
R = C.base(rows, betas); C.mdis(R)                      # r['m'] = the shipped chain
T = C.TUNE
p = lambda name, s: print(f"{name:<34} n {s['n']} base {s['a']:.4f} cand {s['b']:.4f} d {s['d']:+.4f} t {s['t']:+.2f}")
print('== T1 market gap as a filter (keep 0)')
for v0 in (0.33, 0.5, 0.75, 1.0, 1.5, 2.5):
    for q in (0.0, 0.02, 0.05, 0.1):
        C.mdis(R, kal=(v0, q), key='c'); p(f'v0 {v0} q {q}', C.score(R, 'm', 'c', T))
print('== T1b carry of last season\'s gap, shipped update')
for keep in (0.15, 0.3, 0.45, 0.6):
    C.mdis(R, keep=keep, key='c'); p(f'keep {keep}', C.score(R, 'm', 'c', T)); p('   week 1', C.score(R, 'm', 'c', T, lambda r: r['w'] == 1))
print('== T2 Huber loss in the margin weights')
for d in (6, 10, 14, 20, 28):
    r2, _, _ = C.load(sys.argv[1], last=C.TUNE[1]); Q = C.base(r2, None, huber=d); C.mdis(Q, key='c')
    bym = {r['id']: r['m'] for r in R}
    for r in Q:
        r['m'] = bym[r['id']]
    p(f'huber {d}', C.score(Q, 'm', 'c', T)); p('   FBS-FCS', C.score(Q, 'm', 'c', T, lambda r: r['fcs']))
print('== T3 second stage for FBS-FCS games')
r2, _, _ = C.load(sys.argv[1], last=C.TUNE[1]); Q = C.base(r2, betas, fcs2=True); C.mdis(Q, key='c')
bym = {r['id']: r['m'] for r in R}
for r in Q:
    r['m'] = bym[r['id']]
p('fcs second stage', C.score(Q, 'm', 'c', T)); p('   FBS-FCS', C.score(Q, 'm', 'c', T, lambda r: r['fcs']))
