#!/usr/bin/env python3
"""Refit the CATALOGUE > OUTFITS colour weights on the check / X ratings (Nov 29 2026).

Reads https://arkndjl.net/api/fits (worker/site.js): one row a vote, k = the outfit, v = 1 check / 0 X, p = its seven rule
scores in PARTS order (each 0-1), n = 1 for Noah's own votes. Writes data/outfits_fit.json, which
layouts/shortcodes/arkndjlfits.html reads: the weights only when they shipped, the line (thresh) when it shipped.

Target = Noah's taste. His votes are the held-out set and weigh 1 in training; visitor votes weigh VISITOR_W (a pooled, noisier
signal; one vote an outfit a browser). With fewer than MIN_N of his votes (or under MIN_CLASS checks or Xs) the target falls back
to all votes pooled, which needs MIN_POOL; below both nothing ships and the page keeps the hand weights and 82.

Models (logistic, Newton):
  base: logit P(check) = a + s * (w0 . p), w0 = the hand weights (2 parameters).
  fit:  logit P(check) = a + b . p, b shrunk toward s * w0 by an L2 penalty LAMBDA (the hand weights are the prior).
Held out: 5-fold cross-validation repeated 4 times on the target votes (training folds keep every other vote). Weights ship
when the fit's out-of-fold log loss beats base with paired t <= -2 over the target votes. New weights = max(b, 0) normalised
to sum 1. The line (thresh) = the score where the shipped model puts P(check) at .5, between 70 and 95; it ships when its
out-of-fold accuracy is at least the current line's (82).

  python3 scripts/outfits_fit.py           # fetch, fit, write
  python3 scripts/outfits_fit.py --test    # synthetic votes: checks the fit finds a planted weight and the gates
"""
import json
import math
import random
import sys
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "data" / "outfits_fit.json"
URL = "https://arkndjl.net/api/fits"
PARTS = ["harmony", "palette", "neutral", "value", "match", "balance", "echo"]
HAND = {"harmony": .26, "palette": .10, "neutral": .12, "value": .18, "match": .16, "balance": .12, "echo": .06}
HAND_THRESH = 82
MIN_N, MIN_CLASS, MIN_POOL = 40, 10, 200
VISITOR_W = 0.3
LAMBDA = 2.0


def solve(A, b):
    n = len(b)
    M = [row[:] + [b[i]] for i, row in enumerate(A)]
    for c in range(n):
        piv = max(range(c, n), key=lambda r: abs(M[r][c]))
        M[c], M[piv] = M[piv], M[c]
        if abs(M[c][c]) < 1e-12:
            M[c][c] = 1e-12
        for r in range(n):
            if r != c:
                f = M[r][c] / M[c][c]
                for j in range(c, n + 1):
                    M[r][j] -= f * M[c][j]
    return [M[i][n] / M[i][i] for i in range(n)]


def sig(z):
    return 1 / (1 + math.exp(-max(-30, min(30, z))))


def logit_fit(X, y, w, prior=None, lam=None, iters=50):
    """Weighted logistic regression by Newton; lam[j] * (theta_j - prior_j)^2 / 2 penalty."""
    d = len(X[0])
    prior = prior or [0.0] * d
    lam = lam or [1e-6] * d
    th = prior[:]
    for _ in range(iters):
        g = [lam[j] * (th[j] - prior[j]) for j in range(d)]
        H = [[(lam[i] if i == j else 0.0) for j in range(d)] for i in range(d)]
        for x, yy, ww in zip(X, y, w):
            p = sig(sum(t * v for t, v in zip(th, x)))
            r, q = ww * (p - yy), ww * p * (1 - p)
            for i in range(d):
                g[i] += r * x[i]
                for j in range(i, d):
                    H[i][j] += q * x[i] * x[j]
        for i in range(d):
            for j in range(i):
                H[i][j] = H[j][i]
        step = solve(H, g)
        th = [t - s for t, s in zip(th, step)]
        if max(abs(s) for s in step) < 1e-7:
            break
    return th


def hand_score(p):
    return sum(HAND[k] * v for k, v in zip(PARTS, p))


def fit_base(rows):
    X = [[1.0, hand_score(r["p"])] for r in rows]
    a, s = logit_fit(X, [r["v"] for r in rows], [r["w"] for r in rows])
    return a, s


def fit_full(rows, a0, s0):
    prior = [a0] + [s0 * HAND[k] for k in PARTS]
    lam = [1e-6] + [LAMBDA] * len(PARTS)
    X = [[1.0] + list(r["p"]) for r in rows]
    return logit_fit(X, [r["v"] for r in rows], [r["w"] for r in rows], prior, lam)


def ll(p, y):
    p = min(1 - 1e-6, max(1e-6, p))
    return -(y * math.log(p) + (1 - y) * math.log(1 - p))


