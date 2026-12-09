#!/usr/bin/env python3
"""NHL: the ARK Ranking against the standings and MoneyPuck (prereg.md).   python3 scripts/research/rank_vs_public_dec09/nhl.py"""
from datetime import datetime, timedelta
import gzip, json, os, sys
from collections import defaultdict
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE); sys.path.insert(0, os.path.abspath(os.path.join(HERE, '..', '..')))
import core as K
import nhl_games as N
LAST = 2026


def main():
    hist = [g for g in N.load_hist() if g['S'] <= LAST]
    F = json.load(open(N.FIT)); P, feats = F['params'], F['feats']
    m = N.Model(P); m.moves = N.hist_moves(hist)
    rows = []; snaps = []; cur = None; teams = defaultdict(set)
    for g in hist:
        teams[g['S']].update((g['h'], g['a']))
    for g in hist:
        m.advance(g['day'], g['S'])
        if (g['S'], g['day']) != cur:
            cur = (g['S'], g['day'])
            if g['S'] >= N.SCORE_FROM:
                snaps.append((g['S'], g['day'], {t: {k: float(v) for k, v in N.comps(m, t).items()} for t in teams[g['S']]}))
        if g['S'] >= N.SCORE_FROM and g.get('hs') is not None:
            rows.append((g, m.feats(g)))
        m.update(g)
    S, y, mg, tot, pc, tc, day = N.arrays(rows); X = N.design(rows, feats)
    trn = ~np.isnan(pc) if 'mkt' in feats else np.ones(len(y), bool)
    p = N.walk_logit(X, y, S, N.SCORE_FROM + 1, trn)
    coef = {}
    for s in range(N.SCORE_FROM + 1, LAST + 1):
        tr = (S < s) & trn
        coef[s] = dict(zip(feats, N.logit_fit(X[tr], y[tr])))
    # the check that the snapshot is the model's own team part: a game's inputs are the two teams' parts apart
    g, f = rows[-1]; sn = next(x for x in reversed(snaps) if x[1] == g['day'])[2]
    for k in ('elo', 'xg'):
        assert abs((sn[g['h']][k] - sn[g['a']][k]) - f[k]) < 1e-6, (k, sn[g['h']][k] - sn[g['a']][k], f[k])
    team = [k for k in feats if k in ('elo', 'xg', 'g', 'x5', 'st', 'mkt', 'gk', 'rv')]
    ark = K.System('ARKRANK', pub=False)
    for s, d, c in snaps:
        if s in coef:
            ark.add(s, d, vals={t: sum(coef[s][k] * v[k] for k in team) for t, v in c.items()})
    G = [{'id': g['id'], 'S': g['S'], 'day': g['day'], 'h': g['h'], 'a': g['a'], 'y': g['hs'] - g['as'], 'home': f['home'],
          'line': (g.get('c') or {}).get('p'), 'per': g.get('per')} for g, f in rows]
    # the standings as the league counts them: two for a win, one for a loss past regulation
    pts = lambda g: ((2, 1 if (g.get('per') or 3) > 3 else 0) if g['y'] > 0 else (1 if (g.get('per') or 3) > 3 else 0, 2))
    base = K.baselines(G, pts)
    base['standings'].label = 'Standings (points %)'; base['pointDiff'].label = 'Goal differential'
    mp = json.load(gzip.open(os.path.join(N.ROOT, 'scripts', 'data', 'public_ratings', 'nhl_moneypuck.json.gz'), 'rt'))
    # MoneyPuck's number only where its file was last written before the puck dropped (start times are Eastern)
    def mpk(g):
        r = mp.get(str(g['id'])) or [None]
        if r[0] is None or len(r) < 4 or not r[3] or not g.get('t'):
            return np.nan
        return r[0] if datetime.strptime(r[3], '%Y-%m-%dT%H:%MZ') < datetime.strptime(g['t'][:16], '%Y-%m-%dT%H:%M') + timedelta(hours=4) else np.nan
    fc = {'model': p, 'moneypuck': [mpk(g) for g, f in rows]}
    mon = np.array([d[5:7] for d in day]); early = np.isin(mon, ['10', '11'])
    K.run('nhl', G, {'ark': ark, **base}, 2020, LAST, prob=True, forecasts=fc, early=early,
          tables={'lined': (['ark', 'srs', 'pointDiff', 'standings', 'close'], 2020)},
          note={'teamParts': team, 'market': 'mkt' in team, 'weights': {k: round(float(coef[LAST][k]), 4) for k in feats}})


if __name__ == '__main__':
    main()
