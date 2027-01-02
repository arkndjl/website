#!/usr/bin/env python3
# Copyright (c) 2025-2026 Noah Dengler. All rights reserved. See LICENSE.
"""Retest cs2_reach_centred: the T1% line on the raw rating against the rating less the pool's mean that day (players with 1,000
rounds in the year, seen in the last 120 days). Same cutoffs and split as prospect_fit in scripts/cs2_players.py.
Gate (registered Dec 7 2026): held log loss t <= -2 against the raw line, mean given inside two standard errors of the rate."""
import datetime as dt
import json
import math
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
sys.path.insert(0, str(ROOT / "scripts"))
import cs2_players as P  # noqa: E402

fj = json.loads(P.FIT.read_text())
p, M = fj["params"], P.Maps()
c = P.contributions(M, np.array([fj["beta"][k] for k in P.STATS]), np.array(fj["mline"]), p.get("pm", 0.0))
pdir = P.load_pdir()
X, last = [], min(int(M.gd.max()), P.ordd(P.LOCK))


def centre(T, th):
    r12 = np.bincount(M.p, M.R * ((M.d < T) & (M.d >= T - 365)), len(M.pids))
    seen = np.zeros(len(M.pids))
    np.maximum.at(seen, M.p, np.where(M.d < T, M.d, 0))
    return float(th[(r12 >= 1000) & (seen >= T - 120)].mean())


for d in [x for x in ("2024-10-01", "2025-01-01", "2025-04-01", "2025-07-01", "2025-10-01")]:
    T = P.ordd(d)
    assert T + 365 <= last
    pr = P.prospect_rows(M, c, p, T, pdir)
    i = pr["i"]
    X.append({"d": d, "th": pr["th"][i], "rise": pr["rise"][i], "mu": centre(T, pr["th"]), "pid": i,
              "y": ((P.s_maps(M, T + 365) - pr["sm"])[i] >= P.T1_MAPS).astype(float)})
Tn = dt.date.fromisoformat(P.LOCK).toordinal() + 1
now = {"mu": centre(Tn, P.ratings(M, c, Tn, p)[0])}
col = lambda x, cen: np.column_stack([np.ones(len(x["y"])), x["th"] - (x["mu"] if cen else 0), x["rise"]])  # noqa: E731
tr, he = [x for x in X if x["d"] < P.HELD[0]], [x for x in X if x["d"] >= P.HELD[0]]


def fit(rows, cen):
    A, y, w = np.concatenate([col(x, cen) for x in rows]), np.concatenate([x["y"] for x in rows]), np.zeros(3)
    for _ in range(50):
        q = 1 / (1 + np.exp(-A @ w))
        w -= np.linalg.solve((A * (q * (1 - q))[:, None]).T @ A + 1e-6 * np.eye(3), A.T @ (q - y))
    return w


y = np.concatenate([x["y"] for x in he])
out, L = {"mu": {x["d"]: round(x["mu"], 3) for x in X} | {"now": round(now["mu"], 3)}, "n": len(y), "rate": round(float(y.mean()), 4)}, {}
for nm, cen in (("raw", 0), ("centred", 1)):
    w = fit(tr, cen)
    q = np.clip(1 / (1 + np.exp(-np.concatenate([col(x, cen) for x in he]) @ w)), 1e-6, 1 - 1e-6)
    L[nm] = -(y * np.log(q) + (1 - y) * np.log(1 - q))
    out[nm] = {"w": [round(float(v), 4) for v in w], "ll": round(float(L[nm].mean()), 5), "given": round(float(q.mean()), 4)}
d, pid = L["centred"] - L["raw"], np.concatenate([x["pid"] for x in he])
g = np.array([d[pid == k].sum() for k in np.unique(pid)])            # a player is in two held cutoffs: one cluster
se = math.sqrt(float(y.mean() * (1 - y.mean()) / len(y)))
out["t"] = round(float(d.sum() / math.sqrt(((g - 0) ** 2).sum())), 2)
out["within2se"] = bool(abs(out["centred"]["given"] - y.mean()) <= 2 * se)
out["pass"] = bool(out["t"] <= -2 and out["within2se"])
out["wAllCentred"] = [round(float(v), 4) for v in fit(X, 1)]
(HERE / "results_reach.json").write_text(json.dumps(out, indent=1) + "\n")
print(json.dumps(out))
