#!/usr/bin/env python3
# Copyright (c) 2025-2026 Noah Dengler. All rights reserved. See LICENSE.
"""prereg.md: the ARKRWA term's audit check and family A (head to head, weights by what is known, ridge round-share
rating) on the rows of rows.py -> results.json.

    python3 scripts/research/audit_dec21/cs2/family_a.py
"""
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
import cs2_model as CM  # noqa: E402
import cs2_players as P  # noqa: E402

TUNE, HELD = ("2024-08-07", "2025-06-30"), ("2025-07-01", "2026-11-10")
OUT = HERE / "results.json"


def tm(dl, mo):
    by = defaultdict(list)
    for x, m in zip(dl, mo):
        by[m].append(x)
    v = np.array([np.mean(z) for _, z in sorted(by.items())])
    return float(v.mean() / (v.std(ddof=1) / math.sqrt(len(v)))), int((v < 0).sum()), len(v)


def tpone(t, df):
    xs = np.linspace(-60, t, 60001)
    c = math.exp(math.lgamma((df + 1) / 2) - math.lgamma(df / 2)) / math.sqrt(df * math.pi)
    f = c * (1 + xs * xs / df) ** (-(df + 1) / 2)
    return float(((f[1:] + f[:-1]) / 2 * np.diff(xs)).sum())


class T:
    def __init__(self, rows):
        self.rows = rows
        self.y = np.array([r["s"] for r in rows], float)
        self.d = np.array([r["d"] for r in rows])
        self.mo = np.array([r["d"][:7] for r in rows])
        self.top = np.array([r["top"] for r in rows])
        self.tr = (self.d >= TUNE[0]) & (self.d <= TUNE[1])
        self.he = (self.d >= HELD[0]) & (self.d <= HELD[1])
        self.X = np.array([[r["x"], r["v"], r["t"], r["z"]] for r in rows])

    def pred(self, X, pat=None):
        """Chances from weights fit by tier (and pattern) on tune."""
        q, w = np.zeros(len(self.y)), {}
        for tier in (True, False):
            m = self.top == tier
            pats = [None] if pat is None else sorted(set(pat[m]))
            for g in pats:
                a = m if g is None else m & (pat == g)
                tr = a & self.tr
                if g is not None and tr.sum() < 150:
                    tr = (pat == g) & self.tr
                wt = CM.fitlog(X[tr], self.y[tr])
                w[f"{'top' if tier else 'rest'}{'' if g is None else ':' + str(g)}"] = [round(float(z), 4) for z in wt] + [int(tr.sum())]
                q[a] = 1 / (1 + np.exp(-X[a] @ wt))
        return q, w

    def cmp(self, q1, q0):
        dl = CM.ll(q1, self.y) - CM.ll(q0, self.y)
        o = {"tune": round(float(dl[self.tr].mean()), 5)}
        for nm, m in (("held", self.he), ("top", self.he & self.top)):
            t, neg, n = tm(dl[m], self.mo[m])
            o[nm] = {"n": int(m.sum()), "ll0": round(float(CM.ll(q0, self.y)[m].mean()), 5),
                     "ll1": round(float(CM.ll(q1, self.y)[m].mean()), 5), "d": round(float(dl[m].mean()), 5),
                     "t": round(t, 2), "months": [neg, n], "p": tpone(t, n - 1)}
        return o


def h2h(rows):
    meet, f = defaultdict(list), np.zeros(len(rows))
    for i, r in enumerate(rows):
        D = P.ordd(r["d"])
        k, sg = ((r["a"], r["b"]), 1) if r["a"] < r["b"] else ((r["b"], r["a"]), -1)
        f[i] = sg * max(-3, min(3, sum(x for e, x in meet[k] if D - 365 <= e < D)))
        meet[k].append((D, sg * (1 if r["s"] == 1 else -1)))
    return f


