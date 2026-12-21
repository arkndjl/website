#!/usr/bin/env python3
# Copyright (c) 2025-2026 Noah Dengler. All rights reserved. See LICENSE.
"""bo3.gg map results for the COUNTER-STRIKE ARKBOARD: every finished pro match since Jun 2020 with its maps (map name,
map number, winner, round score), and the map-level team rating built on them.

    python3 scripts/cs2_bo3.py           # add the last 14 days (matches + maps) to scripts/data/cs2_bo3.json.gz
    python3 scripts/cs2_bo3.py --full    # re-pull everything (~2,300 pages, ~15 min)

Source: bo3.gg's public API (api.bo3.gg/api/v1, no key): /matches (finished, with team ids, names, format, tier) and
/games (one row per map, winner and loser team ids through winner_team_clan / loser_team_clan). Odds fields are not
read or stored.

Used by scripts/cs2_model.py:
  - join(series): one bo3 match per Valve/Liquipedia series (same team keys, same day or one off, same winner), so a
    series' player Elo update can run map by map on round share.
  - TeamMaps: team Elo on bo3 team ids, one update per map on round share, plus each team's offset on each map;
    series chance through a greedy veto (each side bans its worst map and picks its best, both orders averaged).
Writes scripts/data/cs2_bo3.json.gz (committed): {"matches": [[id, start, team1, team2, name1, name2, winner, score1,
score2, bo, tier]], "games": [[id, match, begin, map, number, winner, loser, rounds won, rounds lost]]}.
"""
import datetime as dt
import gzip
import json
import math
import sys
import time
import urllib.parse
import urllib.request
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from cs2_data import UA, key  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "scripts" / "data" / "cs2_bo3.json.gz"
API = "https://api.bo3.gg/api/v1/"
Q = {"games": "games?page[offset]={}&page[limit]=100&sort={}begin_at&with=winner_team_clan,loser_team_clan",
     "matches": "matches?page[offset]={}&page[limit]=100&sort={}start_date&filter[matches.status][in]=finished"
                "&with=teams"}
# team map Elo (tuned Aug 2024 - Jun 2025 on Valve's series, scripts/cs2_model.py --fit)
TM = {"K": 0.03, "Kn": 2.0, "Km": 0.04, "nm0": 10, "span": 0.3, "new": {"s": 0.3, "a": 0.2}}


def get(path):
    url = API + urllib.parse.quote(path, safe="/?&=,%")
    for t in range(5):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA})
            with urllib.request.urlopen(req, timeout=60) as r:
                return json.load(r)
        except Exception as e:  # noqa: BLE001
            if t == 4:
                raise
            print("bo3", path[:60], e, file=sys.stderr)
            time.sleep(2 ** t)


def slim(kind, r):
    if kind == "games":
        w, lo = r.get("winner_team_clan") or {}, r.get("loser_team_clan") or {}
        return [r["id"], r["match_id"], r["begin_at"], r["map_name"], r["number"], w.get("team_id"), lo.get("team_id"),
                r["winner_clan_score"], r["loser_clan_score"]]
    t1, t2 = r.get("team1") or {}, r.get("team2") or {}
    return [r["id"], r["start_date"], r["team1_id"], r["team2_id"], t1.get("name"), t2.get("name"), r["winner_team_id"],
            r["team1_score"], r["team2_score"], r["bo_type"], r["tier"]]


def pull(kind, full):
    """-> rows: everything (full) or the newest pages back to 14 days ago."""
    if full:
        n = get(Q[kind].format(0, ""))["total"]["count"]
        with ThreadPoolExecutor(4) as ex:
            pages = ex.map(lambda o: get(Q[kind].format(o, ""))["results"], range(0, n + 100, 100))
            return [slim(kind, r) for p in pages for r in p]
    cut = (dt.datetime.now(dt.timezone.utc) - dt.timedelta(days=14)).isoformat()
    out, off = [], 0
    while off < 5000:
        res = get(Q[kind].format(off, "-"))["results"]
        out += [slim(kind, r) for r in res]
        if not res or min((r.get("begin_at") or r.get("start_date") or "") for r in res) < cut:
            break
        off += 100
    return out


