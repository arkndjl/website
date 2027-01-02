#!/usr/bin/env python3
# Copyright (c) 2025-2026 Noah Dengler. All rights reserved. See LICENSE.
"""Counter-Strike ratings, ARK Ranking and match chances (the COUNTER-STRIKE ARKBOARD), from scripts/cs2_data.py.

    python3 scripts/cs2_model.py --fit   # backtest: tune Aug 2024 - Jun 2025, held out Jul 2025 on -> data/cs2_fit.json
    python3 scripts/cs2_model.py         # build data/cs2.json (ARK Ranking, matches, results, model card)

The rating (scored against Valve's VRS points and a team-name Elo, out of sample):
  - Player Elo. Every player carries a rating from team to team; a roster's strength is the mean of its five. A new
    player's K starts at Kmax and falls toward Kmin over ~n0 series. A series that joins a bo3.gg match
    (scripts/cs2_bo3.py) updates once per map on round share (x kmap of K each), so 13-3 counts more than 13-11:
    held out .5903 -> .5673 on its own (Oct 28 2026). Players first seen after the burn-in start at
    mu_new (most new names are tier-2 and below), and every player starts from Valve's 2022-23 sample season
    (data/matchdata_sample_20230829.json in Valve's repo, played forward with the same rules).
  - Region offsets (Europe / Americas / Asia, Valve's regions), moved only by inter-region series.
  - Team map rating (cs2_bo3.TeamMaps): bo3.gg team Elo on every map since Jun 2020, round share, team x map offsets,
    series chance through a greedy veto; a third logit term (0 when a series has no bo3 match): .5673 -> .5593.
  - Match chance: logistic on the rating gap plus Valve's VRS points gap (the snapshot before the day) plus the team
    map logit, weights fit separately for series between two VRS top-50 teams and the rest.
  - Polymarket (scripts/cs2_poly.py, data/cs2_poly.json): where it lists a series its price an hour before the start is
    blended in, weights by tier (held out Jan 2 2027, by day: .5727 to .5632 outside the VRS top 50, t -5.05; .6530 to
    .6480 between two top-50 teams, t -3.11). The Thunderpick archive's chances (tp) stay model-only: that picks test was pre-registered on them.
FAILED (weight 0, numbers in data/cs2_fit.json): team-name Elo beside player Elo, roster continuity, inactivity decay,
Bo1/Bo3/Bo5 slopes (tested on the 2022-23 sample, the only history with maps), Kalman player ratings.
Over-confidence in some months (Sep 2025, Jan 2026, Sep-Oct 2026; scripts/cs2_calib_research.py): real, not Valve's
late-listed series (series listed within 45 days score slope .98 held out); the player Elo term loses about a third of
its weight in those months. FAILED, by month: days-since-last-series x logit (all t -4.2 but top 50 -0.7), trailing
90/180-day temperature (all or top 50 only), weights refit each month on all rows so far.
Second family (top-50 aimed): player Elo x staleness (all -5.0, top 50 -1.7), one pooled staleness coefficient (-5.6 /
-1.65), staleness of established players only (-2.8 / -0.8): all FAIL the top-50 gate. Lead: retest as top-50 data grows.
Nov 13 2026 (scripts/cs2_nov13_research.py, pre-registered in research/cs2_nov13_prereg.md, Holm over 8): round share
adjusted for side and buy matchup from bo3.gg round rows (scripts/cs2_rounds.py), Valve's VRS factors as separate
terms, new-player start from teammates, event-tier K, Bo1/Bo5 slopes, experience shrink and a boosted-tree stack all
FAIL (best: the stack, t by month -2.5, p .011). Shipped from it: maps not played to the end are skipped (valid), the
player rating's teammate prior (scripts/cs2_players.py), and Thunderpick's price blended into the shown series chance.
Map chances on the map-win scale (Nov 2 2026, scripts/cs2_scale_research.py): TeamMaps' round-share logit is ~2.4x too
flat as a map-win chance, but rescaling it before the veto / Bo3 maths moves held log loss -.00004 (t -1.0, 8/17 months):
the blend weight absorbs the scale. Kept as is.
Lower-tier matches (Nov 23 2026, scripts/cs2_lowtier_research.py): bo3.gg tier B/C/D matches that join no Valve series
(8.4k since 2024, fives from the map stats) update the player Elo at K x kx .5, never scored. Held out with the ARKRWA term
.5522 -> .5459 (t by month -4.2, 14/17 months), top 50 even (+.0004). Liquipedia was not used: robots.txt bars
/counterstrike/api.php for every agent and LiquipediaDB is Enterprise-only.
The map pool and veto chances use c fit on Polymarket Map 1 prices instead (data/cs2_map_scale.json, c 1.82),
which held out beat the outcome fit's 2.43 on Map 1 results (t -2.51 by day).
Settings retune (Nov 23 2026, scripts/cs2_ark_loop.py, weekly): monthly walk-forward pick vs the shipped settings, each
sealed month scored once; passed look 1 (-.0016, t by month -3.5, 13/16, top 50 -2.0, slope .97): Kmin 144 -> 180.
"""
import bisect
import datetime as dt
import gzip
import json
import math
import sys
import time
import urllib.request
from collections import defaultdict
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from cs2_data import UA, VRS, key, nation  # noqa: E402
import cs2_bo3  # noqa: E402
import cs2_poly  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
HIST = ROOT / "scripts" / "data" / "cs2_history.json.gz"
FIT = ROOT / "data" / "cs2_fit.json"
OUT = ROOT / "data" / "cs2.json"
LOGOS = ROOT / "static" / "img" / "cs2"
SAMPLE = VRS / "data" / "matchdata_sample_20230829.json"
TUNE = ("2024-08-07", "2025-06-30")
HELD = ("2025-07-01", "2026-11-10")   # Nov 11 2026 on is the lockbox year: not read here
BURN = "2024-03-15"
TOP = 50
ARK_N = 300  # ARK Ranking depth (was 100 before the lower-tier teams joined the pool, Nov 23 2026)
# rebrands: the new name plays on the old name's five until the new key has a roster of its own in the data
# (ratings follow the players; the new name keeps its display name and logo). Betting sponsors lost their names at
# the Singapore Major (Nov 2026): BC.Game -> GOSH, BetBoom -> BB, 1win -> THEONE. Unlisted rebrands are caught by
# roster overlap (rated() in build: SHARED+ of the five in common with a team that has a VRS standing).
RENAMED = {"gosh": "bcgame", "bb": "betboom", "theone": "1win"}
SHARED = 3
DEF = {"K": 480, "Kmin": 144, "n0": 100, "mu_new": -100, "Kr": 8, "warm": 1.0, "kmap": 0.6, "span": 0.4,
       "valid": 1,  # valid: only maps played to the end (13+ rounds) update on round share (forfeits are listed 1-0)
       "kx": 0.5, "xt": "bcd"}  # lower-tier bo3.gg matches with no Valve series update the players at K x kx (Nov 23)
OLD = {"K": 160, "Kmin": 32, "n0": 100, "mu_new": -100, "Kr": 8, "warm": 1.0}  # the Oct 26 series-level model


def day(d):
    return dt.date.fromisoformat(d).toordinal()


def kfac(p, n):
    return p["Kmin"] + (p["K"] - p["Kmin"]) * math.exp(-n / p["n0"])


def warm_start(p):
    """Where a player starts: Valve's 2022-23 sample season played forward (nicks join the live rosters; centred on its mean),
    else his ESEA rating on the pro scale (scripts/cs2_start.py, Dec 21 2026) while the setting `start` is on."""
    es = {}
    if p.get("start"):
        es = {q: v[0] for q, v in json.loads((ROOT / "data" / "cs2_start.json").read_text())["by"].items()}
    return {**es, **sample_start(p)}


def sample_start(p):
    if not p.get("warm"):
        return {}
    if not SAMPLE.exists():   # the board shifts about 60 Elo without it: a runner that lost Valve's repo says so
        print(f"cs2: {SAMPLE.name} is missing, every player starts at {p['mu_new']}", file=sys.stderr)
        return {}
    d = json.load(open(SAMPLE))
    pl, pn = {}, defaultdict(int)
    for m in sorted(d["matches"], key=lambda m: m["matchStartTime"]):
        ra = [x["nick"] for x in m["team1Players"]]
        rb = [x["nick"] for x in m["team2Players"]]
        if len(ra) < 3 or len(rb) < 3:
            continue
        xa = sum(pl.get(q, p["mu_new"]) for q in ra) / len(ra)
        xb = sum(pl.get(q, p["mu_new"]) for q in rb) / len(rb)
        e = 1 / (1 + 10 ** (-(xa - xb) / 400))
        s = 1 if m["winningTeam"] == 1 else 0
        for ros, sg in ((ra, 1), (rb, -1)):
            for q in ros:
                pl[q] = pl.get(q, p["mu_new"]) + sg * kfac(p, pn[q]) * (s - e)
                pn[q] += 1
    mean = sum(pl.values()) / len(pl)
    return {q: (v - mean) * p["warm"] for q, v in pl.items()}


