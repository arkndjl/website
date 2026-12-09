# Copyright (c) 2025-2026 Noah Dengler. All rights reserved. See LICENSE.
"""NBA game model: this season's live inputs beside the history rows its weights were fit on (retest
game_input_drift_gate, Dec 9 2026). One walk with the fit's params and play chances over the committed history and
this season's finished games (ESPN), each input's mean and sd by season, the same calendar window (Oct 20 to Dec 9)
for the history seasons, and the margin error of the walk's margin against the close.

    python3 scripts/research/game_drift_dec09/nba.py [--out file.json]
"""
import datetime as dt
import json
import math
import os
import sys
from collections import defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))
sys.path.insert(0, os.path.join(ROOT, 'scripts'))
import nba_games as N  # noqa: E402


def stats(v):
    v = [x for x in v if x is not None and not (isinstance(x, float) and math.isnan(x))]
    if not v:
        return None
    m = sum(v) / len(v)
    return {'n': len(v), 'mean': round(m, 3), 'sd': round((sum((x - m) ** 2 for x in v) / len(v)) ** .5, 3),
            'meanAbs': round(sum(abs(x) for x in v) / len(v), 3)}


def main():
    F = json.load(open(N.FIT))
    feats, b = F['feats'], F['coef']
    hist, names = N.load_hist()
    S = max(g['S'] for g in hist) + 1
    cur = []
    for r in N.season_games(S, live=True):
        names.update(r.pop('nm', {}))
        if r['fin']:
            cur.append(r)
    games = hist + cur
    inj = N.load_inj(cur)
    m = N.Model(names, F['P'], inj=inj, **F['params'])
    rows = []
    for g in games:
        x, _ = m.feats(g)
        if g['S'] >= (N.FIRST + 1 if '--all' in sys.argv else S - 5) and g.get('fin'):
            mu = sum(b[f] * x[f] for f in feats)
            rows.append((g, x, mu))
        m.update(g)
    out = {'feats': feats, 'coef': b, 'bySeason': {}, 'window': {}}
    by = defaultdict(list)
    win = defaultdict(list)
    for g, x, mu in rows:
        by[g['S']].append((g, x, mu))
        md = g['tip'][5:10]
        if g['t'] == 2 and ('10-15' <= md <= '12-09'):
            win[g['S']].append((g, x, mu))
    for key, grp in (('bySeason', by), ('window', win)):
        for s, rr in sorted(grp.items()):
            o = {f: stats([x[f] for _, x, _ in rr]) for f in feats + ['roster', 'linst']}
            ln = [(g, mu) for g, _, mu in rr if g.get('L') is not None]
            o['_mae'] = round(sum(abs(g['hs'] - g['as'] - mu) for g, mu in ln) / max(1, len(ln)), 3)
            o['_maeLine'] = round(sum(abs(g['hs'] - g['as'] - g['L']) for g, _ in ln) / max(1, len(ln)), 3)
            o['_gapLine'] = round(sum(mu - g['L'] for g, mu in ln) / max(1, len(ln)), 3)
            o['_n'] = len(ln)
            # each input's part of the margin's distance from the close: the weighted input's mean against the
            # line's residual on it (the part of the line the model disagrees with)
            out[key][s] = o
    if '--rows' in sys.argv:          # every scored game's inputs, margin, result and close, for a look by hand
        import gzip
        with gzip.open(sys.argv[sys.argv.index('--rows') + 1], 'wt') as f:
            json.dump([{'S': g['S'], 'tip': g['tip'], 't': g['t'], 'h': g['h'], 'a': g['a'], 'y': g['hs'] - g['as'],
                        'L': g.get('L'), 'mu': round(mu, 3), 'x': {k: round(v, 4) for k, v in x.items()}}
                       for g, x, mu in rows], f)
    js = json.dumps(out, indent=1)
    if '--out' in sys.argv:
        open(sys.argv[sys.argv.index('--out') + 1], 'w').write(js)
    print(js)


if __name__ == '__main__':
    main()
