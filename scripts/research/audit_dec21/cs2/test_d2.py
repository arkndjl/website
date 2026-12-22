#!/usr/bin/env python3
# Copyright (c) 2025-2026 Noah Dengler. All rights reserved. See LICENSE.
"""prereg.md test D2: the Elo settings searched on tune over the fixed rows, then one held score -> results_d2.json."""
import gzip
import json
import pickle
import sys
from multiprocessing import Pool
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import family_a as FA  # noqa: E402
import cs2_ark_loop as LP  # noqa: E402
import cs2_bo3  # noqa: E402

CM = FA.CM
C = FA.ROOT / "scripts" / ".cache" / "cs2"
_G = {}


def init():
    H = json.load(gzip.open(CM.HIST))
    _G["s"] = [r for r in H["series"] if r[6] == "vrs" and r[0] <= FA.HELD[1]]
    _G["v"] = CM.Vrs(H["vrs"])


def cols(p, upto):
    rows, _ = CM.replay([r for r in _G["s"] if r[0] <= upto], _G["v"], p, bo3=cs2_bo3.Bo3())
    return [(r["d"], r["a"], r["b"], r["x"]) for r in rows if r["d"] >= FA.TUNE[0]]


def tune_loss(p):
    """Tune log loss with this setting's x in place of the base's (v, t and z do not read the settings)."""
    base = [r for r in pickle.load(open(C / "audit_rows.pkl", "rb")) if r["d"] <= FA.TUNE[1]]
    x = [z for z in cols(p, FA.HELD[1]) if z[0] <= FA.TUNE[1]]   # names are learned from the whole list, so it is played whole
    assert [(a, b, c) for a, b, c, _ in x] == [(r["d"], r["a"], r["b"]) for r in base], "rows differ"
    S = FA.T([dict(r, x=z[3]) for r, z in zip(base, x)])
    q, _ = S.pred(S.X)
    return float(CM.ll(q, S.y).mean())


def main():
    p = json.loads(CM.FIT.read_text())["params"]
    log = []
    with Pool(2, initializer=init) as pool:
        best = pool.apply(tune_loss, (p,))
        log.append(["live settings", best])
        print(log[-1], flush=True)
        for _ in range(3):
            cs = LP.candidates(p)[1:]
            ls = pool.map(tune_loss, [c for _, c in cs], chunksize=1)
            i = min(range(len(ls)), key=ls.__getitem__)
            if ls[i] >= best - 1e-6:
                break
            best, p = ls[i], cs[i][1]
            log.append([cs[i][0], best])
            print(log[-1], flush=True)
        x = pool.apply(cols, (p, FA.HELD[1]))
    rows = pickle.load(open(C / "audit_rows.pkl", "rb"))
    assert [(a, b, c) for a, b, c, _ in x] == [(r["d"], r["a"], r["b"]) for r in rows], "rows differ"
    pickle.dump([dict(r, x=z[3]) for r, z in zip(rows, x)], open(C / "audit_rows_d2.pkl", "wb"))
    (HERE / "results_d2.json").write_text(json.dumps({"params": p, "search": log}, indent=1))
    print(p)


if __name__ == "__main__":
    main()
