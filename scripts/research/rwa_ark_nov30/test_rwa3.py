#!/usr/bin/env python3
# Copyright (c) 2025-2026 Noah Dengler. All rights reserved. See LICENSE.
"""The reads after round 2 (prereg.md amendments): `stab` + `unc` at eight passes against the stack, the `ridge` ARK
weights as ARKRWA's row values, and the shipped pick's numbers for the page -> data/rwa_ark_research.json "rwa3"
    python3 scripts/research/rwa_ark_nov30/test_rwa3.py"""
import json
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import lib as L  # noqa: E402

OUT = os.path.join(L.ROOT, 'data', 'rwa_ark_research.json')
KAP = 100
XF = lambda r: [r['gap'] * r['n'] / (r['n'] + KAP), r['gap'] * r['b3'] * r['n'] / (r['n'] + KAP)]


def main():
    ms, M, X = L.load()
    V = L.values(M)
    D = json.load(open(OUT))
    P8, P32 = dict(L.BASE, s=.25), dict(L.BASE, s=.25, it=32)
    Rb = L.table(ms, L.gaps(ms, M, V, L.BASE))
    R8 = L.table(ms, L.gaps(ms, M, V, P8))
    R32 = L.table(ms, L.gaps(ms, M, V, P32))
    b, _ = L.walk(Rb, L.HELD_S)
    a8, sl8 = L.walk(R8, L.HELD_S, XF)
    a32, _ = L.walk(R32, L.HELD_S, XF)
    res = {'eight_vs_stack': L.verdict(a8, a32, R8), 'eight_vs_shipped': L.verdict(a8, b, R8), 'slopes_eight': sl8}
    pick = P8 if res['eight_vs_stack']['all']['t'] <= -2 else P32
    res['pick'] = {'p': pick, 'kap': KAP}
    # the ridge ARK weights as ARKRWA's row values, in the picked form
    bt = np.array([D['ark']['ridge']['beta'][f] for f in L.FEATS])
    Rr = L.table(ms, L.gaps(ms, M, L.values(M, beta=bt), pick))
    Rp = R8 if pick is P8 else R32
    ap = a8 if pick is P8 else a32
    ar, _ = L.walk(Rr, L.HELD_S, XF)
    res['ridge_weights_in_rwa'] = L.verdict(ar, ap, Rr)
    # calibration of the pick on held Main (said against won, by tenths), for the write-up
    for k in ('eight_vs_stack', 'eight_vs_shipped', 'ridge_weights_in_rwa'):
        v = res[k]
        print(k, v['all'], 'main', v['main'], {s: (x['diff'], x['t']) for s, x in v['seasons'].items()}, file=sys.stderr)
    print(res['pick'], file=sys.stderr)
    D['rwa3'] = res
    json.dump(D, open(OUT, 'w'), indent=1)


if __name__ == '__main__':
    main()
