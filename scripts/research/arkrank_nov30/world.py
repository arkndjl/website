#!/usr/bin/env python3
# Copyright (c) 2025-2026 Noah Dengler. All rights reserved. See LICENSE.
"""ARKRANK world (Nov 30 2026): the ESEA rating that places ESEA fives on the pro scale (scripts/esea_rate.py) against
the Nov 23 one (esea_tiers_research.anchored: any name match is an anchor).

    python3 scripts/research/arkrank_nov30/world.py          # ~10 min -> data/esea_rate_fit.json
    python3 scripts/research/arkrank_nov30/world.py --quick  # the tune searches only, printed

Pre-registered before any held number was read:
  - Rows: every ESEA league match in research/esea_regions.json.gz where both sides fielded four or more, the chance
    read before the match (point in time; a forfeit moves ratings as a win, Noah's rule, and is not scored).
    Season 53 warms the ratings up. TUNE = seasons 54-55 (Jul to Dec 2025), HELD = seasons 56 on (Jan 2026 on).
  - Base = the live Nov 23 rating run as it runs live (name bridges, each division's start level from three passes
    over every season, which sees ahead; that favours the base).
  - Candidate, built on TUNE only, one step at a time, each kept when it lowers tune log loss:
      1 bridges checked against the lineup (three shared names with one pro lineup inside 270 days; two also tried)
      2 a new player starts at his teammates' level, else the division's running level (no look ahead)
      3 K, Kmin, n0   4 Bo1 round-share span, a 2-1 series worth y3   5 season carry rho
      6 a bridged player under the anchor bar starts at his pro rating   7 the anchor bar
  - Second candidate, added after the tune search of the first and before any candidate's held number was read. The
    search above kept pushing toward less anchoring (lower K, a higher anchor bar): on TUNE the anchors hurt. So:
      B no bridges inside the rating at all. Each region's division levels (what a new player is worth in
        Intermediate, Main, Advanced) are fit on the results, read off the players who change division
        (esea_rate.fit_gaps, TUNE and earlier only); K, Kmin, n0, a team-season term, the FACEIT level a player held
        at the match, season carry, span and y3 searched on TUNE. The pro scale enters once, after the rating: the
        region's median (pro player Elo - ESEA rating) over lineup-checked players (esea_rate.link).
    The candidate with the lower TUNE log loss is the one judged; the other's held number is reported.
  - SHIP when, on HELD: log loss falls against the base with t by month <= -2 (and the day-clustered paired t of
    scripts/harness.py agrees in sign), no region x division is worse at t by month >= 2, and the scale check is not
    worse: each bridged anchor is held out in one of five folds and rated from his ESEA results alone, and the mean
    absolute gap between that rating and his pro player Elo must not rise (the gap is the error an ESEA-only five
    carries onto the pro scale). Every kept step's own held change is reported, whatever it is.
"""
import datetime as dt
import gzip
import hashlib
import json
import math
import pickle
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "scripts"))
import cs2_bo3  # noqa: E402
import cs2_model as M  # noqa: E402
import esea_rate as X  # noqa: E402
import esea_tiers_research as R  # noqa: E402
import harness  # noqa: E402
import names  # noqa: E402

OUT = ROOT / "data" / "esea_rate_fit.json"
CACHE = ROOT / "scripts" / ".cache" / "cs" / "arkrank_world.pkl"
TUNE, HELD0 = (54, 55), 56
OLD = {"anchor": 30, "K": 128, "Kmin": 26, "n0": 50, "span": .5}


