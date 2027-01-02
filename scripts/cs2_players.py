#!/usr/bin/env python3
# Copyright (c) 2025-2026 Noah Dengler. All rights reserved. See LICENSE.
"""Counter-Strike players: ratings, prospects, transfer values and team tiers (data/cs2_players.json).

    python3 scripts/cs2_players.py --fit   # backtests -> data/cs2_players_fit.json (settings, scores, failed terms)
    python3 scripts/cs2_players.py --game  # only the series model's player term, at the saved settings
    python3 scripts/cs2_players.py         # build data/cs2_players.json and add tiers to data/cs2.json

Data: per-map player stats from bo3.gg (scripts/cs2_pstats.py, since Jan 2024), map results and event tiers
(scripts/cs2_bo3.py), bo3.gg's player directory (birthdays, photos).

Rating (ARKRWA, round win % added per round, opponent-adjusted):
  1. Stat weights: a team's round share on a map regressed on the sum of its five players' per-round stats (kills,
     deaths, assists, damage, KAST, opening kills/deaths, trade kills, traded deaths, multi-kill rounds, clutches).
     A player's map line times the weights, minus the average line's, is his share of the team's round share: the five
     add up to the team's share above .5.
  2. Opponents: each map line is credited with the opposing five's mean rating (x w_opp), solved iteratively, so 0.5
     of round share against a top team counts for more than against a tier-3 side.
  3. Time decay (half-life h days) and shrinkage toward the prior (k rounds of the prior), both tuned on predicting
     the round share of later maps out of sample (walk forward, monthly cutoffs).
Prospects: players with fewer than T1_MAPS maps at S-tier events, graded by projected rating against tier-1 teams
(the rating above, plus a rise term only if it passes the backtest).
Transfer value (xTV): Elo the player adds to a team over a replacement-level player, priced with a curve anchored
on publicly reported buyouts (data/cs2_fees.json), with an age term from the data's own aging curve.
Tiers: an event-access cut on team Elo: Tier 1 = a team whose rating usually plays S-tier events (bo3.gg tiers), and so
on down, fit on the last 180 days.
"""
import datetime as dt
import gzip
import json
import math
import sys
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import cs2_bo3  # noqa: E402
from cs2_data import key, nation  # noqa: E402
import cs2_pstats as PS  # noqa: E402
import cs2_sig  # noqa: E402
import names  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
FIT = ROOT / "data" / "cs2_players_fit.json"
OUT = ROOT / "data" / "cs2_players.json"
FEES = ROOT / "data" / "cs2_fees.json"
STATS = ["k", "d", "a", "adr", "kast", "fk", "fd", "tk", "td", "mk", "cl", "hs", "gd"]  # Nov 3: hs (t -10.4), damage taken (t -6.8)
TIER = {"s": 1, "a": 2, "b": 3, "c": 4, "d": 5}
T1_MAPS = 20
LOCK = "2026-11-10"   # the last day a fit may read an outcome on: Nov 11 2026 on is the lockbox year
PRO_MIN_R, PRO_MAX = 300, 800   # prospect pool: rounds in the last year (Nov 23 2026, was 1,000), list cap (was 200)


def ordd(s):
    return dt.date.fromisoformat(s[:10]).toordinal()


class Maps:
    """Every player-map row joined to its map (date, rounds, result, event tier)."""

    def __init__(self, bo3=None):
        bo3 = bo3 or cs2_bo3.load()
        mt = {m[0]: m for m in bo3["matches"]}
        gm = {g[0]: g for g in bo3["games"] if g[5] is not None and g[7] is not None}
        rows = []
        for f in sorted(PS.DIR.glob("*.json.gz")):
            with gzip.open(f, "rt") as fh:
                rows += json.load(fh)["rows"]
        by_g = defaultdict(list)
        for r in rows:
            if r[0] in gm and r[2] is not None:
                by_g[r[0]].append(r)
        G, P, S, X, D, TR, TM, NICK = [], [], [], [], [], [], [], {}
        games = []
        seen_maps = set()
        for g, rs in by_g.items():
            gg = gm[g]
            sides = defaultdict(list)
            for r in rs:
                sides[r[2]].append(r)
            if len(sides) != 2 or any(len(v) != 5 for v in sides.values()):
                continue
            w, lo, rw, rl = gg[5], gg[6], gg[7], gg[8]
            if {w, lo} != set(sides) or rw + rl < 13:
                continue
            # one map listed twice (two game ids, often under an alias team id or a second match id): same ten players,
            # same map, same rounds, same day. 90 of 62,134 maps in the Nov 24 2026 files (port round Nov 24 2026,
            # scripts/research/metric_audit_nov24/port/tennis_cs2_cbb/dups2.py); the first listing stays
            dk = (frozenset((frozenset(r[1] for r in sides[w]), frozenset(r[1] for r in sides[lo]))),
                  (gg[3] or "").lower().removeprefix("de_"), rw, rl, gg[2][:10])
            if dk in seen_maps:
                continue
            seen_maps.add(dk)
            m = mt.get(gg[1])
            tier = TIER.get(m[10], 5) if m else 5
            gi = len(games)
            games.append((g, gg[2][:10], w, lo, rw, rl, tier, gg[3]))
            for side, tid in enumerate((w, lo)):
                for r in sides[tid]:
                    R = rw + rl
                    G.append(gi), P.append(r[1]), S.append(side), D.append(ordd(gg[2]))
                    TM.append(tid)
                    X.append([r[3] / R, r[4] / R, r[5] / R, r[12] / 1000,
                              r[11] / 1000, r[7] / R, r[8] / R, r[9] / R, r[10] / R, r[15] / R, r[14] / R, r[6] / R,
                              (r[17] if len(r) > 17 else 0) / 100 / R])
                    TR.append(tier)
                    NICK[r[1]] = r[16]
        self.games = games
        self.g = np.array(G)
        self.p_raw = np.array(P)
        self.pids, self.p = np.unique(self.p_raw, return_inverse=True)
        self.side = np.array(S)
        self.X = np.array(X, dtype=float)
        self.d = np.array(D)
        self.tier = np.array(TR)
        self.team = np.array(TM)
        self.nick = NICK
        self.R = np.array([games[i][4] + games[i][5] for i in G], dtype=float)
        # round share of the player's own team
        self.y = np.array([(games[i][4] if s == 0 else games[i][5]) / (games[i][4] + games[i][5])
                           for i, s in zip(G, S)])
        # index: (game, side) -> the five row indices
        self.five = np.zeros((len(games), 2, 5), dtype=int)
        cnt = np.zeros((len(games), 2), dtype=int)
        for i, (gi, s) in enumerate(zip(G, S)):
            self.five[gi, s, cnt[gi, s]] = i
            cnt[gi, s] += 1
        self.gd = np.array([ordd(g[1]) for g in games])
        self.gR = np.array([g[4] + g[5] for g in games], dtype=float)
        self.gs = np.argsort(self.gd, kind="stable")
        self.gs_d = self.gd[self.gs]
        print(f"maps {len(games)}, player-maps {len(G)}, players {len(self.pids)}", file=sys.stderr)


def stat_weights(M, mask_games=None, l2=1e-4):
    """Team round share on the sum of its five per-round stat lines -> weights, intercept, mean line."""
    gi = np.arange(len(M.games)) if mask_games is None else np.where(mask_games)[0]
    Xt = M.X[M.five[gi, 0]].sum(1)  # winners' side 0 and losers' side 1 both used
    Xl = M.X[M.five[gi, 1]].sum(1)
    yt = M.y[M.five[gi, 0, 0]]
    yl = M.y[M.five[gi, 1, 0]]
    X = np.vstack([Xt, Xl])
    y = np.concatenate([yt, yl])
    mu, sd = X.mean(0), X.std(0) + 1e-9
    Z = np.column_stack([np.ones(len(X)), (X - mu) / sd])
    w = np.linalg.solve(Z.T @ Z + l2 * len(X) * np.diag([0] + [1] * (Z.shape[1] - 1)), Z.T @ y)
    beta = w[1:] / sd
    r2 = 1 - ((Z @ w - y) ** 2).sum() / ((y - y.mean()) ** 2).sum()
    return beta, mu / 5, float(r2)


def contributions(M, beta, mline, pm=0.0, y=None):
    """Each player-map's share of his team's round share above .5 (x100: round win % added). pm: share of the team's
    residual (round share its five box lines miss) credited to each of the five equally, x pm (box + plus-minus)."""
    c = (M.X - mline) @ beta * 100
    if pm:
        tot = np.zeros((len(M.games), 2))
        np.add.at(tot, (M.g, M.side), c)
        c = c + pm * (100 * ((M.y if y is None else y) - 0.5) - tot[M.g, M.side]) / 5
    return c


