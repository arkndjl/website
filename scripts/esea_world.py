#!/usr/bin/env python3
# Copyright (c) 2025-2026 Noah Dengler. All rights reserved. See LICENSE.
"""ARKRANK world: 1NT's worldwide rank and the ESEA division levels (CS2 Tiers 5 and 6), from every region's ESEA results.

    python3 scripts/esea_world.py          # ~4 min -> data/esea_world.json
    python3 scripts/esea_world.py --test   # the rating's self-test (no data files)

Reads research/esea_regions.json.gz (scripts/esea_regions_fetch.mjs; esea-research.yml refreshes the current season
weekly) and rates it with scripts/esea_rate.py (Nov 30 2026, scripts/research/arkrank_nov30/world.py, settings in
data/esea_rate_fit.json): an ESEA rating with no pro players inside it, each region's division levels fit on the
results (refit here on every season on file), then one offset a region onto the pro scale, the median of (pro player
Elo - ESEA rating) over the players whose pro lineup matches their ESEA five (esea_rate.bridges / link).
  - levels: each region's Advanced / Main median team rating in the latest season, on the pro scale (pl + Valve's
    region offset, the same scale as data/cs2.json teams[].pl). cs2_players.tiers(): a ranked team below the Tier 3 cut
    is Tier 5 under NA's ESEA Advanced median, Tier 6 under NA ESEA Main's (EU's divisions rate above both).
  - world rank (Noah Nov 30) = the five's place on one ladder of ARK's pool (ark_pool) and this season's ESEA fives of
    every region: 1 + ARK teams above it on ARK's sort key + ESEA fives rated above it. "a" / now.ark keep the ARK
    Ranking equivalent alone (Nov 23). 1NT weekly: point-in-time ratings, its share of that week's ESEA fives rated
    above it read off today's field (so weeks compare), its NA ESEA rank and tier; "raw" is the rank against that
    week's own VRS ladder.
The file is written only when it passes check() (1NT placed, a full field, both regions linked); the run ends red
when it does not, or when the region file is over STALE days old, so data-health.yml opens an issue.
"""
import datetime as dt
import gzip
import json
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import cs2_bo3  # noqa: E402
import cs2_model as M  # noqa: E402
import esea_rate as X  # noqa: E402
import esea_tiers_research as R  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "data" / "esea_world.json"
ME = R.ME
REGV = {"NA": "Americas", "EU": "Europe"}
STALE = 9   # days: the weekly pull is a week apart


def ts(m):
    return dt.datetime.fromtimestamp(m["at"], dt.timezone.utc).date().isoformat()


def ark_pool(rows, st, vrs, p, raw, today):
    """ARK Ranking's pool and sort key, as cs2_model.build() has it: every team with 15+ series and one in the last 120
    days (Valve series and lower-tier bo3.gg matches), ordered on W_top . (five's player Elo + region offset, VRS points or the 400 floor) / 400. The top 150 are
    re-sorted on the Bo3 chance against the top 20 (team map and ARKRWA terms too), so a rank beyond ~150 is this order."""
    global W0, W1
    try:   # the pool cs2_model.build() ranked (rebrands merged, same weights): data/cs2.json arkPool
        ap = json.loads((ROOT / "data" / "cs2.json").read_text())["arkPool"]
        W0, W1 = ap["w"]
        if ap.get("idle", 120) == AF["idlePro"]:
            return ap["z"]
        w = ap["w"]   # the board was built on another idle limit: the same key, cut here until cs2.yml runs again
    except (OSError, ValueError, KeyError):
        w = None
    if w is None:
        fitj = json.loads(M.FIT.read_text())
        w = fitj["weights"]["top"]
        try:
            import cs2_players
            live = cs2_players.Live(cs2_bo3.Bo3(raw))
            if live.w:
                w = live.w["top"]
        except Exception as ex:  # noqa: BLE001
            print("ARKRWA weights skipped:", ex)
    W0, W1 = float(w[0]), float(w[1])
    vt = vrs.tab[vrs.dates[-1]]
    cut = (min(today, dt.date.fromisoformat(LASTV or today.isoformat())) - dt.timedelta(days=AF["idlePro"])).isoformat()
    lastd, n = {}, defaultdict(int)
    for r in list(rows) + list(st.get("xrows") or []):   # lower-tier bo3.gg matches count, as in cs2_model.build()
        for k in (r["a"], r["b"]):
            lastd[k] = max(lastd.get(k, ""), r["d"])
            n[k] += 1
    out = []
    for k in lastd:
        ros = st["lastros"].get(k)
        if lastd[k] >= cut and n[k] >= 15 and ros:
            x = sum(st["pl"].get(q, p["mu_new"]) for q in ros) / len(ros) + st["roff"].get(vrs.region(k, today.isoformat()), 0)
            v = vt.get(k)
            out.append(W0 * x / 400 + W1 * (v[1] if v else 400) / 400)
    return out


