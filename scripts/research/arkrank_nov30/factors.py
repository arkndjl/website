#!/usr/bin/env python3
# Copyright (c) 2025-2026 Noah Dengler. All rights reserved. See LICENSE.
"""ARKRANK world, round 2 (Nov 30 2026, Noah): does the world ladder order teams better with prize money, head to head
results (a team Elo), regional adjustments, tournament wins and league placements beside what it already reads, and
how long may a five sit idle before it leaves the ladder.

    python3 scripts/research/arkrank_nov30/factors.py     # ~6 min -> data/arkrank_factors.json

Pre-registered before any held number was read.
  The ladder has two halves, so each idea is tried on each half that has the data for it.
  PRO half (ARK Ranking's pool): rows = every Valve-listed series, the shipped replay (cs2_model.replay, data/cs2_fit.json
    params), base = the shipped three-term logistic (player Elo gap with region offsets, VRS points gap, team map
    logit), fit by tier (two VRS top-50 teams / the rest) on TUNE Aug 2024 - Jun 2025, scored on HELD Jul 2025 on (the
    model's own split). A candidate adds one term, the difference of a team feature read before the series:
      prize    log10(1 + prize money in Valve's ledger over the trailing window); window 182 / 365 days or Valve's
               linear decay over 180, picked on TUNE
      cashes   sqrt(paid placements in the ledger, trailing 365 days) (league and event placements)
      telo     a team Elo by team name on series results (the head to head system); K 16 / 32 / 64 picked on TUNE
      h2h      the two teams' own meetings: net series wins over the trailing 365 days, capped at 3
      titles   S-tier events won over the trailing 365 days (bo3.gg catalog: the winner of the event's last match)
      region   one constant a region (Americas, Asia against Europe) on top of the rating's own region offsets
  ESEA half (ESEA fives): rows = every played league match, the shipped rating (esea_rate.rate, data/esea_rate_fit.json),
    base = a one-term logistic on its rating gap, TUNE seasons 54-55, HELD 56 on (the rating's own split). Candidates:
      telo     a team Elo by team id carried over seasons (the rating has a team term that starts new each season)
      h2h      net wins in the two teams' earlier meetings, capped at 3
      place    last season's regular-season win share minus .5 (league placement; ESEA pays by placement, so this
               is the prize term too: the file carries no dollar amounts)
      playoff  playoff series won last season, capped at 5
      title    won its division's playoff final last season
      region   none to try: NA and EU never meet in ESEA; each region's levels and its offset are already fit
  GATE, each half: the term lowers HELD log loss with t by month <= -2, and its one-sided p clears Holm over that
    half's family (6 pro, 5 ESEA) at .05; pro also needs top-50 pairs no worse than +.0005. A term that passes enters
    the half's rating and so the ladder; the rest go to data/retests.json with what they scored.
  IDLE: a five leaves the ladder after g idle days, g = the smallest of 60 / 90 / 120 / 150 / 180 / 240 / 365 at
    which fewer than half of the fives idle that long come back inside the next 180 days with three of the same five
    (pro: Valve and bo3.gg series; ESEA: league matches, so the gap between seasons counts). Picked on idle spells that
    began before Jul 2025 (ESEA: before season 56), reported again on the later spells; if the later share is back over
    .6 at the picked g the pick fails and the live rule stays (120 days pro, this season ESEA). Spells with less than
    180 days of data after g are left out.
"""
import datetime as dt
import gzip
import json
import math
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import cs2_bo3  # noqa: E402
import cs2_model as M  # noqa: E402
import esea_rate as X  # noqa: E402
from cs2_data import key  # noqa: E402
import world as W  # noqa: E402

OUT = ROOT / "data" / "arkrank_factors.json"
GS = (60, 90, 120, 150, 180, 240, 365)
BACK = 180


def od(d):
    return dt.date.fromisoformat(d).toordinal()


def tmo(dl, months):
    mo = defaultdict(list)
    for x, m in zip(dl, months):
        mo[m].append(x)
    v = np.array([np.mean(z) for _, z in sorted(mo.items())])
    t = float(v.mean() / (v.std(ddof=1) / math.sqrt(len(v)))) if len(v) > 2 else 0.0
    return t, int((v < 0).sum()), len(v)


def pone(t, n):
    """One-sided p of a t (lower is better) with n - 1 df, by the normal for n > 30 else Student's t (series)."""
    from math import erf
    if n > 30:
        return .5 * (1 + erf(t / math.sqrt(2)))
    # Student t cdf by numeric integration
    df = n - 1
    xs = np.linspace(-40, t, 20001)
    c = math.gamma((df + 1) / 2) / (math.sqrt(df * math.pi) * math.gamma(df / 2))
    return float(np.sum((lambda f: (f[1:] + f[:-1]) / 2 * np.diff(xs))(c * (1 + xs * xs / df) ** (-(df + 1) / 2))))


