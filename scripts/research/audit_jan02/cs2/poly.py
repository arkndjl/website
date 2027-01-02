#!/usr/bin/env python3
# Copyright (c) 2025-2026 Noah Dengler. All rights reserved. See LICENSE.
"""B2 of prereg.md: the Polymarket blend refit on the served five-term chance (weights fit on tune), price an hour before the start,
series to Nov 10 2026. Reads the listing and price cache of scripts/cs2_poly.py --fit and the rows of rows.py.
First half of the joined held series fits, second half scores; t by day."""
import datetime as dt
import gzip
import json
import math
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import tests as Z  # noqa: E402
import cs2_poly as PO  # noqa: E402
from cs2_data import key  # noqa: E402

ev = json.load(gzip.open(PO.CACHE / "listing.json.gz"))
ml = {m["tok"]: m for m in PO.moneylines(ev) if m["res"] in (["1", "0"], ["0", "1"])}
have = {}
for line in open(PO.CACHE / "asof.jsonl"):
    r = json.loads(line)
    have[r["tok"]] = r["h"]
w = json.loads(Z.P.FIT.read_text())["game"]["w"]
X = Z.mat(Z.BASE)
lg5 = np.array([float(X[i] @ np.array(w["top" if Z.TOP[i] else "rest"])) for i in range(len(Z.R))])
idx = defaultdict(list)
for i, r in enumerate(Z.R):
    if Z.HE[i]:
        idx[(r["d"], r["a"], r["b"])].append(i)
J, seen = [], set()
for t, m in ml.items():
    v = [p for ts, p in have.get(t) or []]
    if not v or not 0.02 < v[-1] < 0.98 or m["ev"] in seen:
        continue
    ka, kb = key(m["a"]), key(m["b"])
    d0 = dt.datetime.fromtimestamp(m["t0"], dt.timezone.utc).date()
    for dd in (0, -1, 1, 2):
        d = (d0 + dt.timedelta(days=dd)).isoformat()
        hit = [(i, 1) for i in idx.get((d, ka, kb), [])[:1]] + [(i, -1) for i in idx.get((d, kb, ka), [])[:1]]
        if hit:
            i, s = hit[0]
            seen.add(m["ev"])
            J.append((Z.R[i]["d"], i, s * math.log(v[-1] / (1 - v[-1]))))
            break
J.sort()
I, P = np.array([j[1] for j in J]), np.array([j[2] for j in J])
Q, S, T, D = lg5[I], Z.S[I], Z.TOP[I], np.array([j[0] for j in J])
fh = np.arange(len(J)) < len(J) // 2
ll = lambda z, s: Z.CM.ll(1 / (1 + np.exp(-z)), s)  # noqa: E731


def dt_(d, day):
    g = np.array([d[day == x].sum() for x in np.unique(day)])
    return [round(float(d.mean()), 5), round(float(g.sum() / math.sqrt((g ** 2).sum())), 2)]


old = json.loads(PO.OUT.read_text())["weights"]
out = {"n": len(J), "days": [D[0], D[len(J) // 2], D[-1]], "tiers": {}, "weights": {}}
for nm, m in (("top", T), ("rest", ~T)):
    a, b = m & fh, m & ~fh
    F = np.column_stack([Q, P - Q])
    wt, w1 = Z.CM.fitlog(F[a], S[a]), Z.CM.fitlog(Q[a][:, None], S[a])
    z = {"alone": Q[b], "recal": Q[b] * w1[0], "blend": F[b] @ wt, "price": P[b]} | ({"stored": F[b] @ np.array(old[nm])} if nm in old else {})
    o = {"nFit": int(a.sum()), "nHeld": int(b.sum()), "ll": {k: round(float(ll(v, S[b]).mean()), 5) for k, v in z.items()}, "wFit": [round(float(x), 3) for x in wt],
         "blendVsRecal": dt_(ll(z["blend"], S[b]) - ll(z["recal"], S[b]), D[b]), "blendVsAlone": dt_(ll(z["blend"], S[b]) - ll(z["alone"], S[b]), D[b])}
    if nm in old:
        o["blendVsStored"] = dt_(ll(z["blend"], S[b]) - ll(z["stored"], S[b]), D[b])
    o["pass"] = o["blendVsRecal"][1] <= -2.45
    if o["pass"]:
        out["weights"][nm] = [round(float(x), 3) for x in Z.CM.fitlog(F[m], S[m])]
    out["tiers"][nm] = o
(HERE / "results_poly.json").write_text(json.dumps(out, indent=1) + "\n")
print(json.dumps(out))
