#!/usr/bin/env python3
# Copyright (c) 2025-2026 Noah Dengler. All rights reserved. See LICENSE.
"""prereg.md test B: the player Elo gap as it is served between two Valve snapshots -> results_b.json.

Two states run side by side with cs2_model.replay's updates. `full` is the backtest's state. A served state is a copy of
`full` at each snapshot day; until the next snapshot only matches bo3.gg shows update it, at a weight by event tier.
The rows of rows.py are matched by (date, teams, five) and checked: the full state's gap has to equal theirs.
"""
import gzip
import json
import math
import pickle
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(HERE))
import cs2_bo3  # noqa: E402
import cs2_model as CM  # noqa: E402
from cs2_model import key  # noqa: E402
import family_a as FA  # noqa: E402

CAP = "2026-11-10"
VAR = {"now": {"s": 0, "a": 0, "b": .5, "c": .5, "d": .5}, "B1": {"s": 1, "a": 1, "b": .5, "c": .5, "d": .5},
       "B2": {"s": 1, "a": 1, "b": 1, "c": 1, "d": 1}}


class St:
    def __init__(self):
        self.pl, self.pn, self.roff, self.team = {}, defaultdict(int), defaultdict(float), {}

    def copy(self):
        o = St()
        o.pl, o.pn, o.roff, o.team = dict(self.pl), defaultdict(int, self.pn), defaultdict(float, self.roff), dict(self.team)
        return o