W0, W1 = 1.0, 0.0
AF = X.factors()
LASTV = None   # the last Valve series on file: pro idle days count back from it (Valve lists a month at a time)


def main():
    H = json.load(gzip.open(M.HIST))
    global LASTV
    LASTV = H.get("lastVrs")
    series = [r for r in H["series"] if r[6] == "vrs"]
    raw = cs2_bo3.load()
    E = json.load(gzip.open(R.SRC))
    # a forfeit FACEIT never started has no time: it takes its stage's median match time (it still counts as a win)
    st_at = defaultdict(list)
    for m in E["matches"]:
        if m.get("at"):
            st_at[(m["season"], m["region"], m["div"], m["stage"])].append(m["at"])
    for m in E["matches"]:
        if not m.get("at") and st_at.get((m["season"], m["region"], m["div"], m["stage"])):
            m["at"] = int(np.median(st_at[(m["season"], m["region"], m["div"], m["stage"])]))
    E["matches"] = [m for m in E["matches"] if m.get("at")]
    p = dict(json.loads(M.FIT.read_text())["params"])
    today = dt.date.today()
    months = [f"{y}-{m:02d}-01" for y in range(2024, today.year + 1) for m in range(1, 13)]
    months = [x for x in months if "2024-02-01" <= x <= today.isoformat()]
    bo3 = cs2_bo3.Bo3(raw)
    prow, st = M.replay(series, M.Vrs(H["vrs"]), dict(p, xrows=True), bo3=bo3, snaps=months)
    snaps = st["snaps"]
    fit = json.loads(X.FIT.read_text())
    P = X.P()
    mine = sorted((m for m in E["matches"] if any(m[f].get("id") == ME for f in ("f1", "f2"))), key=lambda m: m["at"])
    d0 = dt.date.fromisoformat(ts(mine[0])) if mine else today
    weeks = []
    w = d0 + dt.timedelta(days=(7 - d0.weekday()) % 7 or 7)  # Mondays after 1NT's first league match
    while w <= today:
        weeks.append(w.isoformat())
        w += dt.timedelta(days=7)
    first = min(m["season"] for m in E["matches"])
    tune0 = {tuple(k.split(" ", 1)): v for k, v in (fit.get("gapsTune") or {}).items()}
    dstart = X.fit_gaps(E, P, first + 1, start=tune0)   # the first season warms the ratings up, as in the test
    keep = {}
    out, rt, nrt, tm = X.rate(E, {}, None, None, P, dstart, weeks=list(weeks), keep=keep)
    vrs = M.Vrs(H["vrs"])
    # the pro scale: one offset a region, from the players whose pro lineup matches their ESEA five
    idx, spell = X.lineups(series, bo3, cs2_bo3.map_rosters())
    bridge, _ = X.bridges(E, idx, spell)
    home = {}
    for m in E["matches"]:
        for f in ("f1", "f2"):
            for q in m[f].get("roster") or []:
                home[q[0]] = m["region"]
    snl = snaps[months[-1]]
    lk = X.link(rt, nrt, bridge, snl, home, anchor=P["anchor"])

    def snap_at(d):
        return snaps[max([x for x in months if x <= d] or [months[0]])]

    po = X.playoffs(E)

    def five(roster, rts, tms, rg, dv, tid=None, sea=None):
        vals = [rts[x[0]] if x[0] in rts else dstart.get((rg, dv), 0.0) - P["lv"] * (10 - x[3] if x[3] else 0) for x in roster]
        # playoff series won last season (factors.py, held t -3.31): AF["playoff"] Elo each, 0 when it did not pass
        return (float(np.mean(vals)) + tms.get((tid, sea), 0.0) + lk.get(rg, [0.0])[0]
                + (AF["playoff"] * po.get((tid, sea - 1), 0) if sea else 0.0)
                + snl["roff"].get(REGV.get(rg, "Asia"), 0.0))

    def ladder(d, sn):
        vd = vrs.before(d)
        lad = []
        for vk, (rk, pts, nm, _) in vrs.tab[vd].items():
            r5 = sn["lastros"].get(vk)
            if r5:
                lad.append(float(np.mean([sn["pl"].get(x, -100) for x in r5])) + sn["roff"].get(vrs.region(vk, d), 0))
        return lad

    def arkz(s):   # an ESEA five on ARK's sort key: no VRS points = the same 400-point floor every unlisted team gets
        return W0 * s / 400 + W1 * 1.0

    # levels: latest season's median team rating per region x division, second half of the season
    last = max(m["season"] for m in E["matches"])
    levels = {}
    for (rg, dv) in {(o["region"], o["div"]) for o in out}:
        os_ = [o for o in out if o["season"] == last and (o["region"], o["div"]) == (rg, dv)]
        if len(os_) < 30:
            os_ = [o for o in out if o["season"] == last - 1 and (o["region"], o["div"]) == (rg, dv)]
        if len(os_) < 30:
            continue
        ds = sorted(o["d"] for o in os_)
        by = defaultdict(list)
        for o in os_:
            if o["d"] >= ds[len(ds) // 2]:
                by[o["a"]].append(o["sa"])
                by[o["b"]].append(o["sb"])
        med = [float(np.median(v)) for v in by.values() if len(v) >= 3]
        levels.setdefault(rg, {})[dv] = round(float(np.median(med)) + lk.get(rg, [0.0])[0]
                                              + snl["roff"].get(REGV.get(rg, "Asia"), 0.0), 1)

    def tier(s, rg="NA"):   # one ladder (NA's levels) for every region, as cs2_players.tiers()
        lv = levels.get("NA") or {}
        if "Advanced" in lv and s >= lv["Advanced"]:
            return 4
        return 5 if "Main" in lv and s >= lv["Main"] else 6

    # ESEA teams that are already on the ARK board under the same name are counted there, not twice
    tname = {}
    for x in E["matches"]:
        for g in ("f1", "f2"):
            if x[g].get("id"):
                tname[x[g]["id"]] = x[g].get("name")
    import names
    try:
        board_t = [t for t in json.loads((ROOT / "data" / "cs2.json").read_text())["teams"] if t.get("k") != "1nt" and not t.get("esea")]
    except (OSError, ValueError, KeyError):
        board_t = []
    pool_names = {names.key(t["n"]) for t in board_t}
    dup = {tid for tid, n in tname.items() if n and len(names.key(n)) >= 3 and names.key(n) in pool_names and tid != ME}
    nname = len(dup)
    # the same five under another name: an ESEA five sharing three players with a ranked pro roster (every rated team
    # with a series inside the idle limit, by name key), and ESEA team ids that share three players (the later one stays)
    cutp = (min(today, dt.date.fromisoformat(LASTV or today.isoformat())) - dt.timedelta(days=AF["idlePro"])).isoformat()
    plast, pn = {}, defaultdict(int)
    for r in list(prow) + list(st.get("xrows") or []):
        for k in (r["a"], r["b"]):
            plast[k] = max(plast.get(k, ""), r["d"])
            pn[k] += 1
    pro5 = [frozenset(names.key(q) for q in ros) for k, ros in st["lastros"].items()
            if ros and plast.get(k, "") >= cutp and pn[k] >= 15 and k != "1nt"]
    pro5 += [frozenset(names.key(q) for q in t.get("ros") or []) for t in board_t]
    byname = defaultdict(list)
    for i, f5 in enumerate(pro5):
        for q in f5:
            byname[q].append(i)
    lastm = {}
    for x in sorted(E["matches"], key=lambda m: m["at"]):
        for g in ("f1", "f2"):
            if x[g].get("id") and x[g]["id"] != "bye" and len(x[g]["roster"]) >= 4:
                lastm[x[g]["id"]] = (x["at"], x[g]["roster"])
    npro = nesea = 0
    for tid, (_, ros) in lastm.items():
        if tid == ME or tid in dup:
            continue
        hits = defaultdict(int)
        for pid, nick, gname, _ in ros:
            for i in {i for k in X._keys(nick, gname) for i in byname.get(k, ())}:
                hits[i] += 1
        if hits and max(hits.values()) >= X.NEED:
            dup.add(tid)
            npro += 1
    bypid = defaultdict(list)
    for tid, (at, ros) in sorted(lastm.items(), key=lambda kv: (kv[0] != ME, -kv[1][0])):   # 1NT first, then latest first
        if tid in dup:
            continue
        mine5 = {q[0] for q in ros}
        hits = defaultdict(int)
        for q in mine5:
            for o in bypid[q]:
                hits[o] += 1
        if hits and max(hits.values()) >= X.NEED:
            dup.add(tid)
            nesea += 1
            continue
        for q in mine5:
            bypid[q].append(tid)
    dedup = {"name": nname, "proFive": npro, "eseaFive": nesea}
    idle_e = AF["idleEsea"]

    def active(at, d, sea, cursea):
        """A five is on the ladder at day d when its last league match is inside the idle limit (no limit shipped: this
        season's teams)."""
        if idle_e:
            return (dt.date.fromisoformat(d) - dt.datetime.fromtimestamp(at, dt.timezone.utc).date()).days <= idle_e
        return sea == cursea

    byat = sorted(E["matches"], key=lambda m: m["at"])

    def point(d, rts, tms):
        sn = snap_at(d)
        before = [m for m in mine if ts(m) < d and len(m["f1" if m["f1"]["id"] == ME else "f2"]["roster"]) >= 4]
        if not before:
            return None
        m = before[-1]
        f = "f1" if m["f1"]["id"] == ME else "f2"
        sea = m["season"]
        s1 = five(m[f]["roster"], rts, tms, "NA", m["div"], ME, sea)
        lad = ladder(d, sn)
        # every region's fives that week: the last five each team fielded, inside the idle limit, each five once
        wl = {}
        for x in byat:
            if ts(x) >= d:
                break
            if x["season"] >= sea - 1:
                for g in ("f1", "f2"):
                    if x[g].get("id") and x[g]["id"] != "bye" and len(x[g]["roster"]) >= 4 and (x[g]["id"] not in dup or x[g]["id"] == ME):
                        wl[x[g]["id"]] = (x["region"], x["div"], x[g]["roster"], x["season"], x["at"])
        wl = {tid: v for tid, v in wl.items() if tid == ME or active(v[4], d, v[3], sea)}
        na = {tid: five(ros, rts, tms, "NA", dv, tid, se) for tid, (rg, dv, ros, se, _) in wl.items() if rg == "NA"}
        na[ME] = s1
        wf = sorted(five(ros, rts, tms, rg, dv, tid, se) for tid, (rg, dv, ros, se, _) in wl.items() if tid != ME)
        return {"d": d, "s": round(s1, 1), "ros": [x[1] for x in m[f]["roster"]], "vrs": 1 + sum(v > s1 for v in lad), "of": len(lad), "q": sum(v > s1 for k, v in na.items() if k != ME) / max(1, len(na) - 1), "field": wf,
                "qw": sum(v > s1 for v in wf) / max(1, len(wf)),
                "na": 1 + sum(v > s1 for k, v in na.items() if k != ME), "naOf": len(na), "season": sea, "div": m["div"],
                "tier": tier(s1)}

    # every team of the latest season (any region): today's world rank (ARK Ranking equivalent) and tier, by FACEIT id
    d1 = (today + dt.timedelta(days=1)).isoformat()
    sn1, lad1 = snap_at(d1), ark_pool(prow, st, vrs, p, raw, today)
    latest = {}
    for x in sorted(E["matches"], key=lambda m: m["at"]):
        if x["season"] >= last - 1:
            for g in ("f1", "f2"):
                if x[g].get("id") and x[g]["id"] != "bye" and len(x[g]["roster"]) >= 4:
                    latest[x[g]["id"]] = (x["region"], x["div"], x[g]["roster"], x["season"], x["at"])
    teams = {}
    # divisions that passed the board test (scripts/esea_board_research.py "promoted"): their teams go on the ARK board
    try:
        promo = set(json.loads((ROOT / "data" / "esea_board_research.json").read_text()).get("promoted") or [])
    except (OSError, ValueError):
        promo = set()
    board = []
    # the world ladder (Noah, Nov 30): ARK's pool and this season's ESEA fives on one list. An ESEA five's rank is one
    # more than the ARK teams above it on ARK's sort key plus the ESEA fives rated above it ("a" keeps the ARK Ranking
    # equivalent alone, which is where scripts/cs2_model.py seats a five on the ARK board).
    val = {tid: five(ros, rt, tm, rg, dv, tid, se) for tid, (rg, dv, ros, se, _) in latest.items()}
    on = {tid for tid, v in latest.items() if tid not in dup and active(v[4], d1, v[3], last)}
    cur = sorted(val[tid] for tid in on)

    def world(s, own=0):   # own = 1 when the five itself is in `cur`
        return 1 + sum(v > arkz(s) for v in lad1) + max(0, len(cur) - int(np.searchsorted(cur, s, side="right")) )
    for tid, (rg, dv, ros, se, _) in latest.items():
        s = val[tid]
        teams[tid] = {"w": world(s), "a": 1 + sum(v > arkz(s) for v in lad1), "t": tier(s, rg), "s": round(s, 1),
                      "n": tname.get(tid) or "", "rg": rg, "d": dv}
        if f"{rg} {dv}" in promo and tid != ME and tid in on:
            board.append({"w": teams[tid]["w"], "a": teams[tid]["a"], "t": teams[tid]["t"], "s": teams[tid]["s"], "id": tid,
                          "n": tname.get(tid) or tid, "rg": rg, "div": dv, "ros": [q[1] for q in ros]})
    # the whole ladder for the CS2 ARK Ranking board (Noah, Nov 30): every ESEA five on it carries its roster, last
    # match and an Elo on the board's scale (1500 = the average top-20 team, from the sort key alone), and every ranked
    # pro team its world rank (its ARK rank plus the ESEA fives above its key)
    top20 = float(np.mean(sorted(lad1, reverse=True)[:20])) if lad1 else 0.0
    for tid in on:
        rg, dv, ros, se, at = latest[tid]
        teams[tid].update({"on": 1, "ros": [q[1] for q in ros], "last": dt.datetime.fromtimestamp(at, dt.timezone.utc).date().isoformat(),
                           "elo": round(1500 + (arkz(val[tid]) - top20) * 400 / np.log(10))})
    # one order: pro teams keep their ARK order, and a five sits after the pro teams whose key is above its own ("a"),
    # so a pro team's world rank is its place among pro teams plus the fives seated at or before it
    seats = sorted(teams[tid]["a"] for tid in on)
    # prize money (Valve's ledger, scripts/data/cs2_prizes.json.gz) and S-tier events won (bo3.gg catalog), trailing
    # 365 days; an ESEA five's titles are the division playoff finals it won in that time (the file has no prize amounts)
    d365 = (today - dt.timedelta(days=365)).isoformat()
    prize, won = defaultdict(float), defaultdict(int)
    try:
        for tk, dd, v in json.load(gzip.open(ROOT / "scripts" / "data" / "cs2_prizes.json.gz"))["prizes"]:
            if dd >= d365:
                prize[tk] += v
        from cs2_data import key as ckey
        for e in json.load(gzip.open(ROOT / "scripts" / "data" / "cs2_events.json.gz"))["events"].values():
            ms = [m for m in e["matches"] if m[12] == "finished" and m[8]]
            if len(ms) >= 7:
                m = max(ms, key=lambda m: m[1])
                if m[1][:10] >= d365:
                    won[ckey(m[6] if m[8] == m[4] else m[7])] += 1
    except (OSError, ValueError, KeyError) as ex:
        print("prize ledger skipped:", ex)
    fin = {}
    for x in byat:
        if x.get("stage") in X.PO_STAGES and x.get("winner") in ("faction1", "faction2") and ts(x) >= d365:
            fin[(x["season"], x["region"], x["div"], x["stage"])] = x["f1" if x["winner"] == "faction1" else "f2"].get("id")
    for k4, tid in fin.items():
        if tid in teams and k4[0] < last:   # a finished season's last playoff match is its final
            teams[tid]["titles"] = teams[tid].get("titles", 0) + 1
    pro, i = {}, 0
    for t in board_t:
        i += 1
        pro[t["k"]] = {"w": i + int(np.searchsorted(seats, i, side="right")), "prize": round(prize.get(t["k"], 0)), "titles": won.get(t["k"], 0)}
    pts = [x for x in (point(w, *keep[w]) for w in weeks) if x]
    now = point((today + dt.timedelta(days=1)).isoformat(), rt, tm)
    if not now:
        sys.exit("esea_world: 1NT has no league match with four or more players; file kept")
    # the weekly world rank on today's ladder: the raw rank against each week's own VRS ladder is not comparable over time
    # (Valve's ranked field grew from ~225 to ~350 teams, mostly near ESEA's level, and the pro scale drifts against the
    # ESEA ratings). Each week keeps only 1NT's place in that week's NA ESEA field (share of teams rated above it, all
    # divisions, opponent-adjusted, point in time); that share is read off today's NA field and placed on today's ladder.
    # World ladder by week (Nov 30): the week's ratings and field are point in time, and 1NT's share of every region's
    # ESEA fives rated above it that week (qw) is read off today's field, so a season with more teams does not move it.
    field = [v for v in cur]
    # North America's own ladder (Noah, Nov 30): the ARK-rated teams Valve lists in the Americas outside South America
    # (the board's flag) and the active NA ESEA fives; by week, 1NT's share of that week's NA ESEA fives above it (q)
    # is read off today's NA field, as the world rank is
    # r-sa = the South America plate team_flag() gives a five of mixed South American nationalities (the board files it under South America)
    SOUTH = {"br", "ar", "cl", "uy", "pe", "co", "py", "bo", "ec", "ve", "r-sa"}
    napro = sorted(W0 * t["pl"] / 400 + W1 * (t.get("vpts") or 400) / 400 for t in board_t
                   if t.get("rg") == "Americas" and t.get("fl") not in SOUTH and t.get("pl") is not None)
    nacur = sorted(val[tid] for tid in on if latest[tid][0] == "NA" and tid != ME)

    def na_rank(s):
        return 1 + sum(v > arkz(s) for v in napro) + sum(v > s for v in nacur)

    def na_today(q):
        if not nacur:
            return None
        return na_rank(nacur[min(len(nacur) - 1, max(0, int(round((1 - q) * (len(nacur) - 1)))))])
    natotal = len(napro) + len(nacur) + 1
    total = len(lad1) + len(cur) + (0 if ME in on else 1)

    def on_today(q):
        if not field:
            return None
        i = min(len(field) - 1, max(0, int(round((1 - q) * (len(field) - 1)))))
        return world(field[i])
    for x in pts:
        x["raw"] = x["vrs"]
        x["vrs"] = on_today(x["qw"])
        x["of"] = total
        x["nar"], x["narOf"] = na_today(x["q"]), natotal
    now["raw"], now["ark"] = now["vrs"], 1 + sum(v > arkz(now["s"]) for v in lad1)
    now["vrs"], now["of"], now["pool"], now["esea"] = teams[ME]["w"] if ME in teams else world(now["s"]), total, len(lad1), len(cur)
    now["nar"], now["narOf"], now["naPro"] = na_rank(now["s"]), natotal, len(napro)
    for x in pts + [now]:
        x["q"], x["qw"] = round(x["q"], 3), round(x["qw"], 3)
        x.pop("field", None)
        if x is not now:
            x.pop("ros", None)
    res = {"asof": today.isoformat(), "data": E.get("asof"), "levels": levels, "now": now, "weekly": pts,
           "seasons": [min(m["season"] for m in E["matches"]), last], "nMatches": len(E["matches"]), "teams": teams,
           "board": sorted(board, key=lambda b: -b["s"]),
           "link": {rg: {"off": round(v[0], 1), "n": v[1]} for rg, v in sorted(lk.items())},
           "gaps": {f"{k[0]} {k[1]}": v for k, v in sorted(dstart.items())}, "bridges": len(bridge),
           "pro": pro, "dedup": dedup, "idle": {"pro": AF["idlePro"], "esea": AF["idleEsea"]},
           "terms": {"playoff": round(AF["playoff"], 2), "h2h": AF["h2h"]}}
    bad = check(res)
    if bad:
        sys.exit("esea_world: " + "; ".join(bad) + "; file kept")
    tmp = OUT.with_suffix(".tmp")
    tmp.write_text(json.dumps(res, indent=1, default=float))
    tmp.replace(OUT)
    print(json.dumps({k: v for k, v in res.items() if k not in ("weekly", "teams", "board")}, indent=1, default=float), len(pts), "weeks")
    age = data_age(res, today)
    if age is None or age > STALE:
        sys.exit(f"esea_world: the region file is {age} days old (limit {STALE}): the weekly pull did not land")


def data_age(res, today):
    try:
        return (today - dt.date.fromisoformat(str(res.get("data"))[:10])).days
    except ValueError:
        return None


def check(res):
    """Why this result must not replace the file on disk ([] = it may)."""
    bad = []
    now = res.get("now") or {}
    if not now.get("vrs") or not now.get("of"):
        bad.append("1NT not placed")
    elif not 1 <= now["vrs"] <= now["of"] + 1:
        bad.append(f"1NT's rank {now['vrs']} is outside the pool of {now['of']}")
    if (now.get("pool") or 0) < 150:
        bad.append(f"ARK pool of {now.get('pool')} teams (150 at least)")
    if len(res.get("teams") or {}) < 300:
        bad.append(f"{len(res.get('teams') or {})} ESEA teams placed (300 at least)")
    for rg, least in (("NA", 40), ("EU", 100)):
        n = ((res.get("link") or {}).get(rg) or {}).get("n", 0)
        if n < least:
            bad.append(f"{rg} tied to the pro scale by {n} players ({least} at least)")
    lv = (res.get("levels") or {}).get("NA") or {}
    if not ("Advanced" in lv and "Main" in lv and lv["Advanced"] > lv["Main"]):
        bad.append("NA Advanced and Main levels missing or out of order")
    if not res.get("weekly"):
        bad.append("no weekly history")
    return bad


def selftest():
    """The rating on made-up leagues: a stronger division's level is found from the players who move up, a name alone
    is no bridge, and check() stops a broken result."""
    import random
    rnd = random.Random(7)
    ms, t0 = [], 1_700_000_000
    true = {}
    teams = {dv: [f"{dv[:1]}{i}" for i in range(12)] for dv in ("Main", "Advanced")}
    for dv, base in (("Main", 0.0), ("Advanced", 300.0)):
        for t in teams[dv]:
            true[t] = base + rnd.gauss(0, 60)
    for sea in (1, 2, 3, 4):
        if sea > 1:   # two Main teams go up each season with their players
            up = sorted(teams["Main"], key=lambda t: -true[t])[:2]
            teams["Main"] = [t for t in teams["Main"] if t not in up] + [f"M{sea}n{i}" for i in range(2)]
            for t in teams["Main"][-2:]:
                true[t] = rnd.gauss(0, 60)
            teams["Advanced"] += up
        for dv in ("Main", "Advanced"):
            for _ in range(len(teams[dv]) * 8):
                a, b = rnd.sample(teams[dv], 2)
                pa = 1 / (1 + 10 ** (-(true[a] - true[b]) / 400))
                w = rnd.random() < pa
                t0 += 3600
                ms.append({"season": sea, "region": "NA", "div": dv, "stage": "Regular Season", "at": t0, "bo": 3,
                           "winner": "faction1" if w else "faction2", "score": {"faction1": 2 if w else 0, "faction2": 0 if w else 2},
                           "f1": {"id": a, "name": a, "roster": [[f"{a}p{i}", f"{a}nick{i}", None, 10] for i in range(5)]},
                           "f2": {"id": b, "name": b, "roster": [[f"{b}p{i}", f"{b}nick{i}", None, 10] for i in range(5)]}})
    E = {"matches": ms}
    P = dict(X.BASE, K=48, Kmin=12, tk=16, rho=.85)
    g = X.fit_gaps(E, P, 2)
    gap = g[("NA", "Advanced")] - g[("NA", "Main")]
    assert 150 <= gap <= 500, gap
    out, rt, n, tm = X.rate(E, {}, None, None, P, g)
    l1, l0 = X.loss(out, 2), X.loss(X.rate(E, {}, None, None, P, {})[0], 2)
    assert l1 <= l0 and l1 < .6932, (l1, l0)
    # bridges: three shared names with one pro lineup, not one
    ser = [["2026-01-01", "x", "y", 0, ["A0nick0", "A0nick1", "A0nick2", "zzzz1", "zzzz2"], ["M0nick0", "qqqq1", "qqqq2", "qqqq3", "qqqq4"]]]
    idx, spell = X.lineups(ser)
    for m in ms:
        m["at"] = 1_767_225_600 + (m["at"] - 1_700_000_000) // 100
    ver, loose = X.bridges(E, idx, spell)
    assert set(ver) == {"A0p0", "A0p1", "A0p2"} and "M0p0" in loose and "M0p0" not in ver, (ver, len(loose))
    ok = {"now": {"vrs": 250, "of": 311, "pool": 311}, "teams": {str(i): 1 for i in range(400)}, "link": {"NA": {"n": 150}, "EU": {"n": 500}},
          "levels": {"NA": {"Advanced": 100, "Main": -200}}, "weekly": [1]}
    assert check(ok) == []
    assert check(dict(ok, now={})) and check(dict(ok, teams={})) and check(dict(ok, link={"NA": {"n": 3}, "EU": {"n": 500}}))
    assert check(dict(ok, levels={"NA": {"Advanced": 0, "Main": 5}}))
    assert data_age({"data": "2026-11-20T00:00:00Z"}, dt.date(2026, 11, 30)) == 10
    print("esea_world test ok (division gap found %d, true 300; log loss %.4f, flat %.4f)" % (gap, l1, l0))


if __name__ == "__main__":
    selftest() if "--test" in sys.argv else main()