def load():
    E = json.load(gzip.open(R.SRC))
    st_at = defaultdict(list)
    for m in E["matches"]:
        if m.get("at"):
            st_at[(m["season"], m["region"], m["div"], m["stage"])].append(m["at"])
    for m in E["matches"]:
        k = (m["season"], m["region"], m["div"], m["stage"])
        if not m.get("at") and st_at.get(k):
            m["at"] = int(np.median(st_at[k]))
    E["matches"] = [m for m in E["matches"] if m.get("at")]
    if CACHE.exists() and "--fresh" not in sys.argv:
        D = pickle.load(open(CACHE, "rb"))
        if D.get("data") == E.get("asof"):
            return E, D
    H = json.load(gzip.open(M.HIST))
    series = [r for r in H["series"] if r[6] == "vrs"]
    raw = cs2_bo3.load()
    p = dict(json.loads(M.FIT.read_text())["params"])
    today = dt.date.today()
    months = [f"{y}-{m:02d}-01" for y in range(2024, today.year + 1) for m in range(1, 13)]
    months = [x for x in months if "2024-02-01" <= x <= today.isoformat()]
    _, st = M.replay(series, M.Vrs(H["vrs"]), dict(p, xrows=True), bo3=cs2_bo3.Bo3(raw), snaps=months)
    snaps = {k: {kk: v[kk] for kk in ("pl", "pn", "roff")} for k, v in st["snaps"].items()}
    idx, spell = X.lineups(series, cs2_bo3.Bo3(raw), cs2_bo3.map_rosters())
    D = {"data": E.get("asof"), "months": months, "snaps": snaps, "pro": R.pro_nicks(series)}
    D["ver"], D["loose"] = X.bridges(E, idx, spell)
    D["ver2"], _ = X.bridges(E, idx, spell, need=2)
    CACHE.parent.mkdir(parents=True, exist_ok=True)
    pickle.dump(D, open(CACHE, "wb"))
    return E, D


def ll(rows):
    q = np.clip(np.array([o["e"] for o in rows]), 1e-6, 1 - 1e-6)
    y = np.array([o["w"] for o in rows])
    return -(y * np.log(q) + (1 - y) * np.log(1 - q))


def split(out):
    pl = [o for o in out if not o["ff"]]
    return [o for o in pl if TUNE[0] <= o["season"] <= TUNE[1]], [o for o in pl if o["season"] >= HELD0]


def tmonth(d, rows):
    mo = defaultdict(list)
    for x, o in zip(d, rows):
        mo[o["d"][:7]].append(x)
    m = np.array([np.mean(v) for _, v in sorted(mo.items())])
    if len(m) < 3:
        return None, int((m < 0).sum()), len(m)
    return float(m.mean() / (m.std(ddof=1) / math.sqrt(len(m)))), int((m < 0).sum()), len(m)


def slope(rows):
    q = np.clip(np.array([o["e"] for o in rows]), 1e-6, 1 - 1e-6)
    y = np.array([o["w"] for o in rows])
    z, b = np.log(q / (1 - q)), 1.0
    for _ in range(50):
        pr = 1 / (1 + np.exp(-b * z))
        b -= np.sum((pr - y) * z) / (np.sum(pr * (1 - pr) * z * z) + 1e-9)
    return float(b)


def base_run(E, D, pro=None):
    pro = D["pro"] if pro is None else pro
    ds = {}
    for it in range(3):
        out, rt = R.anchored(E, pro, D["snaps"], D["months"], ds, OLD)
        lv = defaultdict(list)
        for o in out:
            lv[(o["region"], o["div"])] += [o["sa"], o["sb"]]
        if it < 2:
            ds = {k: float(np.median(v)) for k, v in lv.items()}
    # the same matches in the same order as the new engine, which marks the forfeits
    ref = X.rate(E, {}, None, None, dict(X.BASE))[0]
    assert [(o["d"], o["a"], o["b"]) for o in ref] == [(o["d"], o["a"], o["b"]) for o in out]
    for o, r in zip(out, ref):
        o["ff"] = r["ff"]
    return out, rt


def cand_run(E, D, p, bridge, ds0, free=()):
    return X.rate(E, bridge, D["snaps"], D["months"], p, ds0, free=free)[:3]


def fold(pid, k=5):
    return int(hashlib.md5(pid.encode()).hexdigest(), 16) % k


