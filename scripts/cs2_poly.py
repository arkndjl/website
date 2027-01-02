#!/usr/bin/env python3
# Copyright (c) 2025-2026 Noah Dengler. All rights reserved. See LICENSE.
"""Polymarket CS2 prices as an input to the Counter-Strike match chance (data only, never a betting venue).

    python3 scripts/cs2_poly.py --fit    # backtest + weights -> data/cs2_poly.json (pulls ~12k price histories, cached)
    python3 scripts/cs2_poly.py          # live: today's open Polymarket CS2 moneylines (what cs2_model.build() reads)

Polymarket lists most pro and tier-2 CS2 series (series_id 10310 on gamma-api, Sep 2025 on; earlier ones under the
counter-strike / cs2 tags). The price an hour before
the start, against the chance the site serves on series after its weights were fit (Jul 2025 to Nov 10 2026): the price
carries what the model lacks (stand-ins, roster news). The blend is a logistic on logit(model) and the price's gap from
it, weights by tier, fit on the first half of the joined series in time and scored on the second half (paired, clustered
by day); a tier whose blend misses the ship bar gets no weights. Rerun after a change to the series chance (the weights
follow the chance they were fit on; `on` holds its settings and cs2_sig.py checks them).

Endpoints (public, no key): gamma-api.polymarket.com/events (listing, outcomes, token ids, gameStartTime),
data-api.polymarket.com/v2/prices-history (the clob address was retired by Jan 2 2027 and answers with an error; asOf
returns the last price known by a time, on a 3-hour grid once a match is some months old). Thin books spike to .5 or 0/1 when empty,
so prices outside .02-.98 are dropped.
"""
import datetime as dt
import gzip
import json
import math
import subprocess
import sys
import time
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(Path(__file__).resolve().parent))
from cs2_data import key  # noqa: E402

OUT = ROOT / "data" / "cs2_poly.json"
CACHE = ROOT / "scripts" / ".cache" / "cs2_poly"
GAMMA = "https://gamma-api.polymarket.com/events"
HISTORY = "https://data-api.polymarket.com/v2/prices-history"
SERIES = "10310"
TAGS = ("counter-strike", "cs2")       # listings before the CS2 series existed
LEAD = 3600                            # the price an hour before the start


def get(u, tries=4):
    for k in range(tries):
        try:
            # --compressed: Polymarket serves /events pages above 50 rows gzip only
            r = subprocess.run(["curl", "-sS", "--compressed", "-m", "30", u], capture_output=True, text=True, timeout=40)
            return json.loads(r.stdout)
        except (ValueError, subprocess.TimeoutExpired):
            time.sleep(2 * (k + 1))
    return None


def before(tok, ts):
    """[[unix, price]] of a token as it stood at ts (one point, [] = never traded); a failed call raises, never reads as no price"""
    d = get(f"{HISTORY}?token_id={tok}&asOf={int(ts)}")
    if d is None or "data" not in d:
        raise RuntimeError(f"Polymarket price history: {d}")
    return [[x["timestamp"], float(x["price"])] for x in d["data"]
            if x["timestamp"] <= ts and (x["resolution_seconds"] or 0.005 < float(x["price"]) < 0.995)]  # 0 = a single tick, at .0 / 1. the settled price


def moneylines(events):
    """the series moneyline of each event: [{ev, a, b, t0, tok, res}] (a = the first outcome; tok prices a)"""
    out = []
    for e in events:
        for m in e.get("markets", []):
            st, q = m.get("gameStartTime"), m.get("question") or ""
            if not st or not m.get("clobTokenIds"):
                continue
            smt = m.get("sportsMarketType")
            if smt and smt != "moneyline":
                continue
            if not smt and (" vs" not in q or any(w in q.lower() for w in ("map ", "o/u", "total", "handicap"))):
                continue
            outs = json.loads(m["outcomes"])
            if len(outs) != 2 or outs[0] in ("Yes", "No", "Over", "Under"):
                continue
            t0 = int(dt.datetime.fromisoformat(st.replace("+00", "+00:00").replace("Z", "+00:00")).timestamp())
            out.append({"ev": e["id"], "a": outs[0], "b": outs[1], "t0": t0, "tok": json.loads(m["clobTokenIds"])[0],
                        "res": json.loads(m.get("outcomePrices") or "[]"), "bid": m.get("bestBid"), "ask": m.get("bestAsk"),
                        "open": bool(m.get("acceptingOrders"))})
    return out


def listing(q, start, end, step=7):
    seen, out, d0 = set(), [], start
    while d0 < end:
        d1 = d0 + dt.timedelta(days=step)
        off = 0
        while True:
            d = get(f"{GAMMA}?{q}&limit=100&offset={off}&end_date_min={d0}T00:00:00Z&end_date_max={d1}T00:00:00Z")
            if not d:
                break
            out += [e for e in d if e["id"] not in seen]
            seen.update(e["id"] for e in d)
            off += 100
            if len(d) < 100:
                break
        d0 = d1
    return out


