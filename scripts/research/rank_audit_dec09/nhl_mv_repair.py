#!/usr/bin/env python3
# Copyright (c) 2025-2026 Noah Dengler. All rights reserved. See LICENSE.
"""Repairs the NHL ARK Ranking's move base (data/nhl_games.json mvHist) for the days the board ran on an empty game list.

The stats API answered every /game query with "Invalid filter" from Dec 2 2026 until PR #1656 (Dec 7): the board ran on
no games of this season, records read 0-0-0, and the 2026-12-05 and 2026-12-06 snapshots in mvHist hold those ratings
(mean |rating| gap .20 goals against every rebuild from the real games; the Dec 7 snapshot sits .014 from the rebuild).
2026-12-05 is the Saturday post the week's moves count from, so every +/- on the board was read against a broken board.
This rebuilds each damaged snapshot from the games final before that board day (the morning run's view), at the fit's
weights, and writes the rank and rating back. The rebuild has no live trade moves (the board's lineup term reads them),
which is the .014 left on Dec 7.

    python3 scripts/research/rank_audit_dec09/nhl_mv_repair.py [--dry]
"""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', '..'))
import nhl_data as D      # noqa: E402
import nhl_games as G     # noqa: E402

DAMAGED = ['2026-12-05', '2026-12-06']


def rebuild(day, hist, finals, fit):
    m, _, _ = G.walk(hist + [g for g in finals if g['day'] < day], fit['params'])
    r = {t: G.team_margin(m, fit, t) for t in G.TEAMS}
    order = sorted(r, key=lambda t: -r[t])
    return {t: [order.index(t) + 1, round(r[t], 4)] for t in G.TEAMS}


def main(dry=False):
    out = json.load(open(G.OUT))
    hist = {k: v for k, v in out.get('mvHist', {}).items() if k in DAMAGED}
    if not hist:
        return print('nothing to repair: no damaged snapshot left in mvHist')
    fit = json.load(open(G.FIT))
    S = D.current_season()
    cur = G.season_rows(S, D.moneypuck_teams(), fresh=False, odds=False)
    G.set_lineups(S, G.lineups_from_logs(D.skater_logs(S)))
    finals = [g for g in cur if g['final'] and g['hs'] is not None]
    H = G.load_hist()
    for day in sorted(hist):
        new = rebuild(day, H, finals, fit)
        gap = sum(abs(new[t][1] - hist[day][t][1]) for t in new) / len(new)
        print(day, 'mean |rating change|', round(gap, 3), 'top 5 was', sorted(hist[day], key=lambda t: hist[day][t][0])[:5],
              'now', sorted(new, key=lambda t: new[t][0])[:5])
        out['mvHist'][day] = new
    base = out['mvHist'].get(out.get('mvFrom') or '')
    if base:
        for r in out['power']:
            b = base.get(r['t'])
            if b:
                r['prev'] = b[0]
                r['dR'] = round(r['rating'] - b[1], 4)
    if not dry:
        json.dump(out, open(G.OUT, 'w'), indent=None, separators=(',', ':'))
        print('wrote', G.OUT)


if __name__ == '__main__':
    main('--dry' in sys.argv)
