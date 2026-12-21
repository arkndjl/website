#!/usr/bin/env python3
# Copyright (c) 2025-2026 Noah Dengler. All rights reserved. See LICENSE.
"""prereg.md test C: a new pro starts at his ESEA rating plus his region's offset, both as of the first of the month of his
first Valve series, in place of mu_new. Division levels are the ones fit on seasons 54-55 (gapsTune). -> results_c.json. Two checks after the score, neither a new look: the five-term model (round share in), and
--nogaps, every division at one level (the levels were fit on seasons 54-55, which run into the held window). --pit: a player is tied to his pro name only by ESEA
matches before his first month and lineups first seen by its end."""
import datetime as dt
import gzip
import json
import pickle
import sys
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import family_a as FA  # noqa: E402
import cs2_bo3  # noqa: E402
import esea_rate as X  # noqa: E402

CM = FA.CM
C = FA.ROOT / "scripts" / ".cache" / "cs2"


def day(m):
    return dt.datetime.fromtimestamp(m["at"], dt.timezone.utc).date().isoformat()


def main():
    H = json.load(gzip.open(CM.HIST))
    series = [r for r in H["series"] if r[6] == "vrs" and r[0] <= FA.HELD[1]]
    p = json.loads(CM.FIT.read_text())["params"]
    vrs = CM.Vrs(H["vrs"])
    months = [x for x in (f"{y}-{m:02d}-01" for y in (2024, 2025, 2026) for m in range(1, 13)) if "2024-02-01" <= x <= FA.HELD[1]]
    bo3 = cs2_bo3.Bo3()
    base, st = CM.replay(series, vrs, p, bo3=bo3, snaps=list(months))
    E = json.load(gzip.open(FA.ROOT / "research" / "esea_regions.json.gz"))
    E["matches"] = [m for m in E["matches"] if m.get("at") and day(m) <= FA.HELD[1]]
    idx, spell = X.lineups(series, bo3, cs2_bo3.map_rosters())
    bridge, _ = X.bridges(E, idx, spell)
    fit = json.loads((FA.ROOT / "data" / "esea_rate_fit.json").read_text())
    ds = {tuple(k.split(" ", 1)): v for k, v in fit["gapsTune"].items()} if "--nogaps" not in sys.argv else {}
    keep = {}
    X.rate(E, {}, None, None, X.P(), ds, weeks=list(months), keep=keep)
    home, cnt, ms, i = {}, Counter(), sorted(E["matches"], key=lambda m: m["at"]), 0
    n_at = {}
    for mo in months:
        while i < len(ms) and day(ms[i]) < mo:
            for f in ("f1", "f2"):
                for q in ms[i][f].get("roster") or []:
                    cnt[q[0]] += 1
                    home[q[0]] = ms[i]["region"]
            i += 1
        n_at[mo] = (dict(cnt), dict(home))
    deb, seen = {}, Counter()
    for r in base:
        for q in (r["r"][4] or []) + (r["r"][5] or []):
            deb.setdefault(q, r["d"])
    start, off, pit = {}, {}, {}
    by_nick = {}
    for pid, q in bridge.items():
        by_nick.setdefault(q, []).append(pid)
    for q, d in deb.items():
        mo = d[:7] + "-01"
        if d < FA.TUNE[0] or q not in by_nick or mo not in keep:
            continue
        n, hm = n_at[mo]
        if mo not in off:
            off[mo] = X.link(keep[mo][0], n, bridge, st["snaps"][mo], hm)
        if "--pit" in sys.argv:
            if mo not in pit:
                end = CM.day(mo[:8] + "28") + 4
                ix2 = {k: {ln: dd for ln, dd in v.items() if dd[0] < end} for k, v in idx.items()}
                b2, _ = X.bridges({"matches": [m for m in E["matches"] if day(m) < mo]}, {k: v for k, v in ix2.items() if v}, spell)
                pit[mo] = {}
                for pid, nk in b2.items():
                    pit[mo].setdefault(nk, []).append(pid)
        for pid in (pit[mo].get(q, ()) if "--pit" in sys.argv else by_nick[q]):
            if pid in keep[mo][0] and n.get(pid, 0) >= 10 and hm[pid] in off[mo]:
                start[q] = keep[mo][0][pid] + off[mo][hm[pid]][0]
    ws = CM.warm_start
    CM.warm_start = lambda pp: {**start, **ws(pp)}
    new, _ = CM.replay(series, vrs, p, bo3=cs2_bo3.Bo3())
    CM.warm_start = ws
    x = {r["i"]: r["x"] for r in new}
    rows = pickle.load(open(C / "audit_rows.pkl", "rb"))
    base = [r for r in base if r["d"] >= FA.TUNE[0]]
    assert [(r["d"], r["a"], r["b"]) for r in base] == [(r["d"], r["a"], r["b"]) for r in rows]
    hit = []
    for r in base:
        ros = (r["r"][4] or []) + (r["r"][5] or [])
        for q in ros:
            seen[q] += 1
        hit.append(any(q in start and seen[q] <= 30 for q in ros))
    S, S1 = FA.T(rows), FA.T([dict(r, x=x[b["i"]]) for r, b in zip(rows, base)])
    q0, q1 = S.pred(S.X)[0], S1.pred(S1.X)[0]
    l0, l1 = CM.ll(q0, S.y), CM.ll(q1, S1.y)
    import numpy as np
    hit = np.array(hit)
    dl = l1 - l0
    v = np.array(list(start.values()))
    res = {"players": len(start), "start": [round(float(z)) for z in np.percentile(v, [10, 50, 90])], "mu_new": p["mu_new"],
           "tune": round(float(dl[S.tr].mean()), 5)}
    for g, m in (("held", S.he), ("top", S.he & S.top), ("with a new pro", S.he & hit)):
        t, neg, k = FA.tm(dl[m], S.mo[m])
        res[g] = {"n": int(m.sum()), "ll0": round(float(l0[m].mean()), 5), "ll1": round(float(l1[m].mean()), 5),
                  "d": round(float(dl[m].mean()), 5), "t": round(t, 2), "months": [neg, k]}
    F = pickle.load(open(C / "audit_feats.pkl", "rb"))["ridge"]
    q0, q1 = S.pred(np.column_stack([S.X, F]))[0], S1.pred(np.column_stack([S1.X, F]))[0]
    res["five terms"] = S.cmp(q1, q0)
    f = HERE / "results_c.json"
    tag = [a[2:] for a in ("--nogaps", "--pit") if a in sys.argv]
    if tag:
        res = dict(json.loads(f.read_text()), **{" ".join(tag): res})
    f.write_text(json.dumps(res, indent=1))
    print(json.dumps(res, indent=1))


if __name__ == "__main__":
    main()
