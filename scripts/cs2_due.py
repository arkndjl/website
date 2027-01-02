#!/usr/bin/env python3
# Copyright (c) 2025-2026 Noah Dengler. All rights reserved. See LICENSE.
"""Which of cs2.yml's slower steps are due, by the time since each last ran (scripts/data/cs2_due.json) and never by the clock
hour a run starts in: GitHub starts a scheduled run late or not at all, and from Dec 28 2026 to Jan 2 2027 none started in the
hour 00 UTC the player directory waited for.

    python3 scripts/cs2_due.py pdir     # exit 0 when due (and stamps the try), 1 when not
    python3 scripts/cs2_due.py refit
    python3 scripts/cs2_due.py --test

pdir: bo3.gg's player directory, 22 hours after the last try. refit: the monthly refits, when the event backtest's fit is 28
days old, and again three days after a try that did not renew it (the player fit takes most of an hour)."""
import datetime as dt
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
F = ROOT / "scripts" / "data" / "cs2_due.json"


def due(what, now, last, fit=None):
    """last: the last try (iso or None); fit: the event backtest's own stamp."""
    age = lambda s: (now - dt.datetime.fromisoformat(s.replace("Z", "+00:00"))).total_seconds() / 3600 if s else 1e9  # noqa: E731
    if what == "pdir":
        return age(last) >= 22
    return age(fit) >= 28 * 24 and age(last) >= 72


def main(what):
    now = dt.datetime.now(dt.timezone.utc)
    st = json.loads(F.read_text()) if F.exists() else {}
    try:
        fit = json.loads((ROOT / "data" / "cs2_events_fit.json").read_text()).get("asof")
    except (OSError, ValueError):
        fit = None
    if not due(what, now, st.get(what), fit):
        return 1
    st[what] = now.strftime("%Y-%m-%dT%H:%M:%SZ")
    F.write_text(json.dumps(st, indent=1) + "\n")
    return 0


def test():
    n = dt.datetime(2027, 1, 2, 5, tzinfo=dt.timezone.utc)
    assert due("pdir", n, None) and due("pdir", n, "2027-01-01T05:00:00Z") and not due("pdir", n, "2027-01-01T20:00:00Z")
    assert not due("refit", n, None, "2026-12-21T00:00:00Z") and due("refit", n, None, "2026-12-01T00:00:00Z")
    assert not due("refit", n, "2027-01-01T00:00:00Z", "2026-12-01T00:00:00Z") and due("refit", n, "2026-12-29T00:00:00Z", None)
    print("cs2_due: ok")


if __name__ == "__main__":
    test() if "--test" in sys.argv else sys.exit(main(sys.argv[1]))
