#!/usr/bin/env python3
# Copyright (c) 2025-2026 Noah Dengler. All rights reserved. See LICENSE.
"""The series model's check for the pro rating at 32 opponent passes (prereg.md, cross test) -> data/rwa_ark_research.json "cs2.game"."""
import json
import os
import sys

import numpy as np

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..', '..'))
sys.path.insert(0, os.path.join(ROOT, 'scripts'))
import cs2_players as C  # noqa: E402

OUT = os.path.join(ROOT, 'data', 'rwa_ark_research.json')
C.Snaps.save = lambda self: None   # a test never replaces the run's cache
M = C.Maps()
fj = json.load(open(C.FIT))
p = fj['params']
c = C.contributions(M, np.array([fj['beta'][k] for k in C.STATS]), np.array(fj['mline']), p.get('pm', 0.0))
res = {}
for it in (6, 32):
    res[str(it)] = C.game_test(M, c, dict(p, it=it))
    print(it, res[str(it)], file=sys.stderr)
D = json.load(open(OUT))
D['cs2']['game'] = res
json.dump(D, open(OUT, 'w'), indent=1)