def ratings(M, c, T, p):
    """Ratings at day T (ordinal) from player-maps before T: decay half-life p['h'] days, shrink p['k'] rounds toward
    the prior, opponents' mean rating credited x p['opp'] (iterated). -> (theta per player, rounds weight)."""
    n = len(M.pids)
    ng = int(np.searchsorted(M.gs_d, T))          # maps before T (M.gs: maps in date order)
    gi = M.gs[:ng]
    five = M.p[M.five[gi]]                        # (maps, side, 5) player indices
    wg = M.gR[gi] * np.exp(-(T - M.gd[gi]) * math.log(2) / p["h"])   # one weight a map: rounds x decay
    fl = five.ravel()
    per = np.repeat(wg, 10)
    wsum = np.bincount(fl, per, n)
    theta = np.zeros(n)
    prior = p.get("prior", 0.0)
    # tier lift (Nov 3): + ssg x share of the last year's rounds at S/A-tier events. Low-tier pools connect to the top
    # through few maps, so opponent credit alone left their ratings high (S/A-exposed fives beat the rating prediction
    # by .037 round share per unit of share gap, t 13.7)
    lift = p.get("ssg", 0.0) * sa_share(M, T) if p.get("ssg") else np.zeros(n)
    own = np.bincount(fl, per * c[M.five[gi]].ravel(), n)     # the box line's part, the same on every pass
    slift = lift[five].sum(2)
    tp = p.get("tp")
    # opponent passes (32 since Nov 30 2026, scripts/research/rwa_ark_nov30/cross_cs2.py). Sums by side of a map in place
    # of a mean by player line: the same numbers, about ten times faster (Dec 21 2026, checked in --test)
    for _ in range(int(p.get("it", 6))):
        s5 = theta[five].sum(2)
        opp = np.bincount(fl, np.repeat((wg[:, None] * (s5 + slift)[:, ::-1]).ravel(), 5), n) / 5
        pri = prior
        if tp:  # shrink toward the teammates' mean (rounds-weighted over the player's maps), not toward 0
            mate = (np.bincount(fl, np.repeat((wg[:, None] * s5).ravel(), 5), n) - wsum * theta) / 4
            pri = prior + tp * mate / np.maximum(wsum, 1e-9)
        theta = (own + p["opp"] * opp + p["k"] * pri) / (wsum + p["k"])
    return theta + lift, wsum


def predict_score(M, c, p, months):
    """Walk forward: ratings at each month start predict that month's map round shares. -> (mse, mse of flat .5, n)."""
    err, base, nn = 0.0, 0.0, 0
    for mo in months:
        T = ordd(mo + "-01")
        T2 = ordd((dt.date.fromordinal(T) + dt.timedelta(days=32)).replace(day=1).isoformat())
        theta, _ = ratings(M, c, T, p)
        gi = np.where((M.gd >= T) & (M.gd < T2))[0]
        if not len(gi):
            continue
        ta = theta[M.p[M.five[gi, 0]]].sum(1)
        tb = theta[M.p[M.five[gi, 1]]].sum(1)
        y = M.y[M.five[gi, 0, 0]]
        pred = 0.5 + p.get("a", 1.0) * (ta - tb) / 200
        err += ((pred - y) ** 2).sum()
        base += ((0.5 - y) ** 2).sum()
        nn += len(gi)
    return err / nn, base / nn, nn


def logfit(x, y, l2=1e-6):
    X = np.column_stack([np.ones(len(x)), x])
    w = np.zeros(2)
    for _ in range(60):
        q = 1 / (1 + np.exp(-X @ w))
        H = (X * (q * (1 - q))[:, None]).T @ X + l2 * np.eye(2)
        w -= np.linalg.solve(H, X.T @ (q - y))
    return w


def tiers(teams, bo3, days=180):
    """Event-access tiers for the ranked teams (list of cs2.json team dicts, edited in place: tier, ev).
    Over the last `days`, every series a ranked team played is one row: its Elo and the event's bo3.gg tier. A logistic
    of 'S-tier event' on Elo gives the Elo where a team plays mostly S-tier events: the Tier 1 cut. 'S or A' gives
    Tier 2, 'S, A or B' Tier 3; below that, Tier 4. -> {"cuts": [t1, t2, t3], "n": rows, "days": days}"""
    since = (dt.date.today() - dt.timedelta(days=days)).isoformat()
    tid = {t["k"]: bo3.team_of(t["k"]) for t in teams}
    by = defaultdict(list)
    for r in bo3.mt.values():
        if (r[1] or "") >= since:
            for x in (r[2], r[3]):
                by[x].append(TIER.get(r[10], 5))
    E, Y = [], []
    for t in teams:
        ev = by.get(tid[t["k"]], []) if tid[t["k"]] else []
        t["ev"] = [round(sum(1 for v in ev if v == j) / len(ev), 2) for j in (1, 2, 3)] if ev else None
        E += [t["elo"]] * len(ev)
        Y += ev
    E, Y = (np.array(E, float) - 1400) / 100, np.array(Y)
    cuts = []
    for j in (1, 2, 3):
        w = logfit(E, (Y <= j).astype(float))
        cuts.append(round(1400 - 100 * w[0] / w[1]) if w[1] > 0 else None)
    # Tiers 5 and 6 (Nov 23 2026): below Tier 3, a team rated (player Elo + region offset, teams[].pl) under its
    # ESEA Advanced median is Tier 5, under ESEA Main's Tier 6 (data/esea_world.json, scripts/esea_world.py). NA's
    # levels for every region, so tiers stay in rating order: EU's Advanced and Main rate well above NA Advanced (Tier 4)
    lv = {}
    try:
        lv = json.loads((ROOT / "data" / "esea_world.json").read_text()).get("levels") or {}
    except (OSError, ValueError):
        pass
    for t in teams:
        t["tier"] = next((i + 1 for i, c in enumerate(cuts) if c is not None and t["elo"] >= c), 4)
        r = lv.get("NA") or {}   # one ladder for every region: EU's ESEA divisions rate above NA Advanced (Tier 4)
        if t["tier"] == 4 and t.get("pl") is not None and r.get("Advanced") is not None and t["pl"] < r["Advanced"]:
            t["tier"] = 6 if r.get("Main") is not None and t["pl"] < r["Main"] else 5
    return {"cuts": cuts, "n": int(len(Y)), "days": days,
            "esea": {g: {k: v for k, v in x.items() if k in ("Advanced", "Main")} for g, x in lv.items() if g in ("NA", "EU")}}


TUNE = ("2024-07-01", "2025-06-30")
HELD = ("2025-07-01", "2099-12-31")
DEF = {"h": 180, "k": 300, "opp": 1.0, "prior": 0.0, "a": 1.0, "it": 32}   # it: opponent passes (rwa_ark_nov30/cross_cs2.py, cross_cs2_game.py)


def months(a, b, last):
    out, d = [], dt.date.fromisoformat(a[:8] + "01")
    end = min(dt.date.fromisoformat(b), last)
    while d <= end:
        out.append(d.isoformat()[:7])
        d = (d + dt.timedelta(days=32)).replace(day=1)
    return out


def fit_scale(M, c, p, mos):
    """Least-squares a for pred = .5 + a (sum theta A - sum theta B) / 200 over the walk-forward months."""
    num = den = 0.0
    for mo in mos:
        T = ordd(mo + "-01")
        T2 = ordd((dt.date.fromordinal(T) + dt.timedelta(days=32)).replace(day=1).isoformat())
        theta, _ = ratings(M, c, T, p)
        gi = np.where((M.gd >= T) & (M.gd < T2))[0]
        x = (theta[M.p[M.five[gi, 0]]].sum(1) - theta[M.p[M.five[gi, 1]]].sum(1)) / 200
        y = M.y[M.five[gi, 0, 0]] - 0.5
        num += (x * y).sum()
        den += (x * x).sum()
    return num / den if den else 1.0


def map_sq(M, c, p, months):
    """Per-map squared errors of the walk-forward round-share prediction (as predict_score)."""
    out = []
    for mo in months:
        T = ordd(mo + "-01")
        T2 = ordd((dt.date.fromordinal(T) + dt.timedelta(days=32)).replace(day=1).isoformat())
        theta, _ = ratings(M, c, T, p)
        gi = np.where((M.gd >= T) & (M.gd < T2))[0]
        x = (theta[M.p[M.five[gi, 0]]].sum(1) - theta[M.p[M.five[gi, 1]]].sum(1)) / 200
        out.append((M.y[M.five[gi, 0, 0]] - 0.5 - p.get("a", 1.0) * x) ** 2)
    return np.concatenate(out)