class Vrs:
    def __init__(self, vrs):
        self.dates = sorted(vrs)
        self.tab = {d: {} for d in self.dates}
        self.reg = defaultdict(dict)
        for d in self.dates:
            for rk, n, pts, ros, rg in vrs[d]:
                self.tab[d].setdefault(key(n), (rk, pts, n, ros))
                if rg:
                    self.reg[key(n)][d] = rg

    def before(self, date):
        i = bisect.bisect_left(self.dates, date) - 1
        return self.dates[i] if i >= 0 else None

    def get(self, k, date):
        v = self.before(date)
        return self.tab[v].get(k) if v else None

    def region(self, k, date):
        m = self.reg.get(k)
        if not m:
            return None
        v = self.before(date) or self.dates[0]
        ds = [x for x in m if x <= v]
        return m[max(ds)] if ds else m[min(m)]


def repeats_dropped(series):
    """Indices of the series to keep: Valve's detail pages list one series several times under other team names (same
    day, same two fives, 98.4% the same winner; 9,624 of 37,399 rows, Nov 24 2026). The replay rated each copy after
    the first had updated the players, which leaked results into the backtest (held ll .5538 with the copies, .6134 on
    first rows only; scripts/research/metric_audit_nov24/cs2/team.py). The first row of each (date, five, five) stays."""
    seen, keep = set(), []
    for j, r in enumerate(series):
        ra, rb = r[4] or [], r[5] or []
        if len(ra) == 5 and len(rb) == 5:
            k = (r[0][:10], frozenset((frozenset(ra), frozenset(rb))))
            if k in seen:
                continue
            seen.add(k)
        keep.append(j)
    return keep


def replay(series, vrs, p, ignore_warm=False, bo3=None, snaps=None, show=None):
    """Play every series forward. -> (rows: one per series with the pre-series gap, state at the end).
    With bo3 (cs2_bo3.Bo3): a series that joins a bo3.gg match updates the players once per map on round share (K x
    kmap each), and each row carries t, the bo3 team map rating's series logit through the veto (0 if not joined).
    show: an ISO date; the S and A-tier bo3.gg matches from that day on that join no Valve series (not listed by
    Valve yet, mostly) come back in state["shown"] with their gaps before the match. They never touch a rating (retest
    cs2_between_snapshots): the results table, the form and the records read them.
    snaps: ISO dates; the state before the first series on or after each is kept in state["snaps"] (cs2_events)."""
    warm = {} if ignore_warm else warm_start(p)
    tview, tm, shown, nshown = {}, None, [], 0
    keep = repeats_dropped(series)
    series = [series[j] for j in keep]
    orig = list(range(len(series)))  # combined index -> index in `series` (None: a bo3.gg-only lower-tier match)
    if bo3 is not None and p.get("kx"):
        bo3.join(series)
        ext = cs2_bo3.lowtier(bo3, series, set(p.get("xt", "bcd")))
        bo3.alias = {}  # the combined join learns its own aliases from scratch (join() starts from the current ones)
        comb = sorted([(r[0], 0, i, r) for i, r in enumerate(series)] + [(r[0], 1, None, r) for r in ext],
                      key=lambda z: z[:2])  # Valve rows first within a day
        orig = [z[2] for z in comb]
        series = [z[3] for z in comb]
    if bo3 is not None:
        bo3.valid_only = bool(p.get("valid"))
        joined = bo3.join(series)
        ask = defaultdict(list)
        for i, m in joined.items():
            ask[m[0]].append(i)
        for m, r in cs2_bo3.lowtier(bo3, series, {"s", "a"}, since=show, ids=True) if show else ():
            shown.append({"m": m, "r": r, "d": r[0], "a": bo3.k(m[2]), "b": bo3.k(m[3])})
            ask[m[0]].append(("show", m[0]))
        shown.sort(key=lambda x: x["m"][1])
        tm = cs2_bo3.TeamMaps(bo3, p.get("tm") or cs2_bo3.TM)
        tview = tm.play(ask=ask)
    orig = [keep[o] if o is not None else None for o in orig]  # back to the caller's index (repeats dropped)
    pl, pn, lastros, roff, team = {}, defaultdict(int), {}, defaultdict(float), {}
    hist = defaultdict(list)  # team key -> [(date, rating after)]
    rows, xrows = [], ([] if p.get("xrows") else None)
    want, kept = sorted(snaps or []), {}

    def rate_shown(x):
        d, a, b, r = x["d"], x["a"], x["b"], x["r"]
        sx = []
        for k, ros in ((a, r[4]), (b, r[5])):
            rg = vrs.region(k, d)
            sx.append(sum(pl.get(q, warm.get(q, p["mu_new"])) for q in ros) / len(ros) + (roff[rg] if rg else 0))
        va, vb = vrs.get(a, d), vrs.get(b, d)
        t, tid = tview.get(("show", x["m"][0]), (0.0, x["m"][2]))
        x.update({"x": (sx[0] - sx[1]) / 400, "v": ((va[1] if va else 400) - (vb[1] if vb else 400)) / 400,
                  "t": t if tid == x["m"][2] else -t, "s": 1 - r[3],
                  "top": bool(va and vb and va[0] <= TOP and vb[0] <= TOP)})
    for i, r in enumerate(series):
        d, a, b, y, ra, rb = r[:6]
        while nshown < len(shown) and shown[nshown]["d"] <= d:   # before anything of its day is played
            rate_shown(shown[nshown])
            nshown += 1
        while want and d >= want[0]:
            kept[want.pop(0)] = {"pl": dict(pl), "pn": dict(pn), "lastros": dict(lastros), "roff": dict(roff), "team": dict(team)}
        ka, kb = key(a), key(b)
        ra = ra or lastros.get(ka)
        rb = rb or lastros.get(kb)
        if ra:
            lastros[ka] = ra
        if rb:
            lastros[kb] = rb
        if p.get("tprior") and d >= BURN:  # a new player starts part-way to the teammates he joins
            for ros in (ra, rb):
                known = [pl[q] for q in ros or [] if q in pl and pn[q] >= 10]
                if known:
                    for q in ros:
                        if q not in pl and q not in warm:
                            pl[q] = p["mu_new"] + p["tprior"] * (sum(known) / len(known) - p["mu_new"])

        def pv(q):
            if q not in pl:
                pl[q] = warm.get(q, 0.0 if d < BURN else p["mu_new"])
            return pl[q]

        def tr(ros, k):
            return sum(pv(q) for q in ros) / len(ros) if ros else team.get(k, p["mu_new"])

        rga, rgb = vrs.region(ka, d), vrs.region(kb, d)
        sa = tr(ra, ka) + (roff[rga] if rga else 0)
        sb = tr(rb, kb) + (roff[rgb] if rgb else 0)
        e = 1 / (1 + 10 ** (-(sa - sb) / 400))
        s = 1 - y
        va, vb = vrs.get(ka, d), vrs.get(kb, d)
        t = 0.0
        if i in tview:
            t = tview[i][0] if bo3.k(tview[i][1]) == ka else -tview[i][0]
        jm = bo3.joined.get(i) if bo3 is not None else None
        both = (ra or []) + (rb or [])
        if orig[i] is not None:
            rows.append({"i": orig[i], "d": d, "a": ka, "b": kb, "x": (sa - sb) / 400, "sa": sa, "sb": sb,
                         "v": ((va[1] if va else 400) - (vb[1] if vb else 400)) / 400, "t": t,
                         "top": bool(va and vb and va[0] <= TOP and vb[0] <= TOP), "s": s, "r": r,
                         "bo": (jm[9] if jm else 0) or 0, "tier": jm[10] if jm else None,
                         "u": sum(math.exp(-pn[q] / p["n0"]) for q in both) / len(both) if both else 1.0})
        elif xrows is not None:  # a lower-tier match: its pre-match gap, for scripts/cs2_ark_lowtier_research.py
            xrows.append({"d": d, "a": ka, "b": kb, "na": a, "nb": b, "x": (sa - sb) / 400, "s": s,
                          "tier": r[7] if len(r) > 7 else None,
                          "u": sum(math.exp(-pn[q] / p["n0"]) for q in both) / len(both) if both else 1.0})
        kt = p.get("ktier", 1.0) if jm and jm[10] in ("s", "a") else 1.0
        if r[6] == "bo3":  # a bo3.gg-only match (no Valve series): updates only, K x kx
            kt *= p.get("kx", 1.0)
        elif r[6] == "esea":  # an ESEA league match (scripts/esea_tiers_research.py): K x kxe
            kt *= p.get("kxe", 1.0)
        team[ka] = team.get(ka, p["mu_new"]) + 32 * (s - e)
        team[kb] = team.get(kb, p["mu_new"]) - 32 * (s - e)
        if p["Kr"] and rga and rgb and rga != rgb:
            roff[rga] += p["Kr"] * (s - e)
            roff[rgb] -= p["Kr"] * (s - e)
        ups = bo3.map_updates(i, ka, p["span"]) if bo3 is not None else None
        if ups:
            for sm in ups:
                em = 1 / (1 + 10 ** (-(tr(ra, ka) - tr(rb, kb) + (roff[rga] if rga else 0)
                                       - (roff[rgb] if rgb else 0)) / 400))
                for ros, sg in ((ra, 1), (rb, -1)):
                    for q in ros or []:
                        pl[q] = pv(q) + sg * kt * p["kmap"] * kfac(p, pn[q]) * (sm - em)
        else:
            for ros, sg in ((ra, 1), (rb, -1)):
                for q in ros or []:
                    pl[q] = pv(q) + sg * kt * kfac(p, pn[q]) * (s - e)
        for ros in (ra, rb):
            for q in ros or []:
                pn[q] += 1
        for k, ros, rg in ((ka, ra, rga), (kb, rb, rgb)):
            if orig[i] is not None:
                hist[k].append((d, tr(ros, k) + (roff[rg] if rg else 0)))
    for x in shown[nshown:]:
        rate_shown(x)
    if bo3 is not None:  # joins keyed by the caller's series index, as before
        bo3.joined_all = bo3.joined
        bo3.joined = {orig[i]: m for i, m in bo3.joined.items() if orig[i] is not None}
    for w in want:
        kept[w] = {"pl": dict(pl), "pn": dict(pn), "lastros": dict(lastros), "roff": dict(roff), "team": dict(team)}
    return rows, {"pl": pl, "pn": pn, "lastros": lastros, "roff": dict(roff), "team": team, "hist": hist, "tm": tm,
                  "snaps": kept, "xrows": xrows, "shown": shown}


