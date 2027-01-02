#!/usr/bin/env python3
# Copyright (c) 2025-2026 Noah Dengler. All rights reserved. See LICENSE.
"""Counter-Strike data layer (the COUNTER-STRIKE ARKBOARD): every pro CS2 series between ranked rosters since early
2024, from free sources.

    python3 scripts/cs2_data.py          # sync Valve's standings repo, rebuild the history

Sources (free, no key):
  - Valve's Regional Standings (github.com/ValveSoftware/counter-strike_regional_standings, the VRS that seeds Major
    invites): every published snapshot (weekly Aug-Dec 2024, monthly since) lists every ranked roster's series over
    the six months before it: date, opponent, win/loss, the five players, and the roster's VRS points. The union of
    all snapshots is the series history (Feb 2024 on); each snapshot's points are VRS as it stood that day, the
    baseline our ratings are scored against. Shallow clone in scripts/.cache/cs/vrs (~300 MB, not committed).
  - Between Valve's monthly snapshots the schedule and the results come from bo3.gg (scripts/cs2_bo3.py, read by
    scripts/cs2_model.py). Liquipedia's match ticker did that until Jan 2 2027: its page changed on Nov 18 2026 and the
    parse returned nothing for six weeks without an error, and its robots.txt closes /counterstrike/api.php.

Writes scripts/data/cs2_history.json.gz (committed): {"series": [[date, teamA, teamB, winner 0/1, rosterA, rosterB, src,
fmt]], "vrs": {snapshot date: [[rank, name, points, roster, region]]}}.
"""
import gzip
import html
import json
import re
import subprocess
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CACHE = ROOT / "scripts" / ".cache" / "cs"
VRS = CACHE / "vrs"
VRS_GIT = "https://github.com/ValveSoftware/counter-strike_regional_standings"
OUT = ROOT / "scripts" / "data" / "cs2_history.json.gz"
UA = "arkndjl.net-arkboard/1.0 (https://arkndjl.net; https://arkndjl.net)"

# Liquipedia's short names that differ from Valve's (after key()); the same spellings on other feeds
ALIAS = {"navi": "natusvincere", "mongolz": "themongolz", "nip": "ninjasinpyjamas", "fazeclan": "faze"}


def key(name):
    """Team join key: lower case, letters and digits, a leading/trailing 'team' and 'esports'/'gaming' dropped."""
    # Liquipedia's link titles for teams without a page carry " (page does not exist)"
    k = re.sub(r"[^a-z0-9]", "", re.sub(r"\s*\(page does not exist\)", "", html.unescape(name or ""), flags=re.I).lower())
    for w in ("esports", "esport", "gaming", "club"):
        if k.endswith(w) and len(k) > len(w) + 1:
            k = k[: -len(w)]
    if k.startswith("team") and len(k) > 5:
        k = k[4:]
    if k.endswith("team") and len(k) > 5:
        k = k[:-4]
    return ALIAS.get(k, k)


def sync_vrs():
    if (VRS / ".git").exists():
        subprocess.run(["git", "-C", str(VRS), "fetch", "-q", "--depth", "1", "origin", "main"], check=True)
        subprocess.run(["git", "-C", str(VRS), "reset", "-q", "--hard", "origin/main"], check=True)
    else:
        CACHE.mkdir(parents=True, exist_ok=True)
        subprocess.run(["git", "clone", "-q", "--depth", "1", VRS_GIT, str(VRS)], check=True)


ROW = re.compile(r"^\|\s*(\d+)\s*\|\s*(\d+)\s*\|\s*(\d{4}-\d\d-\d\d)\s*\|\s*(.+?)\s*\|\s*([WL])\s*\|(.*)\|\s*(.+?)\s*\|\s*$")


def parse_snapshots():
    """-> (series rows per snapshot, standings per snapshot). Live snapshots only (Valve's 'invitation' copies
    repeat them)."""
    snaps, stand = {}, {}
    for ydir in sorted((VRS / "live").iterdir()):
        det = ydir / "details"
        if not det.is_dir():
            continue
        for sdir in sorted(det.iterdir()):
            d = sdir.name.replace("_", "-")
            byid, region = defaultdict(list), {}
            for f in sdir.iterdir():
                txt = f.read_text(encoding="utf-8", errors="replace")
                m = re.search(r"Team Name:\s*(.+?)<br", txt)
                if not m:
                    continue
                team = html.unescape(m.group(1).strip())
                rg = re.search(r"Region:\s*\[([^\]]+)\]", txt)
                region[team] = rg.group(1).strip() if rg else None
                for line in txt.splitlines():
                    r = ROW.match(line)
                    if r:
                        _, mid, date, opp, wl, _, roster = r.groups()
                        byid[mid].append((team, html.unescape(opp), wl, date,
                                          [p.strip() for p in roster.split(",")]))
            snaps[d] = byid
            g = ydir / f"standings_global_{sdir.name}.md"
            rows = []
            if g.exists():
                for line in g.read_text(encoding="utf-8").splitlines():
                    c = [x.strip() for x in line.strip().strip("|").split("|")]
                    if len(c) >= 4 and c[0].isdigit():
                        n = html.unescape(c[2])
                        rows.append([int(c[0]), n, float(c[1]), [p.strip() for p in c[3].split(",")], region.get(n)])
            stand[d] = rows
    return snaps, stand