def upcoming(hours=72):
    """bo3.gg's upcoming and live matches starting within `hours` (any tier): [id, start, team1, team2, name1, name2, bo,
    tier, event, status, score1, score2]. Odds fields are not read."""
    q = ("matches?page[offset]={}&page[limit]=100&sort=start_date&filter[matches.status][in]=upcoming,current"
         "&with=teams,tournament")
    end = (dt.datetime.now(dt.timezone.utc) + dt.timedelta(hours=hours)).isoformat()
    out = []
    for off in range(0, 1000, 100):
        res = get(q.format(off))["results"]
        for r in res:
            if (r.get("start_date") or "") > end:
                return out
            t1, t2, tn = r.get("team1") or {}, r.get("team2") or {}, r.get("tournament") or {}
            if r.get("team1_id") and r.get("team2_id"):
                out.append([r["id"], r["start_date"], r["team1_id"], r["team2_id"], t1.get("name"), t2.get("name"),
                            r.get("bo_type"), r.get("tier"), tn.get("name"), r.get("status"), r.get("team1_score"),
                            r.get("team2_score")])
        if len(res) < 100:
            break
    return out


def load():
    try:
        with gzip.open(OUT, "rt") as f:
            return json.load(f)
    except (FileNotFoundError, OSError, ValueError):
        return {"matches": [], "games": []}


def sync(full=False):
    d = load()
    for kind in ("matches", "games"):
        rows = {r[0]: r for r in d[kind]}
        new = pull(kind, full)
        rows.update({r[0]: r for r in new})
        d[kind] = sorted(rows.values(), key=lambda r: (r[1] if kind == "matches" else r[2]) or "")
        print(f"bo3 {kind}: {len(new)} pulled, {len(d[kind])} kept")
    OUT.parent.mkdir(parents=True, exist_ok=True)
    with gzip.open(OUT, "wt") as f:
        json.dump(d, f, separators=(",", ":"))


def sig(x):
    return 1 / (1 + math.exp(-x))


def logit(p):
    p = min(max(p, 1e-6), 1 - 1e-6)
    return math.log(p / (1 - p))


def shift(d, k):
    return (dt.date.fromisoformat(d) + dt.timedelta(days=k)).isoformat()


def share_score(rs, span):
    return min(1.0, max(0.0, (rs - 0.5) / span * 0.5 + 0.5))


def round_share(won, lost, span):
    """Map result as a score in [0, 1]: .5 + half the round share's distance from .5 over span (13-3 counts more)."""
    return share_score(won / ((won + lost) or 24), span)


def real_map(g):
    """A map played to the end: 13+ rounds for the winner, more than the loser (bo3.gg lists forfeits as 1-0)."""
    return g[7] >= 13 and g[7] > g[8]