def holm(res, alpha=.05):
    ks = sorted(res, key=lambda k: res[k]["p"])
    ok = True
    for i, k in enumerate(ks):
        ok = ok and res[k]["p"] <= alpha / (len(ks) - i)
        res[k]["holm"] = bool(ok)


def judge(base_cols, feat, y, groups, months, tr, he, extra=None):
    """Fit base and base + feat by group on tr, score on he. -> dict."""
    q0, q1 = np.zeros(len(y)), np.zeros(len(y))
    wts = {}
    for g in sorted(set(groups)):
        a = (groups == g) & tr
        b = groups == g
        w0 = M.fitlog(base_cols[a], y[a])
        Z = np.column_stack([base_cols, feat])
        w1 = M.fitlog(Z[a], y[a])
        q0[b] = 1 / (1 + np.exp(-base_cols[b] @ w0))
        q1[b] = 1 / (1 + np.exp(-Z[b] @ w1))
        wts[str(g)] = [round(float(z), 4) for z in w1]
    dl = M.ll(q1, y) - M.ll(q0, y)
    t, neg, n = tmo(dl[he], months[he])
    r = {"tune": round(float(dl[tr].mean()), 5), "held": round(float(dl[he].mean()), 5), "t": round(t, 2),
         "months": [neg, n], "p": pone(t, n), "w": wts, "n": int(he.sum())}
    if extra is not None:
        r["top"] = round(float(dl[he & extra].mean()), 5)
    return r, q0, q1


# ---------------------------------------------------------------------------------------------------- pro half
def pro():
    H = json.load(gzip.open(M.HIST))
    series = [r for r in H["series"] if r[6] == "vrs"]
    vrs = M.Vrs(H["vrs"])
    p = dict(json.loads(M.FIT.read_text())["params"])
    bo3 = cs2_bo3.Bo3()
    allr, st = M.replay(series, vrs, dict(p, xrows=True), bo3=bo3)
    rows = [r for r in allr if r["d"] >= M.TUNE[0]]
    y = np.array([r["s"] for r in rows], float)
    d = np.array([r["d"] for r in rows])
    tr, he = (d >= M.TUNE[0]) & (d <= M.TUNE[1]), d >= M.HELD[0]
    months = np.array([r["d"][:7] for r in rows])
    grp = np.array([1 if r["top"] else 0 for r in rows])
    B = M.cols(rows, "blend")
    top = grp == 1
    L = json.load(gzip.open(ROOT / "scripts" / "data" / "cs2_prizes.json.gz"))
    led = defaultdict(list)
    for tk, dd, v in L["prizes"]:
        led[tk].append((od(dd), v))

    def prize(k, D, kind):
        if kind == "lin180":
            return sum(v * max(0.0, 1 - (D - e) / 180) for e, v in led.get(k, ()) if e < D)
        return sum(v for e, v in led.get(k, ()) if D - kind <= e < D)
    feats = {}
    for kind in (182, 365, "lin180"):
        feats[f"prize:{kind}"] = np.array([math.log10(1 + prize(r["a"], od(r["d"]), kind))
                                            - math.log10(1 + prize(r["b"], od(r["d"]), kind)) for r in rows])
    feats["cashes"] = np.array([math.sqrt(sum(1 for e, _ in led.get(r["a"], ()) if od(r["d"]) - 365 <= e < od(r["d"])))
                                - math.sqrt(sum(1 for e, _ in led.get(r["b"], ()) if od(r["d"]) - 365 <= e < od(r["d"])))
                                for r in rows])
    # team Elo and head to head, over every Valve series from the start (warm before TUNE)
    idx = {id(r["r"]): i for i, r in enumerate(rows)}
    for K in (16, 32, 64):
        te, f = defaultdict(float), np.zeros(len(rows))
        for r in allr:
            a, b = r["a"], r["b"]
            if id(r["r"]) in idx:
                f[idx[id(r["r"])]] = (te[a] - te[b]) / 400
            e = 1 / (1 + 10 ** (-(te[a] - te[b]) / 400))
            te[a] += K * (r["s"] - e)
            te[b] -= K * (r["s"] - e)
        feats[f"telo:{K}"] = f
    meet, f = defaultdict(list), np.zeros(len(rows))
    for r in allr:
        a, b, D = r["a"], r["b"], od(r["d"])
        pk, sg = ((a, b), 1) if a < b else ((b, a), -1)
        if id(r["r"]) in idx:
            f[idx[id(r["r"])]] = sg * max(-3, min(3, sum(x for e, x in meet[pk] if D - 365 <= e < D)))
        meet[pk].append((D, sg * (1 if r["s"] == 1 else -1)))
    feats["h2h"] = f
    # S-tier titles: the winner of each event's last finished match
    ev = json.load(gzip.open(ROOT / "scripts" / "data" / "cs2_events.json.gz"))["events"]
    won = defaultdict(list)
    for e in ev.values():
        ms = [m for m in e["matches"] if m[12] == "finished" and m[8]]
        if len(ms) < 7:
            continue
        m = max(ms, key=lambda m: m[1])
        won[key(m[6] if m[8] == m[4] else m[7])].append(od(m[1][:10]))
    feats["titles"] = np.array([sum(1 for e in won.get(r["a"], ()) if od(r["d"]) - 365 <= e < od(r["d"]))
                                - sum(1 for e in won.get(r["b"], ()) if od(r["d"]) - 365 <= e < od(r["d"])) for r in rows], float)
    rg = lambda k, dd, name: 1.0 if vrs.region(k, dd) == name else 0.0  # noqa: E731
    feats["region"] = np.column_stack([[rg(r["a"], r["d"], n) - rg(r["b"], r["d"], n) for r in rows] for n in ("Americas", "Asia")])
    res, picks = {}, {}
    for fam in ("prize", "cashes", "telo", "h2h", "titles", "region"):
        opts = [k for k in feats if k.split(":")[0] == fam]
        best = min(opts, key=lambda k: judge(B, feats[k], y, grp, months, tr, he)[0]["tune"])
        r, _, _ = judge(B, feats[best], y, grp, months, tr, he, top)
        r["form"] = best
        res[fam] = r
        picks[fam] = best
        print("pro", fam, best, r["tune"], r["held"], r["t"], r["months"], "top", r["top"], flush=True)
    holm(res)
    for k, r in res.items():
        r["pass"] = bool(r["held"] < 0 and r["t"] <= -2 and r["holm"] and r["top"] <= .0005)
    # idle spells: every series a team played (Valve + lower-tier bo3.gg), by team key with its five
    ap = defaultdict(list)
    for r in allr:
        for k, ros in ((r["a"], r["r"][4]), (r["b"], r["r"][5])):
            ap[k].append((od(r["d"]), frozenset(ros or ())))
    for r in st.get("xrows") or []:
        for k in (r["a"], r["b"]):
            ap[k].append((od(r["d"]), frozenset()))
    end = max(x[0] for v in ap.values() for x in v)
    return {"n": int(he.sum()), "tune": list(M.TUNE), "held": M.HELD[0], "terms": res}, idle(ap, end, od("2025-07-01"))


