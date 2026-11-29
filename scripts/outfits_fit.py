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

Piece types (Noah, Nov 29: which kinds of clothes go together beyond colour). Every wearable piece in data/arkcatalog.json is
tagged by rules on its type, name and brand (tag() below, written to data/outfits_tags.json, which the page reads): cat (tee,
jersey, hoodie, ...), aes (street, fan, heritage, band, lux, basic), team, form (1 athletic, 2 casual, 3 dressed up). An
outfit's type features are its pairs of pieces: cat x cat and aes x aes (one feature a kind of pair), same team / two teams,
and the formality spread. Kept only when MIN_SUPPORT target votes have it.
  colour: logit P(check) = a + s * score / 100 (score = the colour score shown when it was rated)
  types:  the same plus beta . features, ridge AFF_LAMBDA toward 0
Held out the same way as the weights (5-fold x 4 on the target votes, paired t on log loss). The type term ships when t <= -2
with MIN_N_AFF of Noah's votes; the page then adds 100 * beta . features / s to the score. Lift = the check rate with the pair
against the rate without; top and bottom pairs by shrunk beta are written either way once there are enough votes.

Piece stars (Noah, Nov 29; 1-5 in half steps, every piece starts at 2.5): like adjusted plus-minus. One logistic regression of
every vote on the colour score (the control) and one 0/1 term a piece in the outfit, Noah's votes at 1 and visitors' at VISITOR_W,
each piece's term shrunk to 0 by PIECE_LAMBDA, so a piece gets no credit for riding with strong pieces and stays near 2.5 until
the votes say otherwise. Stars = 2.5 + beta / STAR_STEP, rounded to the half, held to 1-5; n = Noah's votes with the piece, nv
the visitors'. A description, not a model gate: it ships as it stands and moves with each refresh.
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
MIN_N_AFF, MIN_SUPPORT, AFF_LAMBDA = 60, 6, 4.0
PIECE_LAMBDA, STAR_STEP = 6.0, 0.5
CATALOG = ROOT / "data" / "arkcatalog.json"
TAGS = ROOT / "data" / "outfits_tags.json"
SLOT = {"top": "top", "bottom": "bottom", "shoes": "shoes", "outer": "outer", "cap": "hat", "acc": "acc", "jewelry": "jew"}
LUX = ("SAINT LAURENT", "CHROME HEARTS", "ANN DEMEULEMEESTER", "VIVIENNE WESTWOOD", "ENFANTS RICHES", "BLEUE BURNHAM", "WERKSTATT")
STREET = ("AWAKE", "HELLSTAR", "SP5DER", "DENIM TEARS", "THUG CLUB", "WHO DECIDES WAR", "KITH", "JORDAN", "SOULLAND", "YVL", "NEW BALANCE")
BAND = ("THE STROKES", "THE VOIDZ", "GEESE")
TEAMS = ("black yankees", "mets", "knicks", "yankees", "dodgers", "giants", "white sox", "bulls", "magic", "raptors", "canucks", "rays", "eagles", "cubans")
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


def tag(it):
    """Rules on type, name and brand; anything they miss falls to the slot's plain kind."""
    t, n, b = it.get("type", ""), it.get("name", "").lower(), it.get("brand", "").upper()
    has = lambda *w: any(x in n for x in w)
    if t == "top":
        cat = "jersey" if has("jersey") else "hoodie" if has("hood") else "knit" if has("sweater", "cardigan") else \
            "sweatshirt" if has("sweatshirt", "pullover", "half zip") else "longsleeve" if has("long sleeve", "longsleeve", "thermal", "raglan") else "tee"
    elif t == "bottom":
        cat = "denim" if has("jean", "denim", "flare", "wash") else "trackpant" if has("track") else "sweats"
    elif t == "shoes":
        cat = "boot" if has("boot") else "slide" if has("slipper", "slide") else "sneaker"
    elif t == "outer":
        cat = "varsity" if has("varsity") else "bomber" if has("bomber", "flight", "ma-1") else "shell" if has("windbreaker", "coach", "track", "anorak") else "zip"
    elif t == "cap":
        cat = "beanie" if has("knit", "beanie") else "fitted" if has("59fifty", "59forty") else "ballcap"
    elif t == "acc":
        cat = "glasses" if has("sunglass") else "bag"
    else:
        cat = "ring" if has("ring") and not has("earring") else "earring" if has("earring") else "bracelet" if has("bracelet") else "chain"
    era = "heritage" if ("EBBETS" in b or "M&N" in b or has("cooperstown", "hardwood classics") or any(f"19{d}" in n for d in "0123456789")) else "modern"
    aes = "lux" if any(x in b for x in LUX) else "band" if any(x in b for x in BAND) else "heritage" if era == "heritage" else \
        "fan" if (b.startswith("'47") or "NEW ERA" in b or "ALPHA" in b or "NIKE" in b and has("jersey")) else "street" if any(x in b for x in STREET) else "basic"
    team = next((x for x in TEAMS if x in n or x in b.lower()), "")
    form = {"jersey": 1, "sweats": 1, "trackpant": 1, "slide": 1, "beanie": 2, "fitted": 1, "ballcap": 1, "shell": 1,
            "knit": 3, "boot": 3, "varsity": 3, "bomber": 3}.get(cat, 2)
    if aes == "lux":
        form = 3
    return {"cat": cat, "aes": aes, "team": team, "form": form}


