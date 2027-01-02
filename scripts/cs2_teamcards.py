#!/usr/bin/env python3
# Copyright (c) 2025-2026 Noah Dengler. All rights reserved. See LICENSE.
"""Counter-Strike team cards (the ARK Ranking dropdown and its teamGFX card): one pack a team on the world ladder.

    python3 scripts/cs2_teamcards.py --pull        # bo3.gg events with every placement, recent and upcoming matches
    python3 scripts/cs2_teamcards.py --pull --full # the whole event catalogue again (first run, or after a gap)
    python3 scripts/cs2_teamcards.py               # packs -> static/data/cs2teams/<shard>.json, data/cs2_teamcards.json
    python3 scripts/cs2_teamcards.py --test

Sources, all official matches (league, cup and qualifier series under a team name; no pugs, no scrims):
  ARK teams   data/cs2.json (rank, ARK, Elo, ARKRWA, map ratings, form), scripts/data/cs2_history.json.gz (Valve's series
              lists: every series with both fives, and Valve's standings by snapshot),
              scripts/data/cs2_tourn.json.gz (bo3.gg: each event's tier, prize pool and placements with prize money;
              matches with their event, 240 days back and what is scheduled), data/cs2_value.json (transactions).
  ESEA fives  research/esea_regions.json.gz (every league match of every region since S53 with both fives and the
              stage), data/esea_world.json (world rank, division, rating), scripts/data/esea_league_log.jsonl (NA lines
              not yet played), data/esea.json (1NT: map records, FACEIT elo, flags).

A pack: id (name, flag, region, tier, logo), ranks (world, region, ARK), `sp` a rank or record series for the
sparkline, `tro` first places, `fin` the latest finishes, `acc` accolades (each one counted from the rows above, never
typed), `mv` roster moves, `ros` the five, `maps`, `res` the latest series, `up` what is scheduled, `usd` prize money.
Nothing here is fitted: the card is descriptive, and the one predictive figure (a scheduled series' win chance) is
the board's two Elo figures on its own scale (400 = 10 to 1).

Shards: static/data/cs2teams/<x>.json, x = the sum of the key's character codes, mod 16 (`shard()`; the page computes the same).
"""
import datetime as dt
import gzip
import html
import json
import re
import sys
import time
import urllib.parse
import urllib.request
import zlib
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CAT = ROOT / "scripts" / "data" / "cs2_tourn.json.gz"
OUTD = ROOT / "static" / "data" / "cs2teams"
META = ROOT / "data" / "cs2_teamcards.json"
API = "https://api.bo3.gg/api/v1/"
UA = "arkboard/1.0"
BACK = 240        # days of bo3.gg matches kept with their event
ALIAS = {"navi": "natusvincere", "mongolz": "themongolz", "nip": "ninjasinpyjamas", "fazeclan": "faze"}


def key(name):
    """scripts/cs2_data.py key(): lower case, letters and digits, 'team' / 'esports' / 'gaming' / 'club' dropped."""
    k = re.sub(r"[^a-z0-9]", "", re.sub(r"\s*\(page does not exist\)", "", html.unescape(name or ""), flags=re.I).lower())
    for w in ("esports", "esport", "gaming", "club"):
        if k.endswith(w) and len(k) > len(w) + 1:
            k = k[: -len(w)]
    if k.startswith("team") and len(k) > 5:
        k = k[4:]
    if k.endswith("team") and len(k) > 5:
        k = k[:-4]
    return ALIAS.get(k, k)


def shard(k):
    return "%x" % (sum(str(k).encode()) & 15)


def get(path):
    url = API + urllib.parse.quote(path, safe="/?&=,%")
    for t in range(5):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA})
            with urllib.request.urlopen(req, timeout=90) as r:
                return json.load(r)
        except Exception as e:  # noqa: BLE001
            if t == 4:
                raise
            print("bo3", path[:60], e, file=sys.stderr)
            time.sleep(2 ** t)


def load_gz(p, default):
    try:
        with gzip.open(p, "rt") as f:
            return json.load(f)
    except (OSError, ValueError):
        return default


def slim_t(r):
    pz = []
    for p in r.get("tournament_prizes") or []:
        t = p.get("teams") or {}
        q = p.get("qualified_to_tournament") or {}
        if p.get("team_id"):
            pz.append([p["team_id"], t.get("name"), p.get("place"), p.get("club_money") or p.get("money") or 0, q.get("name")])
    return [r["name"], r.get("tier"), (r.get("start_date") or "")[:10], (r.get("end_date") or "")[:10], r.get("prize") or 0,
            r.get("event_type"), r.get("status"), pz]


def slim_m(r):
    t1, t2 = r.get("team1") or {}, r.get("team2") or {}
    return [r["id"], r.get("start_date"), r.get("team1_id"), r.get("team2_id"), t1.get("name"), t2.get("name"),
            r.get("winner_team_id"), r.get("team1_score"), r.get("team2_score"), r.get("bo_type"), r.get("tier"),
            r.get("tournament_id"), r.get("status")]