def idle(ap, end, cut):
    """ap: team -> [(day, five)]. -> per g: share of fives idle g days that came back within BACK days with three of
    the same five (a five with no roster on file counts on the team alone), on spells starting before / after cut."""
    out = {}
    for g in GS:
        c = {"tune": [0, 0], "held": [0, 0]}
        for k, v in ap.items():
            v = sorted(v, key=lambda x: x[0])
            if len(v) < 5:
                continue
            for i, (D, five) in enumerate(v):
                nxt = v[i + 1][0] if i + 1 < len(v) else None
                if nxt is not None and nxt - D < g:
                    continue
                if D + g + BACK > end:
                    continue
                last5 = next((f for _, f in reversed(v[: i + 1]) if f), frozenset())
                back = 0
                for D2, f2 in v[i + 1:]:
                    if D2 > D + g + BACK:
                        break
                    if not last5 or not f2 or len(last5 & f2) >= 3:
                        back = 1
                        break
                s = c["tune" if D < cut else "held"]
                s[0] += back
                s[1] += 1
        out[str(g)] = {k: [v[0], v[1], round(v[0] / v[1], 3) if v[1] else None] for k, v in c.items()}
    pick = next((g for g in GS if out[str(g)]["tune"][2] is not None and out[str(g)]["tune"][2] < .5), None)
    ok = bool(pick and (out[str(pick)]["held"][2] is None or out[str(pick)]["held"][2] <= .6))
    return {"by": out, "pick": pick, "holds": ok}