def tags_all():
    items = json.loads(CATALOG.read_text()).get("items", [])
    return {it["id"]: dict(tag(it), s=SLOT[it["type"]]) for it in items if it.get("type") in SLOT}


def features(ids, tg):
    """The type features of one outfit (the page's typeFeat() is the same)."""
    ps = [tg[i] for i in ids if i in tg]
    f = {}
    for i in range(len(ps)):
        for j in range(i + 1, len(ps)):
            a, b = ps[i], ps[j]
            for dim in ("cat", "aes"):
                k = dim + ":" + "|".join(sorted((a[dim], b[dim])))
                f[k] = 1.0
            if a["team"] and b["team"]:
                f["team:same" if a["team"] == b["team"] else "team:two"] = 1.0
    cl = [p["form"] for p in ps if p["s"] in ("top", "outer", "bottom", "shoes")]
    if cl:
        f["form:spread"] = (max(cl) - min(cl)) / 2
    return f


def affinity(raw, tg):
    rows = []
    for r in raw:
        if r.get("v") not in (0, 1) or not r.get("k"):
            continue
        rows.append({"v": r["v"], "c": float(r.get("s") or 0) / 100, "n": int(bool(r.get("n"))), "w": 1.0 if r.get("n") else VISITOR_W,
                     "f": features(r["k"].split(","), tg)})
    noah = [r for r in rows if r["n"]]
    out = {"n": len(noah), "need": MIN_N_AFF, "shipped": False}
    checks = sum(r["v"] for r in noah)
    if len(noah) < MIN_N_AFF or not (MIN_CLASS <= checks <= len(noah) - MIN_CLASS):
        return out
    cnt = {}
    for r in noah:
        for k in r["f"]:
            cnt[k] = cnt.get(k, 0) + 1
    keys = sorted(k for k, c in cnt.items() if MIN_SUPPORT <= c <= len(noah) - MIN_SUPPORT)
    if not keys:
        return out
    X = lambda r: [1.0, r["c"]] + [r["f"].get(k, 0.0) for k in keys]
    lam = [1e-6, 1e-6] + [AFF_LAMBDA] * len(keys)
    fitc = lambda rs: logit_fit([[1.0, r["c"]] for r in rs], [r["v"] for r in rs], [r["w"] for r in rs])
    fitt = lambda rs: logit_fit([X(r) for r in rs], [r["v"] for r in rs], [r["w"] for r in rs], None, lam)
    rnd, idx = random.Random(17), [i for i, r in enumerate(rows) if r["n"]]
    acc = {i: [[], [], [], []] for i in idx}
    for _ in range(4):
        rnd.shuffle(idx)
        for f in range(5):
            test = set(idx[f::5])
            tr = [r for i, r in enumerate(rows) if i not in test]
            c0, t0 = fitc(tr), fitt(tr)
            for i in test:
                r = rows[i]
                pc = sig(c0[0] + c0[1] * r["c"])
                pt = sig(sum(a * b for a, b in zip(t0, X(r))))
                e = acc[i]
                e[0].append(ll(pc, r["v"])); e[1].append(ll(pt, r["v"]))
                e[2].append(int((pc >= .5) == bool(r["v"]))); e[3].append(int((pt >= .5) == bool(r["v"])))
    col = lambda j: [sum(acc[i][j]) / len(acc[i][j]) for i in sorted(acc)]
    m, t = paired_t(col(1), col(0))
    mean = lambda a: sum(a) / len(a)
    out["cv"] = {"ll_colour": round(mean(col(0)), 4), "ll_types": round(mean(col(1)), 4), "t": round(t, 2),
                 "acc_colour": round(mean(col(2)), 3), "acc_types": round(mean(col(3)), 3)}
    th = fitt(rows)
    beta = dict(zip(keys, th[2:]))
    base = checks / len(noah)
    def lift(k):
        w = [r["v"] for r in noah if r["f"].get(k)]
        wo = [r["v"] for r in noah if not r["f"].get(k)]
        return round((sum(w) / len(w)) / max(1e-6, sum(wo) / len(wo) if wo else base), 2) if w else None
    rank = sorted(keys, key=lambda k: beta[k])
    row = lambda k: {"pair": k, "beta": round(beta[k], 3), "lift": lift(k), "n": cnt[k]}
    out["top"] = [row(k) for k in rank[::-1][:8]]
    out["bottom"] = [row(k) for k in rank[:8]]
    if m < 0 and t <= -2 and th[1] > 0:
        out["shipped"] = True
        out["beta"] = {k: round(v, 4) for k, v in beta.items()}
        out["s"] = round(th[1], 4)
    return out


