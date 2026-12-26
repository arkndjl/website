"""The bar from the tests the site ran twice: every arm a results file holds with a tune t and a held t.

No model of the effects: for each read, how often the other read of the same arm went the same way. Chance
reads (|t| < 1) repeat their sign about half the time, reads past 6 almost always. A read that repeats at
rate P is chance with probability at most (q - P) / (q - c), c the chance rate and q the ceiling, so the bar
is the |t| at which the isotonic repeat curve crosses (c + q) / 2. Bootstrap by results file, and a second
read with every results file weighted once. Adds "pairs" to data/gate_bar_research.json.
"""
import datetime as dt
import glob
import json
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))
OUT = os.path.join(ROOT, "data/gate_bar_research.json")


def tv(d):
    if isinstance(d, dict):
        v = d.get("t")
        if isinstance(v, (int, float)) and not isinstance(v, bool):
            return float(v)
    return None


def collect():
    files = set(glob.glob(os.path.join(ROOT, "scripts/research/**/*.json"), recursive=True))
    files |= set(glob.glob(os.path.join(ROOT, "data/*research*.json")))
    pairs = []

    def walk(o, f):
        if isinstance(o, dict):
            a = b = None
            for k1, k2 in (("t_tune", "t_held"), ("t_tune", "t_hold"), ("tune_t", "held_t")):
                if isinstance(o.get(k1), (int, float)) and isinstance(o.get(k2), (int, float)):
                    a, b = float(o[k1]), float(o[k2])
            if a is None:
                for k1, k2 in (("tune", "held"), ("tune", "hold"), ("tune", "test")):
                    if k1 in o and k2 in o and tv(o[k1]) is not None and tv(o[k2]) is not None:
                        a, b = tv(o[k1]), tv(o[k2])
            if a is not None and abs(a) < 60 and abs(b) < 60 and a == a and b == b:
                pairs.append((f, a, b))
            for v in o.values():
                walk(v, f)
        elif isinstance(o, list):
            for v in o[:5000]:
                walk(v, f)

    for f in sorted(files):
        if "gate_bar" in f or os.path.getsize(f) > 30e6:
            continue
        try:
            o = json.load(open(f))
        except Exception:
            continue
        walk(o, os.path.relpath(f, ROOT))
    return pairs


def pav(x, y, w):
    """isotonic (non-decreasing) fit of y on x, pool adjacent violators."""
    o = np.argsort(x)
    xs, ys, ws = x[o], y[o].astype(float), w[o].astype(float)
    blocks = []
    for xi, yi, wi in zip(xs, ys, ws):
        blocks.append([yi * wi, wi, xi, xi])
        while len(blocks) > 1 and blocks[-2][0] / blocks[-2][1] > blocks[-1][0] / blocks[-1][1]:
            s1, w1, lo, _ = blocks.pop(-2)
            blocks[-1][0] += s1
            blocks[-1][1] += w1
            blocks[-1][2] = lo
    return [(lo, hi, sw / ww) for sw, ww, lo, hi in blocks]


def repeat_curve(a, b, w=None):
    """P(the other read goes the same way | this read's |t|), each pair read both ways."""
    x = np.r_[abs(a), abs(b)]
    y = np.r_[np.sign(a) * np.sign(b), np.sign(a) * np.sign(b)] > 0
    ww = np.r_[w, w] if w is not None else np.ones_like(x)
    keep = (a != 0) & (b != 0)
    keep = np.r_[keep, keep]
    return x[keep], y[keep], ww[keep]


def bar(a, b, w=None):
    """|t| where the repeat rate is halfway from chance (|t| < 1) to the ceiling (|t| >= 6).

    With c the rate for chance reads and q the rate for reads that are surely real, a read whose rate is P is
    chance with probability (q - P) / (q - c) at most (real reads at the margin repeat no better than q), so the
    halfway point is where chance falls to one half.
    """
    x, y, ww = repeat_curve(a, b, w)
    c = np.average(y[x < 1], weights=ww[x < 1])
    q = np.average(y[x >= 6], weights=ww[x >= 6])
    mid = (c + q) / 2
    for lo, hi, p in pav(x, y, ww):
        if p >= mid:
            return float(lo), float(c), float(q)
    return None, float(c), float(q)


