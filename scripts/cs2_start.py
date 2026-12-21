#!/usr/bin/env python3
# Copyright (c) 2025-2026 Noah Dengler. All rights reserved. See LICENSE.
"""Where a new pro would start in the CS2 player Elo: his ESEA rating on the pro scale -> data/cs2_start.json.
Not served (Dec 21 2026): kept for retest `arkrank_inputs`.

    python3 scripts/cs2_start.py          # by hand, for the retest (about two minutes)
    python3 scripts/cs2_start.py --test

A player's first Valve series starts everyone at one level (`mu_new`). Here a player whose ESEA five ties his FACEIT account to
his pro name (esea_rate.bridges) starts at his ESEA rating plus his region's offset to the pro scale (esea_rate.link), all as of
the first of the month of his first series: 10+ ESEA matches before that day, the tie made only from ESEA matches before it and
lineups seen by the end of that month. Held Jul 2025 - Nov 10 2026 it read series log loss .58700 to .58682, t by month -3.35,
13 of 17 months (scripts/research/audit_dec21/cs2, test C). It did not ship: the ESEA archive starts in April 2025, so three
players of the tune window have a start level and the tune sign cannot be read, the division levels were fit on seasons inside
the held window, and the test knew a tie from lineups seen up to a month after the series it scored.
cs2_model.warm_start reads the file only while `start` is 1 in the settings (data/cs2_fit.json), which it is not."""
import datetime as dt
import gzip
import json
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import cs2_bo3  # noqa: E402
import cs2_model as CM  # noqa: E402
import cs2_sig  # noqa: E402
import esea_rate as X  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "data" / "cs2_start.json"
FROM, NMIN = "2024-08-07", 10   # the first rows the series model is fit on; ESEA matches a player needs


def day(m):
    return dt.datetime.fromtimestamp(m["at"], dt.timezone.utc).date().isoformat()


def levels(until=None):
    """{nick: [start level, month]} from everything on file (until: an ISO day, for a rerun of the test)."""
    until = until or dt.date.today().isoformat()
    H = json.load(gzip.open(CM.HIST))
    series = [r for r in H["series"] if r[6] == "vrs" and r[0] <= until]
    p = dict(json.loads(CM.FIT.read_text())["params"], start=0)
    months = [f"{y}-{m:02d}-01" for y in range(2024, int(until[:4]) + 1) for m in range(1, 13)]
    months = [x for x in months if "2024-02-01" <= x <= until]
    bo3 = cs2_bo3.Bo3()
    rows, st = CM.replay(series, CM.Vrs(H["vrs"]), p, bo3=bo3, snaps=list(months))
    E = json.load(gzip.open(ROOT / "research" / "esea_regions.json.gz"))
    ms = sorted((m for m in E["matches"] if m.get("at") and day(m) <= until), key=lambda m: m["at"])
    E["matches"] = ms
    idx, spell = X.lineups(series, bo3, cs2_bo3.map_rosters())
    ds = {tuple(k.split(" ", 1)): v for k, v in json.loads((ROOT / "data" / "esea_rate_fit.json").read_text())["gapsTune"].items()}
    keep = {}
    X.rate(E, {}, None, None, X.P(), ds, weeks=list(months), keep=keep)
    every, _ = X.bridges(E, idx, spell)      # the offset's players: identity only, their two ratings are as of the month
    debut = {}
    for r in rows:
        for q in (r["r"][4] or []) + (r["r"][5] or []):
            debut.setdefault(q, r["d"])
    known = set(every.values())
    by_mo = {}
    for q, d in debut.items():
        if d >= FROM and q in known:
            by_mo.setdefault(d[:7] + "-01", []).append(q)
    cnt, home, i, out = Counter(), {}, 0, {}
    for mo in months:
        while i < len(ms) and day(ms[i]) < mo:
            for f in ("f1", "f2"):
                for q in ms[i][f].get("roster") or []:
                    cnt[q[0]] += 1
                    home[q[0]] = ms[i]["region"]
            i += 1
        if not by_mo.get(mo) or not i or mo not in keep:
            continue
        rt = keep[mo][0]
        off = X.link(rt, cnt, every, st["snaps"][mo], home)
        end = CM.day(mo[:8] + "28") + 4
        ix = {k: {ln: dd for ln, dd in v.items() if dd[0] < end} for k, v in idx.items()}
        tie = {}
        for pid, nk in X.bridges({"matches": ms[:i]}, {k: v for k, v in ix.items() if v}, spell)[0].items():
            tie.setdefault(nk, []).append(pid)
        for q in by_mo[mo]:
            for pid in tie.get(q, ()):
                if pid in rt and cnt[pid] >= NMIN and home[pid] in off:
                    out[q] = [round(rt[pid] + off[home[pid]][0], 1), mo]
    return out


def main():
    out = levels()
    if len(out) < 200:
        raise SystemExit(f"cs2_start: {len(out)} players, expected 300 or more; the file on main stays")
    OUT.write_text(json.dumps({"asof": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
                               "on": cs2_sig.on(0, 1), "n": len(out), "by": dict(sorted(out.items()))}, separators=(",", ":"), ensure_ascii=False))
    print(f"cs2_start: {len(out)} players")


def _test():
    """the levels are read only while the setting is on, and the file is then what the replay starts a new pro at"""
    p = dict(json.loads(CM.FIT.read_text())["params"])
    assert not p.get("start"), "start levels are not shipped (retest arkrank_inputs)"
    assert CM.warm_start(p) == CM.sample_start(p)
    if OUT.exists():
        d = json.loads(OUT.read_text())["by"]
        q = next(iter(d))
        assert CM.warm_start(dict(p, start=1, warm=0))[q] == d[q][0]
    print("cs2_start: ok")


if __name__ == "__main__":
    _test() if "--test" in sys.argv else main()
