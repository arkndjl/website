#!/usr/bin/env python3
# Copyright (c) 2025-2026 Noah Dengler. All rights reserved. See LICENSE.
"""One row a Valve-listed series with the live model's four columns (player Elo x, VRS v, team map logit t, the fives'
ARKRWA z as of the day), Aug 2024 to Nov 10 2026, saved to scripts/.cache/cs2/audit_rows.pkl for the tests here.
Nothing after CAP is written (CS2's lockbox starts Nov 11 2026).

    python3 scripts/research/audit_dec21/cs2/rows.py
"""
import gzip
import json
import pickle
import sys
import time
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT / "scripts"))
import cs2_bo3  # noqa: E402
import cs2_model as CM  # noqa: E402
import cs2_players as P  # noqa: E402
import names  # noqa: E402

CAP = "2026-11-10"
OUT = ROOT / "scripts" / ".cache" / "cs2" / "audit_rows.pkl"


def main():
    t0 = time.time()
    H = json.load(gzip.open(CM.HIST))
    series = [r for r in H["series"] if r[6] == "vrs" and r[0] <= CAP]
    bo3 = cs2_bo3.Bo3()
    rows, _ = CM.replay(series, CM.Vrs(H["vrs"]), json.loads(CM.FIT.read_text())["params"], bo3=bo3)
    print("replay", len(rows), round(time.time() - t0), flush=True)
    fj = json.loads(P.FIT.read_text())
    M = P.Maps()
    c = P.contributions(M, np.array([fj["beta"][k] for k in P.STATS]), np.array(fj["mline"]), fj["params"]["pm"])
    nk, nkt = P.nick_index(M, bo3)
    snaps = P.Snaps(M, c, fj["params"])
    out = []
    for r in rows:
        if r["d"] < CM.TUNE[0]:
            continue
        th = snaps.at(P.ordd(r["d"]))

        def mean(ros, k):
            ix = [nkt.get((names.key(q), k), nk.get(names.key(q))) for q in ros or []]
            v = [th[i] for i in ix if i is not None]
            return float(np.mean(v)) if len(v) >= 3 else None
        a, b = mean(r["r"][4], r["a"]), mean(r["r"][5], r["b"])
        out.append({k: r[k] for k in ("d", "a", "b", "x", "v", "t", "top", "s", "bo", "tier", "u")}
                   | {"ra": r["r"][4], "rb": r["r"][5], "za": a, "zb": b, "m": bo3.joined.get(r["i"], [None])[0],
                      "z": (a - b) / 10 if a is not None and b is not None else 0.0})
        if snaps.new >= 100:
            snaps.save()
            print(r["d"], len(out), round(time.time() - t0), flush=True)
    snaps.save()
    OUT.parent.mkdir(parents=True, exist_ok=True)
    pickle.dump(out, open(OUT, "wb"))
    print(len(out), "rows", round(time.time() - t0))


if __name__ == "__main__":
    main()