class Bo3:
    def __init__(self, d=None):
        d = d or load()
        self.mt = {r[0]: r for r in d["matches"] if r[1] and r[2] is not None and r[3] is not None}
        self.maps = defaultdict(list)
        for g in d["games"]:
            if g[1] in self.mt and g[5] is not None and g[6] is not None and g[7] is not None:
                self.maps[g[1]].append(g)
        for v in self.maps.values():
            v.sort(key=lambda g: g[4] or 0)
        names = defaultdict(lambda: defaultdict(int))
        for r in self.mt.values():
            names[r[2]][key(r[4])] += 1
            names[r[3]][key(r[5])] += 1
        self.tkey = {t: max(v, key=v.get) for t, v in names.items()}
        self.alias = {}
        self.adj = {}  # game id -> the map winner's adjusted round share (scripts/cs2_rounds.py), when set
        self.adj_elo = True  # the player Elo's map updates read it (the team map rating: its own "adj" setting)
        self.valid_only = False  # rate only finished maps (13+ rounds for the winner); forfeits and cut-off maps skip
        self.byday = defaultdict(list)
        for r in sorted(self.mt.values(), key=lambda r: r[1]):
            self.byday[r[1][:10]].append(r)

    def k(self, t):
        return self.alias.get(t, self.tkey.get(t))

    def _join(self, series):
        out, used = {}, set()
        for i, r in enumerate(series):
            d, a, b = r[0], key(r[1]), key(r[2])
            win = a if r[3] == 0 else b
            for off in (0, -1, 1):
                m = next((m for m in self.byday.get(shift(d, off), []) if m[0] not in used and m[6] is not None
                          and {self.k(m[2]), self.k(m[3])} == {a, b} and self.k(m[6]) == win), None)
                if m:
                    out[i] = m
                    used.add(m[0])
                    break
        return out

    def join(self, series):
        """-> {series index: bo3 match}. bo3 team names that differ from Valve's are learned from series that join on
        the other side, day and winner (3+ agreeing series)."""
        j = self._join(series)
        for _ in range(2):
            votes = defaultdict(lambda: defaultdict(int))
            used = {m[0] for m in j.values()}
            for i, r in enumerate(series):
                if i in j:
                    continue
                d, a, b = r[0], key(r[1]), key(r[2])
                for off in (0, -1, 1):
                    for m in self.byday.get(shift(d, off), []):
                        if m[0] in used:
                            continue
                        k1, k2 = self.tkey[m[2]], self.tkey[m[3]]
                        for x, tid in ((k1, m[3]), (k2, m[2])):
                            if x == a:
                                votes[tid][b] += 1
                            if x == b:
                                votes[tid][a] += 1
            self.alias = {t: max(v, key=v.get) for t, v in votes.items()
                          if max(v.values()) >= 3 and max(v, key=v.get) != self.tkey[t]}
            j = self._join(series)
        self.side_a = {}
        self._join_fives(series, j)
        self.joined = j
        return j

    def _join_fives(self, series, j):
        """Rows no name joins, by the two fives: a match a day either side with 4+ of each five and the same winner (Dec 21
        2026). side_a: {series index: the bo3 team id on side A}, since the names cannot say which side is which."""
        import names
        if not hasattr(self, "_fives"):
            self._fives, ros = defaultdict(list), map_rosters()
            for m in self.mt.values():
                side = match_fives(self, m, ros) if m[1][:10] >= "2024-01-01" and m[6] is not None else None
                if side and all(len(v) >= 4 for v in side.values()):
                    s1, s2 = (frozenset(names.key(n) for n in side[t]) for t in (m[2], m[3]))
                    for q in s1 | s2:
                        self._fives[(m[1][:10], q)].append((m, s1, s2))
        used = {m[0] for m in j.values()}
        for i, r in enumerate(series):
            if i in j or len(r[4] or []) < 4 or len(r[5] or []) < 4:
                continue
            a, b = (frozenset(names.key(q) for q in x) for x in (r[4], r[5]))
            hit = None
            for off in (0, -1, 1):
                for q in a:
                    for m, s1, s2 in self._fives.get((shift(r[0][:10], off), q), ()):
                        ta, tb, sa, sb = (m[2], m[3], s1, s2) if len(a & s1) >= len(a & s2) else (m[3], m[2], s2, s1)
                        if m[0] not in used and len(a & sa) >= 4 and len(b & sb) >= 4 and m[6] == (ta if r[3] == 0 else tb):
                            hit = hit or (m, ta)
                if hit:
                    break
            if hit:
                j[i], self.side_a[i] = hit
                used.add(hit[0][0])

    def is_a(self, i, tid, ka):
        """Whether bo3 team `tid` is side A (Valve key ka) of joined series i."""
        return tid == self.side_a[i] if i in self.side_a else self.k(tid) == ka

    def score(self, g, span, use=True):
        """The map winner's score in [0, 1]: the adjusted round share where the map has rounds, else the plain one."""
        rs = self.adj.get(g[0]) if use else None
        return round_share(g[7], g[8], span) if rs is None else share_score(rs, span)

    def map_updates(self, i, ka, span):
        """Joined series i -> [(score for side A in [0, 1])] per map, or None."""
        m = self.joined.get(i)
        if not m or not self.maps.get(m[0]):
            return None
        out = []
        for g in self.maps[m[0]]:
            if not real_map(g):
                if not self.valid_only:  # as before: a 1-0 forfeit counts as a full share, a 0-0 map as 0 for side A
                    out.append(round_share(*((g[7], g[8]) if self.is_a(i, g[5], ka) else (g[8], g[7])), span))
                continue
            sw = self.score(g, span, self.adj_elo)
            out.append(sw if self.is_a(i, g[5], ka) else 1 - sw)
        return out

    def team_of(self, k):
        """Valve team key -> the bo3 team id that played most under it."""
        if not hasattr(self, "_tid"):
            n = defaultdict(lambda: defaultdict(int))
            for r in self.mt.values():
                for t in (r[2], r[3]):
                    n[self.k(t)][t] += 1
            self._tid = {kk: max(v, key=v.get) for kk, v in n.items()}
        return self._tid.get(k)