def piece_stars(raw, tg):
    rows = [r for r in raw if r.get("v") in (0, 1) and r.get("k")]
    out = {i: {"st": 2.5, "n": 0, "nv": 0, "y": 0, "yv": 0} for i in tg}
    if not rows:
        return out
    ids = sorted({i for r in rows for i in r["k"].split(",") if i in tg})
    col = {i: j for j, i in enumerate(ids)}
    X, y, w = [], [], []
    for r in rows:
        x = [1.0, float(r.get("s") or 0) / 100] + [0.0] * len(ids)
        for i in r["k"].split(","):
            if i in col:
                x[2 + col[i]] = 1.0
                out[i]["n" if r.get("n") else "nv"] += 1
                out[i]["y" if r.get("n") else "yv"] += r["v"]
        X.append(x); y.append(r["v"]); w.append(1.0 if r.get("n") else VISITOR_W)
    lam = [1e-6, 1e-6] + [PIECE_LAMBDA] * len(ids)
    th = logit_fit(X, y, w, None, lam)
    for i, j in col.items():
        b = th[2 + j]
        out[i]["b"] = round(b, 3)
        out[i]["st"] = max(1.0, min(5.0, round((2.5 + b / STAR_STEP) * 2) / 2))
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
    # types: a voter who likes hoodies over denim and hates two teams at once
    tg = tags_all()
    ids = {s: [i for i, t in tg.items() if t["s"] == s] for s in ("top", "bottom", "shoes", "hat")}
    raw = []
    for i in range(500):
        k = [rnd.choice(ids["top"]), rnd.choice(ids["bottom"]), rnd.choice(ids["shoes"])] + ([rnd.choice(ids["hat"])] if rnd.random() < .6 else [])
        f = features(k, tg)
        sc = 60 + 40 * rnd.random()
        z = (sc - 80) / 8 + 2.0 * f.get("cat:denim|hoodie", 0) - 2.5 * f.get("team:two", 0)
        raw.append({"k": ",".join(k), "v": int(rnd.random() < sig(z)), "s": sc, "n": 1})
    a = affinity(raw, tg)
    assert a["shipped"], a
    assert a["beta"].get("team:two", 0) < 0 and a["beta"].get("cat:denim|hoodie", 0) > 0, a
    assert not affinity(raw[:30], tg)["shipped"]
    # stars: one loved hoodie, one hated pair of slides, everything else noise; the hoodie's usual partners stay near 2.5
    top, sh = ids["top"][0], ids["shoes"][0]
    raw = []
    for i in range(300):
        k = [rnd.choice(ids["top"][:10]), rnd.choice(ids["bottom"]), rnd.choice(ids["shoes"][:10])]   # a fixed pool, so the test does not thin out as the catalogue grows
        z = 1.5 * (k[0] == top) - 1.5 * (k[2] == sh)
        raw.append({"k": ",".join(k), "v": int(rnd.random() < sig(z)), "s": 85, "n": 1})
    st = piece_stars(raw, tg)
    assert st[top]["st"] >= 3.5 and st[sh]["st"] <= 1.5, (st[top], st[sh])
    assert all(1.5 <= v["st"] <= 3.5 for i, v in st.items() if i not in (top, sh) and v["n"]), [v for v in st.values() if v["n"]]
    assert piece_stars([], tg)[top]["st"] == 2.5
    print("ok stars", st[top], st[sh])
    print("ok types", json.dumps({k: a[k] for k in ("cv",)}), a["top"][:2], a["bottom"][:2])


if __name__ == "__main__":
    if "--test" in sys.argv:
        test()
        sys.exit(0)
    try:
        raw = fetch()
    except Exception as e:  # the site down: keep the last file
        print("outfits_fit: fetch failed:", e)
        sys.exit(0)
    tg = tags_all()
    TAGS.write_text(json.dumps(tg, indent=0, ensure_ascii=False, sort_keys=True) + "\n")
    out = run(raw)
    out["types"] = affinity(raw, tg)
    out["pieces"] = piece_stars(raw, tg)
    old = json.loads(OUT.read_text()) if OUT.exists() else {}
    if {k: v for k, v in old.items() if k != "asof"} != {k: v for k, v in out.items() if k != "asof"}:
        OUT.write_text(json.dumps(out, indent=1) + "\n")
    print("outfits_fit:", json.dumps({k: out.get(k) for k in ("n", "n_visitors", "target", "shipped", "thresh", "cv", "types")}))
