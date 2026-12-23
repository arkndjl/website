#!/usr/bin/env python3
"""The in-season rows of cbb_fvdist_dec02/build.py without the game logs: preseason and whole-season lines only (the season
line is Barttorvik's official one from the careers kit), which is all the two live maps read. -> scripts/.cache/cbb/fvdist_rows.pkl.gz"""
import gzip, json, os, pickle, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', 'cbb_fvdist_dec02')); sys.path.insert(0, os.path.join(HERE, '..', '..'))
import cbb_fit as F, cbb_draftday as DD, cbb_live_backtest as B
import build as Q
from multiprocessing import Pool


def season(y):
    out = []
    for c in Q.careers:
        for i, s in enumerate(c['seasons']):
            if s['year'] != y or not (s['mp'] or 0) * (s['gp'] or 0): continue
            f = F.features(c, i); g = DD.exit_features(c, i)
            out.append({'y': y, 'pid': str(c['pid']), 'name': c['name'], 'team': s['team'], 'yr': s['yr'], 'brole': s['role'], 'last': c['last'], 'new': bool(f['newcomer']),
                        'out': c['nba']['fvx'], 'outh': c['nba']['fvh'], 'draft': c['nba']['draft'], 'pick': c['nba']['pick'], 'final': i == len(c['seasons']) - 1,
                        'x_pre': Q.vec(f, Q.NEW if f['newcomer'] else Q.RET), 'x_full': Q.vec(g, Q.RET), 'ex_pre': Q.vec(f, Q.EXTRA), 'ex_full': Q.vec(g, Q.EXTRA),
                        'full_n': (s['mp'] or 0) * (s['gp'] or 0), 'dates': [None] * len(B.CHECK)})
    return out


if __name__ == '__main__':
    with Pool(4) as p: rows = sum(p.map(season, list(B.SEASONS), chunksize=1), [])
    pickle.dump({'rows': rows, 'new': Q.NEW, 'ret': Q.RET, 'extra': Q.EXTRA, 'check': B.CHECK}, gzip.open(Q.OUT, 'wb', 1))
    print('rows', len(rows), '->', Q.OUT)
