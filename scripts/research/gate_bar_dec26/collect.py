"""Every signed held-out t the site has written down (prereg.md).

Reads the merged pull request bodies (scripts/data/arklog_prs.json.gz) and data/retests.json, keeps each
clause "<metric> <a> to <b> ... t <x>", signs it by whether the metric got better, and writes
scripts/research/gate_bar_dec26/record.json: one row a test {pr, m, a, b, t, z, src, s}.
"""
import gzip
import json
import os
import re

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "record.json")

LOSS = ("log loss", "log-loss", "rmse", "mse", "mae", "squared error", "error", "deviance", "brier",
        "pinball", "miss", "rps", "ranked probability score")
GAIN = ("r²", "r2", "r", "accuracy", "right calls", "spearman", "auc", "log score", "pseudo-r2", "corr")
NUM = r"-?\d*\.\d+|-?\d+(?:\.\d+)?"
MET = (r"(?P<m>log[ -]loss|ranked probability score|squared error|right calls|log score|pseudo-R2|pinball(?: loss)?|"
       r"RMSE|MSE|MAE|RPS|R²|R2|Brier|deviance|accuracy|Spearman|AUC|error|miss|corr|\br\b)")
PAT = re.compile(MET + r"(?P<gap>[^;\d]{0,45}?)(?P<a>" + NUM + r")\s*(?:to|->|→)\s*(?P<b>" + NUM + r")"
                 r"(?P<mid>[^;]{0,110}?)\bt(?: by [a-z ]{2,12}?| on [a-z ]{2,12}?)?\s*=?\s*(?P<t>" + NUM + r")(?![\d.])",
                 re.I)
SPLIT = re.compile(r"(?<=[a-z0-9%\)])\.\s+(?=[A-Z(])|\n+|;\s")


def kind(m):
    m = m.lower()
    if m in LOSS or m.startswith("pinball") or m.startswith("log"):
        return -1 if m != "log score" else 1
    if m in GAIN:
        return 1
    return 0


def clauses(text):
    for s in SPLIT.split(text or ""):
        for mt in PAT.finditer(s):
            gap = mt.group("gap") + mt.group("mid")
            # a second "x to y" before the t means the t belongs to that one
            if re.search(r"\d\s+to\s+-?\.?\d", mt.group("mid")):
                continue
            # nominal, not held out: in-sample reads and fitted slopes are not tests
            if re.search(r"in[- ]sample|by construction", gap, re.I):
                continue
            # the metric is the last one named before the numbers
            names = re.findall(MET, mt.group("m") + mt.group("gap"), re.I)
            m = names[-1] if names else mt.group("m")
            k = kind(m)
            if not k:
                continue
            try:
                a, b, t = float(mt.group("a")), float(mt.group("b")), float(mt.group("t"))
            except ValueError:
                continue
            if a == b or abs(t) > 40:
                continue
            better = (b - a) * k > 0
            yield {"m": m.lower(), "a": a, "b": b, "t": t,
                   "z": abs(t) if better else -abs(t), "s": s.strip()[:240]}


def main():
    rows, seen = [], set()
    prs = json.load(gzip.open(os.path.join(ROOT, "scripts/data/arklog_prs.json.gz")))
    for p in prs:
        for c in clauses(p.get("b")):
            key = (c["a"], c["b"], round(abs(c["t"]), 2))
            if key in seen:
                continue
            seen.add(key)
            rows.append(dict(c, pr=p.get("n"), src="pr"))
    for x in json.load(open(os.path.join(ROOT, "data/retests.json")))["tests"]:
        for txt in (x.get("was"), json.dumps(x.get("result", {}).get("e", ""))):
            for c in clauses(txt if isinstance(txt, str) else ""):
                key = (c["a"], c["b"], round(abs(c["t"]), 2))
                if key in seen:
                    continue
                seen.add(key)
                rows.append(dict(c, pr=x.get("pr"), src="retest:" + x["key"]))
    json.dump(rows, open(OUT, "w"), indent=0)
    print(len(rows), "tests;", sum(r["src"] == "pr" for r in rows), "from pull requests")


if __name__ == "__main__":
    main()