_ROS = {}


def map_rosters():
    """bo3 game id -> {bo3 team id: [nick, ...]} from the per-map player stats (scripts/cs2_pstats.py), cached."""
    if not _ROS:
        for f in sorted((ROOT / "scripts" / "data" / "cs2_pstats").glob("*.json.gz")):
            d = json.load(gzip.open(f))
            c = {k: i for i, k in enumerate(d["cols"])}
            for r in d["rows"]:
                _ROS.setdefault(r[c["g"]], defaultdict(list))[r[c["t"]]].append(r[c["nick"]])
    return _ROS


def match_fives(bo3, m, ros):
    """bo3 match -> {team id: its five, most maps first} over its finished maps, or None with no finished map."""
    gs = [g for g in bo3.maps.get(m[0], []) if real_map(g)]
    if not gs:
        return None
    side = {}
    for t in (m[2], m[3]):
        c = defaultdict(int)
        for g in gs:
            for n in ros.get(g[0], {}).get(t, []):
                c[n] += 1
        side[t] = sorted(c, key=lambda n: -c[n])[:5]
    return side


def lowtier(bo3, series, tiers):
    """bo3.gg matches that join no Valve series, as extra series rows for the player Elo (scripts/cs2_model.replay):
    tier in `tiers`, since 2024, 1+ finished map, both sides with 4+ players in the map stats (each side's five = most
    maps in the match), nicks in Valve's spelling where names.key agrees. Row source "bo3" (updated, never scored).
    scripts/cs2_lowtier_research.py, Nov 23 2026: held t by month -4.2 with the ARKRWA term, 14/17 months, top 50 even."""
    import names
    ros = map_rosters()
    vn = defaultdict(int)
    for r in series:
        for x in (r[4] or []) + (r[5] or []):
            vn[x] += 1
    vkey = {}
    for n in sorted(vn, key=lambda n: -vn[n]):
        vkey.setdefault(names.key(n), n)
    used = {m[0] for m in bo3.joined.values()}
    out = []
    for m in bo3.mt.values():
        if m[0] in used or m[6] is None or m[1][:10] < "2024-01-01" or m[10] not in tiers:
            continue
        side = match_fives(bo3, m, ros)
        if side is None:
            continue
        side = {t: [vkey.get(names.key(n), n) for n in v] for t, v in side.items()}
        if len(side[m[2]]) < 4 or len(side[m[3]]) < 4:
            continue
        out.append([m[1][:10], m[4], m[5], 0 if m[6] == m[2] else 1, side[m[2]], side[m[3]], "bo3", m[10]])
    return out


def veto(da, pool, bo):
    """Greedy veto on map edges da[map] (A minus B, logits): ban your worst, pick your best; both orders.
    -> [maps played] for each order (Bo3: pick, pick, decider)."""
    seq = {1: "BBBBBB", 5: "BBPPPP"}.get(bo, "BBPPBB")
    out = []
    for first in (1, -1):
        rem, played, side = list(pool), [], first
        for act in seq:
            if len(rem) <= 1:
                break
            if act == "B":
                m = min(rem, key=lambda q: side * da.get(q, 0))
            else:
                m = max(rem, key=lambda q: side * da.get(q, 0))
                played.append(m)
            rem.remove(m)
            side = -side
        out.append(played + rem[:1])
    return out