def fitlog(X, s, l2=1e-3):
    w = np.zeros(X.shape[1])
    for _ in range(60):
        q = 1 / (1 + np.exp(-X @ w))
        g = X.T @ (q - s) + l2 * w
        H = (X * (q * (1 - q))[:, None]).T @ X + l2 * np.eye(len(w))
        w -= np.linalg.solve(H, g)
    return w


def ll(q, s):
    q = np.clip(q, 1e-6, 1 - 1e-6)
    return -(s * np.log(q) + (1 - s) * np.log(1 - q))


def cols(rows, kind):
    x = np.array([r["x"] for r in rows])
    v = np.array([r["v"] for r in rows])
    t = np.array([r.get("t", 0.0) for r in rows])
    return {"ark": x[:, None], "vrs": v[:, None], "blend2": np.column_stack([x, v]),
            "blend": np.column_stack([x, v, t])}[kind]


def tiered(train, test, kind):
    """Fit the logistic separately for top-50 pairs and the rest; -> (chances on test, weights)."""
    out = np.zeros(len(test))
    ws = {}
    for tier in (True, False):
        tr = [r for r in train if r["top"] == tier]
        idx = [i for i, r in enumerate(test) if r["top"] == tier]
        w = fitlog(cols(tr, kind), np.array([r["s"] for r in tr]))
        ws["top" if tier else "rest"] = [round(float(z), 4) for z in w]
        if idx:
            out[idx] = 1 / (1 + np.exp(-cols([test[i] for i in idx], kind) @ w))
    return out, ws


def tstat(dl):
    return float(dl.mean() / (dl.std() + 1e-12) * math.sqrt(len(dl)))


def fit():
    H = json.load(gzip.open(HIST))
    series = [r for r in H["series"] if r[6] == "vrs"]
    vrs = Vrs(H["vrs"])
    # settings shipped by the retune loop (scripts/cs2_ark_loop.py writes params + loop) stay: a refit from DEF undid
    # them and dropped `loop`, which refit.py's lost-keys guard failed on (Dec 15 2026)
    prev = json.loads(FIT.read_text()) if FIT.exists() else {}
    loop = prev.get("loop")
    p = dict(DEF, **prev["params"]) if loop and prev.get("params") else dict(DEF)
    win = lambda rows, w: [r for r in rows if w[0] <= r["d"] <= w[1]]  # noqa: E731
    bo3 = cs2_bo3.Bo3()
    rows, _ = replay(series, vrs, p, bo3=bo3)
    tr, he = win(rows, TUNE), win(rows, HELD)
    s = np.array([r["s"] for r in he])
    preds = {}
    preds["VRS points"], _ = tiered(tr, he, "vrs")
    preds["ARK rating"], _ = tiered(tr, he, "ark")
    preds["ARK + VRS"], wts = tiered(tr, he, "blend")
    # comparison ratings, same windows
    preds["ARK + VRS without the team map term"], _ = tiered(tr, he, "blend2")
    r2, _ = replay(series, vrs, OLD)
    preds["Oct 26 model: series-level player Elo + VRS"], _ = tiered(win(r2, TUNE), win(r2, HELD), "blend2")
    r2, _ = replay(series, vrs, dict(p, kmap=1.0))
    preds["series-level player Elo, K %d-%d" % (p["K"], p["Kmin"])], _ = tiered(win(r2, TUNE), win(r2, HELD), "ark")
    preds["team-name Elo"] = team_elo(series, vrs, win)
    joined = np.array([r["i"] in bo3.joined for r in he])
    subsets = {"all": [True] * len(he), "joined": joined, "top50": [r["top"] for r in he],
               "top20": [bool((va := vrs.get(r["a"], r["d"])) and (vb := vrs.get(r["b"], r["d"])) and va[0] <= 20
                              and vb[0] <= 20) for r in he]}
    score = {}
    base = ll(preds["VRS points"], s)
    ours = ll(preds["ARK + VRS"], s)
    for sub, m in subsets.items():
        m = np.array(m)
        score[sub] = {"n": int(m.sum()), "models": []}
        for nm, q in preds.items():
            l = ll(q, s)
            score[sub]["models"].append({
                "name": nm, "ll": round(float(l[m].mean()), 4),
                "acc": round(float(((q[m] > .5) == (s[m] == 1)).mean()), 4),
                "vsVrs": round(float((l - base)[m].mean()), 4), "tVrs": round(tstat((l - base)[m]), 2),
                "vsArk": round(float((l - ours)[m].mean()), 4), "tArk": round(tstat((l - ours)[m]), 2)})
    # live weights: refit on every scored series (tune + held out)
    _, live = tiered(win(rows, ("2024-08-07", "2099-12-31")), he[:1], "blend")
    cal = calib(preds["ARK + VRS"], s)
    old = ll(preds["Oct 26 model: series-level player Elo + VRS"], s)
    months = sorted({r["d"][:7] for r in he})
    mwin = sum(float(ours[[r["d"][:7] == mo for r in he]].mean()) < float(old[[r["d"][:7] == mo for r in he]].mean())
               for mo in months)
    out = {"params": p, "teamMaps": cs2_bo3.TM, "nJoined": len(bo3.joined), "nSeriesFit": len(series),
           "monthsBeatOld": [mwin, len(months)], "weights": live, "weightsTune": wts, "tune": list(TUNE), "held": [HELD[0], min(HELD[1], rows[-1]["d"])],
           "nTune": len(tr), "score": score, "calibration": cal,
           "failed": [
               {"term": "team-name Elo beside player Elo", "note": "player + team: held t +0.2 (all), +0.4 (top 50)"},
               {"term": "roster continuity", "note": "share of the five kept from the last series: tune -0.0002"},
               {"term": "inactivity decay", "note": "pull toward 0 after 30 days away: tune +-0.0001, held +0.0006 top 50"},
               {"term": "Bo1 / Bo3 / Bo5 slopes", "note": "2022-23 sample (maps known): Bo1 slope 1.21 vs Bo3 1.26, held t -0.9"},
               {"term": "team map Elo without round share", "note": "map wins only: tune .5822 vs .5801 on round share"},
               {"term": "player Elo per map on wins only", "note": "no round share: tune .5845 vs .5618"},
               {"term": "rating start by bo3 tier", "note": "lower start for tier-c/d teams: tune +.0006"},
               {"term": "Kalman player ratings", "note": "variance per player: tune .5985 vs Elo .5869"},
               {"term": "round share adjusted for side and buy", "note": "bo3.gg rounds, Nov 13: player Elo held +.0003 (t by month +0.3), team map rating -.0001 (-1.5)"},
               {"term": "VRS factors as separate terms", "note": "bounty offered / collected, opponent network, LAN wins, H2H: held +.0008"},
               {"term": "new-player start from teammates", "note": "held -.0002, t by month -2.2, fails Holm over 8"},
               {"term": "event-tier K", "note": "no setting beat the base on tune"},
               {"term": "Bo1 / Bo5 slopes on bo3.gg formats", "note": "held -.0001, t by month -1.2"},
               {"term": "experience shrink", "note": "held -.0005, t by month -2.3, top 50 worse; fails Holm"},
               {"term": "boosted-tree stack", "note": "held -.0018, t by month -2.5 (p .011), fails Holm over 8: lead"},
               {"term": "closing line", "note": "Thunderpick forward archive: the model's picks lose to the close, so no picks"}]}
    if loop:
        out["loop"] = loop
    FIT.write_text(json.dumps(out, indent=1))
    for sub, v in score.items():
        print(sub, v["n"])
        for m in v["models"]:
            print(f"  {m['name']:38s} {m['ll']:.4f} acc {m['acc']:.3f} vs VRS {m['vsVrs']:+.4f} t {m['tVrs']:+.2f}"
                  f"  vs ARK+VRS {m['vsArk']:+.4f} t {m['tArk']:+.2f}")
    print("weights", live)


