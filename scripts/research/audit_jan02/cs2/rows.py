#!/usr/bin/env python3
# Copyright (c) 2025-2026 Noah Dengler. All rights reserved. See LICENSE.
"""One row a Valve-listed series, Aug 2024 to Nov 10 2026, with the five columns of the served series chance (player Elo x, VRS
v, team map logit t, ARKRWA z, round share q), saved to scripts/.cache/cs2/jan02_rows.pkl for tests.py. Nothing later is
written (the lockbox)."""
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

OUT = ROOT / "scripts" / ".cache" / "cs2" / "jan02_rows.pkl"


def main():
    t0 = time.time()
    H = json.load(gzip.open(CM.HIST))
    series = [r for r in H["series"] if r[6] == "vrs" and r[0] <= P.LOCK]
    bo3, vrs = cs2_bo3.Bo3(), CM.Vrs(H["vrs"])
    rows, _ = CM.replay(series, vrs, json.loads(CM.FIT.read_text())["params"], bo3=bo3)
    rows = [r for r in rows if r["d"] >= CM.TUNE[0]]
    print("replay", len(rows), round(time.time() - t0), flush=True)
    live = P.Live(bo3)
    out = []
    for r in rows:
        z, q = live.terms(r["r"][4], r["a"], r["r"][5], r["b"], r["d"])
        out.append({k: r[k] for k in ("d", "a", "b", "x", "v", "t", "top", "s", "bo")}
                   | {"ra": r["r"][4], "rb": r["r"][5], "z": z, "q": q, "m": bo3.joined.get(r["i"], [None])[0]})
    live.snaps.save()
    OUT.parent.mkdir(parents=True, exist_ok=True)
    pickle.dump(out, open(OUT, "wb"))
    print(len(out), "rows", round(time.time() - t0))


if __name__ == "__main__":
    main()