def fit():
    M = Maps()
    last = min(dt.date.fromordinal(int(M.gd.max())), dt.date.fromisoformat(LOCK))
    tune_g = (M.gd < ordd(TUNE[1]))
    beta, ml, r2 = stat_weights(M, tune_g)
    cs = {pm: contributions(M, beta, ml, pm) for pm in (0.0, 0.25, 0.5, 1.0)}
    tm, hm = months(*TUNE, last), months(*HELD, last)
    # scoring months are thinned to every second month in the grid (speed); held months are all scored.
    # opp > 1 over-credits (fed back through the iteration; top-50 game test worse at 2), 0.5 lost on Nov 2: kept 1.0
    grid = []
    for h in (120, 180, 365):
        for k in (25, 50, 100):
            for pm, cc in cs.items():
                p = dict(DEF, h=h, k=k, opp=1.0, pm=pm)
                p["a"] = fit_scale(M, cc, p, tm[::2])
                e, b0, n = predict_score(M, cc, p, tm[1::2])
                grid.append((e, p))
                print(f"h {h} k {k} pm {pm} a {p['a']:.2f} mse {e:.5f} flat {b0:.5f}", file=sys.stderr)
    grid.sort(key=lambda x: x[0])
    best = grid[0][1]
    c = cs[best["pm"]]
    # tier lift, tuned on the same tune months after the grid
    lifts = []
    for g in (0.0, 0.25, 0.5, 0.75, 1.0, 1.5):
        q = dict(best, ssg=g)
        q["a"] = fit_scale(M, c, q, tm[::2])
        lifts.append((predict_score(M, c, q, tm[1::2])[0], g, q))
        print(f"lift {g} mse {lifts[-1][0]:.6f}", file=sys.stderr)
    best = min(lifts, key=lambda x: x[0])[2]
    # teammate prior: shrink toward tp x the rounds-weighted mean rating of the player's teammates instead of
    # toward 0 (scripts/cs2_nov13_research.py P1: held t by month -3.6, series model t -5.6), same tune months
    tps = []
    for g in (0.0, 0.25, 0.5, 0.75, 1.0):
        q = dict(best, tp=g)
        q["a"] = fit_scale(M, c, q, tm[::2])
        tps.append((predict_score(M, c, q, tm[1::2])[0], g, q))
        print(f"teammate prior {g} mse {tps[-1][0]:.6f}", file=sys.stderr)
    best = min(tps, key=lambda x: x[0])[2]
    out = {"beta": dict(zip(STATS, [round(float(b), 4) for b in beta])), "mline": [round(float(x), 5) for x in ml],
           "r2": round(r2, 3), "params": best, "tune": list(TUNE), "held": [HELD[0], last.isoformat()]}
    # held out: ours vs alternatives (each with its own a fit on tune), paired t on per-map squared error
    j11 = [STATS.index(x) for x in STATS if x not in ("hs", "gd")]
    X0 = M.X
    M.X = X0[:, j11]
    b11, m11, _ = stat_weights(M, tune_g)
    c_old = contributions(M, b11, m11)
    M.X = X0[:, :-1]
    b12, m12, _ = stat_weights(M, tune_g)
    c_nogd = contributions(M, b12, m12, best["pm"])
    M.X = X0
    alts = {"ARK player rating": (c, best),
            "Nov 2 rating (no headshots, damage taken, plus-minus or tier lift)": (c_old, dict(DEF, h=180, k=50, opp=1.0)),
            "no damage taken": (c_nogd, best),
            "no plus-minus": (cs[0.0], dict(best, pm=0.0)),
            "no tier lift": (c, dict(best, ssg=0.0)),
            "no teammate prior": (c, dict(best, tp=0.0)),
            "no opponent credit": (c, dict(best, opp=0.0)),
            "kills minus deaths per round": ((M.X[:, 0] - M.X[:, 1]) * 100 / 2, best)}
    score, e_ours = [], None
    for nm, (cc, pp) in alts.items():
        pp = dict(pp)
        pp["a"] = fit_scale(M, cc, pp, tm[::2])
        e = map_sq(M, cc, pp, hm)
        b0 = map_sq(M, cc, dict(pp, a=0.0), hm).mean()
        if e_ours is None:
            e_ours = e
        dl = e - e_ours
        score.append({"name": nm, "mse": round(float(e.mean()), 6), "flat": round(float(b0), 6), "n": len(e),
                      "r2": round(float(1 - e.mean() / b0), 4),
                      "t": round(float(dl.mean() / (dl.std() + 1e-12) * math.sqrt(len(dl))), 2)})
        print(nm, score[-1], file=sys.stderr)
    out["score"] = score
    out["mapOffsets"] = map_offset_score(M, c, best, tm, hm)
    print("map offsets", out["mapOffsets"], file=sys.stderr)
    pdir = load_pdir()
    out["mapOffsets"]["on"] = on = cs2_sig.on(rp=best)
    out["prospects"] = prospect_fit(M, c, best, pdir)
    print("prospects", json.dumps(out["prospects"], default=str)[:1500], file=sys.stderr)
    out["aging"] = ag = aging_fit(M, c, best, pdir)
    print("aging", ag, file=sys.stderr)
    out["value"] = fee_fit(M, c, best, pdir, ag, best["a"], cs2_bo3.Bo3())
    print("value", out["value"], file=sys.stderr)
    for k in ("prospects", "aging", "value"):
        if out[k]:
            out[k]["on"] = on
    out["game"] = game_test(M, c, best)
    print("game", out["game"], file=sys.stderr)
    FIT.write_text(json.dumps(out, indent=1))
    return out


def window_stats(M, c, theta, T0, T1, p):
    """Rounds-weighted mean of opponent-credited contributions over maps in [T0, T1) (no shrink, no decay), with the
    opponents' ratings theta. -> (mean per player, rounds per player)."""
    m = (M.d >= T0) & (M.d < T1)
    opp = theta[M.p][M.five[M.g, 1 - M.side]].mean(1)
    adj = c + p["opp"] * opp
    n = len(M.pids)
    w = M.R * m
    r = np.bincount(M.p, w, n)
    return np.bincount(M.p, w * adj, n) / np.maximum(r, 1), r


KMAP = 1000      # player x map offsets: rounds of shrink toward 0 (metric audit Nov 24 2026, P2)


def map_key(g):
    """a Maps game's map name, one spelling per map (bo3.gg lists de_mirage, de_Mirage and cache)"""
    return (g[7] or "").lower().removeprefix("de_")


def map_offsets(M, c, theta, T, p, k=KMAP):
    """Player x map offsets as of day T: each player's opponent-credited contribution minus his rating on each map,
    decayed like the rating (half-life p['h']) and shrunk k rounds toward 0. Rating + offset predicts that map's round
    share better than the rating alone: held Jul 2025 - Oct 2026 map MSE .027816 -> .027691 (t by month -7.0, 15/16;
    tune t -3.7; scripts/research/metric_audit_nov24/cs2/candidates.py P2). -> (offsets [player, map], map names)."""
    names_ = sorted({map_key(g) for g in M.games})
    code = {x: j for j, x in enumerate(names_)}
    mc = np.array([code[map_key(g)] for g in M.games])[M.g]
    m = M.d < T
    w = M.R * np.exp(-(T - M.d) * math.log(2) / p["h"]) * m
    opp = theta[M.p][M.five[M.g, 1 - M.side]].mean(1)
    res = c + p["opp"] * opp - theta[M.p]
    key_ = M.p * len(names_) + mc
    nk = len(M.pids) * len(names_)
    off = np.bincount(key_, w * res, nk) / (np.bincount(key_, w, nk) + k)
    return off.reshape(len(M.pids), len(names_)), names_


def map_offset_score(M, c, p, tm, hm, k=KMAP):
    """Walk forward as map_sq: ratings (+ map offsets) at each month start -> that month's map round shares; scale a
    fit on tune months [::2] for each. -> held MSE with and without the offsets, t by month (negative = offsets better)."""
    def month(mo, use):
        T = ordd(mo + "-01")
        T2 = ordd((dt.date.fromordinal(T) + dt.timedelta(days=32)).replace(day=1).isoformat())
        th, _ = ratings(M, c, T, p)
        gi = np.where((M.gd >= T) & (M.gd < T2))[0]
        va, vb = th[M.p[M.five[gi, 0]]], th[M.p[M.five[gi, 1]]]
        if use:
            off, nm = map_offsets(M, c, th, T, p, k)
            code = {x: j for j, x in enumerate(nm)}
            mj = np.array([code[map_key(M.games[g])] for g in gi])[:, None]
            va, vb = va + off[M.p[M.five[gi, 0]], mj], vb + off[M.p[M.five[gi, 1]], mj]
        return (va.sum(1) - vb.sum(1)) / 200, M.y[M.five[gi, 0, 0]] - 0.5
    out, per = {}, {}
    for use in (False, True):
        xy = [month(mo, use) for mo in tm[::2]]
        a = sum((x * y).sum() for x, y in xy) / sum((x * x).sum() for x, y in xy)
        per[use] = [float(((y - a * x) ** 2).mean()) for x, y in (month(mo, use) for mo in hm)]
        out["mse1" if use else "mse0"] = round(float(np.mean(per[use])), 6)
    d = np.array(per[True]) - np.array(per[False])
    out.update(k=k, months=len(hm), t=round(float(d.mean() / (d.std(ddof=1) / math.sqrt(len(d)) + 1e-12)), 2),
               better=int((d < 0).sum()))
    return out


