#!/usr/bin/env python3
"""One-time import of Noah's earlier self-made boards from the posts that published them into data/myboards/<id>.json.
Each file: id, sport, cycle, ver, date, title, post (link), cols [[key, label]], rows [{rk, name, ...}], optional "cmp".
New boards are written by hand (or dictated) in the same shape; see layouts/shortcodes/myboards.html."""
import json, re, pathlib, sys
ROOT = pathlib.Path(__file__).resolve().parent.parent
OUT = ROOT / "data" / "myboards"

def strip(c):
    c = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", c)
    c = c.replace("**", "").replace("\\", "").strip()
    return c

def table(path, text=None):
    tabs, rows = [], []
    for ln in (text if text is not None else pathlib.Path(path).read_text()).splitlines() + [""]:
        if ln.startswith("|"):
            if not re.match(r"^\|\s*:?-", ln):
                rows.append([strip(x) for x in re.split(r"(?<!\\)\|", ln.strip().strip("|"))])
        elif rows:
            tabs.append(rows); rows = []
    t = next(t for t in tabs if t[0][0].upper() == "RK")   # the board, not the FV key table
    return t[0], t[1:]

def num(x):
    try: return float(x)
    except ValueError: return None

def final_text():
    """the final 2026 NBA board lived as a table on the college basketball page's past boards tab until Dec 7 (commit 375c076)"""
    import subprocess
    t = subprocess.run(["git", "show", "375c076:content/arkboard-college-basketball.md"], capture_output=True, text=True, cwd=ROOT).stdout
    return t.split('{{< wintable title="ARKBOARD NBA 2026" icon="basketball" filter="FV,Team" >}}')[1].split("{{< /wintable >}}")[0]

BOARDS = [
 dict(id="nba-draft-2026-v1", file="nba-future-value-grading-system.md", sport="nba", cycle="2026", ver="v1", date="2026-01-31",
      title="NBA 2026 draft, v1", post="/posts/nba-future-value-grading-system/"),
 dict(id="nba-draft-2026-final", file=None, sport="nba", cycle="2026", ver="final", date="2026-06-19",
      title="NBA 2026 draft, final", post="https://x.com/ARKNDJL/status/2067982251699126724"),
 dict(id="nba-draft-2026-v2", file="arkboard-nba-2026-v2.md", sport="nba", cycle="2026", ver="v2", date="2026-02-08",
      title="NBA 2026 draft, v2", post="/posts/arkboard-nba-2026-v2/"),
 dict(id="nba-draft-2026-v3", file="arkboard-nba-2026-v3.md", sport="nba", cycle="2026", ver="v3", date="2026-02-15",
      title="NBA 2026 draft, v3", post="/posts/arkboard-nba-2026-v3/"),
 dict(id="mlb-draft-2026-hitters-v1", file="ARKBOARD-MLB-DRAFT-HITTERS-v1.md", sport="mlb", cycle="2026", ver="hitters v1", date="2026-05-07",
      title="MLB 2026 draft, hitters v1", post="/posts/arkboard-mlb-draft-hitters-v1/"),
]
LAB = {"rk": "RK", "name": "Player", "fv": "FV", "pos": "Pos", "team": "Team", "age": "Age", "cls": "Class", "ht": "Ht", "wt": "Wt", "bats": "Bats"}
MAP = {"rk": "rk", "player": "name", "fv": "fv", "pos": "pos", "team": "team", "school": "team", "age": "age", "class": "cls", "ht": "ht", "wt": "wt", "bats": "bats"}

for b in BOARDS:
    f = b.pop("file")
    head, body = table(None, final_text()) if f is None else table(ROOT / "content" / "posts" / f)
    keys = [MAP[h.lower()] for h in head]
    rows = []
    for r in body:
        d = dict(zip(keys, r))
        rk = d.pop("rk")
        row = {"rk": int(rk.lstrip("#")) if rk.lstrip("#").isdigit() else None}   # UR, N/A: listed, not ranked
        for k, v in d.items():
            if k in ("age", "wt"): row[k] = num(v)
            else: row[k] = v
        if row.get("team", "").upper() == "INTERNATIONAL": row["team"] = "International"
        rows.append(row)
    order = ["fv", "pos", "team", "age", "cls", "ht", "wt", "bats"]   # key stat first, then what reads it
    cols = [[k, LAB[k]] for k in sorted((k for k in keys if k not in ("rk", "name")), key=order.index)]
    head = json.dumps(dict(b, cols=cols), ensure_ascii=False, indent=1).replace('\n  [\n   "', '\n  ["').replace('",\n   "', '", "').replace('"\n  ]', '"]')
    (OUT / (b["id"] + ".json")).write_text(head[:-2] + ',\n "rows": [\n' + ",\n".join("  " + json.dumps(r, ensure_ascii=False) for r in rows) + "\n ]\n}\n")
    print(b["id"], len(rows))
