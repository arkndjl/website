#!/usr/bin/env python3
# Copyright (c) 2025-2026 Noah Dengler. All rights reserved. See LICENSE.
"""Family A and B1 of prereg.md on the rows of rows.py.

    python3 scripts/research/audit_jan02/cs2/tests.py base|a1|a2|a3|a4|b1     # -> results_<name>.json beside this file
"""
import bisect
import datetime as dt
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
import cs2_bo3  # noqa: E402
import cs2_model as CM  # noqa: E402
import cs2_players as P  # noqa: E402
import names  # noqa: E402

R = pickle.load(open(ROOT / "scripts" / ".cache" / "cs2" / "jan02_rows.pkl", "rb"))
BASE = ("x", "v", "t", "z", "q")
TR = np.array([r["d"] <= CM.TUNE[1] for r in R])
HE = np.array([r["d"] >= CM.HELD[0] for r in R])
S = np.array([r["s"] for r in R], float)
TOP = np.array([bool(r["top"]) for r in R])
MO = np.array([r["d"][:7] for r in R])


def mat(cols, sub=None):
    return np.array([[(sub or {}).get(c, {}).get(i, r.get(c)) if sub and c in sub else r[c] for c in cols] for i, r in enumerate(R)], float)


def loss(X, fitmask=TR):
    """Weights by tier on the tune rows -> (log loss of every row, weights)."""
    q, w = np.zeros(len(R)), {}
    for tier in (True, False):
        m = TOP == tier
        w["top" if tier else "rest"] = b = CM.fitlog(X[m & fitmask], S[m & fitmask])
        q[m] = 1 / (1 + np.exp(-X[m] @ b))
    return CM.ll(q, S), {k: [round(float(x), 4) for x in v] for k, v in w.items()}


def pair(l1, l0, m):
    d = (l1 - l0)[m]
    by = np.array([d[MO[m] == x].mean() for x in np.unique(MO[m])])
    return {"n": int(m.sum()), "ll0": round(float(l0[m].mean()), 5), "ll1": round(float(l1[m].mean()), 5), "d": round(float(d.mean()), 5),
            "t": round(float(by.mean() / (by.std(ddof=1) + 1e-12) * math.sqrt(len(by))), 2), "months": [int((by < 0).sum()), len(by)]}


def verdict(X1, X0):
    l1, w = loss(X1)
    l0, _ = loss(X0)
    tune = round(float((l1 - l0)[TR].mean()), 5)
    h, t5 = pair(l1, l0, HE), pair(l1, l0, HE & TOP)
    return {"tune": tune, "held": h, "top50": t5, "w": w, "pass": bool(tune < 0 and h["t"] <= -2.45 and t5["d"] <= .0005)}


def best(forms):
    """forms: {setting: X} -> the setting with the lowest tune loss, then its verdict."""
    X0 = mat(BASE)
    tl = {k: round(float(loss(X)[0][TR].mean()), 5) for k, X in forms.items()}
    k = min(tl, key=tl.get)
    return {"tuneLoss": tl, "pick": k, **verdict(forms[k], X0)}


def orient(ref, out):
    """A walk's logits for team a. ref = the same walk as served: it gives back the stored column up to the side it is read from,
    and that side is the sign."""
    return {i: v if abs(ref[i][0] - R[i]["t"]) <= abs(ref[i][0] + R[i]["t"]) else -v for i, (v, _) in out.items()}


def ask_of():
    ask = defaultdict(list)
    for i, r in enumerate(R):
        if r["m"] is not None:
            ask[r["m"]].append(i)
    return ask


def joined():
    bo3 = cs2_bo3.Bo3()
    H = json.load(gzip.open(CM.HIST))
    bo3.join([r for r in H["series"] if r[6] == "vrs" and r[0] <= P.LOCK])
    bo3.valid_only = bool(json.loads(CM.FIT.read_text())["params"].get("valid"))
    return bo3, H


