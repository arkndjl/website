#!/usr/bin/env python3
# Copyright (c) 2025-2026 Noah Dengler. All rights reserved. See LICENSE.
"""Which settings each fitted Counter-Strike block was fit on, and whether they are still the ones in force (retest
cs2_fit_params_guard, Dec 21 2026).

On Dec 1 2026 the player rating went from 6 to 32 opponent passes and only one of the lines fit on it was refit, so for a week
the prospect, reach and aging lines graded prospects 4.5 FV low. Each fit now writes `on` beside its numbers: the settings
of the player rating (data/cs2_players_fit.json params) and, where the block reads the player Elo too, the settings of
that Elo (data/cs2_fit.json params). check() lists every block whose `on` differs from the settings in force; the build gate
(scripts/check_build.py) fails on it, and cs2_players.build() and cs2_model.build() stop on it.

    python3 scripts/cs2_sig.py          # the check
    python3 scripts/cs2_sig.py --test
"""
import json
import sys
from pathlib import Path

DATA = Path(__file__).resolve().parent.parent / "data"
RATING = ("h", "k", "opp", "prior", "it", "pm", "ssg", "tp")   # `a` is a scale read off the rating, not a setting
ELO = ("K", "Kmin", "n0", "mu_new", "Kr", "warm", "kmap", "span", "valid", "kx", "xt", "start")
# (file, block or None for the whole file, reads the player rating, reads the player Elo, the command that refits it)
BLOCKS = (("cs2_players_fit.json", "mapOffsets", 1, 0, "cs2_players.py --fit"),
          ("cs2_players_fit.json", "prospects", 1, 0, "cs2_players.py --fit"),
          ("cs2_players_fit.json", "aging", 1, 0, "cs2_players.py --fit"),
          ("cs2_players_fit.json", "value", 1, 0, "cs2_players.py --fit"),
          ("cs2_players_fit.json", "game", 1, 1, "cs2_players.py --game"),
          ("cs2_proj_fit.json", None, 1, 0, "cs2_proj_research.py"),
          ("cs2_value_fit.json", None, 1, 0, "cs2_value.py --fit"),
          ("cs2_events_fit.json", None, 1, 1, "cs2_events.py --fit"),
          ("cs2_poly.json", None, 1, 1, "cs2_poly.py --fit"),
          ("cs2_pickem_fit.json", None, 1, 1, "cs2_pickem.py --prep, then --fit"))


def text(p, keys):
    return " ".join(f"{k}={p[k]:g}" if isinstance(p[k], (int, float)) else f"{k}={p[k]}" for k in keys if k in p)


def load(name):
    try:
        return json.loads((DATA / name).read_text())
    except (OSError, ValueError):
        return {}


def on(rating=True, elo=False, rp=None, ep=None):
    """The stamp a fit writes: the settings in force, or the ones passed in."""
    out = {}
    if rating:
        out["rating"] = text(rp or load("cs2_players_fit.json").get("params", {}), RATING)
    if elo:
        out["elo"] = text(ep or load("cs2_fit.json").get("params", {}), ELO)
    return out


def check(files=None, only=None):
    """One line a block fit on settings that are not the ones in force. files: {name: dict} stands in for data/."""
    get = files.get if files is not None else load
    pf, ef = get("cs2_players_fit.json") or {}, get("cs2_fit.json") or {}
    if not pf.get("params") or not ef.get("params"):
        return []
    errs = []
    for name, blk, r, e, cmd in BLOCKS:
        if only and (name, blk) not in only:
            continue
        d = get(name) or {}
        d = d.get(blk) if blk else d
        if not d:
            continue
        want, have = on(r, e, pf["params"], ef["params"]), d.get("on") or {}
        for k, v in want.items():
            if have.get(k) != v:
                errs.append(f"data/{name}{' ' + blk if blk else ''}: fit on {k} settings [{have.get(k) or 'not recorded'}], in force "
                            f"[{v}] (rerun scripts/{cmd})")
    return errs


def _test():
    rp = {"h": 180, "k": 25, "opp": 1.0, "it": 32, "a": 1.5}
    ep = {"K": 384.0, "xt": "bcd"}
    st = on(1, 1, rp, ep)
    assert st == {"rating": "h=180 k=25 opp=1 it=32", "elo": "K=384 xt=bcd"}, st
    F = {"cs2_players_fit.json": {"params": rp, "aging": {"b": [1], "on": on(1, 0, rp, ep)}, "game": {"on": st}}, "cs2_fit.json": {"params": ep}}
    assert check(F) == []
    F["cs2_players_fit.json"]["params"] = dict(rp, a=1.7)            # the scale alone is not a setting
    assert check(F) == []
    F["cs2_players_fit.json"]["params"] = dict(rp, it=6)             # Dec 1 2026
    assert len(check(F)) == 2
    F["cs2_players_fit.json"]["params"] = rp
    F["cs2_fit.json"] = {"params": dict(ep, K=480)}                  # the retune loop alone
    assert len(check(F)) == 1 and " game" in check(F)[0]
    del F["cs2_players_fit.json"]["aging"]["on"]                     # a fit that forgot its stamp
    assert len(check(F)) == 2
    print("cs2_sig: ok")


if __name__ == "__main__":
    if "--test" in sys.argv:
        _test()
    else:
        e = check()
        print("\n".join(e) or "cs2 fits: every block fit on the settings in force")
        sys.exit(bool(e))
