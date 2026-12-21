#!/usr/bin/env python3
# Copyright (c) 2025-2026 Noah Dengler. All rights reserved. See LICENSE.
"""The NFL game model's design, as scripts/games_wf/nfl_wf.py builds it, for the structure tests of prereg.md.
    python3 scripts/research/audit_dec21/football2/nfl_dump.py <out.json.gz>
One row a finished game from 2012: season, week, the inputs (nfl_games.FEATS), the result, the closing line."""
import gzip, json, os, sys
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(os.path.join(HERE, '..', '..', '..', '..'))
sys.path.insert(0, os.path.join(ROOT, 'scripts'))
import nfl_games as N

F = json.load(open(N.FIT))
allg = list(N.rows(N.get('games.csv', N.GAMES)))
last = max(int(g['season']) for g in allg if g['home_score'] not in ('', 'NA'))
games, box, qbs = N.load(last)
N.index_qbs(qbs, games); N.load_qb_teams(last)
inj = N.injury_history(games, range(N.INJ_FIRST, last + 1), live=last if last > 2025 else None)
_, data = N.walk(games, box, qbs, F['params'])
out = []
for g, x, tx in data:
    if g['home_score'] in ('', 'NA') or int(g['season']) < 2012:
        continue
    r = inj.get(g['game_id'])
    if r:
        x['inj'] = (r[2] + r[3]) - (r[0] + r[1]); x['ir'] = r[5] - r[4]
    out.append({'id': g['game_id'], 'S': int(g['season']), 'wk': int(g['week']), 'po': int(g['game_type'] != 'REG'), 'date': g['gameday'],
                'x': [float(x[f]) for f in N.FEATS], 'y': N.num(g['result']), 'L': N.num(g['spread_line'], None), 'ot': g.get('overtime') == '1'})
json.dump({'feats': N.FEATS, 'sd': F['sd'], 'rows': out}, gzip.open(sys.argv[1], 'wt'))
print(len(out), 'games', N.FEATS, 'last season', last)