class Carry(cs2_bo3.TeamMaps):
    """TeamMaps whose new ids start from the id their five came from."""
    c = 0.0

    def play(self, upto=None, ask=None, snaps=None):
        ros = cs2_bo3.map_rosters()
        last, first, seen, self.ncar = {}, {}, defaultdict(int), 0       # nick -> (day, id)
        for m in sorted(self.b.mt.values(), key=lambda r: r[1]):
            d = P.ordd(m[1])
            for t in (m[2], m[3]):
                if seen[t] < 10 and t not in first:
                    five = {n for g in self.b.maps.get(m[0], []) for n in ros.get(g[0], {}).get(t, [])}
                    src = defaultdict(int)
                    for n in five:
                        if n in last and last[n][1] != t and d - last[n][0] <= 120:
                            src[last[n][1]] += 1
                    if five:
                        first[t] = (m[0], max(src, key=src.get)) if src and max(src.values()) >= 3 else None
            for g in self.b.maps.get(m[0], []):
                for t, ns in ros.get(g[0], {}).items():
                    seen[t] += 1
                    for n in ns:
                        last[n] = (d, t)
        self.start = defaultdict(list)
        for t, v in first.items():
            if v:
                self.start[v[0]].append((t, v[1]))
        return super().play(upto, ask, snaps)


def a1():
    bo3, _ = joined()
    ask, forms, n = ask_of(), {"0": mat(BASE)}, None
    ref = cs2_bo3.TeamMaps(bo3).play(upto=P.LOCK + "T99", ask=ask)
    chk = orient(ref, ref)
    print("base column gap", max(abs(chk[i] - R[i]["t"]) for i in chk), flush=True)
    for c in (.5, .75, 1.0):
        tm = Carry(bo3)
        # the carry happens on the id's first match: play() sets R just before it, so wrap the rating table's first read
        ids = {}

        class RT(dict):
            def __setitem__(self, t, v, _c=c, _tm=tm, _ids=ids):
                if t not in self and t in _ids and _ids[t] in self:
                    v = _c * self[_ids[t]] + (1 - _c) * v
                    for (q, mp), o in list(_tm.Mo.items()):
                        if q == _ids[t]:
                            _tm.Mo[(t, mp)] = _c * o
                    _tm.ncar += 1
                dict.__setitem__(self, t, v)
        tm.R = RT()
        sup = cs2_bo3.TeamMaps.play
        cs2_bo3.TeamMaps.play = lambda self, upto=None, ask=None, snaps=None: (ids.update({t: o for v in self.start.values() for t, o in v}), sup(self, upto, ask, snaps))[1]
        try:
            out = tm.play(upto=P.LOCK + "T99", ask=ask)
        finally:
            cs2_bo3.TeamMaps.play = sup
        n = tm.ncar
        forms[str(c)] = mat(BASE, {"t": orient(ref, out)})
    return {"carried": n} | best(forms)


def a2():
    bo3, _ = joined()
    fj = json.loads(P.FIT.read_text())
    M = P.Maps()
    c = P.contributions(M, np.array([fj["beta"][k] for k in P.STATS]), np.array(fj["mline"]), fj["params"].get("pm", 0.0))
    nk, nkt = P.nick_index(M, bo3)
    snaps = P.Snaps(M, c, fj["params"])
    tm, ask = cs2_bo3.TeamMaps(bo3), ask_of()
    days = sorted({r["d"][:8] + "01" for r in R})
    tm.play(upto=P.LOCK + "T99", snaps=days)
    forms = {"0": mat(BASE)}
    for K in (300, 1000):
        off, col = {}, {}
        for d in days:
            T = P.ordd(d)
            off[d] = P.map_offsets(M, c, snaps.at(T), T, fj["params"], K)
        for i, r in enumerate(R):
            if r["m"] is None:
                col[i] = 0.0
                continue
            d = r["d"][:8] + "01"
            o, nm = off[d]
            ia, ib = ([nkt.get((names.key(q), k), nk.get(names.key(q))) for q in ros or []] for ros, k in ((r["ra"], r["a"]), (r["rb"], r["b"])))
            ia, ib = [x for x in ia if x is not None], [x for x in ib if x is not None]
            pool = tm.snaps[d].pool(d)
            if len(ia) < 3 or len(ib) < 3 or not pool:
                col[i] = 0.0
                continue
            g = o[ia].mean(0) - o[ib].mean(0)
            da = {mp: float(g[nm.index(mp.lower().removeprefix("de_"))]) for mp in pool}
            pl = cs2_bo3.veto(da, pool, r["bo"] or 3)
            col[i] = float(np.mean([np.mean([da[q] for q in p_]) for p_ in pl])) * 10
        forms[str(K)] = mat((*BASE, "mo"), {"mo": col})
    snaps.save()
    return best(forms)


def a3():
    H = json.load(gzip.open(CM.HIST))
    ds = sorted(H["vrs"])
    col = {}
    for i, r in enumerate(R):
        j = bisect.bisect_left(ds, r["d"]) - 1
        col[i] = r["v"] * (P.ordd(r["d"]) - P.ordd(ds[j])) / 30 if j >= 0 else 0.0
    return best({"0": mat(BASE), "age": mat((*BASE, "va"), {"va": col})})