def s_maps(M, T):
    """Maps each player has played at S-tier events before day T."""
    return np.bincount(M.p, (M.tier == 1) & (M.d < T), len(M.pids))


def ages(M, pdir, T):
    out = np.full(len(M.pids), np.nan)
    for i, pid in enumerate(M.pids):
        b = (pdir.get(str(pid)) or [None] * 3)[2]
        if b:
            try:
                out[i] = (T - ordd(b)) / 365.25
            except ValueError:
                pass
    return out


def prospect_rows(M, c, p, T, pdir, min_r=1000, recent=120):
    """Prospect pool at day T, as the live list takes it: under T1_MAPS S-tier maps, min_r+ rounds in the last year and
    a map in the last `recent` days. (Fit on 600+ rounds with no recency rule, the kept model's held MSE on the live
    rule's rows was .841 against .798 fit on them, t -12.6.) -> dict of arrays."""
    th, _ = ratings(M, c, T, p)
    th6, _ = ratings(M, c, T - 182, p)
    _, r12 = window_stats(M, c, th, T - 365, T, p)
    sm = s_maps(M, T)
    lastd = np.zeros(len(M.pids))
    m = M.d < T
    np.maximum.at(lastd, M.p[m], M.d[m])
    ok = (sm < T1_MAPS) & (r12 >= min_r) & (lastd >= T - recent)
    return {"i": np.where(ok)[0], "th": th, "rise": th - th6, "r12": r12, "age": ages(M, pdir, T), "sm": sm,
            "ss": sa_share(M, T)}


def sa_share(M, T):
    """Share of each player's rounds over the last year played at S- or A-tier events (bo3.gg tiers)."""
    m = (M.d >= T - 365) & (M.d < T)
    n = len(M.pids)
    return np.bincount(M.p, M.R * m * (M.tier <= 2), n) / np.maximum(np.bincount(M.p, M.R * m, n), 1)


def ols(X, y, w=None):
    w = np.ones(len(y)) if w is None else w
    Xw = X * w[:, None]
    return np.linalg.lstsq(Xw.T @ X + 1e-6 * np.eye(X.shape[1]), Xw.T @ y, rcond=None)[0]


def prospect_fit(M, c, p, pdir):
    """Walk forward over quarterly cutoffs: a prospect's rating over the next 12 months (opponent-credited, 600+
    rounds) from his rating now, his 6-month rise and age. Tune cutoffs before HELD, scored on the rest.
    The target is the rating of those who go on to play 600+ rounds (68% of a pool; the rest finish about 1.0 under
    the projection). A two-part target, P(600+ rounds) x that rating + the rest's partial lines, was tested on the
    held cutoffs over everyone with 100+ later rounds and lost: MSE .941 -> 1.141 round-weighted (t +13.0), 1.518 ->
    1.518 equal-weighted (t 0.0), .872 -> 1.096 on the 600+ rows."""
    last = min(int(M.gd.max()), ordd(LOCK))   # no cutoff whose outcome year reaches into the lockbox
    cuts = []
    d = dt.date(2024, 10, 1)
    while d.toordinal() + 365 <= last:
        cuts.append(d.toordinal())
        d = (d + dt.timedelta(days=92)).replace(day=1)
    data = []
    for T in cuts:
        pr = prospect_rows(M, c, p, T, pdir)
        thF, _ = ratings(M, c, T + 365, p)
        fut, rf = window_stats(M, c, thF, T, T + 365, p)
        i = pr["i"][rf[pr["i"]] >= 600]
        # reached T1: 20+ S-tier maps within the next year
        reach = (s_maps(M, T + 365) - pr["sm"])[pr["i"]] >= T1_MAPS
        data.append({"T": T, "i": i, "th": pr["th"][i], "rise": pr["rise"][i], "age": pr["age"][i], "y": fut[i],
                     "ss": pr["ss"][i], "w": np.minimum(rf[i], 3000), "reach_all": reach, "th_all": pr["th"][pr["i"]],
                     "rise_all": pr["rise"][pr["i"]], "ss_all": pr["ss"][pr["i"]]})
    tune = [x for x in data if dt.date.fromordinal(x["T"]).isoformat() < HELD[0]]
    held = [x for x in data if dt.date.fromordinal(x["T"]).isoformat() >= HELD[0]]
    if not tune or not held:
        return None

    def stack(xs, cols):
        X = np.concatenate([np.column_stack([np.ones(len(x["y"]))] + [np.nan_to_num(x[k] - (22 if k == "age" else 0))
                                                                      for k in cols]) for x in xs])
        return X, np.concatenate([x["y"] for x in xs]), np.concatenate([x["w"] for x in xs])
    res = {}
    for nm, cols in (("rating now", ["th"]), ("rating + rise", ["th", "rise"]), ("rating + age", ["th", "age"]),
                     ("rating + rise + age", ["th", "rise", "age"]),
                     # Nov 3: share of last year's rounds at S/A-tier events (scripts/cs2_nov03_research.py, t -5.9)
                     ("rating + age + S/A share", ["th", "age", "ss"])):
        X, y, w = stack(tune, cols)
        b = ols(X, y, w)
        Xh, yh, wh = stack(held, cols)
        e = yh - Xh @ b
        res[nm] = {"cols": cols, "b": [round(float(v), 4) for v in b], "mse": float((wh * e * e).sum() / wh.sum()),
                   "n": int(len(yh)), "e": e, "w": wh}
    be, bmse = res["rating now"]["e"], res["rating now"]["mse"]
    for nm, r in res.items():
        dlt = r["w"] * (r["e"] ** 2 - be ** 2)
        r["t"] = round(float(dlt.mean() / (dlt.std() + 1e-12) * math.sqrt(len(dlt))), 2)
        r["dmse"] = round(r["mse"] - bmse, 4)
        r["mse"] = round(r["mse"], 4)
    # the S/A share term on its own: against rating + age
    ra_, rs_ = res["rating + age"], res["rating + age + S/A share"]
    dl = rs_["w"] * (rs_["e"] ** 2 - ra_["e"] ** 2)
    rs_["tTerm"] = round(float(dl.mean() / (dl.std() + 1e-12) * math.sqrt(len(dl))), 2)
    for r in res.values():
        del r["e"], r["w"]
    # reach model: logistic of reaching T1 within a year on rating and rise (all prospects, not only 600+ later)
    def reach_fit(cols):
        Xr = np.concatenate([np.column_stack([np.ones(len(x["th_all"]))] + [x[k] for k in cols]) for x in tune])
        yr = np.concatenate([x["reach_all"] for x in tune]).astype(float)
        wr = np.zeros(Xr.shape[1])
        for _ in range(50):
            q = 1 / (1 + np.exp(-Xr @ wr))
            wr -= np.linalg.solve((Xr * (q * (1 - q))[:, None]).T @ Xr + 1e-6 * np.eye(len(wr)), Xr.T @ (q - yr))
        Xrh = np.concatenate([np.column_stack([np.ones(len(x["th_all"]))] + [x[k] for k in cols]) for x in held])
        yrh = np.concatenate([x["reach_all"] for x in held]).astype(float)
        qh = np.clip(1 / (1 + np.exp(-Xrh @ wr)), 1e-6, 1 - 1e-6)
        return wr, -(yrh * np.log(qh) + (1 - yrh) * np.log(1 - qh)), yr, yrh
    wr, lh, yr, yrh = reach_fit(["th_all", "rise_all"])
    wr2, lh2, _, _ = reach_fit(["th_all", "rise_all", "ss_all"])
    dl = lh2 - lh
    t_ss = round(float(dl.mean() / (dl.std() + 1e-12) * math.sqrt(len(dl))), 2)
    if t_ss < -3.3:  # Bonferroni cut of the Nov 3 test batch
        wr, lh = wr2, lh2
    llh = float(lh.mean())
    pb = yr.mean()
    llb = float(-(yrh * np.log(pb) + (1 - yrh) * np.log(1 - pb)).mean())
    # passing terms (held t < -2 and lower mse) are kept
    keep = "rating now"
    rs_ = res["rating + age + S/A share"]
    if rs_["t"] < -2 and res["rating + age"]["t"] < -2 and rs_["tTerm"] < -3.3:  # term clears the Bonferroni cut
        keep = "rating + age + S/A share"
    for nm in ("rating + rise + age", "rating + rise", "rating + age") if keep == "rating now" else ():
        r = res[nm]
        if r["t"] < -2 and all(res[x]["t"] < -2 for x in (["rating + " + c for c in ("rise", "age") if c in r["cols"]]
                                                          if nm.count("+") == 2 else [nm])):
            keep = nm
            break
    return {"models": res, "keep": keep, "cuts": [dt.date.fromordinal(x["T"]).isoformat() for x in data],
            "nTune": int(sum(len(x["y"]) for x in tune)),
            "reach": {"w": [round(float(v), 4) for v in wr], "tShare": t_ss, "ll": round(llh, 4), "llBase": round(llb, 4),
                      "rate": round(float(yrh.mean()), 3), "n": int(len(yrh))}}


