# Copyright (c) 2025-2026 Noah Dengler. All rights reserved. See LICENSE.
"""NFL game model: this season's inputs beside the history rows its weights were fit on (retest game_input_drift_gate,
Dec 9 2026). One walk with the fit's params over nflverse's games (the fit's own reader), the injury inputs from
injury_history (the fit's), each input's mean and sd by season over weeks 1-13, and the walk's margin error against
the close. The served side (what the page priced before kickoff) is read from the data file's git history by
served.py beside this script.

    python3 scripts/research/game_drift_dec09/nfl.py [--out file.json] [--inj]
"""
import json
import math
import os
import sys
from collections import defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))
sys.path.insert(0, os.path.join(ROOT, 'scripts'))
import nfl_games as G  # noqa: E402


def stats(v):
    if not v:
        return None
    m = sum(v) / len(v)
    return {'n': len(v), 'mean': round(m, 3), 'sd': round((sum((x - m) ** 2 for x in v) / len(v)) ** .5, 3)}


def main():
    F = json.load(open(G.FIT))
    b = F['coef']
    games_all = list(G.rows(G.get('games.csv', G.GAMES)))
    last = max(int(g['season']) for g in games_all if g['home_score'] not in ('', 'NA'))
    games, box, qbs = G.load(last)
    G.index_qbs(qbs, games); G.load_qb_teams(last)
    lo = last - 5
    inj = G.injury_history(games, range(lo, last + 1), live=last) if '--inj' in sys.argv else {}
    _, data = G.walk(games, box, qbs, F['params'])
    by = defaultdict(list)
    for g, x, _ in data:
        s = int(g['season'])
        if s < lo or g['home_score'] in ('', 'NA') or g['game_type'] != 'REG' or int(g['week']) > 13:
            continue
        r = inj.get(g['game_id'])
        if r:
            x['inj'] = (r[2] + r[3]) - (r[0] + r[1]); x['ir'] = r[5] - r[4]
        mu = sum(b[f] * x[f] for f in G.FEATS)
        by[s].append((g, x, mu))
    out = {'coef': b, 'bySeason': {}}
    for s, rr in sorted(by.items()):
        o = {f: stats([x[f] for _, x, _ in rr]) for f in G.FEATS}
        ln = [(g, mu) for g, _, mu in rr if g['spread_line'] not in ('', 'NA')]
        y = lambda g: G.num(g['result'])
        o['_mae'] = round(sum(abs(y(g) - mu) for g, mu in ln) / len(ln), 3)
        o['_maeLine'] = round(sum(abs(y(g) - G.num(g['spread_line'])) for g, _ in ln) / len(ln), 3)
        o['_gapLine'] = round(sum(mu - G.num(g['spread_line']) for g, mu in ln) / len(ln), 3)
        o['_n'] = len(ln)
        out['bySeason'][s] = o
    js = json.dumps(out, indent=1)
    if '--out' in sys.argv:
        open(sys.argv[sys.argv.index('--out') + 1], 'w').write(js)
    print(js)


if __name__ == '__main__':
    main()