def ridge_cols(rows, grid):
    """The ridge round-share rating at the 1st and 16th of each month -> {(half-life, lam): column}."""
    import cs2_bo3
    fj = json.loads(P.FIT.read_text())
    M = P.Maps()
    c = P.contributions(M, np.array([fj["beta"][k] for k in P.STATS]), np.array(fj["mline"]), fj["params"]["pm"])
    nk, nkt = P.nick_index(M, cs2_bo3.Bo3())
    import names
    ids = []
    for r in rows:
        ids.append([[i for i in (nkt.get((names.key(q), k), nk.get(names.key(q))) for q in ros or []) if i is not None]
                    for ros, k in ((r["ra"], r["a"]), (r["rb"], r["b"]))])
    F = M.p[M.five]                      # (maps, 2, 5); side 0 won
    ym = np.array([g[4] / (g[4] + g[5]) - .5 for g in M.games]) * 100
    n = len(M.pids)
    cols = {g: np.zeros(len(rows)) for g in grid}
    by = defaultdict(list)
    for i, r in enumerate(rows):
        by[r["d"][:8] + ("01" if r["d"][8:] < "16" else "16")].append(i)
    warm = {}
    for day in sorted(by):
        T0 = P.ordd(day)
        th = P.ratings(M, c, T0, fj["params"])[0]
        ok = M.gd < T0
        Fo, yo, age = F[ok], ym[ok], T0 - M.gd[ok]
        # ARKRWA's own forecast of the map's round share (scale a) is the prior mean: solve for what is left
        res = yo - fj["params"]["a"] * (th[Fo[:, 0]].sum(1) - th[Fo[:, 1]].sum(1)) / 2
        A = np.concatenate([Fo[:, 0], Fo[:, 1]], 1)
        sg = np.array([1.] * 5 + [-1.] * 5)
        for hl, lam in grid:
            w = np.exp(-age * math.log(2) / hl) * M.gR[ok] / 21
            b = warm.get((hl, lam), np.zeros(n))

            def op(v):
                e = (v[A] * sg).sum(1) * w
                return np.bincount(A.ravel(), (e[:, None] * sg).ravel(), n) + lam * v
            rhs = np.bincount(A.ravel(), ((res * w)[:, None] * sg).ravel(), n)
            r_ = rhs - op(b)
            p_ = r_.copy()
            rs = r_ @ r_
            for _ in range(200):
                if rs < 1e-6 * (rhs @ rhs + 1e-9):
                    break
                Ap = op(p_)
                al = rs / (p_ @ Ap)
                b, r_ = b + al * p_, r_ - al * Ap
                rn = r_ @ r_
                p_, rs = r_ + rn / rs * p_, rn
            warm[(hl, lam)] = b
            for i in by[day]:
                a_, b_ = ids[i]
                if len(a_) >= 3 and len(b_) >= 3:
                    cols[(hl, lam)][i] = (b[a_].mean() - b[b_].mean())
    return cols


def main():
    rows = pickle.load(open(ROOT / "scripts" / ".cache" / "cs2" / "audit_rows.pkl", "rb"))
    assert max(r["d"] for r in rows) <= HELD[1]
    S = T(rows)
    res = {"rows": {"tune": int(S.tr.sum()), "held": int(S.he.sum()), "top": int((S.he & S.top).sum())}}
    q3, _ = S.pred(S.X[:, :3])
    q4, w4 = S.pred(S.X)
    res["rwa_term"] = dict(S.cmp(q4, q3), w=w4)
    print("ARKRWA term", json.dumps(res["rwa_term"]), flush=True)
    fam, extra = {}, {}
    f = h2h(rows)
    q, w = S.pred(np.column_stack([S.X, f]))
    fam["A1 head to head"] = dict(S.cmp(q, q4), w=w)
    has_t = np.array([r["m"] is not None for r in rows])
    has_z = np.array([r["za"] is not None and r["zb"] is not None for r in rows])
    pat = np.where(has_t & has_z, "both", np.where(has_t, "map", np.where(has_z, "rwa", "none")))
    res["patterns"] = {str(k): [int((pat[S.tr] == k).sum()), int((pat[S.he] == k).sum())] for k in set(pat)}
    qp, w = S.pred(S.X, pat)
    fam["A2 weights by pattern"] = dict(S.cmp(qp, q4), w=w)
    for k, v in fam.items():
        print(k, json.dumps(v), flush=True)
    grid = [(h, l) for h in (90, 180, 365) for l in (5, 20, 80)]
    C = ridge_cols(rows, grid)
    tun = {}
    for g in grid:
        qg, _ = S.pred(np.column_stack([S.X, C[g]]))
        tun[g] = float(CM.ll(qg, S.y)[S.tr].mean())
    best = min(tun, key=tun.get)
    q, w = S.pred(np.column_stack([S.X, C[best]]))
    fam["A3 ridge round share"] = dict(S.cmp(q, q4), w=w, form=list(best), grid={f"{h}/{l}": round(v, 5) for (h, l), v in tun.items()})
    print("A3", json.dumps(fam["A3 ridge round share"]), flush=True)
    ok = True
    for i, k in enumerate(sorted(fam, key=lambda k: fam[k]["held"]["p"])):
        r = fam[k]
        ok = ok and r["held"]["p"] <= .05 / (3 - i)
        r["pass"] = bool(ok and r["held"]["d"] < 0 and r["held"]["t"] <= -2 and r["tune"] < 0 and r["top"]["d"] <= .0005)
    res["family"] = fam
    pickle.dump({"h2h": f, "pat": pat, "ridge": C[best]}, open(ROOT / "scripts" / ".cache" / "cs2" / "audit_feats.pkl", "wb"))
    OUT.write_text(json.dumps(res, indent=1))
    print({k: r["pass"] for k, r in fam.items()})


if __name__ == "__main__":
    main()