def vrs_series(snaps):
    """Union of every snapshot's series. Inside a snapshot the match id joins the two rosters' rows; across snapshots
    a series is (date, the two names, winner) and appears as many times as the snapshot that lists it most."""
    best = {}
    for d, byid in snaps.items():
        cnt = defaultdict(list)
        for mid, rows in byid.items():
            a = rows[0]
            team, opp, wl, date, roster = a
            oroster = None
            for b in rows[1:]:
                if b[0] == opp:
                    oroster = b[4]
            win = team if wl == "W" else opp
            k = (date,) + tuple(sorted((team, opp))) + (win,)
            ra = {team: roster, opp: oroster}
            cnt[k].append((int(mid), ra))
        for k, lst in cnt.items():
            prev = best.get(k)
            # more copies wins; same count -> keep the later snapshot (rosters filled more often)
            if prev is None or len(lst) >= len(prev):
                lst.sort(key=lambda x: -x[0])
                if prev is not None and len(lst) == len(prev):
                    for i, (_, ra) in enumerate(lst):  # fill a missing roster from the earlier copy
                        for t in ra:
                            if ra[t] is None and prev[i][1].get(t):
                                ra[t] = prev[i][1][t]
                best[k] = lst
    out = []
    for (date, a, b, win), lst in best.items():
        for mid, ra in lst:
            out.append([date, a, b, 0 if win == a else 1, ra.get(a), ra.get(b), "vrs", None, -mid])
    out.sort(key=lambda r: (r[0], r[8]))  # inside a day: Valve's ids (higher = earlier, only ordered within a
    return [r[:8] for r in out]            # snapshot, so approximate across copies)


COUNTRIES = frozenset("""afghanistan albania algeria argentina armenia australia austria azerbaijan bahrain bangladesh belarus belgium bolivia
bosnia bosniaandherzegovina brazil bulgaria cambodia cameroon canada chile china colombia costarica croatia cyprus czechia czechrepublic denmark
ecuador egypt elsalvador england estonia finland france georgia germany greatbritain greece guatemala honduras hongkong hungary iceland
india indonesia iran iraq ireland israel italy japan jordan kazakhstan kenya kosovo kuwait kyrgyzstan laos latvia lebanon libya lithuania
luxembourg macau malaysia maldives malta mexico moldova mongolia montenegro morocco nepal netherlands newzealand nigeria northmacedonia
norway pakistan palestine panama paraguay peru philippines poland portugal puertorico qatar romania russia saudiarabia scotland serbia
singapore slovakia slovenia southafrica southkorea spain srilanka sweden switzerland syria taiwan tajikistan thailand tunisia turkey turkiye
turkmenistan ukraine unitedarabemirates unitedkingdom unitedstates uruguay usa uzbekistan venezuela vietnam wales""".split())


def nation(name):
    """A national squad (IESF worlds, the Nations Cup): its name is a country's, alone or with "Team" / "fe". Its maps count for the
    players, but it is no club: never a player's team, a transfer, or a row of the ARK Ranking."""
    k = re.sub(r"[^a-z]", "", re.sub(r"^team\s+|\s+(fe|female|women)$", "", (name or "").strip().lower()))
    return k in COUNTRIES


def main():
    sync_vrs()
    snaps, stand = parse_snapshots()
    series = vrs_series(snaps)
    last_vrs = max(r[0] for r in series)
    series.sort(key=lambda r: r[0])
    with gzip.open(OUT, "wt") as f:
        json.dump({"series": series, "vrs": stand, "lastVrs": last_vrs},
                  f, separators=(",", ":"))
    print(f"{len(series)} series, {len(stand)} VRS snapshots, last VRS series {last_vrs}")


def _test():
    assert all(nation(x) for x in ("Romania", "Team Denmark", "Argentina", "Brazil fe")), "a country squad read as a club"
    assert not any(nation(x) for x in ("Kingdom", "Legacy", "Team Liquid", "Vitality", "", None)), "a club read as a country squad"
    print("cs2_data: ok")


if __name__ == "__main__":
    _test() if "--test" in sys.argv else main()