def nick_index(M, bo3):
    """(nick key, team key) -> player id index and nick key -> the index with the most maps (Valve rosters are nicks)."""
    by = defaultdict(lambda: defaultdict(int))
    byt = {}
    for i, (pi, tid) in enumerate(zip(M.p, M.team)):
        nk = names.key(M.nick.get(M.pids[pi]) or "")
        by[nk][pi] += 1
        byt[(nk, bo3.k(int(tid)))] = pi
    return {k: max(v, key=v.get) for k, v in by.items()}, byt


class Snaps:
    """Ratings at a day (maps before it), kept for the run and on disk (scripts/.cache/cs2, one file per settings +
    data state) so the monthly fits that replay every series (game_test, cs2_events, cs2_pickem) share them."""

    def __init__(self, M, c, p):
        import hashlib
        self.M, self.c, self.p, self.th, self.new = M, c, p, {}, 0
        sig = json.dumps([sorted(p.items()), round(float(c.sum()), 6), round(float(np.abs(c).sum()), 4), len(M.p),
                          len(M.pids), int(M.d.max())], default=float)
        self.f = ROOT / "scripts" / ".cache" / "cs2" / f"rwa_snaps_{hashlib.sha1(sig.encode()).hexdigest()[:12]}.npz"
        try:
            with np.load(self.f) as z:
                self.th = {int(k): z[k] for k in z.files}
        except (OSError, ValueError):
            pass

    def at(self, T):
        if T not in self.th:
            self.th[T] = ratings(self.M, self.c, T, self.p)[0].astype(np.float32)
            self.new += 1
        return self.th[T]

    def save(self):
        if self.new < 20:
            return
        try:
            self.f.parent.mkdir(parents=True, exist_ok=True)
            for old in self.f.parent.glob("rwa_snaps_*.npz"):
                old.unlink()
            np.savez(self.f, **{str(k): v for k, v in self.th.items()})
            self.new = 0
        except OSError as e:
            print("rating snapshots not cached:", e, file=sys.stderr)


RS_HL, RS_LAM = 365, 80   # half-life in days and ridge in maps, picked on tune (scripts/research/audit_dec21/cs2, family A3)


class RoundShare:
    """A player's round share beyond his ARKRWA (Dec 21 2026): every map of the last years at once, its round share less what
    the ten players' ARKRWA called, regressed on who played for whom (ridge toward 0, one-year half-life, rounds as
    weights). ARKRWA credits a map through the box score and one opponent mean at a time; this reads what is left through
    shared lineups. Solved on the 1st and the 16th of a month from the maps before that day, in the test and in the serve."""

    def __init__(self, M, snaps):
        self.M, self.snaps = M, snaps
        F = M.p[M.five]                      # (maps, 2, 5); side 0 won
        self.A = np.concatenate([F[:, 0], F[:, 1]], 1)
        self.y = np.array([g[4] / (g[4] + g[5]) - .5 for g in M.games]) * 100
        self.sg = np.array([1.] * 5 + [-1.] * 5)
        self.b, self.last = {}, np.zeros(len(M.pids))

    @staticmethod
    def day(T):
        d = dt.date.fromordinal(T)
        return d.replace(day=1 if d.day < 16 else 16).toordinal()

    def at(self, T):
        T = self.day(T)
        if T in self.b:
            return self.b[T]
        M, n = self.M, len(self.M.pids)
        ok = M.gd < T
        A = self.A[ok]
        th = self.snaps.at(T)
        res = self.y[ok] - self.snaps.p["a"] * (th[A] * self.sg).sum(1) / 2
        w = np.exp(-(T - M.gd[ok]) * math.log(2) / RS_HL) * M.gR[ok] / 21
        flat = A.ravel()

        def op(v):
            return np.bincount(flat, (((v[A] * self.sg).sum(1) * w)[:, None] * self.sg).ravel(), n) + RS_LAM * v
        rhs = np.bincount(flat, ((res * w)[:, None] * self.sg).ravel(), n)
        b = self.last.copy()                 # conjugate gradient from the solve before
        r = rhs - op(b)
        q, rs = r.copy(), r @ r
        for _ in range(400):
            if rs < 1e-12 * (rhs @ rhs + 1e-9):
                break
            Aq = op(q)
            al = rs / (q @ Aq)
            b, r = b + al * q, r - al * Aq
            rn = r @ r
            q, rs = r + rn / rs * q, rn
        self.b[T] = self.last = b
        return b


def five_mean(v, ix):
    """Mean of the five's rated players (None under three)."""
    v = [v[i] for i in ix if i is not None]
    return float(np.mean(v)) if len(v) >= 3 else None


def game_test(M, c, p):
    """Do the five's mean ARKRWA (z) and round share beyond it (r, RoundShare) add to the series model (player Elo + VRS +
    team map rating)? Ratings as of the series' day (maps before it): the form Live serves for upcoming series.
    Until Nov 27 2026 the fit read each month's first day while the serve read today (scripts/research/ctx_nov27/tcs,
    pre-registered: held Jul 2025 - Nov 10 2026 log loss month fit .5954 -> day fit .5946, t by month -0.6, 10/17
    months, top 50 even: an alignment, not a gain). Same tune / held windows and tiered logistic as cs2_model --fit.
    `all` / `top50`: ARKRWA beside the first three; `share`: round share beside those four; `w` holds the terms still on."""
    import cs2_model as CM
    H = json.load(gzip.open(CM.HIST))
    series = [r for r in H["series"] if r[6] == "vrs"]
    vrs = CM.Vrs(H["vrs"])
    bo3 = cs2_bo3.Bo3()
    ep = json.loads(CM.FIT.read_text())["params"]
    rows, _ = CM.replay(series, vrs, ep, bo3=bo3)
    rows = [r for r in rows if CM.TUNE[0] <= r["d"] <= LOCK]
    nk, nkt = nick_index(M, bo3)
    snaps = Snaps(M, c, p)
    share = RoundShare(M, snaps)
    for r in rows:
        T = ordd(r["d"])
        ia, ib = ([nkt.get((names.key(q), k), nk.get(names.key(q))) for q in ros or []]
                  for ros, k in ((r["r"][4], r["a"]), (r["r"][5], r["b"])))
        a, b = five_mean(snaps.at(T), ia), five_mean(snaps.at(T), ib)
        r["zok"] = a is not None and b is not None
        r["z"] = (a - b) / 10 if r["zok"] else 0.0
        r["share"] = five_mean(share.at(T), ia) - five_mean(share.at(T), ib) if r["zok"] else 0.0
    snaps.save()
    tr = [r for r in rows if r["d"] <= CM.TUNE[1]]
    he = [r for r in rows if r["d"] >= CM.HELD[0]]
    s = np.array([r["s"] for r in he])
    top = np.array([r["top"] for r in he])
    mo = np.array([r["d"][:7] for r in he])
    cols, L, W = ("x", "v", "t", "z", "share"), {}, {}
    for k in (3, 4, 5):
        f = lambda rr: np.array([[r[c_] for c_ in cols[:k]] for r in rr])
        q, W[k] = np.zeros(len(he)), {}
        for tier in (True, False):
            t_ = [r for r in tr if r["top"] == tier]
            w = CM.fitlog(f(t_), np.array([r["s"] for r in t_]))
            W[k]["top" if tier else "rest"] = [round(float(z), 4) for z in w]
            q[top == tier] = 1 / (1 + np.exp(-f([r for r in he if r["top"] == tier]) @ w))
        L[k] = CM.ll(q, s)

    def beside(k):
        out = {}
        for nm, m in (("all", np.ones(len(he), bool)), ("top50", top)):
            dl = (L[k + 1] - L[k])[m]
            by = np.array([dl[mo[m] == x].mean() for x in np.unique(mo[m])])
            out[nm] = {"n": int(m.sum()), "ll0": round(float(L[k][m].mean()), 5), "ll1": round(float(L[k + 1][m].mean()), 5),
                       "t": round(float(dl.mean() / (dl.std() + 1e-12) * math.sqrt(len(dl))), 2),
                       "tM": round(float(by.mean() / (by.std(ddof=1) + 1e-12) * math.sqrt(len(by))), 2),
                       "months": [int((by < 0).sum()), len(by)]}
        return out
    res = {"on": cs2_sig.on(1, 1, p, ep), "to": LOCK, "n": len(he),
           "coverage": round(float(np.mean([r["zok"] for r in he])), 3), "w": W[4], **beside(3), "share": beside(4)}
    if term_on(res["share"]):
        res["w"] = W[5]
    return res


