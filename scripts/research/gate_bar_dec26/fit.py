"""The ship bar from the site's own record of t statistics (prereg.md).

Two records:
  arms   every t a research script wrote into a results file (scripts/research/**, data/*research*.json),
         the one record that keeps the arms nobody wrote a sentence about; unsigned
  signed collect.py's clauses, signed by whether the metric got better
(The t's written in pull request bodies were read too and left out: small ones go unwritten ("added nothing"),
so the centre of that record is missing and no null can be matched on it.)
Two-group fit on |z| (Efron): the density by Lindsey's method (Poisson regression on a histogram), the
null N(0, s0^2) and pi0 by central matching, lfdr = pi0 f0 / f. The signed record gives p(|z|), the share
of tests at that size that went the right way, and lfdr on a test that improved = lfdr(|z|) / (2 p).
Writes "central" in data/gate_bar_research.json.
"""
import datetime as dt
import glob
import gzip
import json
import os
import re
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))
OUT = os.path.join(ROOT, "data/gate_bar_research.json")

W = .1          # histogram bin
ZMAX = 8.0      # past this nothing is in doubt
ZC = 1.5        # central matching window
DEG = 6         # polynomial in |z| for log f
LEVELS = (.5, .2)
SKIP = re.compile(r"(coef|beta|cuts|calib|scorecard|diag_|band|bins?\b|bias|\bslope|_fit\.json|gate_bar)", re.I)
TKEY = re.compile(r"^(t|tt|t_(held|hold|tune|diff|ll|mean|model|vs_\w+|[A-Z]_vs_\w+|\w+_vs_\w+))$")


def arms():
    files = set(glob.glob(os.path.join(ROOT, "scripts/research/**/*.json"), recursive=True))
    files |= set(glob.glob(os.path.join(ROOT, "data/*research*.json")))
    out = []
    for f in sorted(files):
        rel = os.path.relpath(f, ROOT)
        if SKIP.search(rel) or os.path.getsize(f) > 30e6:
            continue
        try:
            o = json.load(open(f))
        except Exception:
            continue
        seen = set()

        def walk(x, path):
            if isinstance(x, dict):
                for k, v in x.items():
                    p = path + "." + k
                    if isinstance(v, (int, float)) and not isinstance(v, bool) and TKEY.match(k):
                        if not SKIP.search(p) and abs(v) < 60 and v == v:
                            r = round(abs(v), 3)
                            if r not in seen:
                                seen.add(r)
                                out.append((rel, abs(float(v))))
                    else:
                        walk(v, p)
            elif isinstance(x, list):
                for v in x[:5000]:
                    walk(v, path)
        walk(o, "")
    return out


def text():
    prs = json.load(gzip.open(os.path.join(ROOT, "scripts/data/arklog_prs.json.gz")))
    rx = re.compile(r"(?<![A-Za-z])t(?: by [a-z ]{2,12}?| on [a-z ]{2,12}?)?\s*=?\s*(-?\d*\.\d+)(?![\d.])")
    out = []
    for p in prs:
        s = {round(abs(float(m.group(1))), 2) for m in rx.finditer(p.get("b") or "")}
        out += [(p.get("n"), v) for v in s if v < 60]
    return out


def poisson(X, y, off, it=60):
    b = np.zeros(X.shape[1])
    b[0] = np.log(max(y.sum(), 1) / len(y)) - off.mean()
    for _ in range(it):
        eta = np.clip(X @ b + off, -50, 50)
        mu = np.exp(eta)
        H = X.T @ (X * mu[:, None]) + 1e-8 * np.eye(X.shape[1])
        step = np.linalg.solve(H, X.T @ (y - mu))
        b += step
        if np.abs(step).max() < 1e-9:
            break
    return b


def two_group(z, theo=False):
    z = np.asarray(z, float)
    n = len(z)
    edges = np.arange(0, ZMAX + W / 2, W)
    y, _ = np.histogram(np.minimum(z, ZMAX - 1e-9), edges)
    mid = (edges[:-1] + edges[1:]) / 2
    off = np.log(n * W) * np.ones_like(mid)
    u = mid / ZMAX
    X = np.vstack([u ** k for k in range(DEG + 1)]).T
    f = np.exp(X @ poisson(X, y, off))
    c = mid < ZC
    if theo:
        s0 = 1.0
        f0 = 2 * np.exp(-mid ** 2 / 2) / np.sqrt(2 * np.pi)
        pi0 = min(1.0, float((f[mid < .5]).mean() / f0[mid < .5].mean()))
    else:
        Xc = np.vstack([np.ones(c.sum()), mid[c] ** 2]).T
        a, b2 = poisson(Xc, y[c], off[c])
        s0 = float(np.sqrt(-1 / (2 * b2))) if b2 < 0 else float("inf")
        pi0 = float(min(1.0, np.exp(a) * s0 * np.sqrt(2 * np.pi) / 2))
        f0 = 2 * np.exp(-mid ** 2 / (2 * s0 ** 2)) / (s0 * np.sqrt(2 * np.pi))
    lfdr = np.minimum(1, pi0 * f0 / np.maximum(f, 1e-12))
    return {"n": n, "s0": s0, "pi0": pi0, "mid": mid, "lfdr": lfdr, "f": f}