def pull(full=False):
    d = load_gz(CAT, {"t": {}, "m": []})
    now = dt.datetime.now(dt.timezone.utc)
    # events: all of them once, then the ones ending in the last 60 days or later (placements fill in after the final)
    q = "tournaments?page[offset]={}&page[limit]=50&sort=-end_date&with=tournament_prizes"
    if not full and d["t"]:
        q += "&filter[tournaments.end_date][gte]=" + (now - dt.timedelta(days=60)).date().isoformat()
    n = get(q.format(0))["total"]["count"]
    with ThreadPoolExecutor(3) as ex:
        pages = list(ex.map(lambda o: get(q.format(o))["results"], range(0, n, 50)))
    got = 0
    for p in pages:
        for r in p:
            d["t"][str(r["id"])] = slim_t(r)
            got += 1
    # matches with their event: finished back to BACK days (first run) or 14 days, and everything scheduled
    have = {m[0]: m for m in d["m"]}
    cut = (now - dt.timedelta(days=BACK if full or not have else 14)).isoformat()
    qm = "matches?page[offset]={}&page[limit]=100&sort=-start_date&filter[matches.status][in]=finished&with=teams"
    off, new = 0, 0
    while off < 40000:
        res = get(qm.format(off))["results"]
        for r in res:
            have[r["id"]] = slim_m(r)
            new += 1
        if not res or min((r.get("start_date") or "") for r in res) < cut:
            break
        off += 100
    for i in [i for i, m in have.items() if m[12] != "finished"]:
        del have[i]                                    # scheduled rows are replaced by this run's list
    qu = "matches?page[offset]={}&page[limit]=100&sort=start_date&filter[matches.status][in]=upcoming,current&with=teams"
    for off in range(0, 1000, 100):
        res = get(qu.format(off))["results"]
        for r in res:
            if r.get("team1_id") and r.get("team2_id"):
                have[r["id"]] = slim_m(r)
        if len(res) < 100:
            break
    keep = (now - dt.timedelta(days=BACK)).isoformat()
    d["m"] = sorted((m for m in have.values() if (m[1] or "") >= keep), key=lambda m: m[1] or "")
    d["asof"] = now.strftime("%Y-%m-%dT%H:%M:%SZ")
    CAT.parent.mkdir(parents=True, exist_ok=True)
    with gzip.open(CAT, "wt") as f:
        json.dump(d, f, separators=(",", ":"))
    print(f"bo3 events: {got} pulled, {len(d['t'])} kept; matches: {new} pulled, {len(d['m'])} kept")


# ---------------------------------------------------------------------------------------------------------------------
TIER_T = {"s": "gold", "a": "plat", "b": "lilac"}          # a cup's metal by the event's bo3.gg tier (C and D teal)
NOT_CUP = re.compile(r"qualif|play-?in|\bRMR\b|closed|open qual|relegation", re.I)
DIVN = {"Intermediate": 0, "Main": 1, "Advanced": 2}
MAPN = {"de_dust2": "Dust2", "de_ancient": "Ancient", "de_mirage": "Mirage", "de_cache": "Cache", "de_nuke": "Nuke",
        "de_inferno": "Inferno", "de_anubis": "Anubis", "de_overpass": "Overpass", "de_vertigo": "Vertigo", "de_train": "Train"}


def place_lo(pl):
    m = re.match(r"(\d+)", pl or "")
    return int(m.group(1)) if m else None


def money(n):
    return "$%.1fM" % (n / 1e6) if n >= 1e6 else "$%dK" % round(n / 1e3) if n >= 1e3 else "$%d" % n


MON = "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split()


def mon(d, day_=False):
    """2026-10-11 -> Oct 2026 (or Oct 11)."""
    return MON[int(d[5:7]) - 1] + " " + (str(int(d[8:10])) if day_ else d[:4])


def streaks(ws):
    """ws: 1 / 0 by series, oldest first -> (longest run of wins, the index it ended at, the run the list ends on)."""
    best = cur = end = 0
    for i, w in enumerate(ws):
        cur = cur + 1 if w else 0
        if cur > best:
            best, end = cur, i
    return best, end, cur


def moves(apps, today, back=240, lim=6):
    """Roster moves from lineups. apps: [(day, [names])] oldest first -> [{d, k: in / out, n}] newest first. A player
    is in from his first series when the team had played three before it and he plays three; out after his last when
    the team has played three since without him and he had played three."""
    if len(apps) < 4:
        return []
    first, last, cnt = {}, {}, Counter()
    for i, (d, ns) in enumerate(apps):
        for n in ns:
            first.setdefault(n, i)
            last[n] = i
            cnt[n] += 1
    out = []
    cut = (today - dt.timedelta(days=back)).isoformat()
    for n, c in cnt.items():
        if c < 3:
            continue
        if first[n] >= 3 and apps[first[n]][0] >= cut:
            out.append({"d": apps[first[n]][0], "k": "in", "n": n})
        if len(apps) - 1 - last[n] >= 3 and apps[last[n]][0] >= cut:
            out.append({"d": apps[last[n]][0], "k": "out", "n": n})
    return sorted(out, key=lambda r: r["d"], reverse=True)[:lim]


def elo_p(a, b):
    return round(1 / (1 + 10 ** (-(a - b) / 400)), 3)


