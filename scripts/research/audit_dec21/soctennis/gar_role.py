#!/usr/bin/env python3
"""Retest soccer_gar_role (data/retests.json): minutes an appearance as a rate inside GAR's own fit.

    python3 scripts/research/audit_dec21/soctennis/gar_role.py

The fit of scripts/soccer_players.py at its own settings (shrink, lambda, kept rates, the priors), leave one season out,
with and without one more column: a player's minutes an appearance last season, a z score within his league-season
(minutes weighted), carried at min / (min + 900), the form of the Nov 30 look. 'st' (share of appearances started) is
read beside it. Gate (registered): held-out error lower with the rate than without, the fit's own rule (a rate stays
when dropping it raises the leave-one-season-out error by 1e-5 or more). Seasons 2014-15 to 2025-26; the season in
progress is not read. Needs the Understat cache and the Transfermarkt dump."""
import json
import math
import os
import sys
from collections import defaultdict

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', '..', '..'))
import soccer_data as D  # noqa: E402
import soccer_players as SP  # noqa: E402

LAST = 2026                     # last finished season (2025-26)


def role(rows, kind):
    by = defaultdict(list)
    for r in rows:
        by[(r['lg'], r['S'])].append(r)
    for rs in by.values():
        x = {id(r): (r['min'] / r['mp'] if kind == 'mpa' else (r.get('start') or 0) / r['mp']) for r in rs if r.get('mp')}
        w = {id(r): r['min'] for r in rs if id(r) in x}
        tot = sum(w.values()) or 1
        mu = sum(x[k] * w[k] for k in x) / tot
        sd = math.sqrt(sum(w[k] * (x[k] - mu) ** 2 for k in x) / tot) or 1.0
        for r in rs:
            r[kind] = (x[id(r)] - mu) / sd * r['min'] / (r['min'] + 900) if id(r) in x else 0.0


def by_season(ks, y, pred):
    e = defaultdict(list)
    for k, a, b in zip(ks, y, pred):
        e[k[1]].append((a - b) ** 2)
    return {S: float(np.mean(v)) for S, v in e.items()}


if __name__ == '__main__':
    F = json.load(open(SP.FIT))
    rows = [r for r in D.load(SP.ROWS) if r['S'] <= LAST]
    ts = {k: v for k, v in SP.team_seasons(SP.FIRST, LAST).items()}
    LS, TMV = SP.league_strength(), SP.tm_values()
    SP.prep(rows, F['shrink'])
    for k in ('mpa', 'st'):
        role(rows, k)
    feats = list(F['feats'])
    out = {'seasons': [SP.FIRST, LAST], 'shrink': F['shrink'], 'lambda': F['lambda'], 'feats': feats}
    res = {}
    for name, extra in (('base', []), ('mpa', ['mpa']), ('st', ['st'])):
        ks, X, y = SP.design(rows, ts, feats + extra, priors=SP.PRIORS, LS=LS, TMV=TMV)
        e, pred = SP.loso(ks, X, y, F['lambda'])
        b = SP.ridge(X, y, F['lambda'])
        res[name] = (e, by_season(ks, y, pred), ks, y, pred)
        out[name] = {'mse': round(e, 5), 'r2': round(1 - e / float(np.mean(y ** 2)), 4), 'teamSeasons': len(ks)}
        if extra:
            out[name]['w'] = round(float(b[len(feats)]), 4)
    for name in ('mpa', 'st'):
        d = [res[name][1][S] - res['base'][1][S] for S in sorted(res['base'][1])]
        m, sd = float(np.mean(d)), float(np.std(d, ddof=1))
        out[name].update({'dMse': round(res[name][0] - res['base'][0], 5), 'seasonsBetter': sum(x < 0 for x in d), 'seasonsScored': len(d),
                          'tBySeason': round(m / (sd / math.sqrt(len(d))), 2) if sd else None})
    out['fitR2Held'] = F.get('r2Held')
    json.dump(out, open(os.path.join(HERE, 'gar_role.json'), 'w'), indent=1)
    print(json.dumps(out, indent=1))