def series_from_maps(ps, bo):
    """Chance of winning the series from per-map chances in play order (Bo1 first map, Bo3 three, Bo5 five)."""
    if bo in (1, 2) or len(ps) < 3:
        p = ps[0] if ps else 0.5
        if bo == 3 and len(ps) < 3:
            return p * p * (3 - 2 * p)
        return p
    need = 3 if bo == 5 else 2
    # P(first to `need` wins) over the ordered maps
    states = {(0, 0): 1.0}
    win = 0.0
    for p in ps:
        nxt = defaultdict(float)
        for (w, lo), pr in states.items():
            for dw, q in ((1, p), (0, 1 - p)):
                s = (w + dw, lo + 1 - dw)
                if s[0] == need:
                    win += pr * q
                elif s[1] < need:
                    nxt[s] += pr * q
        states = nxt
    return win


class TeamMaps:
    """Team Elo on bo3 team ids (logit scale), one update per map on round share, plus team x map offsets."""

    def __init__(self, bo3, p=TM):
        self.b, self.p = bo3, p
        self.R, self.Mo = {}, defaultdict(float)
        self.n, self.nm = defaultdict(int), defaultdict(int)
        self.recent = []

    def pool(self, d):
        cut = shift(d[:10], -90)
        cnt = defaultdict(int)
        for day, mp in self.recent:
            if day >= cut:
                cnt[mp] += 1
        tot = sum(cnt.values()) or 1
        return [mp for mp, c in sorted(cnt.items(), key=lambda x: -x[1]) if c / tot > 0.03][:7]

    def chance(self, a, b, bo, d):
        """Series chance for bo3 team a over b (logit), through the veto."""
        x = self.R.get(a, 0.0) - self.R.get(b, 0.0)
        pool = self.pool(d)
        if not pool:
            return logit(series_from_maps([sig(x)], bo))
        da = {mp: self.Mo[(a, mp)] - self.Mo[(b, mp)] for mp in pool}
        pv = [series_from_maps([sig(x + da.get(q, 0)) for q in played] or [sig(x)], bo)
              for played in veto(da, pool, bo)]
        return logit(sum(pv) / len(pv))

    def play(self, upto=None, ask=None, snaps=None):
        """Play every bo3 match forward (to `upto`, exclusive). ask: {match id: [series index]} -> {index: logit for
        the bo3 team listed first}. snaps: ISO dates -> self.snaps[date], a TeamMaps as it stood before that day."""
        out = {}
        p = self.p
        want, self.snaps = sorted(snaps or []), {}
        for m in sorted(self.b.mt.values(), key=lambda r: r[1]):
            while want and m[1][:10] >= want[0]:
                self.snaps[want.pop(0)] = self.copy()
            if upto and m[1] >= upto:
                break
            a, b = m[2], m[3]
            for t in (a, b):
                if t not in self.R:
                    self.R[t] = p["new"].get(m[10], 0.0)
            if ask and m[0] in ask:
                v = self.chance(a, b, m[9] or 3, m[1])
                for i in ask[m[0]]:
                    out[i] = (v, a)
            for g in self.b.maps.get(m[0], []):
                w, lo, mp = g[5], g[6], g[3]
                if {w, lo} != {a, b}:
                    continue
                self.recent.append((m[1][:10], mp))
                if self.b.valid_only and not real_map(g):
                    continue
                e = sig(self.R[w] + self.Mo[(w, mp)] - self.R[lo] - self.Mo[(lo, mp)])
                s = self.b.score(g, p["span"]) if p.get("adj") else round_share(g[7], g[8], p["span"])
                for t, sg in ((w, 1), (lo, -1)):
                    self.R[t] += sg * p["K"] * (1 + p["Kn"] * math.exp(-self.n[t] / 30)) * (s - e)
                    self.n[t] += 1
                    self.Mo[(t, mp)] += sg * p["Km"] / (1 + self.nm[(t, mp)] / p["nm0"]) * (s - e)
                    self.nm[(t, mp)] += 1
            if len(self.recent) > 20000:
                self.recent = self.recent[-12000:]
        for w in want:
            self.snaps[w] = self.copy()
        return out

    def copy(self):
        c = TeamMaps(self.b, self.p)
        c.R, c.Mo = dict(self.R), defaultdict(float, self.Mo)
        c.n, c.nm = defaultdict(int, self.n), defaultdict(int, self.nm)
        c.recent = list(self.recent)
        return c


ODDS = ROOT / "scripts" / "data" / "odds_tp"


