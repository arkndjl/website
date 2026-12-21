#!/usr/bin/env python3
# Copyright (c) 2025-2026 Noah Dengler. All rights reserved. See LICENSE.
"""ESEA ratings on the pro scale (ARKRANK world, Nov 30 2026): the rating behind scripts/esea_world.py and
scripts/esea_board_research.py. It replaces esea_tiers_research.anchored() (kept there for the record).

  - lineups(): every pro lineup (Valve series and bo3.gg map rosters) by nick key, with the days it was seen.
  - bridges(): FACEIT player id -> pro nick, kept only when the lineup agrees: his ESEA five and one pro lineup inside
    WINDOW days share NEED players by name (names.key, 4+ characters). A name alone is not a bridge (two FACEIT
    accounts both read as the pro "flash"; an Intermediate "alex" took a 372-series pro's rating).
  - rate(): one pass, point in time. A bridged player with ANCHOR+ pro series is fixed at his pro player Elo (the
    snapshot before the match's month); everyone else carries an ESEA rating that starts at his teammates' level (or
    his division's running level) and moves on each match.

Settings and the held-out test: scripts/research/arkrank_nov30/world.py -> data/esea_rate_fit.json (read by P()).
"""
import datetime as dt
import json
import math
from collections import defaultdict, deque
from pathlib import Path

import numpy as np

import names

ROOT = Path(__file__).resolve().parent.parent
FIT = ROOT / "data" / "esea_rate_fit.json"
WINDOW, NEED = 270, 3
# the Nov 23 settings (esea_tiers_research.anchored) in this engine's terms; a fit file replaces the tuned ones
BASE = {"anchor": 30, "K": 128, "Kmin": 26, "n0": 50, "span": .5, "y3": 1.0, "init": "div", "rho": 1.0, "seed": 0,
        "lvn": 200, "mates": 2, "tk": 0.0, "lv": 0.0}


def P():
    """The live settings: BASE with the fitted ones over it (data/esea_rate_fit.json "params")."""
    p = dict(BASE)
    try:
        p.update(json.loads(FIT.read_text())["params"])
    except (OSError, ValueError, KeyError):
        pass
    return p


FACTORS = ROOT / "data" / "arkrank_factors.json"


def factors():
    """What scripts/research/arkrank_nov30/factors.py shipped (data/arkrank_factors.json), with the live rules when
    the file is missing or a term did not pass: idle days before a five leaves the ladder (pro 120, ESEA None = this
    season), the head to head weight a net series win by tier (pro ARK order), Elo a playoff series won last season."""
    f = {"idlePro": 120, "idleEsea": None, "h2h": None, "playoff": 0.0}
    try:
        j = json.loads(FACTORS.read_text())
    except (OSError, ValueError):
        return f
    for h, k in (("pro", "idlePro"), ("esea", "idleEsea")):
        i = (j.get("idle") or {}).get(h) or {}
        if i.get("pick") and i.get("holds"):
            f[k] = int(i["pick"])
    t = ((j.get("pro") or {}).get("terms") or {}).get("h2h") or {}
    if t.get("pass") and (t.get("retest") or {}).get("pass", True):   # a later retest that failed takes it back out
        f["h2h"] = {"top": float(t["w"]["1"][-1]), "rest": float(t["w"]["0"][-1])}
    t = ((j.get("esea") or {}).get("terms") or {}).get("playoff") or {}
    if t.get("pass"):
        w = t["w"]["0"]
        f["playoff"] = float(w[1] / w[0] * 400 / math.log(10))
    return f


PO_STAGES, PO_CAP = ("Playoffs", "Playoffs A"), 5


def playoffs(E):
    """(team id, season) -> playoff series won that season (the main bracket), capped at PO_CAP."""
    po = defaultdict(int)
    for m in E["matches"]:
        if m.get("stage") in PO_STAGES and m.get("winner") in ("faction1", "faction2"):
            w = m["f1" if m["winner"] == "faction1" else "f2"].get("id")
            if w and w != "bye":
                po[(w, m["season"])] = min(PO_CAP, po[(w, m["season"])] + 1)
    return po