def lfdr_table(a, b, w=None):
    x, y, ww = repeat_curve(a, b, w)
    c = np.average(y[x < 1], weights=ww[x < 1])
    q = np.average(y[x >= 6], weights=ww[x >= 6])
    out = {}
    for lo, hi in ((0, 1), (1, 1.5), (1.5, 2), (2, 2.5), (2.5, 3), (3, 4), (4, 6), (6, 60)):
        m = (x >= lo) & (x < hi)
        p = float(np.average(y[m], weights=ww[m]))
        out[("%g-%g" % (lo, hi)).replace(".", "_")] = {"n": int(m.sum() / 2 + .5), "repeat": round(p, 3),
                                   "chance_at_most": round(float(min(1, max(0, (q - p) / (q - c)))), 2)}
    return out


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    B = int(args[0]) if args else 1000
    if "--stale" in sys.argv and os.path.exists(OUT):
        asof = json.load(open(OUT)).get("bar", {}).get("asof")
        if asof and (dt.date.today() - dt.date.fromisoformat(asof)).days < 28:
            print("gate bar refit", asof, "- under 28 days, nothing to do")
            return
    pairs = collect()
    a = np.array([p[1] for p in pairs])
    b = np.array([p[2] for p in pairs])
    files = sorted({p[0] for p in pairs})
    per = {f: sum(p[0] == f for p in pairs) for f in files}
    wf = np.array([1 / per[p[0]] for p in pairs])  # every results file counts once
    out = {"n": len(pairs), "files": len(files)}
    for tag, w in (("pairs", None), ("files", wf)):
        bv, c, q = bar(a, b, w)
        out[tag] = {"bar": round(bv, 2) if bv is not None else None, "chance_rate": round(c, 3),
                    "ceiling": round(q, 3), "table": lfdr_table(a, b, w)}
    # held read given the tune read, in the tune's direction
    obs = {}
    for lo, hi in ((0, 1), (1, 2), (2, 2.5), (2.5, 3), (3, 4), (4, 6), (6, 60)):
        for name, x, y in (("held_given_tune", a, b), ("tune_given_held", b, a)):
            m = (abs(x) >= lo) & (abs(x) < hi)
            h = y[m] * np.sign(x[m])
            obs.setdefault(name, {})[("%g-%g" % (lo, hi)).replace(".", "_")] = {
                "n": int(m.sum()), "mean": round(float(h.mean()), 2), "same_sign": round(float((h > 0).mean()), 3),
                "ge2": round(float((h >= 2).mean()), 3)}
    out["observed"] = obs
    out["chance_sd"] = round(float(np.sqrt(np.mean(np.r_[b[abs(a) < .5], a[abs(b) < .5]] ** 2))), 2)
    idx = {f: np.array([i for i, p in enumerate(pairs) if p[0] == f]) for f in files}
    rng = np.random.default_rng(11)
    for tag in ("pairs", "files"):
        bs = []
        for _ in range(B):
            pick = np.concatenate([idx[files[i]] for i in rng.integers(0, len(files), len(files))])
            v = bar(a[pick], b[pick], wf[pick] if tag == "files" else None)[0]
            if v is not None:
                bs.append(v)
        out[tag]["ci90"] = [round(float(x), 2) for x in np.percentile(bs, [5, 50, 95])]
        out[tag]["p_bar_over_2"] = round(float(np.mean(np.array(bs) > 2)), 3)
    res = json.load(open(OUT)) if os.path.exists(OUT) else {}
    res["pairs"] = out
    res["bar"] = {"t": out["pairs"]["bar"], "ci90": out["pairs"]["ci90"], "files_t": out["files"]["bar"],
                  "files_ci90": out["files"]["ci90"], "p_over_2": out["pairs"]["p_bar_over_2"],
                  "n": out["n"], "files": len(files),
                  "asof": dt.date.today().isoformat(),
                  "_": "the ship bar on |t| (Noah, Dec 26 2026): the read past which a test is more likely real than chance, refit monthly"}
    json.dump(res, open(OUT, "w"), indent=1)
    print(json.dumps({k: v for k, v in out.items() if k != "observed"}, indent=1))


if __name__ == "__main__":
    main()