def term_on(g):
    """Whether a shipped player term stays in the series chance after a refit of game_test. A term ships once, through its
    registered gate. A refit then takes it down when it reads worse, and noise around the ship line does not: off when the
    held log loss is not lower on every series, or the top-50 series are worse at t >= 1 by month (the retune loop's line in
    scripts/cs2_ark_loop.py). Until Dec 21 2026 each refit had to clear t < -2 on both again, and the Dec 1 refit (top 50 t
    -1.96, a lower log loss than the refit before it) took ARKRWA out of the ARK Ranking for three weeks unseen."""
    if not g.get("all"):
        return False
    return g["all"]["ll1"] < g["all"]["ll0"] and g["top50"].get("tM", 9.0) < 1


class Live:
    """Player terms for the live series model (scripts/cs2_model.py), A minus B: the five's mean ARKRWA / 10 and, while its
    weight is in the fit, the five's mean round share beyond it. Ratings as of the series' day for a played series (as in
    game_test) and today's for an upcoming one: one form in the fit and the serve. Off (w None) only when term_on() says so,
    and then it says it out loud."""

    def __init__(self, bo3):
        fj = json.loads(FIT.read_text()) if FIT.exists() else {}
        g = fj.get("game") or {}
        err = cs2_sig.check(only=[("cs2_players_fit.json", "game")])
        if err:
            raise SystemExit("\n".join(err))
        self.w = g["w"] if term_on(g) else None
        self.k = len(self.w["top"]) - 3 if self.w else 0     # player terms in the chance
        if not self.w:
            print("cs2: the player rating term is OUT of the series chance", {k: g.get(k) for k in ("all", "top50")})
            return
        self.p = fj["params"]
        self.M = Maps()
        self.c = contributions(self.M, np.array([fj["beta"][k] for k in STATS]), np.array(fj["mline"]),
                               self.p.get("pm", 0.0))
        self.nk, self.nkt = nick_index(self.M, bo3)
        self.snaps = Snaps(self.M, self.c, self.p)
        self.share = RoundShare(self.M, self.snaps)
        self.now = None

    def _sides(self, ra, ka, rb, kb):
        return [[self.nkt.get((names.key(q), k), self.nk.get(names.key(q))) for q in ros or []] for ros, k in ((ra, ka), (rb, kb))]

    def terms(self, ra, ka, rb, kb, d):
        """[ARKRWA gap / 10, round share gap] as far as the fit has weights for them (zeros with under three rated players
        on a side)."""
        if d == "now":  # today's ratings, for upcoming series
            if self.now is None:
                self.now = ratings(self.M, self.c, dt.date.today().toordinal() + 1, self.p)[0]
            th, T = self.now, dt.date.today().toordinal()
        else:
            T = ordd(d)
            th = self.snaps.at(T)
            if self.snaps.new >= 200:   # a full replay: keep the days for the next script of the run
                self.snaps.save()
        ia, ib = self._sides(ra, ka, rb, kb)
        a, b = five_mean(th, ia), five_mean(th, ib)
        if a is None or b is None:
            return [0.0] * self.k
        out = [(a - b) / 10]
        if self.k > 1:
            s = self.share.at(T)
            out.append(five_mean(s, ia) - five_mean(s, ib))
        return out

    def z(self, ra, ka, rb, kb, d):
        return self.terms(ra, ka, rb, kb, d)[0] if self.w else 0.0


def load_pdir():
    try:
        with gzip.open(PS.PDIR, "rt") as fh:
            return json.load(fh)
    except (FileNotFoundError, OSError, ValueError):
        return {}


def aging_fit(M, c, p, pdir):
    """Next year's rating from this year's (shrunk) rating and age: fut = b0 + b1 th + b2 (age-24) + b3 (age-24)^2,
    quarterly cutoffs, players with 1000+ rounds in both years."""
    last = min(int(M.gd.max()), ordd(LOCK))
    X, y, w = [], [], []
    d = dt.date(2024, 7, 1)
    while d.toordinal() + 365 <= last:
        T = d.toordinal()
        th, _ = ratings(M, c, T, p)
        _, r0 = window_stats(M, c, th, T - 365, T, p)
        thF, _ = ratings(M, c, T + 365, p)
        fut, r1 = window_stats(M, c, thF, T, T + 365, p)
        ag = ages(M, pdir, T)
        ok = (r0 >= 1000) & (r1 >= 1000) & ~np.isnan(ag) & (ag > 15) & (ag < 40)
        a = ag[ok] - 24
        X += list(np.column_stack([np.ones(ok.sum()), th[ok], a, a * a]))
        y += list(fut[ok])
        w += list(np.minimum(r1[ok], 3000))
        d = (d + dt.timedelta(days=92)).replace(day=1)
    X, y, w = np.array(X), np.array(y), np.array(w)
    b = ols(X, y, w)
    return {"b": [round(float(v), 5) for v in b], "n": int(len(y)),
            "peak": (round(24 - b[2] / (2 * b[3]), 1) if b[3] < 0 and 16 < 24 - b[2] / (2 * b[3]) < 40 else None)}


def project(th, age, ag, years=2):
    """Ratings for the next `years` seasons through the aging fit (age unknown: 24)."""
    b = ag["b"]
    out, x, a = [], th, (age if age == age and age else 24.0)
    for _ in range(years):
        x = b[0] + b[1] * x + b[2] * (a - 24) + b[3] * (a - 24) ** 2
        out.append(x)
        a += 1
    return out


def value(th, age, repl, ag, v, scale_a):
    """Transfer value (USD): sum over the next two seasons (15% a year discount) of A (exp(b E) - 1), E = round win %
    the player adds over a replacement-level player (scale_a x (rating - replacement) / 2)."""
    tot = 0.0
    for y, x in enumerate(project(th, age, ag)):
        e = max(0.0, scale_a * (x - repl) / 2)
        tot += 0.85 ** y * (math.exp(v["b"] * e) - 1)
    return v["A"] * tot


def fee_fit(M, c, p, pdir, ag, scale_a, bo3):
    """Fit A and b of value() on the reported fees: rating and age at the player's first map for the buying team."""
    fees = json.loads(FEES.read_text())["fees"] if FEES.exists() else []
    pts = []
    nk, _ = nick_index(M, bo3)
    for f in fees:
        pi = nk.get(names.key(f["nick"]))
        if pi is None:
            continue
        rows = np.where(M.p == pi)[0]
        to = key(f["to"])
        new = [i for i in rows if bo3.k(int(M.team[i])) == to]
        if not new:
            continue
        T = int(min(M.d[i] for i in new))
        th, _ = ratings(M, c, T, p)
        rr = window_stats(M, c, th, T - 365, T, p)[1]
        act = rr >= 1000
        if rr[pi] < 1000:  # no year of maps before the move (sh1ro moved before the stats start)
            continue
        repl = float(np.median(th[act]))
        age = ages(M, pdir, T)[pi]
        pts.append({"nick": f["nick"], "usd": f["usd"], "date": dt.date.fromordinal(T).isoformat(),
                    "th": round(float(th[pi]), 3), "age": None if age != age else round(float(age), 2),
                    "repl": round(repl, 3), "rounds": int(rr[pi])})
    best = None
    for b in np.arange(0.01, 3.01, 0.01):
        g = [sum(0.85 ** y * (math.exp(b * max(0, scale_a * (x - q["repl"]) / 2)) - 1)
                 for y, x in enumerate(project(q["th"], q["age"] or 24, ag))) for q in pts]
        if min(g) <= 0:
            continue
        la = np.mean([math.log(q["usd"]) - math.log(x) for q, x in zip(pts, g)])
        err = np.mean([(math.log(q["usd"]) - la - math.log(x)) ** 2 for q, x in zip(pts, g)])
        if best is None or err < best[0]:
            best = (err, float(b), float(math.exp(la)))
    if best is None:
        return None
    v = {"A": round(best[2]), "b": round(best[1], 2), "rmseLog": round(math.sqrt(best[0]), 3), "n": len(pts),
         "fx": round(math.exp(math.sqrt(best[0])), 2)}
    for q in pts:
        q["xtv"] = round(value(q["th"], q["age"] or 24, q["repl"], ag, v, scale_a))
    v["pts"] = pts
    return v


def nat_code(c):
    """bo3.gg country code as the flag file's name (iso2, lower case); "UNKNOWN" or blank = None (no flag to draw)"""
    c = (c or "").strip().lower()
    return c if len(c) == 2 and c.isalpha() else None