# ---------------------------------------------------------------------------------------------------- ESEA half
def esea():
    E, D = W.load()
    fit = json.loads(X.FIT.read_text())
    p = X.P()
    ds = {tuple(k.split(" ", 1)): v for k, v in fit["gapsTune"].items()}
    out = X.rate(E, {}, None, None, p, ds)[0]
    ms = [m for m in sorted(E["matches"], key=lambda m: m.get("at") or 0)]
    rows = [o for o in out if not o["ff"]]
    y = np.array([o["w"] for o in rows])
    sea = np.array([o["season"] for o in rows])
    tr, he = (sea >= W.TUNE[0]) & (sea <= W.TUNE[1]), sea >= W.HELD0
    months = np.array([o["d"][:7] for o in rows])
    grp = np.zeros(len(rows), int)
    B = np.array([(o["sa"] - o["sb"]) / 400 * math.log(10) for o in rows])[:, None]
    # last season's record by team id
    reg, po, fin = defaultdict(lambda: [0, 0]), defaultdict(int), {}
    for m in ms:
        if m.get("winner") not in ("faction1", "faction2"):
            continue
        a, b = m["f1"].get("id"), m["f2"].get("id")
        w, l = (a, b) if m["winner"] == "faction1" else (b, a)
        s = m["season"]
        if m["stage"] == "Regular Season":
            reg[(w, s)][0] += 1
            reg[(w, s)][1] += 1
            reg[(l, s)][1] += 1
        elif m["stage"] in ("Playoffs", "Playoffs A"):
            po[(w, s)] += 1
            fin[(s, m["region"], m["div"], m["stage"])] = w
    champs = {(w, k[0]) for k, w in fin.items()}
    feats = {}

    def prev(fn):
        return np.array([fn(o["a"], o["season"] - 1) - fn(o["b"], o["season"] - 1) for o in rows], float)
    feats["place"] = prev(lambda t, s: (reg[(t, s)][0] / reg[(t, s)][1] - .5) if reg.get((t, s), [0, 0])[1] >= 5 else 0.0)
    feats["playoff"] = prev(lambda t, s: min(5, po.get((t, s), 0)))
    feats["title"] = prev(lambda t, s: 1.0 if (t, s) in champs else 0.0)
    pos = {(o["d"], o["a"], o["b"]): i for i, o in enumerate(rows)}
    for K in (16, 32, 64):
        te, f = defaultdict(float), np.zeros(len(rows))
        for o in out:
            a, b = o["a"], o["b"]
            if not o["ff"]:
                f[pos[(o["d"], a, b)]] = (te[a] - te[b]) / 400
            e = 1 / (1 + 10 ** (-(te[a] - te[b]) / 400))
            te[a] += K * (o["w"] - e)
            te[b] -= K * (o["w"] - e)
        feats[f"telo:{K}"] = f
    meet, f = defaultdict(int), np.zeros(len(rows))
    for o in out:
        a, b = o["a"], o["b"]
        pk, sg = ((a, b), 1) if a < b else ((b, a), -1)
        if not o["ff"]:
            f[pos[(o["d"], a, b)]] = sg * max(-3, min(3, meet[pk]))
        meet[pk] += sg * (1 if o["w"] == 1 else -1)
    feats["h2h"] = f
    res = {}
    for fam in ("telo", "h2h", "place", "playoff", "title"):
        opts = [k for k in feats if k.split(":")[0] == fam]
        best = min(opts, key=lambda k: judge(B, feats[k], y, grp, months, tr, he)[0]["tune"])
        r, _, _ = judge(B, feats[best], y, grp, months, tr, he)
        r["form"] = best
        res[fam] = r
        print("esea", fam, best, r["tune"], r["held"], r["t"], r["months"], flush=True)
    holm(res)
    for k, r in res.items():
        r["pass"] = bool(r["held"] < 0 and r["t"] <= -2 and r["holm"])
    ap = defaultdict(list)
    first56 = None
    for m in ms:
        if not m.get("at"):
            continue
        D_ = dt.datetime.fromtimestamp(m["at"], dt.timezone.utc).date().toordinal()
        if m["season"] == W.HELD0 and first56 is None:
            first56 = D_
        for f_ in ("f1", "f2"):
            if m[f_].get("id") and m[f_]["id"] != "bye" and len(m[f_]["roster"]) >= 4:
                ap[m[f_]["id"]].append((D_, frozenset(x[0] for x in m[f_]["roster"])))
    end = max(x[0] for v in ap.values() for x in v)
    return {"n": int(he.sum()), "tune": list(W.TUNE), "held": W.HELD0, "terms": res}, idle(ap, end, first56)


def main():
    pr, pi = pro()
    es, ei = esea()
    res = {"asof": dt.date.today().isoformat(), "pro": pr, "esea": es, "idle": {"pro": pi, "esea": ei, "back": BACK}}
    w = es["terms"]["playoff"]["w"]["0"]
    res["ship"] = {"h2h": bool(pr["terms"]["h2h"]["pass"]), "playoff": bool(es["terms"]["playoff"]["pass"]),
                   "playoffElo": round(w[1] / w[0] * 400 / math.log(10), 1),
                   "failed": {h: sorted(k for k, r in res[h]["terms"].items() if not r["pass"]) for h in ("pro", "esea")}}
    OUT.write_text(json.dumps(res, indent=1) + "\n")
    for h in ("pro", "esea"):
        print(h, "idle", res["idle"][h]["pick"], res["idle"][h]["holds"],
              {g: (v["tune"][2], v["held"][2]) for g, v in res["idle"][h]["by"].items()})
        print(h, "pass", [k for k, r in res[h]["terms"].items() if r["pass"]])


if __name__ == "__main__":
    main()