def team_elo(series, vrs, win):
    t, rows = {}, []
    for r in (series[j] for j in repeats_dropped(series)):
        d, a, b, y = r[:4]
        ka, kb = key(a), key(b)
        xa, xb = t.get(ka, 0.0), t.get(kb, 0.0)
        e = 1 / (1 + 10 ** (-(xa - xb) / 400))
        s = 1 - y
        va, vb = vrs.get(ka, d), vrs.get(kb, d)
        rows.append({"d": d, "x": (xa - xb) / 400, "v": 0, "s": s,
                     "top": bool(va and vb and va[0] <= TOP and vb[0] <= TOP)})
        t[ka] = xa + 48 * (s - e)
        t[kb] = xb - 48 * (s - e)
    q, _ = tiered(win(rows, TUNE), win(rows, HELD), "ark")
    return q


def calib(q, s):
    out = []
    for lo in np.arange(0.5, 1.0, 0.05):
        qq = np.where(q >= 0.5, q, 1 - q)
        ss = np.where(q >= 0.5, s, 1 - s)
        m = (qq >= lo) & (qq < lo + 0.05)
        if m.sum():
            out.append({"bin": round(float(lo), 2), "n": int(m.sum()), "exp": round(float(qq[m].mean()), 3),
                        "obs": round(float(ss[m].mean()), 3)})
    return out


def fair(q):
    """American odds without the vig for chance q."""
    q = min(max(q, 0.01), 0.99)
    return round(-100 * q / (1 - q)) if q >= 0.5 else round(100 * (1 - q) / q)


def fetch_logos(tids):
    """bo3.gg's team logos for the ranked teams that have none on file, 40 a run ({team key: bo3 team id}), drawn 50 px
    high like the rest. Needs Pillow; without it the page shows the name alone. Logos already on file are never replaced."""
    want = {k: t for k, t in tids.items() if t and not (LOGOS / f"{k}.png").exists()}
    if not want:
        return
    import io
    from PIL import Image
    LOGOS.mkdir(parents=True, exist_ok=True)
    ids, url = list(want.values()), {}
    for i in range(0, len(ids), 100):
        for r in cs2_bo3.get("teams?page[offset]=0&page[limit]=100&filter[teams.id][in]=" + ",".join(map(str, ids[i:i + 100])))["results"]:
            url[r["id"]] = (r.get("image_versions") or {}).get("150x150")
    got = 0
    for k, t in want.items():
        if not url.get(t) or got >= 40:
            continue
        got += 1
        try:
            req = urllib.request.Request(url[t], headers={"User-Agent": UA})
            with urllib.request.urlopen(req, timeout=30) as r:
                im = Image.open(io.BytesIO(r.read())).convert("RGBA")
            im = im.crop(im.getchannel("A").getbbox() or (0, 0, *im.size))
            im.resize((max(1, round(im.width * 50 / im.height)), 50), Image.LANCZOS).save(LOGOS / f"{k}.png", optimize=True)
            time.sleep(.3)
        except Exception as e:  # noqa: BLE001
            print("logo", k, e, file=sys.stderr)


def lower_tier(bo3, names, rank, teams, matches, mchance, up, back=48, ahead=72):
    """The games tab's lower-tier rows: bo3.gg's matches outside the S and A tiers (`matches` has those), and NA ESEA league matches."""
    now = time.time()
    tier = {t["k"]: t.get("tier") for t in teams}
    have = {frozenset((m["ka"], m["kb"])) for m in matches}
    iso = lambda x: dt.datetime.fromisoformat(x.replace("Z", "+00:00")).timestamp()  # noqa: E731
    out = []

    def side(tid, nm):
        k = bo3.k(tid) or key(nm or "")
        return k, (names.get(k) or nm or "TBD")

    def add(src, ts, a, b, ev, lv, bo, sa=None, sb=None, live=False, pa=None, extra=None):
        (ka, na), (kb, nb) = a, b
        if pa is None and ka in names and kb in names:
            pa = mchance(ka, kb, bo or 3)
        row = {"src": src, "ts": int(ts), "a": na, "b": nb, "ev": ev or "", "lv": lv, "bo": bo or None,
               "ta": tier.get(ka), "tb": tier.get(kb), "rka": rank.get(ka), "rkb": rank.get(kb)}
        if pa is not None:
            row["pa"] = round(float(pa), 3)
        if sa is not None:
            row["sa"], row["sb"] = sa, sb
        if live:
            row["live"] = True
        out.append(row | (extra or {}))
    seen = set()
    for r in up:
        if iso(r[1]) > now + ahead * 3600:
            continue
        a, b = side(r[2], r[4]), side(r[3], r[5])
        if frozenset((a[0], b[0])) in have:
            continue
        seen.add(r[0])
        live = r[9] == "current"
        add("bo3", iso(r[1]), a, b, r[8], (r[7] or "").upper(), r[6], *((r[10], r[11]) if live else (None, None)), live=live)
    for m in cs2_bo3.load()["matches"]:
        if m[0] in seen or m[6] is None or not m[1]:
            continue
        ts = iso(m[1])
        if ts < now - back * 3600 or (m[10] or "") in ("s", "a"):
            continue
        add("bo3", ts, side(m[2], m[4]), side(m[3], m[5]), "", (m[10] or "").upper(), m[9], m[7], m[8])
    # ESEA (NA): the league log's lines inside the window, with each side's world rank (data/esea_world.json)
    wt = {}
    try:
        wt = json.loads((ROOT / "data" / "esea_world.json").read_text()).get("teams", {})
    except (OSError, ValueError):
        pass
    try:
        lines = [json.loads(x) for x in (ROOT / "scripts" / "data" / "esea_league_log.jsonl").read_text().splitlines() if x.strip()]
    except OSError:
        lines = []
    for x in lines:
        if x.get("void") or not x.get("at") or not (now - back * 3600 <= x["at"] <= now + ahead * 3600):
            continue
        res = x.get("res") or {}
        sc = res.get("score") or [None, None]
        lv = "T5" if x.get("div") == "advanced" else "T6"
        w1, w2 = wt.get(x.get("t1")) or {}, wt.get(x.get("t2")) or {}
        add("esea", x["at"], (None, x.get("n1") or "TBD"), (None, x.get("n2") or "TBD"),
            "ESEA NA " + ("Advanced" if x.get("div") == "advanced" else "Main"), lv, None, *(sc if res else (None, None)),
            pa=x.get("p"), extra={"wa": w1.get("w"), "wb": w2.get("w"), "ta": w1.get("t"), "tb": w2.get("t")})
    return sorted(out, key=lambda r: (r["ts"] < now - 3 * 3600, r["ts"] if r["ts"] >= now - 3 * 3600 else -r["ts"]))[:240]