# the regions of scripts/team_flag.mjs (the 1NT pages' rule; keep the two lists equal, `--test` checks the cases)
_REG = {
    "r-na": "us ca mx pr vi gt bz sv hn ni cr pa cu do ht jm bs bb tt ag dm gd kn lc vc bm gl",
    "r-sa": "ar bo br cl co ec gy py pe sr uy ve fk gf",
    "eu": "al ad at by be ba bg hr cy cz dk ee fo fi fr de gi gr hu is ie im it xk lv li lt lu mt md mc me nl mk no pl pt ro ru sm rs sk si es se ch ua gb va tr ge am az kz",
    "r-asia": "cn jp kr kp tw hk mo mn in pk bd lk np bt mv id my sg th vn ph kh la mm bn tl ae sa qa kw bh om ye iq ir jo lb sy il ps af uz tm tj kg",
    "r-oce": "au nz fj pg nc pf ws to vu sb ki fm mh pw nr tv",
    "r-af": "za ng eg ma dz tn ly ke gh et tz ug rw sn ci cm ao mz zm zw bw na mg mu sd ss so dj er ml ne td bf bj tg gn sl lr gm gw cv mr ga cg cd cf gq st sc km ls sz mw bi",
}
REGION = {c: r for r, cs in _REG.items() for c in cs.split()}


def team_flag(nats):
    """Team flag from the latest five's nationalities (Noah, Nov 30): the country 3+ of them share, else the region 3+
    share ("r-na", "r-sa", "r-asia", "r-oce", "r-af"; a European majority keeps "eu"), else "eu" (a mixed roster); None
    when fewer than 3 nationalities are known."""
    cc = [(n or "").lower() for n in nats if n][:5]
    if len(cc) < 3:
        return None
    code, k = Counter(cc).most_common(1)[0]
    if k >= 3:
        return code
    rr = Counter(REGION[c] for c in cc if c in REGION).most_common(1)
    return rr[0][0] if rr and rr[0][1] >= 3 else "eu"


def fv_of(x, mu, sd):
    return int(min(80, max(20, round(50 + 10 * (x - mu) / sd))))


def build():
    err = cs2_sig.check(only=[b[:2] for b in cs2_sig.BLOCKS if b[0] in ("cs2_players_fit.json", "cs2_proj_fit.json")])
    if err:
        raise SystemExit("\n".join(err))
    fitj = json.loads(FIT.read_text())
    p = fitj["params"]
    M = Maps()
    beta = np.array([fitj["beta"][k] for k in STATS])
    c = contributions(M, beta, np.array(fitj["mline"]), p.get("pm", 0.0))
    today = dt.date.today()
    T = today.toordinal() + 1
    th, _ = ratings(M, c, T, p)
    th90, _ = ratings(M, c, T - 90, p)
    th6, _ = ratings(M, c, T - 182, p)
    w12m, r12 = window_stats(M, c, th, T - 365, T, p)
    # the last year's ARKRWA with no decay and no shrink (+ the board's tier lift): the season-only number RAR is built on,
    # the same form as the all-time player-seasons (scripts/alltime.py cs2_players)
    s12 = w12m + (p.get("ssg", 0.0) * sa_share(M, T) if p.get("ssg") else 0.0)
    m12 = np.bincount(M.p, M.d >= T - 365, len(M.pids))
    sm = s_maps(M, T)
    # per-map ARKRWA offsets (metric audit Nov 24 2026, P2): shown for maps with 100+ rounds in the last year
    moff, mnames = map_offsets(M, c, th, T, p)
    mcode = {x: j for j, x in enumerate(mnames)}
    mrow = np.array([mcode[map_key(g)] for g in M.games])[M.g]
    mr12 = np.bincount(M.p * len(mnames) + mrow, M.R * (M.d >= T - 365),
                       len(M.pids) * len(mnames)).reshape(len(M.pids), len(mnames))
    pdir = load_pdir()
    age = ages(M, pdir, T)
    bo3 = cs2_bo3.Bo3()
    cs = json.loads((ROOT / "data" / "cs2.json").read_text())
    tinfo = {t["k"]: t for t in cs["teams"]}
    tname = {}
    for r in sorted(bo3.mt.values(), key=lambda r: r[1]):
        tname[r[2]], tname[r[3]] = r[4], r[5]
    # latest map per player: team, date
    order = np.argsort(M.d, kind="stable")
    lastrow = {}
    for i in order:
        lastrow[M.p[i]] = i
    # the team a player is shown on: his latest club map (a national squad's maps count for him but are no move; until
    # Jan 2 2027 the November world championship had 15 players listed on Romania, Denmark and the like)
    nats = {t for t, n in tname.items() if nation(n)}
    lastclub = {}
    for i in order:
        if int(M.team[i]) not in nats:
            lastclub[M.p[i]] = i
    club = lambda i: int(M.team[lastclub[i]]) if i in lastclub else -1  # noqa: E731
    # per-round stat lines over the last year
    w12 = M.R * (M.d >= T - 365)
    agg = {k: np.bincount(M.p, w12 * M.X[:, j], len(M.pids)) / np.maximum(r12, 1) for j, k in enumerate(STATS)}
    act = (r12 >= 1000) & np.array([M.d[lastrow[i]] >= T - 120 if i in lastrow else False for i in range(len(M.pids))])
    repl = float(np.median(th[act]))
    repl12 = float(np.median(s12[act]))   # replacement on the season-only scale (RAR); repl stays the rating's (xTV)
    a = p["a"]
    ag = fitj["aging"]
    v = fitj.get("value")
    t1 = [i for i in np.where(act)[0] if tinfo.get(bo3.k(club(i)), {}).get("tier") == 1]
    mu1, sd1 = float(np.mean(th[t1])), float(np.std(th[t1]) or 1)
    # team ARKRWA: the five's ARKRWA summed (5 x the mean of those with stats, 3+ needed) = round win % above 50 against a
    # five of average Tier-1 players. The same five-mean is the model's player term (Live), so this is display only.
    nk, nkt = nick_index(M, bo3)
    for t in cs["teams"]:
        ix = [nkt.get((names.key(q), t["k"]), nk.get(names.key(q))) for q in t.get("ros") or []]
        tv = [th[i] for i in ix if i is not None]
        t["rwa"] = round(float(a / 2 * 5 * (np.mean(tv) - mu1)), 1) if len(tv) >= 3 else None
        t["fl"] = team_flag([(pdir.get(str(int(M.pids[i]))) or [None] * 4)[3] for i in ix if i is not None])
    by_rwa = sorted((t for t in cs["teams"] if t["rwa"] is not None), key=lambda t: -t["rwa"])
    for j, t in enumerate(by_rwa):
        t["rwaRk"] = j + 1
    (ROOT / "data" / "cs2.json").write_text(json.dumps(cs, separators=(",", ":")))

    # 6-month projection (scripts/cs2_proj_research.py -> data/cs2_proj_fit.json): rating over the pool mean, age
    pj = {}
    try:
        pj = json.loads((ROOT / "data" / "cs2_proj_fit.json").read_text())
    except (OSError, ValueError):
        pass
    pc = pj.get("cLive") if pj.get("keep") == "age" else None
    mact = float(th[act].mean())

    def p6(i):
        if not pc:
            return None
        g = age[i] == age[i]
        u = (age[i] - 24) if g else 0.0
        x = pc[0] + pc[1] * (th[i] - mact) + pc[2] * u + pc[3] * u * u + pc[4] * (0.0 if g else 1.0)
        return round(float(a / 2 * (x + mact - mu1)), 2)

    def row(i):
        pid = int(M.pids[i])
        d = pdir.get(str(pid)) or [None] * 6
        tid = club(i)
        tk = bo3.k(tid)
        ti = tinfo.get(tk, {})
        return {"id": pid, "n": M.nick.get(pid) or d[1], "slug": d[0], "nat": nat_code(d[3]),
                "ph": d[5], "age": None if age[i] != age[i] else round(float(age[i]), 2),
                "tm": ti.get("n") or tname.get(tid) or "", "tk": tk if ti else None, "trk": ti.get("rk"),
                "tier": ti.get("tier", 4), "logo": bool(ti.get("logo")),
                "rwa": round(float(a / 2 * (th[i] - mu1)), 2), "p6": p6(i), "d90": round(float(a / 2 * (th[i] - th90[i])), 2),
                # season ARKRWA: the last year's maps alone (no decay, no shrink) on the board's zero and scale, the rate RAR is
                # built on (the descriptive rate beside the rating; the charts' year ARKRWA is the same form by calendar year)
                "srwa": round(float(a / 2 * (s12[i] - mu1)), 2), "rd": int(round(float(r12[i]))),
                # RAR: a descriptive total, so it reads the year's own lines (s12), not the decayed, shrunk rating
                "rar": round(float(r12[i] * a * (s12[i] - repl12) / 200), 1), "maps": int(m12[i]), "sm": int(sm[i]),
                "kpr": round(float(agg["k"][i]), 3), "dpr": round(float(agg["d"][i]), 3),
                "adr": round(float(agg["adr"][i] * 100), 1), "kast": round(float(agg["kast"][i] * 100), 1),
                "ok": round(float((agg["fk"][i] - agg["fd"][i]) * 100), 1),
                "xtv": int(round(value(float(th[i]), age[i], repl, ag, v, a), -3)) if v else None,
                "mp": {mnames[j]: round(float(a / 2 * moff[i, j]), 2) for j in range(len(mnames))
                       if mnames[j] and mr12[i, j] >= 100},
                "last": dt.date.fromordinal(int(M.d[lastrow[i]])).isoformat()}
    pool = sorted(np.where(act)[0], key=lambda i: -th[i])
    board = [row(i) for i in pool[:400]]
    for k, r in enumerate(board):
        r["rk"] = k + 1
    # prospects: fewer than T1_MAPS S-tier maps; graded on the projected rating over the next year
    pf = fitj.get("prospects") or {}
    keep = (pf.get("models") or {}).get(pf.get("keep"), {"cols": ["th"], "b": [0, 1]})
    rw = (pf.get("reach") or {}).get("w")
    pros = []
    ss = sa_share(M, T)
    # prospects take PRO_MIN_R+ rounds (not the board's 1,000): the kept grade, fit on 1,000+ rows, holds on the
    # 300-999 band held out (t -6.5 at 600-999, -3.5 at 300-599 vs the band constant; bias vs the live pool's t -0.2;
    # mostly C/D-tier players t -6.3; scripts/cs2_prospects_lowtier_research.py)
    actp = (r12 >= PRO_MIN_R) & np.array([M.d[lastrow[i]] >= T - 120 if i in lastrow else False for i in range(len(M.pids))])
    for i in sorted(np.where(actp)[0], key=lambda i: -th[i]):
        if sm[i] >= T1_MAPS:
            continue
        x = {"th": th[i], "rise": th[i] - th6[i], "age": (age[i] - 22) if age[i] == age[i] else 0.0, "ss": ss[i]}
        proj = keep["b"][0] + sum(b * x[k] for b, k in zip(keep["b"][1:], keep["cols"]))
        r = row(i)
        r["proj"] = round(float(a / 2 * (proj - mu1)), 2)
        r["fv"] = fv_of(proj, mu1, sd1)
        r["rise"] = round(float(a / 2 * (th[i] - th6[i])), 2)
        r["ss"] = round(float(ss[i]), 2)
        if rw:
            z = rw[0] + rw[1] * th[i] + rw[2] * (th[i] - th6[i]) + (rw[3] * ss[i] if len(rw) > 3 else 0.0)
            r["t1p"] = round(float(1 / (1 + math.exp(-z))), 3)
        pros.append(r)
    pros.sort(key=lambda r: (-r["proj"], -r.get("t1p", 0)))
    pros = [r for r in pros if r["fv"] > 20][:PRO_MAX]   # graded above the 20 floor
    for k, r in enumerate(pros):
        r["rk"] = k + 1
    out = {"asof": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
           "first": dt.date.fromordinal(int(M.gd.min())).isoformat(), "nMaps": len(M.games), "nPool": int(act.sum()),
           "repl": round(a / 2 * (repl - mu1), 2), "t1sd": round(a / 2 * sd1, 2), "board": board, "prospects": pros,
           "fit": {k: fitj.get(k) for k in ("beta", "r2", "params", "score", "tune", "held", "aging", "game")}}
    out["fit"]["prospects"] = {k: pf.get(k) for k in ("models", "keep", "reach", "cuts", "nTune")}
    # ESEA-only prospects: only once scripts/esea_pro_history.py's standing retest passes (data/esea_pro_test.json)
    try:
        et = json.loads((ROOT / "data" / "esea_pro_test.json").read_text())
    except (OSError, ValueError):
        et = {}
    if et.get("status") == "pass":
        es = [dict(g, fv=fv_of(g["proj"], mu1, sd1), proj=round(float(a / 2 * (g["proj"] - mu1)), 2)) for g in et.get("grades") or []]
        out["esea"] = sorted((g for g in es if g["fv"] > 20), key=lambda g: -g["proj"])[:PRO_MAX]
        out["eseaFv"] = {g["fid"]: g["fv"] for g in es}
    # or once the pre-registered provisional-driver retest passes (scripts/cs2_prov_research.py, weekly; Nov 23 2026:
    # division + team results + movement + FACEIT level all fail held out, so nothing is graded yet)
    if "esea" not in out:
        try:
            pv = json.loads((ROOT / "data" / "cs2_prov_research.json").read_text())
        except (OSError, ValueError):
            pv = {}
        if pv.get("keep") and pv.get("grades"):
            out["esea"] = [g for g in pv["grades"] if g["fv"] > 20][:PRO_MAX]
            out["eseaFv"] = {g["fid"]: g["fv"] for g in pv["grades"]}
    out["fit"]["value"] = v
    try:    # every flag the board and prospects show (static/img/flags/<iso2>.png), so a new country doesn't 404
        import soccer_faces
        soccer_faces.fetch_flags({r.get("nat") for r in board + pros} - {None, ""})
    except Exception as e:  # noqa: BLE001
        print("flags skipped:", e, file=sys.stderr)
    OUT.write_text(json.dumps(out, separators=(",", ":"), allow_nan=False))
    print(f"players: {len(board)} board, {len(pros)} prospects; #1 {board[0]['n']}")