def scale(E, D, kind, p, bridge, ds0, anchors):
    """Held-out anchors: (rating placed from ESEA results alone - pro player Elo) at the end of the data, by method.
    kind "chain": the anchor is played as an unbridged player. kind "levels": the region's link is fit without him."""
    sn = D["snaps"][D["months"][-1]]
    key_of = {}
    for m in E["matches"]:
        for f in ("f1", "f2"):
            for pid, nick, gname, _ in m[f].get("roster") or []:
                key_of[pid] = (m["region"], m["div"], [names.key(c) for c in (gname, nick) if c])
    home = {q: v[0] for q, v in key_of.items()}
    gaps = {"base": [], "new": []}
    if kind == "levels":
        _, rt, n = cand_run(E, D, p, {}, ds0)
    for k in range(5):
        hold = {pid for pid in anchors if fold(pid) == k}
        if kind == "levels":
            al = X.link(rt, n, anchors, sn, home, skip=hold)
            new = {q: al[home[q]][0] + rt[q] for q in hold if n.get(q, 0) >= 10 and home[q] in al}
        else:
            _, rt, n = cand_run(E, D, p, bridge, ds0, free=hold)
            new = {q: rt[q] for q in hold if n.get(q, 0) >= 10}
        drop = {kk for q in hold for kk in key_of[q][2]}
        _, rt0 = base_run(E, D, {kk: v for kk, v in D["pro"].items() if kk not in drop})
        for q, v in new.items():
            if q in rt0:
                gaps["new"].append((key_of[q][:2], v - sn["pl"][anchors[q]]))
                gaps["base"].append((key_of[q][:2], rt0[q] - sn["pl"][anchors[q]]))
    res = {}
    for nm, g in gaps.items():
        v = np.array([x for _, x in g])
        res[nm] = {"n": len(v), "bias": round(float(v.mean()), 1), "mae": round(float(np.abs(v).mean()), 1),
                   "rmse": round(float(np.sqrt((v ** 2).mean())), 1), "by": {}}
        for key in sorted({k for k, _ in g}):
            w = np.array([x for k, x in g if k == key])
            if len(w) >= 10:
                res[nm]["by"][f"{key[0]} {key[1]}"] = {"n": len(w), "bias": round(float(w.mean()), 1),
                                                       "mae": round(float(np.abs(w).mean()), 1)}
    return res


def chain(E, D, say=print):
    """Candidate A: the registered steps 1-7, on TUNE. -> (params, bridge tag, start levels, tune log loss, steps)"""
    p = dict(X.BASE)
    steps, memo = [], {}

    def tune(pp, tag):
        if tag not in memo:
            memo[tag] = X.levels0(E, D[tag], D["snaps"], D["months"], pp, upto=53)
        out, _, _ = cand_run(E, D, pp, D[tag], memo[tag])
        return X.loss(out, *TUNE)
    btag = "loose"
    cur = tune(p, btag)
    eng = cur

    def keep(name, pp, tag, val):
        nonlocal p, btag, cur
        steps.append({"step": name, "tune": round(val, 5), "dTune": round(val - cur, 5), "_p": dict(pp), "_b": tag})
        p, btag, cur = pp, tag, val
        say("  kept", name, round(val, 4), flush=True)
    for tag in ("ver", "ver2"):
        v = tune(p, tag)
        if v < cur:
            keep("lineup bridges" + (" (two names)" if tag == "ver2" else ""), p, tag, v)
    for mates in (1, 2, 5):
        v = tune(dict(p, init="mates", mates=mates), btag)
        if v < cur:
            keep(f"start at teammates' level ({mates}+ matches)", dict(p, init="mates", mates=mates), btag, v)
    grids = [("K", (64, 96, 128, 160, 200)), ("Kmin", (12, 18, 26, 36, 48)), ("n0", (15, 30, 50, 80)),
             ("span", (.3, .4, .5, .7, 1.0)), ("y3", (.7, .8, .9, 1.0)), ("rho", (.7, .85, 1.0)), ("seed", (0, 1)),
             ("anchor", (10, 20, 30, 50, 80))]
    for _ in range(2):
        for name, vals in grids:
            best = min(((tune(dict(p, **{name: x}), btag), x) for x in vals if x != p[name]), key=lambda z: z[0])
            if best[0] < cur - 1e-5:
                keep(f"{name} {p[name]} to {best[1]}", dict(p, **{name: best[1]}), btag, best[0])
    return p, btag, memo[btag], cur, steps, eng