def seat_ranks(teams):
    """Every row's `rk` = its place on the world ladder, the one rank the site shows (Noah, Nov 30). Until Jan 2 2027 `rk` was
    the place in this file, where only the promoted ESEA divisions are seated (and fives the ladder drops were too), so the
    games tab, the player boards and the cards named a rank up to 51 places off the ARK Ranking's."""
    try:
        ew = json.loads((ROOT / "data" / "esea_world.json").read_text())
    except (OSError, ValueError):
        return
    et = ew.get("teams") or {}
    seats = sorted(int(t["a"]) for t in et.values() if t.get("on") and t.get("a"))
    if not seats:
        return
    by8 = {i[:8]: t for i, t in et.items()}
    i = 0
    for t in teams:
        if t["k"] == "1nt":
            t["rk"] = int((ew.get("now") or {}).get("w") or (ew.get("now") or {}).get("vrs") or t["rk"])
        elif t.get("esea"):
            t["rk"] = int((by8.get(t["k"][5:]) or {}).get("w") or t["rk"])
        else:
            i += 1
            t["rk"] = i + bisect.bisect_right(seats, i)


def world_ranks(out, teams):
    """World rank of every pro row on today's ARK order (`w`) and on the order the ± moves are read against (`wPrev`).
    data/esea_world.json is rebuilt weekly, so its pro[k].w carried last Monday's ARK order while the ARK column moved daily
    (Dec 9 audit: a day after the rebuild 178 of 256 pro teams sat at the wrong world rank, up to 51 places off). The ESEA
    fives keep their seats (`a`, the ARK teams above their key) from that file: a pro team's world rank is its place among
    pro teams plus the fives seated at or before it, the same arithmetic as esea_world.py."""
    try:
        ew = json.loads((ROOT / "data" / "esea_world.json").read_text())
    except (OSError, ValueError):
        return
    seats = sorted(int(t["a"]) for t in (ew.get("teams") or {}).values() if t.get("on") and t.get("a"))
    if not seats:
        return

    def wr(i):
        return i + bisect.bisect_right(seats, i)
    pro = [t for t in teams if not t.get("esea") and t.get("k") != "1nt"]
    for i, t in enumerate(pro, 1):
        t["w"] = wr(i)
        t.pop("wPrev", None)
    hist, frm = out.get("mvHist") or {}, out.get("mvFrom")
    back = [d for d in hist if frm and d <= frm]
    if back:
        snap = hist[max(back)]
        order = sorted((v[0], k) for k, v in snap.items() if not k.startswith("esea-") and k != "1nt")
        was = {k: wr(j) for j, (_, k) in enumerate(order, 1)}
        for t in pro:
            if t["k"] in was:
                t["wPrev"] = was[t["k"]]


