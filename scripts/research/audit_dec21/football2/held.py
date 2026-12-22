#!/usr/bin/env python3
# Copyright (c) 2025-2026 Noah Dengler. All rights reserved. See LICENSE.
"""The one held read of the CFB tests in prereg.md (C1, C2, C3), tune beside it.
    python3 held.py <dump.json.gz> <out.json>"""
import json, math, sys
import core as C

rows, F, betas = C.load(sys.argv[1]); R = C.base(rows, betas); C.mdis(R)
fbs = lambda r: not r['fcs']; fcs = lambda r: r['fcs']
out = {}


def read(name, Q):
    o = out[name] = {'tune': C.score(Q, 'm', 'c', C.TUNE), 'held': C.score(Q, 'm', 'c', C.HELD), 'heldFbs': C.score(Q, 'm', 'c', C.HELD, fbs),
                     'heldFcs': C.score(Q, 'm', 'c', C.HELD, fcs), 'heldWeek1': C.score(Q, 'm', 'c', C.HELD, lambda r: r['w'] == 1),
                     'heldLogLoss': C.logloss(Q, 'm', 'c', C.HELD), 'bySeason': {S: C.score(Q, 'm', 'c', (S, S)) for S in range(C.HELD[0], C.HELD[1] + 1)}}
    t = o['held']['t']; o['p'] = round(0.5 * math.erfc(-t / math.sqrt(2)) if t > 0 else 0.5 * math.erfc(abs(t) / math.sqrt(2)), 4)
    print(name); [print('   ', k, v) for k, v in o.items()]


C.mdis(R, keep=0.3, key='c'); read('C1 carry .3', R)
r2, _, _ = C.load(sys.argv[1]); Q = C.base(r2, betas, fcs2=True); C.mdis(Q, key='c')
bym = {r['id']: r['m'] for r in R}
for r in Q:
    r['m'] = bym[r['id']]
read('C2 FCS second stage', Q)
C.mdis(R, kal=(1.5, 0.1), key='c'); read('C3 filter (1.5, .1)', R)
ps = sorted((o['p'], k) for k, o in out.items())
for i, (pv, k) in enumerate(ps):
    out[k]['holm'] = round(0.05 / (len(ps) - i), 4)
    out[k]['pass'] = bool(out[k]['held']['t'] <= -2 and out[k]['tune']['d'] < 0 and pv <= out[k]['holm'] and out[k]['heldLogLoss']['t'] <= 1 and all(out[j]['pass'] for _, j in ps[:i]))
    print(k, 'p', pv, 'Holm', out[k]['holm'], 'pass', out[k]['pass'])
json.dump(out, open(sys.argv[2], 'w'), indent=1)
