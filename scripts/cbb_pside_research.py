#!/usr/bin/env python3
# Copyright (c) 2025-2026 Noah Dengler. All rights reserved. See LICENSE.
"""College pARKPM by side against the public halves (Nov 30 2026): pO-ARKPM, pD-ARKPM and pARKPM (board form, point in time,
scripts/data/cbb_xpm_hist.json.gz) on next season's minutes against next season's team adjusted offense, defense and
margin, beside the core form, ARKPM as the board shows it, BPM, game BPM and BPM with ARKPM's minutes shrink. The test
and rules of scripts/cbb_side_research.py, pairs from 2010-11 on (the walk-forward fit needs three pairs behind it).
-> data/cbb_pside_research.json     python3 scripts/cbb_pside_research.py"""
import sys, gzip, json, numpy as np
import os; HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import cbb_side_research as C, cbb_xpm_hist as H, cbb_xpm as X
h = json.load(gzip.open(H.OUT, 'rt'))['rows']; ci = {k: i for i, k in enumerate(H.COLS)}

def hv(n, k):
    return {pid: h[f'{pid}|{n}'][ci[k]] for pid in C.S[n] if f'{pid}|{n}' in h and h[f'{pid}|{n}'][ci[k]] is not None}
rng = np.random.default_rng(0)
PAIRS = [n for n in C.PAIRS if n >= 2011]
pk = [rng.choice(PAIRS, len(PAIRS)) for _ in range(2000)]
sc = lambda Q: np.array([C.r2(sum((Q[n] for n in p), [])) for p in pk])
out = {}
for sd, pk_, xk, bk, gk in (('o', 'px2o', 'oxpm', 'obpm', 'ogbpm'), ('d', 'px2d', 'dxpm', 'dbpm', 'dgbpm'), ('net', 'px2', 'xpm', 'bpm', 'gbpm')):
    tg = lambda vals, n: C.rows(vals, n, sd) if sd != 'net' else [(a[0], a[1] + b[1]) for a, b in zip(C.rows(vals, n, 'o'), C.rows(vals, n, 'd'))]
    for n in PAIRS: X.rxpm_stab([(r, r['e']) for r in C.S[n].values()])
    Q = {'pARKPM': {n: tg(hv(n, pk_), n) for n in PAIRS}, 'pARKPM core': {n: tg(hv(n, pk_.replace('2', '')), n) for n in PAIRS}, 'ARKPM': {n: tg(C.field(n, xk), n) for n in PAIRS},
         'BPM': {n: tg(C.field(n, bk), n) for n in PAIRS}, 'GBPM': {n: tg(C.field(n, gk), n) for n in PAIRS},
         'BPM shrunk': {n: tg(C.shrunk(n, bk, 100, None), n) for n in PAIRS}}
    a = sc(Q['pARKPM'])
    out[sd] = {m: {'team': round(C.r2(sum(q.values(), [])), 4), 'p_better': round(float((a > sc(q)).mean()), 3), 'pairsBetter': int(sum(C.r2(Q['pARKPM'][n]) > C.r2(q[n]) for n in PAIRS))} for m, q in Q.items()}
    print(sd, out[sd], flush=True)
json.dump({'pairs': [PAIRS[0], PAIRS[-1]], 'nPairs': len(PAIRS), 'sides': out}, open(os.path.join(HERE, '..', 'data', 'cbb_pside_research.json'), 'w'), indent=1)