def live():
    """open CS2 moneylines starting in the next 3 days: [{a, b, ka, kb, t0, pa}] with pa = Polymarket's chance for a
    (mid of the best bid and ask when the spread is .10 or less)"""
    now = dt.datetime.now(dt.timezone.utc)
    ev = []
    for off in range(0, 1000, 100):
        d = get(f"{GAMMA}?series_id={SERIES}&closed=false&limit=100&offset={off}"
                f"&end_date_min={now:%Y-%m-%dT%H:%M:%SZ}&end_date_max={now + dt.timedelta(days=4):%Y-%m-%dT%H:%M:%SZ}")
        if not d:
            break
        ev += d
        if len(d) < 100:
            break
    out = []
    for m in moneylines(ev):
        if not m["open"] or m["t0"] < now.timestamp() or m["bid"] is None or m["ask"] is None:
            continue
        bid, ask = float(m["bid"]), float(m["ask"])
        if ask - bid > 0.10:
            continue
        pa = (bid + ask) / 2
        if 0.02 < pa < 0.98:
            out.append({"a": m["a"], "b": m["b"], "ka": key(m["a"]), "kb": key(m["b"]), "t0": m["t0"], "pa": round(pa, 4)})
    return out


def blend(q, p, top, fit=None):
    """our chance q with Polymarket's p (both for the same team), tier weights from data/cs2_poly.json"""
    fit = fit if fit is not None else (json.loads(OUT.read_text()) if OUT.exists() else {})
    w = (fit.get("weights") or {}).get("top" if top else "rest")
    if not w or p is None or not 0.02 < p < 0.98:
        return q
    lg = lambda x: math.log(x / (1 - x))  # noqa: E731
    z = w[0] * lg(q) + w[1] * (lg(p) - lg(q))
    return 1 / (1 + math.exp(-z))