def main():
    H = json.load(gzip.open(CM.HIST))
    p = json.loads(CM.FIT.read_text())["params"]
    vrs = CM.Vrs(H["vrs"])
    series = [r for r in H["series"] if r[6] == "vrs" and r[0] <= CAP]
    series = [series[j] for j in CM.repeats_dropped(series)]
    bo3 = cs2_bo3.Bo3()
    bo3.join(series)
    ext = [r for r in cs2_bo3.lowtier(bo3, series, set("sabcd")) if r[0] <= CAP]
    bo3.alias = {}
    comb = [z[2] for z in sorted([(r[0], 0, r) for r in series] + [(r[0], 1, r) for r in ext if r[7] in "bcd"], key=lambda z: z[:2])]
    late = [r for r in ext if r[7] in "sa"]           # S / A matches Valve never listed: the full state leaves them out
    bo3.valid_only = bool(p.get("valid"))
    bo3.join(comb)
    joined = dict(bo3.joined)
    ros = cs2_bo3.map_rosters()
    warm = CM.warm_start(p)
    full, serv, last = St(), {k: None for k in VAR}, {}
    snaps = sorted(H["vrs"])
    si, rows = 0, []
    by_late = sorted(late, key=lambda r: r[0])
    li = 0

    def run(S, d, ra, rb, ka, kb, s, ups, rga, rgb, mult, do=True):
        def pv(q):
            if q not in S.pl:
                S.pl[q] = warm.get(q, 0.0 if d < CM.BURN else p["mu_new"])
            return S.pl[q]

        def tr(r_, k):
            return sum(pv(q) for q in r_) / len(r_) if r_ else S.team.get(k, p["mu_new"])

        def gap():
            return tr(ra, ka) - tr(rb, kb) + (S.roff[rga] if rga else 0) - (S.roff[rgb] if rgb else 0)
        g0 = gap()
        if not do or not mult:
            return g0
        e = 1 / (1 + 10 ** (-g0 / 400))
        S.team[ka] = S.team.get(ka, p["mu_new"]) + 32 * (s - e)
        S.team[kb] = S.team.get(kb, p["mu_new"]) - 32 * (s - e)
        if p["Kr"] and rga and rgb and rga != rgb:
            S.roff[rga] += p["Kr"] * (s - e)
            S.roff[rgb] -= p["Kr"] * (s - e)
        for sm in ups or [None]:
            em = e if sm is None else 1 / (1 + 10 ** (-gap() / 400))
            for r_, sg in ((ra, 1), (rb, -1)):
                for q in r_ or []:
                    k = CM.kfac(p, S.pn[q]) * mult
                    S.pl[q] = pv(q) + sg * k * ((s - e) if sm is None else p["kmap"] * (sm - em))
        for r_ in (ra, rb):
            for q in r_ or []:
                S.pn[q] += 1
        return g0

    def late_until(d):
        nonlocal li
        while li < len(by_late) and by_late[li][0] < d:
            r = by_late[li]
            li += 1
            for nm, w in VAR.items():
                if serv[nm] is not None and w[r[7]]:
                    ka, kb = key(r[1]), key(r[2])
                    run(serv[nm], r[0], r[4], r[5], ka, kb, 1 - r[3], None, vrs.region(ka, r[0]), vrs.region(kb, r[0]), w[r[7]])
    for i, r in enumerate(comb):
        d, a, b, y, ra, rb, src = r[:7]
        while si < len(snaps) and d > snaps[si]:      # the first match past a snapshot day: the served states restart
            for nm in VAR:
                serv[nm] = full.copy()
            while li < len(by_late) and by_late[li][0] <= snaps[si]:
                li += 1
            si += 1
        late_until(d)
        ka, kb = key(a), key(b)
        ra, rb = ra or last.get(ka), rb or last.get(kb)
        if ra:
            last[ka] = ra
        if rb:
            last[kb] = rb
        rga, rgb = vrs.region(ka, d), vrs.region(kb, d)
        ups = bo3.map_updates(i, ka, p["span"])
        s = 1 - y
        m = joined.get(i)
        seen = m is not None and (src == "bo3" or any(
            cs2_bo3.real_map(g) and all(len(v) >= 4 for v in ros.get(g[0], {}).values()) and len(ros.get(g[0], {})) == 2
            for g in bo3.maps.get(m[0], [])))
        g = {}
        for nm, w in VAR.items():
            if serv[nm] is not None:
                g[nm] = run(serv[nm], d, ra, rb, ka, kb, s, ups, rga, rgb, w.get(m[10], .5) if seen else 0) / 400
        g["full"] = run(full, d, ra, rb, ka, kb, s, ups, rga, rgb, p["kx"] if src == "bo3" else 1.0) / 400
        if src != "bo3":
            rows.append((d, ka, kb, g))
    base = pickle.load(open(ROOT / "scripts" / ".cache" / "cs2" / "audit_rows.pkl", "rb"))
    g = [z for z in rows if z[0] >= CM.TUNE[0]]
    assert len(g) == len(base) and all(z[0] == r["d"] and z[1] == r["a"] and z[2] == r["b"] for z, r in zip(g, base))
    print("full gap against rows.py, largest difference", max(abs(z[3]["full"] - r["x"]) for z, r in zip(g, base)))
    S = FA.T(base)
    qf, w = S.pred(S.X)
    Q = {}
    for nm in ("full", *VAR):
        X = S.X.copy()
        X[:, 0] = [z[3].get(nm, z[3]["full"]) for z in g]
        q = np.zeros(len(S.y))
        for tier in (True, False):
            m = S.top == tier
            q[m] = 1 / (1 + np.exp(-X[m] @ np.array(w["top" if tier else "rest"][:4])))
        Q[nm] = q
    tun = {nm: round(float(CM.ll(Q[nm], S.y)[S.tr].mean()), 5) for nm in Q}
    pick = min(("B1", "B2"), key=tun.get)
    out = {"tune": tun, "pick": pick, "pick_vs_now": S.cmp(Q[pick], Q["now"]), "B1_vs_now": S.cmp(Q["B1"], Q["now"]),
           "now_vs_full": S.cmp(Q["now"], Q["full"])}
    pickle.dump({nm: [z[3].get(nm, z[3]["full"]) for z in g] for nm in Q}, open(ROOT / "scripts" / ".cache" / "cs2" / "audit_served.pkl", "wb"))
    (HERE / "results_b.json").write_text(json.dumps(out, indent=1))
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