def build():
    now = dt.datetime.now(dt.timezone.utc)
    today = now.date()
    C = json.loads((ROOT / "data" / "cs2.json").read_text())
    H = load_gz(ROOT / "scripts" / "data" / "cs2_history.json.gz", {"series": [], "vrs": {}})
    B = load_gz(CAT, {"t": {}, "m": []})
    W = json.loads((ROOT / "data" / "esea_world.json").read_text())
    R = load_gz(ROOT / "research" / "esea_regions.json.gz", {"matches": []})
    E = json.loads((ROOT / "data" / "esea.json").read_text())
    try:
        V = json.loads((ROOT / "data" / "cs2_value.json").read_text())
    except (OSError, ValueError):
        V = {}
    try:
        PB = json.loads((ROOT / "data" / "cs2_players.json").read_text()).get("board", [])
    except (OSError, ValueError):
        PB = []
    try:
        ACC = json.loads((ROOT / "data" / "esea_accolades.json").read_text())
    except (OSError, ValueError):
        ACC = None
    # ESEA fives that cs2_model.py seats on the ARK board (divisions promoted by scripts/esea_board_research.py, keys
    # "esea-<id>") get their pack from the ESEA side below, keyed by FACEIT team id as the board's rows are, so the ARK
    # packs and the bo3.gg join count pro teams (and 1NT) only
    teams = [t for t in C["teams"] if not t["k"].startswith("esea-")]
    # the card's second rank: a pro team's place among pro teams, an ESEA five's among them (`a` in data/esea_world.json)
    place = {t["k"]: i for i, t in enumerate((t for t in teams if t["k"] != "1nt"), 1)}
    N = len(place)
    by = {t["k"]: t for t in teams}
    T, M = B["t"], B["m"]

    # bo3.gg team ids for each ARK team: the key cs2_bo3.Bo3 knows the id by (the name it has carried longest, or the one
    # learned from series that join), and among several ids the exact name, else the busiest id. On the latest name alone
    # 1win's card was empty from Nov 28 2026 on, the day bo3.gg renamed it "1w Team"
    import cs2_bo3
    from cs2_data import nation
    bo3 = cs2_bo3.Bo3()
    bo3.join(H["series"])
    names, busy = {}, Counter()
    for m in M:
        for i, n in ((m[2], m[4]), (m[3], m[5])):
            if n:
                names[i] = n
                busy[i] += 1
    for t in T.values():
        for p in t[7]:
            if p[1]:
                names.setdefault(p[0], p[1])
    cand = defaultdict(list)
    for i, n in names.items():
        if not nation(n):
            cand[bo3.k(i) or key(n)].append(i)
    tid = {}
    for k, t in by.items():
        ids = cand.get(k) or []
        ex = [i for i in ids if names[i].lower() == t["n"].lower()]
        ids = ex or ids
        if ids:
            tid[k] = max(ids, key=lambda i: busy[i])
    idk = {i: k for k, i in tid.items()}

    # placements by bo3.gg team id
    fin = defaultdict(list)
    for t in T.values():
        if t[6] != "finished":
            continue
        for p in t[7]:
            fin[p[0]].append((t[3], t[0], t[1], p[2], p[3] or 0, p[4], t[5]))
    y1 = (today - dt.timedelta(days=365)).isoformat()
    usd1 = {k: sum(r[4] for r in fin[i] if r[0] >= y1) for k, i in tid.items()}
    usdrk = {k: 1 + sum(v > usd1[k] for v in usd1.values()) for k in usd1}

    # every series by team key
    ser = defaultdict(list)
    for s in H["series"]:
        ka, kb = key(s[1]), key(s[2])
        ser[ka].append((s[0], kb, s[2], 1 if s[3] == 0 else 0, s[4]))
        ser[kb].append((s[0], ka, s[1], 1 if s[3] == 1 else 0, s[5]))
    # S and A-tier matches of the last 90 days that Valve's lists do not have (the same rows the board's form adds), so the
    # record, the streak and the months run to today
    d90, used = (today - dt.timedelta(days=90)).isoformat(), {m[0] for m in bo3.joined.values()}
    for m in M:
        if m[12] == "finished" and m[6] and m[10] in ("s", "a") and m[1][:10] >= d90 and m[0] not in used and not (nation(m[4]) or nation(m[5])):
            ka, kb = idk.get(m[2]) or bo3.k(m[2]), idk.get(m[3]) or bo3.k(m[3])
            ser[ka].append((m[1][:10], kb, m[5], 1 if m[6] == m[2] else 0, None))
            ser[kb].append((m[1][:10], ka, m[4], 1 if m[6] == m[3] else 0, None))
    prw = {}
    for p in PB:
        prw.setdefault((p.get("tk"), (p.get("n") or "").lower()), p)
    # a roster player off the player board takes his country from bo3.gg's player directory: the row on this team, else a
    # nickname every row of which names one country (two players sharing a name with two countries get no flag)
    try:
        PD = json.loads(gzip.open(ROOT / "scripts" / "data" / "cs2_pdir.json.gz").read())
    except OSError:
        PD = {}
    pdt, pdn = {}, defaultdict(set)
    for v in PD.values():
        if isinstance(v, list) and len(v) > 4 and v[1] and v[3] and len(v[3]) == 2:
            pdt[(v[4], v[1].lower())] = v[3].lower()
            pdn[v[1].lower()].add(v[3].lower())

    def nat_of(k_, n_):
        c = pdt.get((tid.get(k_), n_.lower()))
        if not c and len(pdn.get(n_.lower(), ())) == 1:
            c = next(iter(pdn[n_.lower()]))
        return c

    rgs = defaultdict(list)
    for t in teams:
        rgs[t.get("rg") or ""].append(t["k"])
    ev_name = lambda i: (T.get(str(i)) or [""])[0]  # noqa: E731

    # every rank on a card is the world rank (the ARK Ranking's one ladder), never Valve's (Noah, Nov 30)
    # a pro row's `w` in data/cs2.json is its world rank on today's ARK order (cs2_model.world_ranks); esea_world.json's
    # pro[k].w is from its weekly run and only the fallback
    wr = lambda k_: (by.get(k_) or {}).get("w") or ((W.get("pro") or {}).get(k_) or {}).get("w")  # noqa: E731

    packs = {}
    for k, t in by.items():
        i = tid.get(k)
        P = {"k": k, "n": t["n"], "kind": "ark", "fl": t.get("fl"), "rg": t.get("rg"), "logo": bool(t.get("logo")),
             "tier": t.get("tier") or 4, "rk": place.get(k) or t["rk"], "of": N, "ark": t.get("ark"), "elo": t.get("elo"),
             "rwa": t.get("rwa"), "rec": [t.get("w90"), t.get("l90")],
             "form": t.get("form") or "", "d30": t.get("d30"), "last": t.get("last")}
        rg = rgs[t.get("rg") or ""]
        if t.get("rg"):
            P["rr"] = [1 + rg.index(k), len(rg), t["rg"]]
        # the trend: series win share by month, last eight months with a series (no weekly world rank is on file for pro teams)
        bym = defaultdict(list)
        for s_ in ser.get(k, []):
            bym[s_[0][:7]].append(s_[3])
        sp = [[MON[int(m_[5:7]) - 1], round(sum(v) / len(v), 3)] for m_, v in sorted(bym.items())[-8:]]
        if len(sp) >= 3:
            P["sp"] = {"l": "series win share by month", "p": sp, "bar": 1}
        rows = sorted(fin.get(i, []), reverse=True) if i else []
        cups = [r for r in rows if r[3] == "1st" and not NOT_CUP.search(r[1])]
        order = {"s": 0, "a": 1, "b": 2}
        P["tro"] = [{"ic": "cup", "t": TIER_T.get(r[2], "teal"), "v": (r[2] or "").upper() + "-tier", "sub": r[1], "d": r[0], "usd": r[4]}
                    for r in sorted(cups, key=lambda r: (order.get(r[2], 3), [-ord(c) for c in r[0]]))[:8]]
        P["tc"] = {x: sum(1 for r in cups if (r[2] if r[2] in order else "c") == x) for x in ("s", "a", "b", "c")}
        P["fin"] = [{"d": r[0], "ev": r[1], "tier": (r[2] or "").upper(), "pl": r[3], "usd": r[4]} | ({"q": r[5]} if r[5] else {}) for r in rows[:8]]
        P["usd"] = {"all": sum(r[4] for r in rows), "y1": usd1.get(k, 0), "rk": usdrk.get(k), "n": len(rows)}
        # accolades, each counted from the rows above
        acc = []
        maj = [r for r in cups if r[2] == "s" and re.search(r"\bMajor\b", r[1])]
        if maj:
            acc.append({"v": str(len(maj)), "l": "Major title" + ("s" if len(maj) > 1 else "") + " · " + ", ".join(sorted({r[0][:4] for r in maj}))})
        if P["tc"]["s"]:
            acc.append({"v": str(P["tc"]["s"]), "l": "S-tier titles · latest " + mon([r for r in cups if r[2] == "s"][0][0])})
        nt = sum(P["tc"].values())
        if nt:
            acc.append({"v": str(nt), "l": "titles since " + min(r[0] for r in cups)[:4] + " · " + str(sum(1 for r in cups if r[6] == "lan")) + " on LAN"})
        fl_ = [r for r in rows if place_lo(r[3]) in (1, 2) and r[3] in ("1st", "2nd") and not NOT_CUP.search(r[1])]
        if fl_:
            acc.append({"v": str(len(fl_)), "l": "final" + ("s" if len(fl_) > 1 else "") + " reached" + ((lambda n_: " · %d at S-tier" % n_ if n_ else "")(sum(1 for r in fl_ if r[2] == "s")))})
        ss = sorted(ser.get(k, []), key=lambda s: s[0])
        if ss:
            best, end, cur = streaks([s[3] for s in ss])
            if best >= 3:
                acc.append({"v": str(best), "l": "series won in a row · ended " + mon(ss[end][0]) if end < len(ss) - 1 or not cur else "series won in a row · live"})
            wins = []
            for s in ss:
                if s[3] and s[0] >= y1:
                    r = wr(s[1])
                    if r:
                        wins.append((r, s[0], s[2]))
            if wins:
                b = min(wins)
                acc.append({"v": "W #" + str(b[0]), "l": "best win by world rank, 12 months · " + b[2] + " · " + mon(b[1], True)})
            acc.append({"v": "%d-%d" % (sum(s[3] for s in ss), sum(1 - s[3] for s in ss)), "l": "series since " + mon(ss[0][0])})
        if P["usd"]["all"]:
            acc.append({"v": money(P["usd"]["all"]), "l": "prize money since " + min(r[0] for r in rows)[:4] + " · " + str(P["usd"]["n"]) + " finishes"})
        P["acc"] = acc[:8]
        # the five: the board's roster with each player's ARKRWA
        P["ros"] = []
        for n in t.get("ros") or []:
            p = prw.get((k, n.lower())) or {}
            P["ros"].append({"n": n} | ({"rwa": p["rwa"]} if p.get("rwa") is not None else {}) | (lambda c_: {"nat": c_} if c_ else {})(p.get("nat") or nat_of(k, n)))
        # moves: the transactions tab's rows for this team, else lineups
        mv = []
        for x in V.get("tx") or []:
            if x.get("tok") == k and x["k"] in ("join", "core"):
                mv.append({"d": x["d"], "k": "in", "n": x.get("n") or "", "o": x.get("fr")})
            elif x.get("frk") == k and x["k"] in ("join", "core", "out"):
                mv.append({"d": x["d"], "k": "out", "n": x.get("n") or "", "o": x.get("to")})
            elif k in (x.get("frk"), x.get("tok")) and x["k"] in ("drop", "rebrand", "exit"):
                mv.append({"d": x["d"], "k": x["k"], "n": x.get("n") or (x.get("fr") or ""), "o": x.get("to") if x["k"] == "rebrand" else None})
        if not mv:
            mv = moves([(s[0], s[4]) for s in ss if s[4]], today)
        P["mv"] = sorted(mv, key=lambda r: r["d"], reverse=True)[:6]
        # maps: the board's map ratings (series model, chance to win the map against the average top-20 team)
        if t.get("maps") and C.get("pool"):
            P["maps"] = sorted(({"m": MAPN.get(m, m), "r": r, "n": n} for m, r, n in zip(C["pool"], t["maps"], t.get("mapsN") or [0] * 7)), key=lambda x: -x["r"])
            P["mapsL"] = "map win chance vs the average top-20 team"
        # results and what is scheduled (bo3.gg, with the event)
        res, up = [], []
        if i:
            for m in M:
                if i not in (m[2], m[3]):
                    continue
                a = m[2] == i
                oi, on = (m[3], m[5]) if a else (m[2], m[4])
                ok = idk.get(oi)
                o = {"o": on or "TBD"} | ({"ok": ok} | ({"ow": wr(ok)} if wr(ok) else {}) if ok else {}) | ({"ol": 1} if ok and by[ok].get("logo") else {})
                if m[12] == "finished" and m[6]:
                    res.append({"d": m[1][:10], "s": [m[7], m[8]] if a else [m[8], m[7]], "w": 1 if m[6] == i else 0, "ev": ev_name(m[11]), "t": (m[10] or "").upper(), "bo": m[9]} | o)
                elif m[12] != "finished":
                    u = {"ts": int(dt.datetime.fromisoformat(m[1].replace("Z", "+00:00")).timestamp()), "ev": ev_name(m[11]), "t": (m[10] or "").upper(), "bo": m[9]} | o
                    if ok and t.get("elo") and by[ok].get("elo"):
                        u["p"] = elo_p(t["elo"], by[ok]["elo"])
                    up.append(u)
        if not res:
            for s in ss[-8:]:
                ok = s[1] if s[1] in by else None
                res.append({"d": s[0], "o": s[2], "w": s[3]} | ({"ok": ok} | ({"ow": wr(ok)} if wr(ok) else {}) if ok else {}) | ({"ol": 1} if ok and by[ok].get("logo") else {}))
        # the board's form and 90-day record run on Valve's ledger, which lags bo3.gg by days or weeks: series played since
        # its last one go on the end, so LAST 10 and the record agree with the results box under them
        lastv = t.get("last") or ""
        newer = sorted((r for r in res if "w" in r and "s" in r and r["d"] > lastv), key=lambda r: r["d"])
        if lastv and newer:
            P["form"] = (P["form"] + "".join("W" if r["w"] else "L" for r in newer))[-10:]
            if P["rec"][0] is not None and P["rec"][1] is not None:
                P["rec"] = [P["rec"][0] + sum(r["w"] for r in newer), P["rec"][1] + sum(1 - r["w"] for r in newer)]
            P["last"] = newer[-1]["d"]
        P["res"] = res[-8:][::-1]
        P["up"] = sorted(up, key=lambda u: u["ts"])[:4]
        packs[k] = P

    # ---- ESEA fives --------------------------------------------------------------------------------------------------
    wt = W.get("teams", {})
    wof = (W.get("now") or {}).get("of")
    em = defaultdict(list)
    for m in R["matches"]:
        if not m.get("at") or not m.get("winner") or "bye" in ((m["f1"].get("name") or "").lower(), (m["f2"].get("name") or "").lower()):
            continue
        for f, g in (("f1", "f2"), ("f2", "f1")):
            em[m[f]["id"]].append((m["at"], m, f, g))
    felo, fav = {}, {}
    for x in ((E.get("rankings") or {}).get("teams") or []):
        if x.get("elo"):
            felo[x["id"]] = x["elo"]
        if x.get("avatar"):
            fav[x["id"]] = x["avatar"]
    # FACEIT's image host sends no CORS header, so a card can only draw the avatars the 1NT pull has saved on the site
    OPP = ROOT / "static" / "img" / "1nt" / "opp"

    def local(u):
        f = (u or "").rsplit("/", 1)[-1]
        return "/img/1nt/opp/" + f if f and (OPP / f).exists() else None
    for m in E.get("matches") or []:
        o = m.get("opp") or {}
        if o.get("id") and o.get("avatar"):
            fav.setdefault(o["id"], o["avatar"])
    fav = {k_: local(v) for k_, v in fav.items() if local(v)}
    pelo = {}

    def scan(o):
        if isinstance(o, dict):
            n = o.get("nickname") or o.get("nick")
            if n and isinstance(o.get("elo"), (int, float)):
                pelo[n] = int(o["elo"])
            for v in o.values():
                scan(v)
        elif isinstance(o, list):
            for v in o:
                scan(v)
    scan(E.get("preview"))
    scan(E.get("profile"))
    scan(E.get("players"))
    scan(E.get("rankings"))
    tfl = E.get("tflags") or {}
    try:
        LOG = [json.loads(x) for x in (ROOT / "scripts" / "data" / "esea_league_log.jsonl").read_text().splitlines() if x.strip()]
    except OSError:
        LOG = []
    pend = defaultdict(list)
    for x in LOG:
        if not x.get("res") and not x.get("void") and (x.get("at") or 0) > now.timestamp() - 3 * 3600:
            dv = "ESEA NA " + ("Advanced" if x.get("div") == "advanced" else "Main")
            pend[x["t1"]].append({"id": x["id"], "ts": x["at"], "o": x.get("n2") or "TBD", "oid": x.get("t2"), "ev": dv, "p": round(x["p"], 3) if x.get("p") is not None else None})
            pend[x["t2"]].append({"id": x["id"], "ts": x["at"], "o": x.get("n1") or "TBD", "oid": x.get("t1"), "ev": dv, "p": round(1 - x["p"], 3) if x.get("p") is not None else None})
    # a match the log priced twice (before and after a lineup or model change) is one series: the later line stands
    pend = {t: list({(u["oid"], u["ts"]): u for u in us}.values()) for t, us in pend.items()}
    erg = defaultdict(list)
    for i, x in sorted(wt.items(), key=lambda kv: kv[1]["w"]):
        erg[x.get("rg")].append(i)
    cur = W.get("now", {}).get("season") or R.get("to")
    ME = (E.get("team") or {}).get("id")
    day = lambda at: dt.datetime.fromtimestamp(at, dt.timezone.utc).date().isoformat()  # noqa: E731

    for i, x in wt.items():
        ms = sorted(em.get(i, []), key=lambda r: r[0])
        P = {"k": i, "n": x["n"], "kind": "esea", "rg": x.get("rg"), "div": x.get("d"), "tier": x.get("t"), "w": x["w"], "wof": wof,
             "rk": x.get("a"), "of": N, "s": x.get("s"), "fl": (tfl.get(i) or [None])[0] or {"NA": "r-na", "EU": "eu"}.get(x.get("rg"))}
        if i in erg.get(x.get("rg"), []):
            P["rr"] = [1 + erg[x["rg"]].index(i), len(erg[x["rg"]]), x["rg"] + " ESEA"]
        if fav.get(i):
            P["logo"] = fav[i]
        if felo.get(i):
            P["felo"] = felo[i]
        seas = defaultdict(lambda: {"w": 0, "l": 0, "pw": 0, "pl": 0, "div": None, "rg": None, "at": 0})
        for at, m, f, g in ms:
            s = seas[m["season"]]
            won = m["winner"] == ("faction1" if f == "f1" else "faction2")
            po = m["stage"] != "Regular Season"
            s["pw" if po and won else "pl" if po else "w" if won else "l"] += 1
            s["div"], s["rg"], s["at"] = m["div"], m["region"], max(s["at"], at)
        ks = sorted(seas)
        tro, fins = [], []
        for j, sn in enumerate(ks):
            s = seas[sn]
            nxt = seas[ks[j + 1]] if j + 1 < len(ks) else None
            mvd = None
            if nxt and nxt["div"] in DIVN and s["div"] in DIVN and nxt["div"] != s["div"]:
                mvd = "up" if DIVN[nxt["div"]] > DIVN[s["div"]] else "down"
            q = []
            if s["pw"] + s["pl"]:
                q.append("playoffs %d-%d" % (s["pw"], s["pl"]))
                tro.append({"ic": "medal", "t": "lilac" if s["pw"] >= 2 else "teal", "v": "playoffs", "sub": "S%d %s %s · %d-%d" % (sn, s["rg"], s["div"], s["pw"], s["pl"]), "d": day(s["at"])})
            if mvd == "up":
                q.append("up to " + nxt["div"])
                tro.append({"ic": "up", "t": "teal", "v": "promoted", "sub": "S%d %s %s to %s" % (sn, s["rg"], s["div"], nxt["div"]), "d": day(s["at"])})
            elif mvd:
                q.append("down to " + nxt["div"])
            fins.append({"d": "S%d" % sn, "ev": "%s %s" % (s["rg"], s["div"]), "pl": "%d-%d" % (s["w"], s["l"])} | ({"q": " · ".join(q)} if q else {}) | ({"live": 1} if sn == cur else {}))
        P["tro"] = sorted(tro, key=lambda r: ({"up": 0, "medal": 1}[r["ic"]], [-ord(c) for c in r["d"]]))[:8]
        P["fin"] = fins[::-1][:8]
        ws = [1 if m["winner"] == ("faction1" if f == "f1" else "faction2") else 0 for _, m, f, _ in ms]
        acc = []
        if ms:
            acc.append({"v": "%d-%d" % (sum(ws), len(ws) - sum(ws)), "l": "league matches since S%d · %d season%s" % (ks[0], len(ks), "" if len(ks) == 1 else "s")})
            pw, pl = sum(s["pw"] for s in seas.values()), sum(s["pl"] for s in seas.values())
            if pw + pl:
                acc.append({"v": "%d-%d" % (pw, pl), "l": "playoff series · %d playoff run%s" % ((lambda n_: (n_, "" if n_ == 1 else "s"))(sum(1 for s in seas.values() if s["pw"] + s["pl"])))})
            ups = sum(1 for r in tro if r["ic"] == "up")
            if ups:
                acc.append({"v": str(ups), "l": "promotion" + ("s" if ups > 1 else "")})
            best, end, c_ = streaks(ws)
            if best >= 3:
                acc.append({"v": str(best), "l": "matches won in a row · " + ("live" if c_ == best else "ended " + mon(day(ms[end][0])))})
            bs = max((s for s in seas.values() if s["w"] + s["l"] >= 8), key=lambda s: s["w"] / (s["w"] + s["l"]), default=None)
            if bs:
                bn = [n for n in ks if seas[n] is bs][0]
                acc.append({"v": "%d-%d" % (bs["w"], bs["l"]), "l": "best regular season · S%d %s" % (bn, bs["div"])})
            top = max((s["div"] for s in seas.values() if s["div"] in DIVN), key=lambda d_: DIVN[d_], default=None)
            if top:
                acc.append({"v": top, "l": "highest division played"})
        P["acc"] = acc
        sp = [["S%d" % n, round(seas[n]["w"] / max(1, seas[n]["w"] + seas[n]["l"]), 3)] for n in ks if seas[n]["w"] + seas[n]["l"] >= 4]
        if len(sp) >= 2:
            P["sp"] = {"l": "regular-season win share by season", "p": sp, "bar": 1}
        # this season's five: the most league matches, then FACEIT level at their latest match
        cnt, lvl = Counter(), {}
        for at, m, f, g in ms:
            if m["season"] == ks[-1]:
                for r in m[f]["roster"]:
                    cnt[r[1]] += 1
                    lvl[r[1]] = r[3]
        P["ros"] = [{"n": n, "g": c} | ({"lvl": lvl[n]} if lvl.get(n) else {}) | ({"elo": pelo[n]} if n in pelo else {}) for n, c in cnt.most_common(5)]
        P["mv"] = [r | {"d": r["d"]} for r in moves([(day(at), [r[1] for r in m[f]["roster"]]) for at, m, f, g in ms], today)]
        res = []
        for at, m, f, g in ms[-8:]:
            o = wt.get(m[g]["id"]) or {}
            sc = m.get("score") or {}
            a, b = sc.get("faction1"), sc.get("faction2")
            res.append({"d": day(at), "o": m[g]["name"], "s": [a, b] if f == "f1" else [b, a], "w": 1 if m["winner"] == ("faction1" if f == "f1" else "faction2") else 0,
                        "ev": "S%d %s%s" % (m["season"], m["div"], "" if m["stage"] == "Regular Season" else " · playoffs"), "bo": m["bo"]}
                       | ({"ow": o["w"]} if o.get("w") else {}) | ({"olu": fav[m[g]["id"]]} if fav.get(m[g]["id"]) else {}))
        P["res"] = res[::-1]
        P["form"] = "".join("W" if w else "L" for w in ws[-10:])
        d90 = now.timestamp() - 90 * 86400
        P["rec"] = [sum(1 for (at, *_), w in zip(ms, ws) if at >= d90 and w), sum(1 for (at, *_), w in zip(ms, ws) if at >= d90 and not w)]
        P["last"] = day(ms[-1][0]) if ms else None
        P["up"] = [{k2: v for k2, v in u.items() if k2 not in ("id", "oid") and v is not None} | ({"ow": wt[u["oid"]]["w"]} if u.get("oid") in wt else {}) | ({"olu": fav[u["oid"]]} if fav.get(u.get("oid")) else {}) for u in sorted(pend.get(i, []), key=lambda u: u["ts"])[:4]]
        packs[i] = P

    # 1NT: its ESEA pack under the board key too, with the 1NT page's own files on top
    if ME in packs:
        P = packs[ME]
        b = by.get("1nt")
        P["logo"] = "/img/1nt/1nt-logo.webp"
        if (W.get("weekly") or []):
            P["sp"] = {"l": "world rank by week", "p": [[w["d"], w["vrs"]] for w in W["weekly"] if w.get("vrs")][-40:], "inv": 1}
        if E.get("pool"):
            P["maps"] = sorted(({"m": MAPN.get("de_" + m["map"], m["map"].title()), "r": round(m["w"] / max(1, m["w"] + m["l"]), 3), "n": m["w"] + m["l"], "wl": "%d-%d" % (m["w"], m["l"])} for m in E["pool"]), key=lambda x: (-x["r"], -x["n"]))
            P["mapsL"] = "league maps this season, won-lost"
        # 1NT's own pull is newer than the weekly region file: this season's record and the latest matches from it
        rec = E.get("record") or {}
        if rec.get("played") and P["fin"] and P["fin"][0].get("live"):
            P["fin"][0]["pl"] = "%d-%d" % (rec["w"], rec["l"])
        own = []
        for m in E.get("matches") or []:
            mp = [x for x in (m.get("maps") or []) if x.get("rf") is not None]
            if m.get("status") != "FINISHED" or not mp or not m.get("at"):
                continue
            mw, ml = sum(1 for x in mp if x.get("win")), sum(1 for x in mp if not x.get("win"))
            oi = (m.get("opp") or {}).get("id")
            own.append({"d": day(m["at"] / 1000), "o": (m.get("opp") or {}).get("name") or "TBD", "s": [mw, ml] if len(mp) > 1 else [mp[0]["rf"], mp[0]["ra"]],
                        "w": 1 if mw > ml else 0, "ev": "S%s %s%s" % (E.get("season"), P.get("div") or "", "" if (m.get("stage") or "Regular Season") == "Regular Season" else " · playoffs"),
                        "bo": m.get("best_of") or len(mp)} | ({"ow": wt[oi]["w"]} if oi in wt else {}) | ({"olu": fav[oi]} if fav.get(oi) else {}))
        if own:
            P["res"] = sorted(own, key=lambda r: r["d"], reverse=True)[:8]
            P["last"] = P["res"][0]["d"]
        if rec.get("form"):
            P["form"] = (P["form"] + rec["form"])[-10:] if not own else "".join("W" if r["w"] else "L" for r in sorted(own, key=lambda r: r["d"])[-10:])
        nx = E.get("next") or {}
        if nx.get("at") and nx["at"] / 1000 > now.timestamp() - 3 * 3600 and not any(abs(u["ts"] - nx["at"] / 1000) < 3600 for u in P["up"]):
            oi = (nx.get("opp") or {}).get("id")
            P["up"] = sorted(P["up"] + [{"ts": int(nx["at"] / 1000), "o": (nx.get("opp") or {}).get("name") or "TBD", "ev": "ESEA S%s" % E.get("season")} | ({"ow": wt[oi]["w"]} if oi in wt else {})], key=lambda u: u["ts"])[:4]
        if ACC:
            tot = ACC.get("totals") or {}
            if ACC.get("shelf"):
                P["tro"] = [{"ic": s.get("ic") or "medal", "t": s.get("t") or "teal", "v": str(s.get("v") or ""), "sub": s.get("sub") or "",
                             "d": s.get("d") or (day(s["at"] / 1000) if s.get("at") else "")} for s in ACC["shelf"][:8]]
            P["usd"] = {"all": tot.get("prize") or 0, "y1": tot.get("prize") or 0}
            # the accolades file reaches back past the region file (S53) and counts playoff series by bracket: its totals lead
            keep = [r for r in P["acc"] if r["l"].startswith(("matches won in a row", "best regular season"))]
            acc = []
            mt = (json.loads((ROOT / "data" / "esea_milestones.json").read_text()).get("totals") or {}) if (ROOT / "data" / "esea_milestones.json").exists() else {}
            if mt.get("w") is not None:
                acc.append({"v": "%d-%d" % (mt["w"], mt["l"]), "l": (lambda n_: "league matches · %d season%s" % (n_, "" if n_ == 1 else "s"))(mt.get("seasons") or tot.get("seasons") or 0)})
            if tot.get("serW") is not None:
                acc.append({"v": "%d-%d" % (tot["serW"], tot["serL"]), "l": (lambda n_: "playoff series · %d playoff run%s" % (n_, "" if n_ == 1 else "s"))(tot.get("po") or 0)})
            if tot.get("up"):
                acc.append({"v": str(tot["up"]), "l": "promotion" + ("s" if tot["up"] > 1 else "") + " to Main"})
            hon = []
            for pl in ACC.get("players") or []:
                hs = [h for h in (pl.get("hon") or []) if h.get("r") and h.get("k")]
                if hs:
                    h = min(hs, key=lambda h: h["r"])
                    hon.append((h["r"], {"v": "#" + str(h["r"]), "l": "%s · %s · S%s %s" % (pl.get("name"), h["k"], h.get("s"), h.get("div") or "")}))
            P["acc"] = (acc + keep + [h for _, h in sorted(hon, key=lambda x: x[0])[:4]])[:8]
        if b:
            P.update({"ark": b.get("ark"), "elo": b.get("elo")})
            packs["1nt"] = P | {"k": "1nt", "eid": ME}

    # the merged world ladder (data/esea_world.json "pro", scripts/esea_world.py): a pro team's world rank, and the board's
    # own prize column (Valve's ledger, trailing 365 days) so the card's tile and the board agree
    pro = W.get("pro") or {}
    prk = sorted((v.get("prize") or 0 for v in pro.values()), reverse=True)
    for k, v in pro.items():
        if k in packs and packs[k]["kind"] == "ark":
            if wr(k):
                packs[k]["w"], packs[k]["wof"] = wr(k), wof
            if v.get("prize"):
                packs[k]["usd"]["y1"], packs[k]["usd"]["rk"], packs[k]["usd"]["of"] = v["prize"], 1 + prk.index(v["prize"]), len(prk)
            else:
                packs[k]["usd"]["y1"] = 0
    for k, P in packs.items():   # a pro team the weekly file has not seen yet still carries its world rank
        if P["kind"] == "ark" and "w" not in P and wr(k):
            P["w"], P["wof"] = wr(k), wof
    return packs, {"asof": now.strftime("%Y-%m-%dT%H:%M:%SZ"), "n": len(packs), "ark": len(by), "esea": len(wt),
                   "events": len(T), "bo3": len(tid), "cat": B.get("asof")}