def share_right(signed):
    """p(|z|): share of tests of that size that went the right way, logistic in |z| on the signed record."""
    z = np.array([abs(r["z"]) for r in signed])
    y = np.array([r["z"] > 0 for r in signed], float)
    X = np.vstack([np.ones_like(z), np.minimum(z, 6)]).T
    b = np.zeros(2)
    for _ in range(50):
        p = 1 / (1 + np.exp(-X @ b))
        H = X.T @ (X * (p * (1 - p))[:, None]) + 1e-6 * np.eye(2)
        b += np.linalg.solve(H, X.T @ (y - p))
    return b


def bar(g, level, p=None):
    l = g["lfdr"]
    if p is not None:
        pr = 1 / (1 + np.exp(-(p[0] + p[1] * np.minimum(g["mid"], 6))))
        l = np.minimum(1, l / (2 * pr))
    ok = np.where((l <= level) & (g["mid"] > .3))[0]
    if not len(ok):
        return None
    i = ok[0]
    if i == 0:
        return float(g["mid"][0])
    # straight line between the two bins either side of the level
    x0, x1, y0, y1 = g["mid"][i - 1], g["mid"][i], l[i - 1], l[i]
    return float(x0 + (y0 - level) * (x1 - x0) / (y0 - y1)) if y0 != y1 else float(x1)


def fdr_tail(g, b):
    """share of chance among every test past the bar (the tail Fdr)."""
    m = g["mid"] >= b
    f0 = g["lfdr"] * g["f"]
    return float(f0[m].sum() / g["f"][m].sum())


def boot(groups, level, theo, p, B=1000, seed=7):
    rng = np.random.default_rng(seed)
    keys = list(groups)
    out = []
    for _ in range(B):
        pick = rng.integers(0, len(keys), len(keys))
        z = np.concatenate([groups[keys[i]] for i in pick])
        try:
            v = bar(two_group(z, theo), level, p)
        except np.linalg.LinAlgError:
            v = None
        if v is not None:
            out.append(v)
    q = np.percentile(out, [5, 50, 95]) if out else [None] * 3
    return [round(float(x), 2) for x in q]


def main():
    if "--stale" in sys.argv and os.path.exists(OUT):
        asof = json.load(open(OUT)).get("bar", {}).get("asof")
        if asof and (dt.date.today() - dt.date.fromisoformat(asof)).days < 28:
            return
    signed = json.load(open(os.path.join(HERE, "record.json")))
    pb = share_right(signed)
    rec = {"arms": arms()}
    res = {"_": "prereg scripts/research/gate_bar_dec26/prereg.md; fit.py", "p_right": [round(float(x), 3) for x in pb]}
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    B = int(args[0]) if args else 1000
    for name, rows in rec.items():
        groups = {}
        for k, v in rows:
            groups.setdefault(k, []).append(v)
        groups = {k: np.array(v) for k, v in groups.items()}
        z = np.concatenate(list(groups.values()))
        r = {"n": int(len(z)), "clusters": len(groups)}
        for theo in (False, True):
            g = two_group(z, theo)
            tag = "theo" if theo else "emp"
            r[tag] = {"s0": round(g["s0"], 3), "pi0": round(g["pi0"], 3)}
            for lv in LEVELS:
                for side, p in (("any", None), ("right", pb)):
                    b = bar(g, lv, p)
                    r[tag]["lfdr%d_%s" % (round(lv * 100), side)] = {
                        "bar": None if b is None else round(b, 2),
                        "fdr": None if b is None else round(fdr_tail(g, b), 3),
                        "ci90": boot(groups, lv, theo, p, B) if lv == .5 else None}
            r[tag]["curve"] = [[round(float(m), 2), round(float(l), 3)] for m, l in zip(g["mid"], g["lfdr"]) if m < 4]
        res[name] = r
        print(name, r["n"], {t: {k: v for k, v in r[t].items() if k != "curve"} for t in ("emp", "theo")})
    old = json.load(open(OUT)) if os.path.exists(OUT) else {}
    old["central"] = res
    json.dump(old, open(OUT, "w"), indent=1)


if __name__ == "__main__":
    main()