def odds_snap(now=None):
    """Thunderpick's series moneyline for every upcoming bo3.gg match that shows one, appended to
    scripts/data/odds_tp/cs2-<yyyy-mm>.jsonl when the no-vig chance moves a point (or first appears). Only matches not
    yet started: bo3.gg keeps updating the price in play, so its stored price on a finished match is not a close.
    Rows: {t, id, start, t1, t2, n1, n2, bo, o1, o2 (decimal), p (no-vig team1), m (model team1, when listed)}. Run by scripts/odds_snap.py."""
    now = now or dt.datetime.now(dt.timezone.utc)
    stamp = now.strftime("%Y-%m-%dT%H:%M:%SZ")
    gs = []
    for off in range(0, 1000, 100):
        res = get(f"matches?page[offset]={off}&page[limit]=100&sort=start_date&filter[matches.status][in]=upcoming")
        for m in res["results"]:
            bu = m.get("bet_updates") or {}
            t1, t2 = bu.get("team_1") or {}, bu.get("team_2") or {}
            if "thunderpick" not in (bu.get("path") or "") or not t1.get("coeff") or not t2.get("coeff"):
                continue
            if not (t1.get("active") and t2.get("active")) or (m.get("start_date") or "") <= stamp:
                continue
            o1, o2 = (t1, t2) if t1.get("team_id") == m["team1_id"] else (t2, t1)
            q1, q2 = 1 / o1["coeff"], 1 / o2["coeff"]
            gs.append({"id": m["id"], "start": m["start_date"], "t1": m["team1_id"], "t2": m["team2_id"],
                       "n1": (m.get("team1") or {}).get("name") or o1.get("name"),
                       "n2": (m.get("team2") or {}).get("name") or o2.get("name"), "bo": m.get("bo_type"),
                       "o1": o1["coeff"], "o2": o2["coeff"], "p": round(q1 / (q1 + q2), 4)})
        if len(res["results"]) < 100:
            break
    # the model's chance at the same moment (data/cs2.json upcoming series, by team key), so CLV can be scored later
    try:
        mods = {}
        cj = json.loads((ROOT / "data" / "cs2.json").read_text())
        tp = cj.get("tp", {})
        for m in cj.get("matches", []):
            pm_ = m.get("pmod", m["pa"])  # the model alone (pa may carry a market blend)
            mods[(m["ka"], m["kb"])] = pm_
            mods[(m["kb"], m["ka"])] = 1 - pm_
        for g in gs:
            pm = tp.get(str(g["id"]), mods.get((key(g["n1"]), key(g["n2"]))))
            if pm is not None:
                g["m"] = round(pm, 4)
    except (OSError, ValueError, KeyError):
        pass
    last = {}
    ODDS.mkdir(parents=True, exist_ok=True)
    for f in sorted(ODDS.glob("cs2-*.jsonl")):
        for x in open(f):
            if x.strip():
                r = json.loads(x)
                last[r["id"]] = r
    new = [dict(g, t=stamp) for g in gs if g["id"] not in last or abs(last[g["id"]]["p"] - g["p"]) >= 0.01
           or last[g["id"]]["start"] != g["start"] or (g.get("m") is not None and last[g["id"]].get("m") is None)]
    if new:
        with open(ODDS / f"cs2-{now:%Y-%m}.jsonl", "a") as f:
            for r in new:
                f.write(json.dumps(r, separators=(",", ":")) + "\n")
    print(f"thunderpick cs2: {len(gs)} priced, {len(new)} new rows")
    return len(new)


def closes():
    """{bo3 match id: (open row, last pre-start row)} from the archive. The open is the first row carrying the model's
    chance (the first row at all when none does)."""
    out = {}
    for f in sorted(ODDS.glob("cs2-*.jsonl")):
        for x in open(f):
            if x.strip():
                r = json.loads(x)
                if r["t"] < r["start"]:
                    o = out.get(r["id"])
                    op = o[0] if o and (o[0].get("m") is not None or r.get("m") is None) else r
                    out[r["id"]] = (op, r)
    return out


if __name__ == "__main__":
    if "--odds" in sys.argv:
        odds_snap()
    else:
        sync(full="--full" in sys.argv)