def build():
    H = json.load(gzip.open(HIST))
    fitj = json.loads(FIT.read_text())
    p = fitj["params"]
    W = {k: np.array(v) for k, v in fitj["weights"].items()}
    vrs = Vrs(H["vrs"])
    bo3 = cs2_bo3.Bo3()
    rows, st = replay(H["series"], vrs, dict(p, xrows=True), bo3=bo3,
                      show=(dt.date.today() - dt.timedelta(days=90)).isoformat())
    tm = st["tm"]
    today = dt.date.today().isoformat()
    last = vrs.dates[-1]
    vt = vrs.tab[last]

    def strength(k, ros=None):
        ros = ros or st["lastros"].get(k)
        rg = vrs.region(k, today)
        x = (sum(st["pl"].get(q, p["mu_new"]) for q in ros) / len(ros)) if ros else st["team"].get(k, p["mu_new"])
        x += st["roff"].get(rg, 0) if rg else 0
        v = vt.get(k)
        return x / 400, (v[1] if v else 400) / 400, v

    # the five's ARKRWA and round share beyond it (scripts/cs2_players.py Live) as the logit terms after the first three
    import cs2_players
    live = cs2_players.Live(bo3)
    if live.w:
        W = {k: np.array(v) for k, v in live.w.items()}

    def pz(ka, kb, ra=None, rb=None, d="now"):
        """The player terms times their weights are added by logit_ab and the results table."""
        return live.terms(ra or st["lastros"].get(ka), ka, rb or st["lastros"].get(kb), kb, d) if live.w else []

    def tmap(ka, kb, bo):
        """bo3 team map rating, series logit through the veto (0 when either team has no bo3 id)."""
        ta, tb = bo3.team_of(ka), bo3.team_of(kb)
        return tm.chance(ta, tb, bo, today) if ta and tb and ta != tb else 0.0

    # a team under a new name (sponsor rebrand) keeps its five's history: an explicit RENAMED entry while the new key
    # has no roster, else the VRS-listed team sharing SHARED+ players when the new key has no VRS standing of its own
    by_pl = defaultdict(set)
    for o, ros in st["lastros"].items():
        if o in vt:
            for q in ros:
                by_pl[q].add(o)
    linked = {}

    def rated(k):
        if k in linked:
            return linked[k]
        o, ros = RENAMED.get(k), st["lastros"].get(k)
        if not (o and not ros and st["lastros"].get(o)):
            o = k
            if ros and k not in vt:
                hits = defaultdict(int)
                for q in ros:
                    for c in by_pl.get(q, ()):
                        hits[c] += 1
                best = max(hits, key=hits.get) if hits else None
                if best and best != k and hits[best] >= SHARED:
                    o = best
        linked[k] = o
        if o != k:
            print(f"cs2: {k} rated as {o} (rebrand)")
        return o

    def logit_ab(ka, kb, bo=3, w=None):
        ka, kb = rated(ka), rated(kb)
        xa, va, ra = strength(ka)
        xb, vb, rb = strength(kb)
        if w is None:
            w = W["top"] if (ra and rb and ra[0] <= TOP and rb[0] <= TOP) else W["rest"]
        return w[0] * (xa - xb) + w[1] * (va - vb) + w[2] * tmap(ka, kb, bo) + sum(a * b for a, b in zip(w[3:], pz(ka, kb)))

    def chance(ka, kb, bo=3):
        return float(1 / (1 + math.exp(-logit_ab(ka, kb, bo))))

    # who is ranked: 15+ series since Feb 2024 and one inside the idle limit (120 days until Nov 30 2026; now the
    # limit scripts/research/arkrank_nov30/factors.py picked: the idle time past which under half of fives come back)
    import esea_rate
    AF = esea_rate.factors()
    lastd, n, form = {}, defaultdict(int), defaultdict(list)
    names = {}
    # idle days count back from the last Valve series on file: Valve lists a month of series at a time, so a team
    # that only plays Valve-listed series looks up to a month idler than it is when counted from today
    cut = (min(dt.date.today(), dt.date.fromisoformat(H.get("lastVrs") or today)) - dt.timedelta(days=AF["idlePro"])).isoformat()
    # head to head (Nov 30 2026, factors.py: held -.0010, t by month -3.86, 17 of 17): the two teams' net series wins
    # over the trailing 365 days, capped at 3; it moved the ARK order only. Out since Dec 21 2026: beside ARKRWA the
    # fitted weight turns negative and held log loss is worse (t by month 3.73, top 50 2.62; `retest` in
    # data/arkrank_factors.json, read by esea_rate.factors())
    d365 = (dt.date.today() - dt.timedelta(days=365)).isoformat()
    meet = defaultdict(int)
    for r in rows:
        if r["d"] >= d365:
            meet[(r["a"], r["b"])] += 1 if r["s"] == 1 else -1
            meet[(r["b"], r["a"])] -= 1 if r["s"] == 1 else -1

    def h2h(ka, kb):
        return (AF["h2h"]["top"] * max(-3, min(3, meet.get((ka, kb), 0)))) if AF["h2h"] else 0.0
    for r in rows:
        for k, nm, won in ((r["a"], r["r"][1], r["s"] == 1), (r["b"], r["r"][2], r["s"] == 0)):
            lastd[k] = r["d"]
            n[k] += 1
            names.setdefault(k, nm)
            if r["r"][6] == "vrs" or k in vt:
                names[k] = nm if r["r"][6] == "vrs" else names[k]
            form[k].append((r["d"], won))
    # lower-tier bo3.gg matches count toward the 15 series and the 120 days too (Nov 23 2026: the ratings call those
    # matches at .6025 held vs .6931 for a coin, 17 of 17 months, data/cs2_ark_lowtier_research.json), so B-D teams rank
    for r in st.get("xrows") or []:
        for k, nm, won in ((r["a"], r["na"], r["s"] == 1), (r["b"], r["nb"], r["s"] == 0)):
            lastd[k] = max(lastd.get(k, ""), r["d"])
            n[k] += 1
            names.setdefault(k, nm)
            form[k].append((r["d"], won))
    # S and A-tier matches Valve's lists do not have (yet: a Major shows up a snapshot after the rest of its weeks): form, 90-day record and last date only, never the rating, the 15
    # series or the idle limit (that one counts back from Valve's last day, see `cut`)
    shown = [x for x in st["shown"] if not nation(x["r"][1]) and not nation(x["r"][2])]
    lastf = {}
    for r in shown:
        for k, won in ((r["a"], r["s"] == 1), (r["b"], r["s"] == 0)):
            form[k].append((r["d"], won))
            lastf[k] = r["d"]
    for k in form:
        form[k].sort(key=lambda z: z[0])
    for k, v in vt.items():
        names[k] = v[2]
    # old series carry Liquipedia's no-page suffix on the name
    names = {k: (v or "").replace(" (page does not exist)", "") for k, v in names.items()}
    cands = [k for k in lastd if lastd[k] >= cut and n[k] >= 15 and st["lastros"].get(k)]
    # one row per five: a rebrand rated as a listed team (rated()) is that team, not a second entry
    cands = [k for k in cands if not nation(names.get(k))]   # a country's squad plays one event together: no row of its own
    cset = set(cands)
    cands = [k for k in cands if rated(k) == k or rated(k) not in cset]
    wt = W["top"]
    z = {k: wt[0] * strength(rated(k))[0] + wt[1] * strength(rated(k))[1] for k in cands}
    order = sorted(cands, key=lambda k: -z[k])
    # ARK: Bo3 chance against the top 20 (top-50 weights, veto included); the top 20 re-picked once on ARK itself
    vs = {}
    for _ in range(2):
        ref = order[:20]
        for k in order[:ARK_N]:
            vs[k] = [logit_ab(k, j, 3, wt) + h2h(k, j) for j in ref if j != k]
        order = sorted(order[:ARK_N], key=lambda k: -np.mean([1 / (1 + math.exp(-x)) for x in vs[k]])) + order[ARK_N:]
    ref = order[:20]
    d30 = (dt.date.today() - dt.timedelta(days=30)).isoformat()

    def moved(k):  # rating change over 30 days (None if no series before then)
        before = [x for d, x in st["hist"][k] if d < d30]
        return strength(k)[0] * 400 - before[-1] if before else None
    # against the top 20's own move, so a pool-wide drift (new players entering low, region offsets) nets out
    drift = float(np.mean([m for m in map(moved, ref) if m is not None] or [0]))
    teams = []
    print("ARK pool", len(order), "teams; listed", min(len(order), ARK_N))
    for i, k in enumerate(order[:ARK_N]):
        ark = float(np.mean([1 / (1 + math.exp(-x)) for x in vs[k]]))
        h = st["hist"][k]
        m30 = moved(k)
        x_now = strength(k)[0] * 400
        y90 = [w for d, w in form[k] if d >= (dt.date.today() - dt.timedelta(days=90)).isoformat()]
        v = vt.get(k)
        teams.append({"rk": i + 1, "k": k, "n": names.get(k, k), "ros": st["lastros"].get(k),
                      "rg": vrs.region(k, today), "ark": round(ark, 4),
                      "elo": round(1500 + float(np.mean(vs[k])) * 400 / math.log(10)),
                      "pl": round(x_now), "d30": round(m30 - drift) if m30 is not None else None,
                      "vrk": v[0] if v else None, "vpts": round(v[1]) if v else None,
                      "w90": sum(y90), "l90": len(y90) - sum(y90),
                      "form": "".join("W" if w else "L" for _, w in form[k][-10:]), "last": max(lastd[k], lastf.get(k, "")),
                      "logo": (LOGOS / f"{k}.png").exists()})
    # 1NT (ESEA, no Valve or bo3.gg series): placed at its world rank (scripts/esea_world.py, same pool and sort key),
    # ARK and Elo read off the teams either side
    try:
        ew = json.loads((ROOT / "data" / "esea_world.json").read_text())["now"]
        at = max(0, min(len(teams), int(ew.get("ark") or ew["vrs"]) - 1))   # ark = the ARK Ranking equivalent
        res1 = []   # 1NT's ESEA series results (data/esea.json, scripts/fetch_esea.mjs)
        try:
            em = json.loads((ROOT / "data" / "esea.json").read_text()).get("matches") or []
            res1 = sorted((m["at"] / 1000, m["result"] == "W") for m in em if m.get("result") in ("W", "L") and m.get("at"))
        except (OSError, ValueError):
            pass
        r90 = [w for t_, w in res1 if t_ >= time.time() - 90 * 86400]
        if at < len(teams):
            teams.insert(at, {"rk": at + 1, "k": "1nt", "n": "1NT", "ros": ew.get("ros") or [], "rg": "Americas",
                              "ark": None, "elo": None, "pl": round(ew["s"]),
                              "d30": None, "vrk": None, "vpts": None, "w90": sum(r90), "l90": len(r90) - sum(r90),
                              "form": "".join("W" if w else "L" for _, w in res1[-10:]),
                              "last": time.strftime("%Y-%m-%d", time.gmtime(res1[-1][0])) if res1 else today,
                              "logo": (LOGOS / "1nt.png").exists(), "esea": ew.get("div") or "Main", "fl": "us"})
            for i, t in enumerate(teams):
                t["rk"] = i + 1
            # ARK and Elo read off the neighbours: its own figure has no team map or ARKRWA term (no pro maps), which
            # the teams around it carry, so a computed one would sit far above them at the same rank
            nb = [teams[j] for j in (at - 1, at + 1) if 0 <= j < len(teams)]
            teams[at]["ark"] = round(float(np.mean([t["ark"] for t in nb])), 4)
            teams[at]["elo"] = round(float(np.mean([t["elo"] for t in nb])))
            teams[at]["tierE"] = ew.get("tier")
    except (OSError, ValueError, KeyError) as ex:
        print("1NT placement skipped:", ex)
    # ESEA divisions that passed the board test (scripts/esea_board_research.py, rerun monthly): their teams are placed
    # the same way, at their world rank (data/esea_world.json "board"), ARK and Elo off the neighbours
    try:
        ewj = json.loads((ROOT / "data" / "esea_world.json").read_text())
        placed = [ewj["now"]["s"]] if any(t["k"] == "1nt" for t in teams) else []
        for b in ewj.get("board") or []:
            if not ((ewj.get("teams") or {}).get(b["id"]) or {}).get("on"):
                continue   # idle, or the same five as a team above it: the world ladder leaves it out, and so does this
            ba = b.get("a") or b["w"]   # the ARK Ranking equivalent ("w" is the world ladder, ESEA fives counted)
            if ba > ARK_N:
                continue
            at = min(len(teams), ba - 1 + sum(s > b["s"] for s in placed))
            placed.append(b["s"])
            teams.insert(at, {"rk": at + 1, "k": "esea-" + b["id"][:8], "n": b["n"], "ros": b.get("ros") or [],
                              "rg": "Europe" if b["rg"] == "EU" else "Americas" if b["rg"] == "NA" else "Asia",
                              "ark": None, "elo": None, "pl": round(b["s"]), "d30": None, "vrk": None, "vpts": None,
                              "w90": 0, "l90": 0, "form": "", "last": today, "logo": False, "esea": b["div"],
                              "tierE": b["t"]})
            nb = [teams[j] for j in (at - 1, at + 1) if 0 <= j < len(teams) and teams[j].get("ark") is not None]
            teams[at]["ark"] = round(float(np.mean([t["ark"] for t in nb])), 4) if nb else None
            teams[at]["elo"] = round(float(np.mean([t["elo"] for t in nb]))) if nb else None
        # fives seated past the last pro team have no pro team under them, so the neighbours' mean would give every one
        # of them the last pro team's ARK and Elo (the pool shrinks when a new Valve snapshot moves the idle window, and
        # the seats in data/esea_world.json are from the pool before it). Those read ARK and Elo off their own rating
        # on the line of the pool's last 40 teams (`pl` is on the pool's scale).
        last = max((i for i, t in enumerate(teams) if not t.get("esea") and t.get("ark") is not None), default=-1)
        tail = [t for t in teams[:last + 1] if not t.get("esea") and t.get("ark") is not None and t.get("pl") is not None][-40:]
        if len(tail) >= 10 and last + 1 < len(teams):
            x = np.array([t["pl"] for t in tail], float)
            if np.ptp(x) > 0:
                la, le = np.polyfit(x, [t["ark"] for t in tail], 1), np.polyfit(x, [t["elo"] for t in tail], 1)
                for t in teams[last + 1:]:
                    if t.get("esea"):
                        t["ark"] = round(float(max(0.0, np.polyval(la, t["pl"]))), 4)
                        t["elo"] = int(round(np.polyval(le, t["pl"])))
        for i, t in enumerate(teams):
            t["rk"] = i + 1
    except (OSError, ValueError, KeyError) as ex:
        print("ESEA board placement skipped:", ex)
    try:
        fetch_logos({t["k"]: bo3.team_of(t["k"]) for t in teams if not t.get("esea") and t["k"] != "1nt"})
    except Exception as ex:  # noqa: BLE001
        print("cs2 logos skipped:", ex)
    # event-access tiers (Tier 1-4) on the ranked teams' Elo
    tier_fit = cs2_players.tiers(teams, bo3)
    for t in teams:
        if t.get("tierE"):   # an ESEA-placed team keeps the tier its ESEA rating gives (scripts/esea_world.py)
            t["tier"] = t.pop("tierE")
    for t in teams:
        t["logo"] = (LOGOS / f"{t['k']}.png").exists()
    seat_ranks(teams)
    rank = {t["k"]: t["rk"] for t in teams}
    # Polymarket's price where it lists the series (scripts/cs2_poly.py), blended in by tier: it carries what the ratings
    # lack (a tier whose held-out read misses the bar has no weights and keeps our own chance)
    try:
        poly = cs2_poly.live()
    except Exception as ex:  # noqa: BLE001
        print("polymarket cs2 skipped:", ex)
        poly = []
    pfit = json.loads(cs2_poly.OUT.read_text()) if cs2_poly.OUT.exists() else {}

    def poly_pa(ka, kb, ts):
        for q in poly:
            if abs(q["t0"] - ts) > 36 * 3600:
                continue
            if (q["ka"], q["kb"]) == (ka, kb):
                return q["pa"]
            if (q["ka"], q["kb"]) == (kb, ka):
                return 1 - q["pa"]
        return None

    def is_top(ka, kb):
        va, vb = vt.get(ka), vt.get(kb)
        return bool(va and vb and va[0] <= TOP and vb[0] <= TOP)
    # Thunderpick's price (scripts/data/odds_tp, the forward archive): on its archived series the price beats the model
    # (scripts/cs2_nov13_research.py M_tp), so the shown chance = a x logit(model) + b x logit(price), a and b refit
    # here on every archived series with a result (a >= 0). The archive's own model column (tp below), the ARK
    # Ranking, event odds and Pick'Em stay model-only.
    tpw, tpp = None, {}
    try:
        won = {r[0]: r[6] for r in bo3.mt.values()}
        arch = cs2_bo3.closes()
        fitr = [(cs2_bo3.logit(o["m"]), cs2_bo3.logit(o["p"]), float(won[mid] == o["t1"]))
                for mid, (o, c) in arch.items() if o.get("m") is not None and won.get(mid) is not None]
        if len(fitr) >= 100:
            A = np.array(fitr)
            w = fitlog(A[:, :2], A[:, 2], l2=1e-2)
            if w[0] < 0:
                w = np.array([0.0, fitlog(A[:, 1:2], A[:, 2], l2=1e-2)[0]])
            tpw = [round(float(z), 4) for z in w]
        nowz = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%S")
        for mid, (o, c) in arch.items():
            if c["start"] > nowz:
                k1, k2 = bo3.k(c["t1"]) or key(c["n1"]), bo3.k(c["t2"]) or key(c["n2"])
                tpp[(k1, k2)], tpp[(k2, k1)] = c["p"], 1 - c["p"]
    except Exception as ex:  # noqa: BLE001
        print("thunderpick blend skipped:", ex)
    # market rating (scripts/cs2odds.py): ridge Bradley-Terry on CS2Odds bookmaker closes, as a second-stage term on the
    # model's logit (research/cs2_market_prereg.md H2, held t -2.7 by day on the four-term chance). Out since Jan 2 2027: on
    # the chance with the round share in it the stored weights made it worse (.6000 to .6039 on the same series) and a refit
    # missed the ship bar (t -2.01; `now` in the file, scripts/research/audit_jan02/cs2/tests.py b1). `now.w` switches it
    # back on, and a series with a side no close has priced keeps the model's own chance
    mkw, mkr = None, {}
    try:
        import cs2odds
        mres = json.loads((ROOT / "data" / "cs2_market_research.json").read_text()).get("now") or {}
        if mres.get("w"):
            mkw, mkr = mres["w"], cs2odds.rating()
    except Exception as ex:  # noqa: BLE001
        print("cs2 market rating skipped:", ex)

    def mchance(ka, kb, bo=3):
        p = chance(ka, kb, bo)
        if mkw is None or ka not in mkr or kb not in mkr:
            return p
        f = mkr[ka] - mkr[kb]
        return float(1 / (1 + math.exp(-(mkw[0] * cs2_bo3.logit(p) + mkw[1] * f))))
    # the next 7 days on bo3.gg (any tier): S and A-tier series priced here, the rest in lower_tier(). Until Jan 2 2027
    # this was Liquipedia's ticker, whose markup changed on Nov 18 2026: every pull after it came back empty
    try:
        up = cs2_bo3.upcoming(7 * 24)
    except Exception as ex:  # noqa: BLE001
        print("cs2 schedule skipped:", ex)
        up = []
    iso = lambda x: dt.datetime.fromisoformat(x.replace("Z", "+00:00")).timestamp()  # noqa: E731
    matches = []
    for q in up:
        if q[7] not in ("s", "a"):
            continue
        m = {"ts": int(iso(q[1])), "a": q[4] or "", "b": q[5] or "", "fmt": f"Bo{q[6] or 3}", "event": q[8] or ""}
        if q[9] == "current":
            m.update(live=True, sa=q[10], sb=q[11])
        ka, kb = bo3.k(q[2]) or key(m["a"]), bo3.k(q[3]) or key(m["b"])
        if ka not in names and kb not in names:
            continue
        bo = int(m["fmt"][2:]) if (m.get("fmt") or "").startswith("Bo") and m["fmt"][2:].isdigit() else 3
        pa = mchance(ka, kb, bo)
        pm = poly_pa(ka, kb, m.get("ts") or 0)
        pmod = pa
        pa = cs2_poly.blend(pa, pm, is_top(ka, kb), pfit)
        if pm is not None:
            m = dict(m, pm=round(pm, 4))
        pt = tpp.get((ka, kb))
        if pt is not None and tpw is not None:  # Thunderpick's current price, blended on the model alone
            pa = 1 / (1 + math.exp(-(tpw[0] * cs2_bo3.logit(pmod) + tpw[1] * cs2_bo3.logit(pt))))
            m = dict(m, tpp=round(pt, 4))
        if pa != pmod:
            m = dict(m, pmod=round(pmod, 4))
        matches.append(dict(m, a=names.get(ka, m["a"]), b=names.get(kb, m["b"]), ka=ka, kb=kb, pa=round(pa, 4), fair=[fair(pa), fair(1 - pa)], rka=rank.get(ka), rkb=rank.get(kb),
                            la=(LOGOS / f"{ka}.png").exists(), lb=(LOGOS / f"{kb}.png").exists()))
    # map pool (display only): each ranked team's map win chance against the top 20's average on that map, on the
    # map-win scale (TeamMaps' round-share logit x c, scripts/cs2_scale_research.py), and each upcoming series' veto
    pool = tm.pool(today)
    # c fit on Polymarket Map 1 closes (data/cs2_map_scale.json: held out May - Nov 10 2026 map log loss .6891 -> .6814,
    # t -2.51 by day, scripts/research/sweep_nov19/tennis-cs2/c5_maps.py); the outcome fit's cFinal otherwise
    sc = 1.0
    for f, k in (("cs2_map_scale.json", "c"), ("cs2_scale_research.json", "cFinal")):
        if (ROOT / "data" / f).exists():
            sc = json.loads((ROOT / "data" / f).read_text()).get(k, 1.0)
            break

    def mr(t, mp):
        return tm.R.get(t, 0.0) + tm.Mo[(t, mp)]
    tids = {t["k"]: bo3.team_of(t["k"]) for t in teams}
    ref20 = [tids[t["k"]] for t in teams[:20] if tids.get(t["k"])]
    avg = {mp: float(np.mean([mr(t, mp) for t in ref20])) for mp in pool}
    for t in teams:
        tid = tids.get(t["k"])
        if tid and tm.n.get(tid, 0) >= 10:
            t["maps"] = [round(1 / (1 + math.exp(-sc * (mr(tid, mp) - avg[mp]))), 3) for mp in pool]
            t["mapsN"] = [tm.nm[(tid, mp)] for mp in pool]
    # round rates over the last 180 days (display only; scripts/cs2_rounds.py)
    try:
        import cs2_rounds
        rst = cs2_rounds.team_stats(cs2_bo3.load(), (dt.date.today() - dt.timedelta(days=180)).isoformat())
        for t in teams:
            v = rst.get(tids.get(t["k"]))
            if v and v[0] >= 10:
                t["rd"] = v
    except Exception as ex:  # noqa: BLE001
        print("cs2 round rates skipped:", ex)
    for m in matches:
        ta, tb = bo3.team_of(m["ka"]), bo3.team_of(m["kb"])
        if not (ta and tb and ta != tb and pool):
            continue
        bo = int(m["fmt"][2:]) if (m.get("fmt") or "").startswith("Bo") and m["fmt"][2:].isdigit() else 3
        da = {mp: tm.Mo[(ta, mp)] - tm.Mo[(tb, mp)] for mp in pool}
        x = tm.R.get(ta, 0.0) - tm.R.get(tb, 0.0)
        # the higher-ranked side starts the veto (Valve: the higher seed picks Team A, who removes first)
        first = 0 if (m.get("rka") or 999) <= (m.get("rkb") or 999) else 1
        played = cs2_bo3.veto(da, pool, bo)[first]
        m["veto"] = [[mp, round(1 / (1 + math.exp(-sc * (x + da[mp]))), 3)] for mp in played]
    # every upcoming series Thunderpick prices on bo3.gg (scripts/data/odds_tp): the model's chance for the first-listed
    # team, read by cs2_bo3.odds_snap so each archived price carries the model beside it (picks are off until CLV passes)
    tp = {}
    for mid, (_, r) in cs2_bo3.closes().items():
        if r["start"] > dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%S"):
            ka, kb = key(r["n1"]), key(r["n2"])
            ka, kb = bo3.k(r["t1"]) or ka, bo3.k(r["t2"]) or kb
            if ka in names and kb in names:
                tp[str(mid)] = round(mchance(ka, kb, r.get("bo") or 3), 4)
    # Novig's moneyline where it lists the series (none listed as of Oct 27 2026; scripts/novig.py archives any it does)
    try:
        import novig
        import polymarket
        nvg = polymarket.h2h_book("cs2")      # Polymarket US after its fee, Novig where it has no series
    except Exception as ex:  # noqa: BLE001
        print("novig cs2 skipped:", ex)
        nvg = []
    for m in matches:
        nv = novig.h2h_price(nvg, m["a"], m["b"], team=True) if nvg else None
        if nv:
            m["nv"] = nv
    # lower tiers (Nov 23 2026): bo3.gg's upcoming / live / last-48h matches outside the S and A tiers (mostly
    # B-D) and NA ESEA Advanced / Main (Tier 5 / 6 level) from the 1NT league log (scripts/data/esea_league_log.jsonl,
    # priced by the ESEA preview model). Model chance only where both sides are rated.
    lower = []
    try:
        lower = lower_tier(bo3, names, rank, teams, matches, mchance, up)
    except Exception as ex:  # noqa: BLE001
        print("cs2 lower tiers skipped:", ex)
    # results: bo3.gg's finished S and A-tier matches of the last 30 days with the chance the model gave before each: off
    # the Valve series it joins (rated, in `rows`), else off the match as it stood that morning (`shown`, never rated)
    pre = {bo3.joined[r["i"]][0]: r for r in rows if r.get("i") in bo3.joined}
    pre.update({x["m"][0]: x for x in shown})
    try:
        trn = json.load(gzip.open(ROOT / "scripts" / "data" / "cs2_tourn.json.gz"))
        evn = {m[0]: (trn["t"].get(str(m[11])) or [""])[0] for m in (trn["m"] if isinstance(trn["m"], list) else trn["m"].values())}
    except (OSError, ValueError, KeyError):
        evn = {}
    since, res, nfin = time.time() - 30 * 86400, [], 0
    for m in bo3.mt.values():
        if m[6] is None or m[10] not in ("s", "a") or iso(m[1]) < since or nation(m[4]) or nation(m[5]):
            continue
        nfin += 1
        r = pre.get(m[0])
        if r is None:
            continue
        ka, kb = bo3.k(m[2]), bo3.k(m[3])
        w = W["top"] if r["top"] else W["rest"]
        zz = sum(a * b for a, b in zip(w[3:], pz(r["a"], r["b"], r["r"][4], r["r"][5], r["d"])))
        p0 = 1 / (1 + math.exp(-(w[0] * r["x"] + w[1] * r["v"] + w[2] * r["t"] + zz)))
        pa = p0 if r["a"] == ka else 1 - p0
        res.append({"ts": int(iso(m[1])), "a": names.get(ka, m[4]), "b": names.get(kb, m[5]), "ka": ka, "kb": kb,
                    "sa": m[7], "sb": m[8], "fmt": f"Bo{m[9] or 3}", "event": evn.get(m[0], ""), "pa": round(float(pa), 4),
                    "fair": [fair(pa), fair(1 - pa)], "rka": rank.get(ka), "rkb": rank.get(kb),
                    "la": (LOGOS / f"{ka}.png").exists(), "lb": (LOGOS / f"{kb}.png").exists()})
    # a quiet feed and a broken one look the same on the page: bo3.gg with finished matches and no row here is an error
    if nfin >= 10 and not res:
        raise SystemExit(f"cs2: {nfin} finished S and A-tier matches in 30 days and none has a row in the results")
    res = sorted(res, key=lambda x: -x["ts"])[:120]
    nlp = len(res)
    out = {"asof": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "vrsDate": last, "lastVrs": H["lastVrs"],
           "nSeries": len(rows), "nLp": nlp, "first": rows[0]["d"], "teams": teams,
           "matches": sorted(matches, key=lambda m: m["ts"]), "results": res, "lower": lower,
           "roff": {k: round(v) for k, v in st["roff"].items()}, "tp": tp, "tpw": tpw, "tiers": tier_fit,
           # ARK's sort key for the whole pool (scripts/esea_world.py places ESEA fives on it): key = w . (x, v)
           "arkPool": {"w": [round(float(wt[0]), 4), round(float(wt[1]), 4)], "idle": AF["idlePro"], "h2h": bool(AF["h2h"]), "z": sorted((round(float(v), 4) for v in z.values()), reverse=True)},
           "fit": {k: fitj.get(k) for k in ("score", "calibration", "failed", "weights", "params", "tune", "held",
                                             "nTune", "nJoined", "nSeriesFit", "teamMaps", "monthsBeatOld")}}
    try:                                       # ARK Ranking movement over the week (scripts/rank_moves.py)
        import rank_moves
        try:
            _old = json.loads(OUT.read_text())
        except (OSError, ValueError):
            _old = None
        rank_moves.apply(out, teams, _old, lambda r: r["k"], lambda r: r["ark"], sport='cs2')
    except Exception as e:  # noqa: BLE001
        print("rank moves failed:", repr(e))
    world_ranks(out, teams)
    out["pool"] = pool
    OUT.write_text(json.dumps(out, separators=(",", ":")))
    # the next Major's odds (scripts/cs2_events.py) from the same series chance
    try:
        import cs2_events
        ev = cs2_events.live(lambda a, b, bo: logit_ab(a, b, bo), dict(names), rank, bo3)
        if ev:
            ev["asof"] = out["asof"]
            ev["logos"] = {t["k"]: (LOGOS / f"{t['k']}.png").exists() for t in ev["teams"]}
            cs2_events.OUT.write_text(json.dumps(ev, separators=(",", ":")))
        elif not cs2_events.ready(cs2_events.current_major()):
            # between Majors (the next one has no ids yet) the last Major's odds and picks are final: stamp
            # `checked` (scripts/checked.py) so data health does not read the quiet stretch as a stale feed
            import checked
            import cs2_pickem
            for f in (cs2_events.OUT, cs2_pickem.OUT):
                old = json.loads(f.read_text()) if f.exists() else None
                w = old and checked.stamp(old, old, dt.datetime.now(dt.timezone.utc))
                if w:
                    f.write_text(json.dumps(w, separators=(",", ":")))
    except Exception as ex:  # noqa: BLE001
        print("cs2 event odds skipped:", ex)
    # Major Pick'Em picks for that stage (scripts/cs2_pickem.py), same series chance
    try:
        import cs2_pickem
        if ev and ev.get("next"):
            cs2_pickem.live(cs2_events.memo(lambda a, b, bo: logit_ab(a, b, bo)), ev["next"])
    except Exception as ex:  # noqa: BLE001
        print("cs2 pick'em skipped:", ex)
    print(f"{len(teams)} teams, {len(matches)} matches, {len(res)} results; #1 {teams[0]['n']} {teams[0]['ark']}")


if __name__ == "__main__":
    fit() if "--fit" in sys.argv else build()