def check(packs, meta):
    bad = []
    if meta["ark"] < 100 or meta["n"] < meta["ark"]:
        bad.append(f"{meta['n']} packs for {meta['ark']} ARK teams")
    if meta["bo3"] < 0.8 * meta["ark"]:
        bad.append(f"only {meta['bo3']} of {meta['ark']} ARK teams joined to bo3.gg")
    for k, p in packs.items():
        for f in ("n", "tro", "fin", "acc", "ros", "mv", "res", "up"):
            if f not in p:
                bad.append(f"{k}: no {f}")
        if any(len(r.get("s") or [0, 0]) != 2 for r in p.get("res", [])):
            bad.append(f"{k}: a result without both scores")
        if len(bad) > 20:
            break
    return bad


def write(packs, meta):
    OUTD.mkdir(parents=True, exist_ok=True)
    sh = defaultdict(dict)
    for k, p in packs.items():
        sh[shard(k)][k] = p
    for x in "0123456789abcdef":
        (OUTD / f"{x}.json").write_text(json.dumps(sh.get(x, {}), separators=(",", ":"), ensure_ascii=False, sort_keys=True))
    META.write_text(json.dumps(meta, indent=1) + "\n")


def selftest():
    assert key("Team Vitality") == "vitality" and key("NAVI") == "natusvincere" and key("FaZe Clan") == "faze"
    assert shard("ab") == "%x" % ((97 + 98) & 15) and len(shard("vitality")) == 1
    assert place_lo("3-4th") == 3 and place_lo("1st") == 1 and place_lo(None) is None
    assert streaks([1, 1, 0, 1, 1, 1, 0]) == (3, 5, 0) and streaks([0, 1, 1]) == (2, 2, 2) and streaks([]) == (0, 0, 0)
    assert money(1250000) == "$1.2M" or money(1250000) == "$1.3M"
    assert money(43750) == "$44K" and money(500) == "$500"
    assert abs(elo_p(1900, 1500) - 10 / 11) < 1e-3 and elo_p(1500, 1500) == 0.5
    t = dt.date(2026, 11, 30)
    apps = [("2026-09-%02d" % d, ["a", "b", "c", "d", "e"]) for d in range(1, 6)] + [("2026-10-%02d" % d, ["a", "b", "c", "d", "f"]) for d in range(1, 6)]
    mv = moves(apps, t)
    assert {(r["k"], r["n"]) for r in mv} == {("in", "f"), ("out", "e")}, mv
    assert moves(apps[:3], t) == [] and moves(apps[:5] + [("2026-10-01", ["a", "b", "c", "d", "z"])], t) == []   # a stand-in is no move
    assert NOT_CUP.search("BLAST Bounty Summer 2026: Closed Qualifier") and not NOT_CUP.search("PGL Masters Bucharest 2026")
    packs, meta = build()
    bad = check(packs, meta)
    assert not bad, bad
    v = packs.get("vitality")
    assert v and v["kind"] == "ark" and v["ros"] and v["res"], "no Vitality pack"
    assert all(r["sub"] and not NOT_CUP.search(r["sub"]) for r in v["tro"])
    assert "1nt" in packs and packs["1nt"]["kind"] == "esea" and packs["1nt"]["ros"]
    rows = json.loads((ROOT / "data" / "cs2.json").read_text())["teams"]
    off = [t["k"] for t in rows if t.get("w") and t["k"] in packs and packs[t["k"]].get("w") != t["w"]]
    assert not off, "card world rank differs from the board's: %s" % off[:5]   # the board and the card read one rank
    for p in packs.values():       # official matches only: every result names an event or a league stage, or comes from Valve's list
        assert all(("ev" in r) or p["kind"] == "ark" for r in p["res"])
    print(f"cs2_teamcards: ok ({meta['n']} packs, {meta['bo3']} of {meta['ark']} ARK teams on bo3.gg, {meta['events']} events)")


if __name__ == "__main__":
    if "--test" in sys.argv:
        selftest()
    elif "--pull" in sys.argv:
        pull("--full" in sys.argv)
    else:
        packs, meta = build()
        bad = check(packs, meta)
        if bad:
            sys.exit("cs2_teamcards: not written: " + "; ".join(bad[:8]))
        write(packs, meta)
        print(f"cs2_teamcards: {meta['n']} packs ({meta['ark']} ARK teams, {meta['esea']} ESEA fives)")