def same_five(a, b, need=NEED):
    """Two rosters are one five when they share `need` players (sets of ids or name keys)."""
    return len(set(a) & set(b)) >= need


def _keys(nick, gname):
    return [k for k in dict.fromkeys(names.key(c) for c in (gname, nick) if c) if len(k) >= 4]


def lineups(series, bo3=None, map_rosters=None):
    """nick key -> {frozenset(lineup keys): [first day, last day]} (day = ordinal), and key -> the pro spelling."""
    idx, spell = defaultdict(dict), {}

    def add(d, ros):
        ks = frozenset(names.key(q) for q in ros)
        for q in ros:
            spell.setdefault(names.key(q), q)
        for k in ks:
            v = idx[k].get(ks)
            if v is None:
                idx[k][ks] = [d, d]
            else:
                v[0], v[1] = min(v[0], d), max(v[1], d)
    for r in series:
        d = dt.date.fromisoformat(r[0]).toordinal()
        for ros in (r[4], r[5]):
            if ros and len(ros) >= 4:
                add(d, ros)
    if bo3 is not None and map_rosters:
        gm = {g[0]: g for gs in bo3.maps.values() for g in gs}
        for g, sides in map_rosters.items():
            gg = gm.get(g)
            m = bo3.mt.get(gg[1]) if gg else None
            if not m:
                continue
            d = dt.date.fromisoformat(m[1][:10]).toordinal()
            for ros in sides.values():
                if len(ros) >= 4:
                    add(d, ros)
    return idx, spell


def bridges(E, idx, spell, window=WINDOW, need=NEED):
    """FACEIT player id -> pro nick, for players whose ESEA five shares `need` names with one pro lineup seen within
    `window` days of the match. -> ({pid: nick}, {pid: nick} by name alone, for the count)."""
    ver, loose = {}, {}
    for m in E["matches"]:
        if not m.get("at"):
            continue
        d = dt.datetime.fromtimestamp(m["at"], dt.timezone.utc).date().toordinal()
        for f in ("f1", "f2"):
            ros = m[f].get("roster") or []
            cand = {}
            for pid, nick, gname, _ in ros:
                ks = [k for k in _keys(nick, gname) if k in idx]
                if ks:
                    cand[pid] = ks
                    loose.setdefault(pid, spell[ks[0]])
            if len(cand) < need:
                continue
            for pid, ks in cand.items():
                if pid in ver:
                    continue
                others = [set(v) for q, v in cand.items() if q != pid]
                for k in ks:
                    hit = False
                    for line, (d0, d1) in idx[k].items():
                        if d0 - window <= d <= d1 + window and sum(1 for o in others if o & line) >= need - 1:
                            hit = True
                            break
                    if hit:
                        ver[pid] = spell[k]
                        break
    return ver, loose


