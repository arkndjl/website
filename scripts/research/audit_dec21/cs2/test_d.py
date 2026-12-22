#!/usr/bin/env python3
# Copyright (c) 2025-2026 Noah Dengler. All rights reserved. See LICENSE.
"""prereg.md test D: the four-term model on the rows as they were kept before (audit_rows_before.pkl, rows.py at the commit
before the fix) and after (audit_rows.pkl), on the series both hold -> results_d.json. --d2 scores the rows at the settings
test_d2.py picked (audit_rows_d2.pkl) once, into results_d2.json."""
import json
import pickle
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import family_a as FA  # noqa: E402

D2 = "--d2" in sys.argv
C = FA.ROOT / "scripts" / ".cache" / "cs2"


def fives(r):
    return (r["d"], frozenset((frozenset(r["ra"] or [r["a"]]), frozenset(r["rb"] or [r["b"]]))))


def main():
    old, new = (pickle.load(open(C / f, "rb")) for f in ("audit_rows_before.pkl", "audit_rows_d2.pkl" if D2 else "audit_rows.pkl"))
    So, Sn = FA.T(old), FA.T(new)
    res = {"rows": [len(old), len(new)], "joined": [sum(r["m"] is not None for r in x) for x in (old, new)]}
    ix = {}
    for i, r in enumerate(new):
        w = frozenset((r["ra"] if r["s"] else r["rb"]) or [r["a"] if r["s"] else r["b"]])
        ix.setdefault((fives(r), w), i)
    pairs = []
    for i, r in enumerate(old):
        w = frozenset((r["ra"] if r["s"] else r["rb"]) or [r["a"] if r["s"] else r["b"]])
        j = ix.get((fives(r), w))
        if j is not None:
            pairs.append((i, j))
    io, jn = np.array(pairs).T
    S = FA.T([new[j] for j in jn])
    res["common"] = {"tune": int(S.tr.sum()), "held": int(S.he.sum())}
    L = FA.CM.ll
    for nm, k in (("three terms", 3), ("four terms", 4)):
        qo, wo = So.pred(So.X[:, :k])
        qn, wn = Sn.pred(Sn.X[:, :k])
        # each side's chance of its own winner: the sides can be listed the other way round
        lo, ln = L(qo, So.y)[io], L(qn, Sn.y)[jn]
        dl = ln - lo
        o = {"tune": round(float(dl[S.tr].mean()), 5), "w": wn}
        for g, m in (("held", S.he), ("top", S.he & So.top[io])):
            t, neg, n = FA.tm(dl[m], S.mo[m])
            o[g] = {"n": int(m.sum()), "ll0": round(float(lo[m].mean()), 5), "ll1": round(float(ln[m].mean()), 5),
                    "d": round(float(dl[m].mean()), 5), "t": round(t, 2), "months": [neg, n]}
        res[nm] = o
    f = HERE / ("results_d2.json" if D2 else "results_d.json")
    if D2:
        res = dict(json.loads(f.read_text()), held=res)
    f.write_text(json.dumps(res, indent=1))
    print(json.dumps(res))


if __name__ == "__main__":
    main()