def levels(E, say=print):
    """Candidate B on TUNE: the settings and each region's division levels, in turn, until neither moves."""
    Et = {"matches": [m for m in E["matches"] if m["season"] <= TUNE[1]]}
    p = dict(X.BASE, K=32, Kmin=32)
    ds, steps = {}, []

    def tune(pp, d):
        return X.loss(X.rate(Et, {}, None, None, pp, d)[0], *TUNE)
    cur = tune(p, ds)
    start = cur
    grids = [("K", (8, 12, 16, 24, 32, 48, 64)), ("Kmin", (12, 16, 24, 32, 40, 48)), ("n0", (20, 50, 100)),
             ("tk", (0, 16, 32, 48, 64)), ("lv", (0, 50, 100, 150)), ("rho", (.7, .85, 1.0)),
             ("y3", (.5, .6, .7, .85, 1.0)), ("span", (.2, .3, .4, .5))]
    for sweep in range(4):
        was = cur
        for name, vals in grids:
            best = min(((tune(dict(p, **{name: x}), ds), x) for x in vals if x != p[name]), key=lambda z: z[0])
            if best[0] < cur - 2e-5:
                steps.append({"step": f"{name} {p[name]} to {best[1]}", "tune": round(best[0], 5), "dTune": round(best[0] - cur, 5)})
                p, cur = dict(p, **{name: best[1]}), best[0]
        d2 = X.fit_gaps(Et, p, TUNE[0], TUNE[1], start=ds)
        v = tune(p, d2)
        if v < cur - 2e-5:
            steps.append({"step": "division levels " + ", ".join(f"{k[0]} {k[1][:3]} {round(x)}" for k, x in sorted(d2.items()) if x),
                          "tune": round(v, 5), "dTune": round(v - cur, 5)})
            ds, cur = d2, v
        say("sweep", sweep, round(cur, 5), {k: p[k] for k, _ in grids}, {f"{k[0]} {k[1][:3]}": x for k, x in sorted(ds.items())}, flush=True)
        if was - cur < 2e-5:
            break
    return p, ds, cur, steps, start