def rate(E, bridge, snaps, months, p, dstart=None, weeks=None, keep=None, free=()):
    """One pass over E["matches"] in time order. -> (rows, ratings, n, team-season terms).

    bridge: {FACEIT pid: pro nick}; `free`: pids played as unbridged (the scale test holds anchors out).
    p["init"]: "div" = a new player starts at dstart[(region, div)] (the Nov 23 rule); "mates" = at the mean of his
    teammates who are anchored or have p["mates"]+ matches, else his division's running level (median of the last
    p["lvn"] fives there, dstart before 30 are seen). p["seed"]: a bridged player under the anchor bar starts at his
    pro rating. p["rho"]: at a player's first match of a new season his rating moves to level + rho x (rating - level).
    p["y3"]: a 2-1 series counts y3 for the winner (a Bo1 counts on round share, p["span"]).
    p["tk"]: a team-season term beside the players (the five's own K). p["lv"]: Elo a new player gives up per FACEIT
    level under 10.
    rows: d, season, region, div, e (side 1's chance), w, a, b, sa, sb, ff (1 = a side did not field four), aa / ab
    (anchored players on each side)."""
    dstart = dstart or {}
    rt, n, seas, out, last = {}, defaultdict(int), {}, [], {}
    tm, seen = defaultdict(float), {}
    lvl = defaultdict(lambda: deque(maxlen=p["lvn"]))
    mk = sorted(months or [])

    def level(rg, dv):
        q = lvl[(rg, dv)]
        return float(np.median(q)) if len(q) >= 30 else dstart.get((rg, dv), 0.0)
    for m in sorted(E["matches"], key=lambda m: m.get("at") or 0):
        if not m.get("at") or m.get("winner") not in ("faction1", "faction2"):
            continue
        if any(not m[f].get("id") or m[f]["id"] == "bye" for f in ("f1", "f2")):
            continue
        ros, ff = {}, 0
        for f in ("f1", "f2"):
            if len(m[f]["roster"]) >= 4:
                ros[f] = last[m[f]["id"]] = m[f]["roster"]
            elif m[f]["id"] in last:   # a forfeit: the no-show side is its last five, the result a series win
                ros[f], ff = last[m[f]["id"]], 1
        if len(ros) < 2:
            continue
        d = dt.datetime.fromtimestamp(m["at"], dt.timezone.utc).date().isoformat()
        while weeks and d >= weeks[0]:
            keep[weeks.pop(0)] = (dict(rt), dict(tm))
        sn = snaps[max([x for x in mk if x <= d] or [mk[0]])] if bridge else None
        rg, dv, sea = m["region"], m["div"], m["season"]
        side = []
        for f in ("f1", "f2"):
            vals, fr, new, na = {}, [], [], 0
            for pid, nick, gname, fl in ros[f]:
                hit = bridge.get(pid) if pid not in free else None
                if hit and sn["pn"].get(hit, 0) >= p["anchor"]:
                    vals[pid] = sn["pl"][hit]
                    na += 1
                    continue
                fr.append(pid)
                if pid in rt:
                    if p["rho"] < 1 and seas.get(pid, sea) != sea:
                        lv = level(rg, dv)
                        rt[pid] = lv + p["rho"] * (rt[pid] - lv)
                    vals[pid] = rt[pid]
                elif p["seed"] and hit and hit in sn["pl"]:
                    vals[pid] = rt[pid] = sn["pl"][hit]
                else:
                    new.append((pid, fl))
                seas[pid] = sea
            if new:
                if p["init"] == "mates":
                    known = [v for q, v in vals.items() if q not in fr or n[q] >= p["mates"]]
                    v0 = float(np.mean(known)) if len(known) >= 2 else level(rg, dv)
                else:
                    v0 = dstart.get((rg, dv), 0.0)
                for pid, fl in new:   # a FACEIT level under 10 starts p["lv"] lower a level
                    vals[pid] = rt[pid] = v0 - p["lv"] * (10 - fl if fl else 0)
            tid = (m[f]["id"], sea)
            side.append((float(np.mean(list(vals.values()))) + tm[tid], fr, m[f]["id"], na, tid))
        e = 1 / (1 + 10 ** (-(side[0][0] - side[1][0]) / 400))
        w = 1.0 if m["winner"] == "faction1" else 0.0
        y = w
        sc = m.get("score") or {}
        s1, s2 = sc.get("faction1"), sc.get("faction2")
        if not ff and s1 is not None and s2 is not None:
            if m.get("bo", 1) == 1 and s1 + s2 >= 13:
                y = min(1.0, max(0.0, .5 + (s1 / (s1 + s2) - .5) / p["span"] / 2))
            elif m.get("bo", 1) == 3 and s1 + s2 == 3 and p["y3"] < 1:
                y = p["y3"] if w else 1 - p["y3"]
        out.append({"d": d, "season": sea, "region": rg, "div": dv, "e": e, "w": w, "a": side[0][2], "b": side[1][2],
                    "sa": side[0][0], "sb": side[1][0], "ff": ff, "aa": side[0][3], "ab": side[1][3]})
        lvl[(rg, dv)].extend((side[0][0], side[1][0]))
        for (_, fr, _, _, tid), sg in ((side[0], 1), (side[1], -1)):
            tm[tid] += sg * p["tk"] * (y - e)
            for pid in fr:
                k = p["Kmin"] + (p["K"] - p["Kmin"]) * math.exp(-n[pid] / p["n0"])
                rt[pid] += sg * k * (y - e)
                n[pid] += 1
    for w_ in weeks or []:
        keep[w_] = (dict(rt), dict(tm))
    return out, rt, n, tm