def fit():
    import numpy as np
    import cs2_bo3
    import cs2_model as M
    import cs2_players as P
    import cs2_sig
    CACHE.mkdir(parents=True, exist_ok=True)
    lp = CACHE / "listing.json.gz"
    if lp.exists():
        ev = json.load(gzip.open(lp))
    else:
        today = dt.date.today()
        ev = listing(f"series_id={SERIES}&closed=true", dt.date(2025, 8, 1), today)
        for t in TAGS:
            ev += listing(f"tag_slug={t}&closed=true", dt.date(2024, 8, 1), dt.date(2025, 11, 1))
        json.dump(ev, gzip.open(lp, "wt"))
    ml = {m["tok"]: m for m in moneylines(ev) if m["res"] in (["1", "0"], ["0", "1"])}
    # the chance the site serves (player Elo, VRS points, team map rating, ARKRWA, round share) at its tune-window weights. Until
    # Jan 2 2027 this read the three-term chance of October, and the stored weights were fit on a chance no page showed
    H = json.load(gzip.open(M.HIST))
    series = [r for r in H["series"] if r[6] == "vrs" and r[0] <= P.LOCK]
    bo3 = cs2_bo3.Bo3()
    rows, _ = M.replay(series, M.Vrs(H["vrs"]), json.loads(M.FIT.read_text())["params"], bo3=bo3)
    he = [r for r in rows if M.HELD[0] <= r["d"] <= P.LOCK]
    snaps, wt = P.Live(bo3), json.loads(P.FIT.read_text())["game"]["w"]
    q = []
    for r in he:
        f = [r["x"], r["v"], r["t"], *snaps.terms(r["r"][4], r["a"], r["r"][5], r["b"], r["d"])]
        q.append(1 / (1 + math.exp(-sum(a * b for a, b in zip(wt["top" if r["top"] else "rest"], f)))))
    snaps.snaps.save()
    idx = defaultdict(list)
    for r, x in zip(he, q):
        idx[(r["d"], r["a"], r["b"])].append((r, float(x)))

    def match(m):
        """(row and our chance, the price's side) of a listed moneyline, or None"""
        ka, kb = key(m["a"]), key(m["b"])
        d0 = dt.datetime.fromtimestamp(m["t0"], dt.timezone.utc).date()
        for dd in (0, -1, 1, 2):
            d = (d0 + dt.timedelta(days=dd)).isoformat()
            if idx.get((d, ka, kb)):
                return idx[(d, ka, kb)][0], 1
            if idx.get((d, kb, ka)):
                return idx[(d, kb, ka)][0], -1
        return None

    hits = {t: x for t, x in ((t, match(m)) for t, m in ml.items()) if x}
    hp = CACHE / "asof.jsonl"
    have = {}
    if hp.exists():
        for line in open(hp):
            r = json.loads(line)
            have[r["tok"]] = r["h"]
    todo = [t for t in hits if t not in have]
    print(f"{len(ml)} moneylines, {len(hits)} on our rows, {len(todo)} prices to pull", flush=True)
    with open(hp, "a") as f, ThreadPoolExecutor(8) as ex:
        for t, h in zip(todo, ex.map(lambda t: before(t, ml[t]["t0"] - LEAD), todo)):
            have[t] = h
            f.write(json.dumps({"tok": t, "h": h}) + "\n")
    J, seen = [], set()
    for t, ((r, qa), side) in hits.items():
        v = have.get(t)
        if not v or not 0.02 < v[-1][1] < 0.98 or ml[t]["ev"] in seen:
            continue
        seen.add(ml[t]["ev"])
        pa = v[-1][1] if side == 1 else 1 - v[-1][1]
        J.append({"d": r["d"], "s": r["s"], "q": qa, "p": pa, "top": bool(r["top"])})
    J.sort(key=lambda r: r["d"])
    h = len(J) // 2
    lg = lambda x: math.log(x / (1 - x))  # noqa: E731
    ll = lambda p, s: -(s * math.log(p) + (1 - s) * math.log(1 - p))  # noqa: E731

    def fitlog(X, y):
        w = np.zeros(X.shape[1])
        for _ in range(50):
            z = 1 / (1 + np.exp(-X @ w))
            w -= np.linalg.solve(X.T @ (X * (z * (1 - z))[:, None]) + 1e-6 * np.eye(X.shape[1]), X.T @ (z - y))
        return w

    def tclust(d, rs):
        g = defaultdict(float)
        for r, x in zip(rs, d):
            g[r["d"]] += x
        g = np.array(list(g.values()))
        return round(float(d.mean() / (g.std(ddof=1) * math.sqrt(len(g)) / len(d))), 2)

    X = lambda rs: np.array([[lg(r["q"]), lg(r["p"]) - lg(r["q"])] for r in rs])  # noqa: E731
    X1 = lambda rs: np.array([[lg(r["q"])] for r in rs])  # noqa: E731
    out = {"asof": dt.date.today().isoformat(), "n": len(J), "split": [J[0]["d"], J[h]["d"], J[-1]["d"]],
           "lead": "price 1 hour before the start", "on": cs2_sig.on(True, True), "tiers": {}, "weights": {}, "weightsTune": {}}
    bar = json.loads((ROOT / "data" / "gate_bar_research.json").read_text())["bar"]["t"]
    for tier, sel in (("top", lambda r: r["top"]), ("rest", lambda r: not r["top"])):
        tr = [r for r in J[:h] if sel(r)]
        te = [r for r in J[h:] if sel(r)]
        if len(tr) < 100 or len(te) < 100:
            continue
        y = lambda rs: np.array([r["s"] for r in rs])  # noqa: E731
        w = fitlog(X(tr), y(tr))
        w1 = fitlog(X1(tr), y(tr))
        zb = 1 / (1 + np.exp(-X(te) @ w))
        z1 = 1 / (1 + np.exp(-X1(te) @ w1))
        lb = np.array([ll(a, b) for a, b in zip(zb, y(te))])
        l1 = np.array([ll(a, b) for a, b in zip(z1, y(te))])
        lq = np.array([ll(r["q"], r["s"]) for r in te])
        lpm = np.array([ll(r["p"], r["s"]) for r in te])
        out["tiers"][tier] = {"nTune": len(tr), "nHeld": len(te), "llModel": round(float(lq.mean()), 4), "llRecal": round(float(l1.mean()), 4),
                              "llPoly": round(float(lpm.mean()), 4), "llBlend": round(float(lb.mean()), 4),
                              "blendVsModel": round(float((lb - l1).mean()), 4), "t": tclust(lb - l1, te),
                              "modelVsPoly": round(float((lq - lpm).mean()), 4), "tModelVsPoly": tclust(lq - lpm, te)}
        out["weightsTune"][tier] = [round(float(x), 3) for x in w]
        # live weights on every joined series, kept only when the held-out blend beat the recalibrated model (the ship bar)
        if out["tiers"][tier]["t"] <= -bar:
            wa = fitlog(X([r for r in J if sel(r)]), y([r for r in J if sel(r)]))
            out["weights"][tier] = [round(float(x), 3) for x in wa]
        print(tier, out["tiers"][tier])
    OUT.write_text(json.dumps(out, indent=1) + "\n")
    print("weights", out["weights"])


if __name__ == "__main__":
    if "--fit" in sys.argv:
        fit()
    else:
        print(json.dumps(live(), indent=1))