def main():
    E, D = load()
    b_out, _ = base_run(E, D)
    b_tu, b_he = split(b_out)
    print("base tune %.4f held %.4f (n %d / %d)" % (ll(b_tu).mean(), ll(b_he).mean(), len(b_tu), len(b_he)), flush=True)
    pa, atag, ads, a_tune, a_steps, a_eng = chain(E, D)
    print("A tune %.4f" % a_tune, flush=True)
    pb, bds, b_tune, b_steps, b_start = levels(E)
    print("B tune %.4f" % b_tune, flush=True)
    kind = "levels" if b_tune < a_tune else "chain"
    if "--quick" in sys.argv:
        return
    # ---- held, read once
    outs = {"chain": cand_run(E, D, pa, D[atag], ads)[0], "levels": cand_run(E, D, pb, {}, bds)[0]}
    lb = ll(b_he)
    days = np.array([o["d"] for o in b_he])
    cands = {}
    for k, o in outs.items():
        tu, he = split(o)
        assert [(x["d"], x["a"], x["b"]) for x in he] == [(x["d"], x["a"], x["b"]) for x in b_he]
        lc = ll(he)
        t, neg, nm = tmonth(lc - lb, b_he)
        pt = harness.paired(lc, lb, cluster=days)
        cands[k] = {"tune": round(float(ll(tu).mean()), 4), "held": round(float(lc.mean()), 4), "slope": round(slope(he), 3),
                    "acc": round(float(np.mean([(x["e"] > .5) == (x["w"] == 1) for x in he])), 3),
                    "d": round(float((lc - lb).mean()), 5), "tMonth": round(t, 2), "months": [neg, nm],
                    "tDay": round(float(pt["t"]), 2), "pDay": float(pt["p"])}
    c_he = split(outs[kind])[1]
    lc = ll(c_he)
    d = lc - lb
    bydiv = {}
    for key in sorted({(o["region"], o["div"]) for o in b_he}):
        ix = [i for i, o in enumerate(b_he) if (o["region"], o["div"]) == key]
        tt, ng, n_ = tmonth(d[ix], [b_he[i] for i in ix])
        bydiv[f"{key[0]} {key[1]}"] = {"n": len(ix), "base": round(float(lb[ix].mean()), 4), "new": round(float(lc[ix].mean()), 4),
                                       "t": round(tt, 2), "months": [ng, n_],
                                       "slope": round(slope([c_he[i] for i in ix]), 3),
                                       "slopeBase": round(slope([b_he[i] for i in ix]), 3),
                                       "acc": round(float(np.mean([(c_he[i]["e"] > .5) == (c_he[i]["w"] == 1) for i in ix])), 3)}
    # the division levels on their own, held: the same settings with every level at zero
    l0 = ll(split(cand_run(E, D, pb, {}, {})[0])[1])
    lB = ll(split(outs["levels"])[1])
    gaps = {"heldFlat": round(float(l0.mean()), 4), "d": round(float((lB - l0).mean()), 5), "t": round(tmonth(lB - l0, b_he)[0], 2)}
    sn = D["snaps"][D["months"][-1]]
    anchors = {pid: q for pid, q in D["ver"].items() if sn["pn"].get(q, 0) >= 30 and q in sn["pl"]}
    sc = scale(E, D, kind, pb if kind == "levels" else pa, D[atag], bds if kind == "levels" else ads, anchors)
    c = cands[kind]
    worst = max(v["t"] for v in bydiv.values())
    ship = bool(c["d"] < 0 and c["tMonth"] <= -2 and c["tDay"] < 0 and worst < 2 and sc["new"]["mae"] <= sc["base"]["mae"])
    res = {"asof": dt.date.today().isoformat(), "data": D["data"], "tune": list(TUNE), "heldFrom": HELD0,
           "bridges": {"names": len(D["loose"]), "lineup": len(D["ver"]), "lineup2": len(D["ver2"]), "anchors": len(anchors)},
           "base": {"tune": round(float(ll(b_tu).mean()), 4), "held": round(float(lb.mean()), 4), "slope": round(slope(b_he), 3),
                    "acc": round(float(np.mean([(o["e"] > .5) == (o["w"] == 1) for o in b_he])), 3)},
           "picked": kind, "new": c, "other": cands["chain" if kind == "levels" else "levels"],
           "held": {"n": len(b_he), "coin": .6931},
           "chain": {"start": round(a_eng, 5), "steps": [{k: v for k, v in s.items() if not k.startswith("_")} for s in a_steps]},
           "levels": {"start": round(b_start, 5), "steps": b_steps, "gapsHeld": gaps},
           "divisions": bydiv, "scale": sc, "ship": ship, "kind": kind if ship else None,
           "params": ({k: pb[k] for k in X.BASE} if kind == "levels" else {k: pa[k] for k in X.BASE}) if ship else {},
           "gapsTune": {f"{k[0]} {k[1]}": v for k, v in sorted(bds.items())}}
    OUT.write_text(json.dumps(res, indent=1))
    print(json.dumps(res, indent=1))


if __name__ == "__main__":
    main()