def levels0(E, bridge, snaps, months, p, upto=None):
    """Each division's start level: three passes of the Nov 23 rule (a new player starts at his division's median
    five) on the matches up to season `upto` (all of them when None)."""
    Es = {"matches": [m for m in E["matches"] if upto is None or m["season"] <= upto]}
    ds = {}
    for _ in range(3):
        out, _, _, _ = rate(Es, bridge, snaps, months, dict(p, init="div", rho=1.0), ds)
        lv = defaultdict(list)
        for o in out:
            lv[(o["region"], o["div"])] += [o["sa"], o["sb"]]
        ds = {k: float(np.median(v)) for k, v in lv.items()}
    return ds


DIVS = ("Intermediate", "Main", "Advanced")


def loss(rows, lo=None, hi=None):
    """Mean log loss of the played matches of seasons lo..hi."""
    q = np.array([o["e"] for o in rows if not o["ff"] and (lo is None or o["season"] >= lo) and (hi is None or o["season"] <= hi)])
    y = np.array([o["w"] for o in rows if not o["ff"] and (lo is None or o["season"] >= lo) and (hi is None or o["season"] <= hi)])
    q = np.clip(q, 1e-6, 1 - 1e-6)
    return float(np.mean(-(y * np.log(q) + (1 - y) * np.log(1 - q))))


def fit_gaps(E, p, lo, hi=None, start=None, steps=(100, 50, 25), top=800):
    """Each region's division levels (Intermediate 0, Main, Advanced; Elo), by the log loss of its matches of seasons
    lo..hi with no bridges: what a new player is worth for the division he enters. The gaps are read off the players
    who change division. Coordinate search from `start` (zeros), each step size in turn. -> {(region, div): level}"""
    ds = {}
    for rg in sorted({m["region"] for m in E["matches"]}):
        Er = {"matches": [m for m in E["matches"] if m["region"] == rg and (hi is None or m["season"] <= hi)]}
        g = [float((start or {}).get((rg, dv), 0.0)) - float((start or {}).get((rg, DIVS[0]), 0.0)) for dv in DIVS[1:]]
        memo = {}

        def f(g):
            k = tuple(g)
            if k not in memo:
                d = {(rg, DIVS[0]): 0.0, (rg, DIVS[1]): g[0], (rg, DIVS[2]): g[1]}
                memo[k] = loss(rate(Er, {}, None, None, p, d)[0], lo, hi)
            return memo[k]
        for st in steps:
            moved = True
            while moved:
                moved = False
                for i in (0, 1):
                    for sg in (1, -1):
                        h = list(g)
                        h[i] += sg * st
                        if 0 <= h[0] <= h[1] <= top and f(h) < f(g) - 1e-6:
                            g, moved = h, True
        ds.update({(rg, DIVS[0]): 0.0, (rg, DIVS[1]): g[0], (rg, DIVS[2]): g[1]})
    return ds


def link(rt, n, bridge, sn, home, anchor=30, nmin=10, skip=()):
    """The ESEA scale's place on the pro scale, by region: the median of (pro player Elo - ESEA rating) over the
    lineup-checked players with `anchor`+ pro series and `nmin`+ ESEA matches. home: pid -> region.
    -> {region: [offset, players]}"""
    by = defaultdict(list)
    for pid, q in bridge.items():
        if pid in skip or pid not in rt or n.get(pid, 0) < nmin or sn["pn"].get(q, 0) < anchor or q not in sn["pl"]:
            continue
        by[home[pid]].append(sn["pl"][q] - rt[pid])
    return {rg: [float(np.median(v)), len(v)] for rg, v in by.items()}
