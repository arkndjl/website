#!/usr/bin/env python3
# Copyright (c) 2025-2026 Noah Dengler. All rights reserved. See LICENSE.
"""The new ARKRWA gap beside the ARKRANK world rating's chance on NA matches (prereg.md, cross tests; reported, cannot
ship until the other regions' box lines are on file) -> data/rwa_ark_research.json "world"."""
import json
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(os.path.dirname(HERE), 'esea_game_nov30'))
import lib as L  # noqa: E402
import feats as F  # noqa: E402

OUT = os.path.join(L.ROOT, 'data', 'rwa_ark_research.json')


def main():
    D = json.load(open(OUT))
    p, kap = D['rwa3']['pick']['p'], D['rwa3']['pick']['kap']
    ms, M, X = L.load()
    wr = F.world(ms)
    R = [r for r in L.table(ms, L.gaps(ms, M, L.values(M), p)) if wr.get(r['id']) is not None]
    for r in R:
        r['wr'] = wr[r['id']]
        r['gu'] = r['gap'] * r['n'] / (r['n'] + kap)
    pa, _ = L.walk(R, L.HELD_S, lambda r: [r['wr']])
    pb, sl = L.walk(R, L.HELD_S, lambda r: [r['wr'], r['gu'], r['gu'] * r['b3']])
    pc, _ = L.walk(R, L.HELD_S, lambda r: [r['gu'], r['gu'] * r['b3']])
    H = [r for r in R if r['season'] in L.HELD_S]
    res = {'n': len(H), 'll': {'world': L.mean(pa, R, L.HELD_S), 'rwa': L.mean(pc, R, L.HELD_S), 'both': L.mean(pb, R, L.HELD_S)}, 'slopes': sl,
           'rwa_beside_world': L.verdict(pb, pa, R), 'world_beside_rwa': L.verdict(pb, pc, R)}
    print(res, file=sys.stderr)
    D['world'] = res
    json.dump(D, open(OUT, 'w'), indent=1)


if __name__ == '__main__':
    main()