def refit_game():
    """--game: the series model's player term alone (game_test) at the saved settings -> the fit file's "game"."""
    fj = json.loads(FIT.read_text())
    M = Maps()
    c = contributions(M, np.array([fj["beta"][k] for k in STATS]), np.array(fj["mline"]), fj["params"].get("pm", 0.0))
    fj["game"] = game_test(M, c, fj["params"])
    print("game", fj["game"], file=sys.stderr)
    FIT.write_text(json.dumps(fj, indent=1))


def _test():
    """the rating pass against a player-by-player version of the same formula, and the player term's stay-on rule"""
    from types import SimpleNamespace
    rng = np.random.default_rng(3)
    ng, n, T = 60, 24, 900
    five = np.arange(ng * 10).reshape(ng, 2, 5)
    M = SimpleNamespace(pids=np.arange(n), five=five, p=np.concatenate([rng.permutation(n)[:10] for _ in range(ng)]),
                        g=np.repeat(np.arange(ng), 10), side=np.tile(np.repeat([0, 1], 5), ng), gd=rng.integers(500, 960, ng),
                        gR=rng.integers(16, 40, ng).astype(float))
    M.d, M.R, M.tier = M.gd[M.g], M.gR[M.g], rng.integers(1, 6, ng)[M.g]
    M.gs = np.argsort(M.gd, kind="stable")
    M.gs_d = M.gd[M.gs]
    c = rng.normal(size=ng * 10)
    p = dict(h=180, k=25, opp=1.0, prior=0.0, it=32, pm=.5, ssg=.75, tp=1.0)
    th, w = np.zeros(n), np.array([sum(M.R[i] * .5 ** ((T - M.d[i]) / 180) for i in np.where((M.p == q) & (M.d < T))[0]) for q in range(n)])
    lift = .75 * sa_share(M, T)
    for _ in range(32):
        new = np.zeros(n)
        for q in range(n):
            a = b = 0.0
            for i in np.where((M.p == q) & (M.d < T))[0]:
                wi = M.R[i] * .5 ** ((T - M.d[i]) / 180)
                us, them = M.p[five[M.g[i], M.side[i]]], M.p[five[M.g[i], 1 - M.side[i]]]
                a += wi * (c[i] + (th + lift)[them].mean())
                b += wi * (th[us].sum() - th[q]) / 4
            new[q] = (a + 25 * b / max(w[q], 1e-9)) / (w[q] + 25)
        th = new
    got, gw = ratings(M, c, T, p)
    assert np.abs(got - th - lift).max() < 1e-9 and np.abs(gw - w).max() < 1e-9
    g = lambda l1, t, m=-8.0: {"w": {"top": [1]}, "all": {"ll0": .605, "ll1": l1, "t": m}, "top50": {"t": t, "tM": t}}
    assert term_on(g(.59, -1.96)) and term_on(g(.59, .9))      # Dec 1 2026: noise at the ship line keeps a shipped term
    assert not term_on(g(.606, -3)) and not term_on(g(.59, 1.2)) and not term_on({})
    print("cs2_players: ok")


if __name__ == "__main__":
    if "--test" in sys.argv:
        _test()
    elif "--game" in sys.argv:
        refit_game()
    elif "--fit" in sys.argv:
        fit()
    else:
        build()
