"""Tennis year-end retest (prereg.md, part A): shared data. Patches the 2026 season value with the official ranks dated
Dec 7 2026, rebuilds peaks, keeps the rarity scale on births 1979-97 and opens the folds to 1979-98.
Reads only; writes nothing outside this folder."""
import gzip
import json
import os
import pickle
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, '..', '..', '..', '..'))
sys.path.insert(0, os.path.join(ROOT, 'scripts'))
import tennis_prospects as T  # noqa: E402

RATINGS = os.path.join(ROOT, 'scripts', 'data', 'tennis_ratings.json.gz')
LIVE_COHORTS = (1979, 1997)
NEW_COHORTS = (1979, 1998)
SNAP = '%02d-%02d' % T.SEL_SNAP


def tail_ratio(R, years=(2023, 2024, 2025)):
    """median pts(rank) / pts(150) at ranks 151-200 over the given year-ends"""
    R = R.assign(y=R.date // 10000)
    out = []
    for y in years:
        g = R[R.date == R[R.y == y].date.max()].groupby('rank').pts.mean()
        out.append(g.reindex(range(151, 201)).interpolate().values / g.loc[150])
    return np.median(np.array(out), 0)


def year_end_2026(tour, R):
    """(date, rank, pid, pts) rows for the Dec 7 2026 official ranking; points 151-200 filled from the tail ratio"""
    d = json.load(gzip.open(RATINGS))
    pre = tour[0]
    rows, nomatch = [], 0
    for k, v in d['players'].items():
        if k[0] != pre or not v.get('rank'):
            continue
        if not k[1:].isdigit():
            nomatch += v['rank'] <= 200
            continue
        rows.append((20261207, int(v['rank']), int(k[1:]), v.get('pts')))
    E = pd.DataFrame(rows, columns=['date', 'rank', 'pid', 'pts']).sort_values('rank').drop_duplicates('rank')
    E['pts'] = pd.to_numeric(E.pts, errors='coerce').astype(float)
    p150 = float(E.loc[E['rank'] <= 150, 'pts'].dropna().iloc[-1])
    tr = tail_ratio(R)
    m = (E['rank'] > 150) & (E['rank'] <= 200)
    E.loc[m, 'pts'] = p150 * tr[E.loc[m, 'rank'].values - 151]
    E.loc[E['rank'] > 200, 'pts'] = p150 * tr[-1] * (200 / E.loc[E['rank'] > 200, 'rank']) ** 1.0   # below replacement: surplus 0
    return E, int(nomatch)


def patched_S(tour, b, trunc_check=False):
    R = b['R']
    R = R[R.date // 10000 != 2026]
    E, nomatch = year_end_2026(tour, b['R'])
    S = T.season_values(pd.concat([R, E], ignore_index=True))
    chk = None
    if trunc_check:   # the same truncation on 2025: ts with true points against ts with points 151+ filled
        last = R[R.date // 10000 == 2025].date.max()
        g = R[R.date == last].copy()
        tr = tail_ratio(b['R'], (2022, 2023, 2024))
        g2 = g.copy()
        p150 = float(g2.loc[g2['rank'] <= 150, 'pts'].dropna().iloc[-1])
        m = (g2['rank'] > 150) & (g2['rank'] <= 200)
        g2.loc[m, 'pts'] = p150 * tr[g2.loc[m, 'rank'].values - 151]
        ref = R[(R.date // 10000 >= 1999) & (R.date // 10000 <= 2008)]
        sv = lambda q: (lambda s_: s_[s_.y == 2025].set_index('pid').ts)(T.season_values(pd.concat([ref, q], ignore_index=True)))  # noqa: E731
        S0 = sv(g)
        S1 = sv(g2).reindex(S0.index)
        top = (g.set_index('pid')['rank'].reindex(S0.index) <= 200).values
        chk = dict(maxAbs=float((S1 - S0)[top].abs().max()), meanAbs=float((S1 - S0)[top].abs().mean()),
                   meanTs=float(S0[top].mean()))
    return S, nomatch, chk


def load():
    """-> rows (October, births 1979-98, pk patched), per tour dict with X, F, y, pos, by, season, kept; and notes"""
    B = T.base()
    rows = pickle.load(open(T.ROWS, 'rb'))
    fit = json.load(open(T.FIT))
    out, notes = {}, {}
    for tour in T.TOURS:
        b = B[tour]
        S, nomatch, chk = patched_S(tour, b, True)
        b['S'] = S
        pk, _ = T.peaks(S, b['P'])
        T.COHORTS = LIVE_COHORTS
        T.SCALE.pop(tour, None)
        sc = T.scale(B, tour)                 # reference births 1979-97, patched 2026
        X = rows[tour]
        X = X[(X.snap == SNAP) & (X.by >= NEW_COHORTS[0]) & (X.by <= NEW_COHORTS[1])].reset_index(drop=True)
        pk_old = X.pk.values.copy()
        X['pk'] = X.pid.map(pk).fillna(0).values
        y = T.fv_rarity(X.pk.values, sc)
        y_old = T.fv_rarity(pk_old, sc)
        m97 = X.by.values <= 1997
        notes[tour] = dict(noSackmannIdTop200=nomatch, truncCheck2025=chk, rows=int(len(X)), rows1998=int((X.by == 1998).sum()),
                           players1998=int(X[X.by == 1998].pid.nunique()),
                           valued1998=int(X[(X.by == 1998) & (X.pk > 0)].pid.nunique()),
                           yChange1979_97=dict(rowsMoved=int((np.abs(y - y_old)[m97] > .5).sum()),
                                               maxAbs=float(np.abs(y - y_old)[m97].max())))
        out[tour] = dict(X=X, F=T.design(X), y=y, pos=X.pk.values > 0, by=X.by.values, season=X.season.values,
                         kept=fit[tour]['kept'], sc=sc)
    T.COHORTS = NEW_COHORTS
    return B, rows, out, notes


def top50(pred, y, season):
    o = np.argsort(-pred)
    return float(pd.Series(y[o]).groupby(season[o]).head(50).mean())


if __name__ == '__main__':
    B, rows, D, notes = load()
    print(json.dumps(notes, indent=1))
    for tour in T.TOURS:
        d = D[tour]
        X = d['X']
        k = (X.by == 1998)
        g = X[k].assign(y=d['y'][k.values]).sort_values('y', ascending=False).drop_duplicates('pid')
        P = B[tour]['P']
        print(tour, [(P.loc[p, 'first'] + ' ' + P.loc[p, 'last'], round(v, 1)) for p, v in zip(g.pid.values[:12], g.y.values[:12])])
        print(tour, 'scale cuts', T.scale_cuts(d['sc']))