def cv(rows, target, reps=4, k=5, seed=11):
    """Out-of-fold log loss and line accuracy for base and fit, one entry a target vote (averaged over the repeats, so the
    paired t counts each vote once)."""
    rnd = random.Random(seed)
    idx = [i for i, r in enumerate(rows) if target(r)]
    acc = {i: {"base": [], "fit": [], "acc_hand": [], "acc_base": [], "acc_fit": []} for i in idx}
    for _ in range(reps):
        rnd.shuffle(idx)
        for f in range(k):
            test = set(idx[f::k])
            tr = [r for i, r in enumerate(rows) if i not in test]
            a0, s0 = fit_base(tr)
            th = fit_full(tr, a0, s0)
            for i in test:
                r = rows[i]
                pb = sig(a0 + s0 * hand_score(r["p"]))
                pf = sig(th[0] + sum(b * v for b, v in zip(th[1:], r["p"])))
                e = acc[i]
                e["base"].append(ll(pb, r["v"]))
                e["fit"].append(ll(pf, r["v"]))
                e["acc_hand"].append(int((100 * hand_score(r["p"]) >= HAND_THRESH) == bool(r["v"])))
                e["acc_base"].append(int((pb >= .5) == bool(r["v"])))
                e["acc_fit"].append(int((pf >= .5) == bool(r["v"])))
    return {m: [sum(acc[i][m]) / len(acc[i][m]) for i in sorted(acc)] for m in ("base", "fit", "acc_hand", "acc_base", "acc_fit")}


def paired_t(a, b):
    d = [x - y for x, y in zip(a, b)]
    n = len(d)
    m = sum(d) / n
    sd = math.sqrt(sum((x - m) ** 2 for x in d) / max(1, n - 1))
    return m, (m / (sd / math.sqrt(n)) if sd > 0 else 0.0)


def run(raw):
    rows = []
    for r in raw:
        p = r.get("p") or []
        if len(p) != len(PARTS) or r.get("v") not in (0, 1):
            continue
        rows.append({"k": r["k"], "v": r["v"], "p": [float(x) for x in p], "n": int(bool(r.get("n"))), "w": 1.0 if r.get("n") else VISITOR_W})
    noah = [r for r in rows if r["n"]]
    vis = [r for r in rows if not r["n"]]
    out = {"asof": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%MZ"), "n": len(noah), "n_visitors": len(vis),
           "checks": sum(r["v"] for r in noah), "need": MIN_N, "need_pool": MIN_POOL, "hand": HAND, "hand_thresh": HAND_THRESH,
           "shipped": False, "thresh_shipped": False}
    ok_noah = len(noah) >= MIN_N and MIN_CLASS <= out["checks"] <= len(noah) - MIN_CLASS
    pool_checks = sum(r["v"] for r in rows)
    ok_pool = len(rows) >= MIN_POOL and MIN_CLASS <= pool_checks <= len(rows) - MIN_CLASS
    if not (ok_noah or ok_pool):
        out["target"] = None
        return out
    if ok_noah:
        out["target"], target = "noah", (lambda r: r["n"] == 1)
    else:
        out["target"], target = "pooled", (lambda r: True)
        for r in rows:
            r["w"] = 1.0
    res = cv(rows, target)
    m, t = paired_t(res["fit"], res["base"])
    mean = lambda a: sum(a) / len(a)
    out["cv"] = {"ll_base": round(mean(res["base"]), 4), "ll_fit": round(mean(res["fit"]), 4), "t": round(t, 2),
                 "acc_hand": round(mean(res["acc_hand"]), 3), "acc_base": round(mean(res["acc_base"]), 3), "acc_fit": round(mean(res["acc_fit"]), 3)}
    a0, s0 = fit_base(rows)
    th = fit_full(rows, a0, s0)
    b = [max(0.0, x) for x in th[1:]]
    if m < 0 and t <= -2 and sum(b) > 0:
        S = sum(b)
        out["shipped"] = True
        out["w"] = {k: round(x / S, 4) for k, x in zip(PARTS, b)}
        a, slope, acc = th[0], S, out["cv"]["acc_fit"]
    else:
        out["w_tried"] = {k: round(x, 3) for k, x in zip(PARTS, th[1:])}
        a, slope, acc = a0, s0, out["cv"]["acc_base"]
    if slope > 0:
        line = max(70.0, min(95.0, -100 * a / slope))
        out["thresh_fit"] = round(line, 1)
        if acc >= out["cv"]["acc_hand"]:
            out["thresh"] = round(line)
            out["thresh_shipped"] = True
    return out


def fetch():
    req = urllib.request.Request(URL, headers={"user-agent": "arkndjl-site-refresh/1.0"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.load(r).get("rows", [])


def test():
    rnd = random.Random(3)
    planted = dict(HAND, match=.50, harmony=.05, echo=.0)   # this voter cares about near misses far more than the hand weights do
    raw = []
    for i in range(400):
        p = [rnd.random() ** .5 for _ in PARTS]
        sc = sum(planted[k] * v for k, v in zip(PARTS, p))
        raw.append({"k": f"A-{i},B-{i},C-{i}", "v": int(rnd.random() < sig(18 * (sc - .70))), "p": p, "n": 1})
    o = run(raw)
    assert o["target"] == "noah" and o["n"] == 400, o
    assert o["shipped"], o["cv"]
    assert o["w"]["match"] > HAND["match"], o["w"]
    few = run(raw[:20])
    assert few["target"] is None and not few["shipped"], few
    print("ok", json.dumps({k: o[k] for k in ("cv", "w", "thresh", "thresh_fit")}))


if __name__ == "__main__":
    if "--test" in sys.argv:
        test()
        sys.exit(0)
    try:
        raw = fetch()
    except Exception as e:  # the site down: keep the last file
        print("outfits_fit: fetch failed:", e)
        sys.exit(0)
    out = run(raw)
    old = json.loads(OUT.read_text()) if OUT.exists() else {}
    if {k: v for k, v in old.items() if k != "asof"} != {k: v for k, v in out.items() if k != "asof"}:
        OUT.write_text(json.dumps(out, indent=1) + "\n")
    print("outfits_fit:", json.dumps({k: out.get(k) for k in ("n", "n_visitors", "target", "shipped", "thresh", "cv")}))