def a4():
    l0, w = loss(mat(BASE))
    X = mat(BASE)
    p = np.array([1 / (1 + math.exp(-float(X[i] @ np.array(w["top" if TOP[i] else "rest"])))) for i in range(len(R))])
    hist = defaultdict(list)
    for i in sorted(range(len(R)), key=lambda i: R[i]["d"]):
        r = R[i]
        hist[r["a"]].append((P.ordd(r["d"]), S[i] - p[i]))
        hist[r["b"]].append((P.ordd(r["d"]), p[i] - S[i]))
    forms = {"0": X}
    for W in (4, 7, 14):
        def f(k, T):
            v = [e for d, e in hist[k] if T - W <= d < T]
            return sum(v) / (len(v) + 2)
        forms[str(W)] = mat((*BASE, "e"), {"e": {i: f(r["a"], P.ordd(r["d"])) - f(r["b"], P.ordd(r["d"])) for i, r in enumerate(R)}})
    return best(forms)


def b1():
    """The bookmaker rating term, leave one day out on Oct 1 to Nov 10 2026, base = the served five-term chance."""
    import cs2odds
    w = json.loads(P.FIT.read_text())["game"]["w"]
    ix = [i for i, r in enumerate(R) if r["d"] >= "2026-10-01"]
    X = mat(BASE)
    lg = np.array([float(X[i] @ np.array(w["top" if TOP[i] else "rest"])) for i in ix])
    rt = {d: cs2odds.rating(asof=d) for d in {R[i]["d"] for i in ix}}
    f = np.array([rt[R[i]["d"]].get(R[i]["a"], np.nan) - rt[R[i]["d"]].get(R[i]["b"], np.nan) for i in ix])
    has = ~np.isnan(f)
    f = np.nan_to_num(f)
    s, day, top = S[ix], np.array([R[i]["d"] for i in ix]), TOP[ix]
    ll = lambda z: CM.ll(1 / (1 + np.exp(-z)), s)  # noqa: E731

    def day_t(d, m):
        g = np.array([d[m & (day == x)].sum() for x in np.unique(day[m])])
        return round(float(d[m].mean()), 5), round(float(g.sum() / math.sqrt((g ** 2).sum())), 2)
    out = {"n": len(ix), "rated": int(has.sum())}
    zs, z1, zh, zo = lg.copy(), lg.copy(), lg.copy(), lg.copy()
    for d in np.unique(day):
        tr, te = day != d, day == d
        b = CM.fitlog(np.column_stack([lg, f])[tr], s[tr])
        zs[te] = np.column_stack([lg, f])[te] @ b
        zo[te] = lg[te] * CM.fitlog(lg[tr, None], s[tr])[0]
        b = CM.fitlog(np.column_stack([lg, f])[tr & has], s[tr & has])
        zh[te & has] = np.column_stack([lg, f])[te & has] @ b
    z1 = lg * .641 + f * .492                                   # what the games tab has shown since Nov 21
    out["ll"] = {"served chance alone": ll(lg).mean(), "recalibrated alone": ll(zo).mean(), "stored weights": ll(z1).mean(), "refit, all rows": ll(zs).mean(),
                 "refit, rated rows only": ll(zh).mean()}
    out["ll"] = {k: round(float(v), 5) for k, v in out["ll"].items()}
    a = np.ones(len(ix), bool)
    for nm, z in (("stored", z1), ("refit", zs), ("ratedOnly", zh)):
        out[nm] = {"vsAlone": day_t(ll(z) - ll(lg), a), "vsRecal": day_t(ll(z) - ll(zo), a), "top50": day_t(ll(z) - ll(lg), top),
                   "unrated rows": day_t(ll(z) - ll(lg), ~has)}
    out["wAll"] = [round(float(x), 3) for x in CM.fitlog(np.column_stack([lg, f]), s)]
    out["wRated"] = [round(float(x), 3) for x in CM.fitlog(np.column_stack([lg, f])[has], s[has])]
    return out


def base():
    l0, w = loss(mat(BASE))
    return {"n": int(HE.sum()), "ll": round(float(l0[HE].mean()), 5), "top50": round(float(l0[HE & TOP].mean()), 5), "w": w}


if __name__ == "__main__":
    nm = sys.argv[1]
    out = globals()[nm]()
    (HERE / f"results_{nm}.json").write_text(json.dumps(out, indent=1) + "\n")
    print(nm, json.dumps(out))
