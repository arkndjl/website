#!/usr/bin/env python3
"""Dec 2 2026 (Noah: the college basketball FV distribution). Builds the in-season rows every test here reads:
each player-season 2010-26 with his preseason features, his features with the line to date at nine dates (as
cbb_live_backtest.py rebuilds them) and with the whole season, his minutes at each date, what he became, and the June
boards. Needs scripts/cbb_careers_kit.py and Barttorvik's game logs (cbb_live_backtest.games caches them).

    python3 scripts/research/cbb_fvdist_dec02/build.py   # -> scripts/.cache/cbb/fvdist_rows.pkl.gz (about 4 min, 4 cores)
"""
import gzip, json, os, pickle, sys
import numpy as np
from multiprocessing import Pool
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', '..'))
import cbb_data as D
import cbb_fit as F
import cbb_live as L
import cbb_live_backtest as B
import cbb_xpm_hist as XH

OUT = os.path.join(D.CACHE, 'fvdist_rows.pkl.gz')
FIT = json.load(open(F.OUT))
LF = json.load(open(L.LIVE_FIT))
RECON = LF['recon']
NEW, RET = FIT['models']['newcomer']['kept'], FIT['models']['returner']['kept']
EXTRA = ['age', 'bpm', 'usg', 'min_per', 'ht', 'pxpm', 'pxpm2', 'obpm', 'rg_lrk', 'lrank']
careers = json.load(open(os.path.join(D.CACHE, 'careers.json')))
THR = F.xpm_scale(careers)
for c in careers: c['nba']['fvx'] = F.xpm_fv(c, THR)
F.horizon_fv(careers); F.set_context(careers)
BY = {str(c['pid']): c for c in careers}
vec = lambda f, ks: [f.get(k) if f.get(k) is not None else np.nan for k in ks]


def season(y):
    by_p, tg = B.load_season(y)
    full_games = np.median([len(v) for v in tg.values() if len(v) >= 10])
    cuts = [f'{y - 1 if m >= 11 else y}{m:02d}{d:02d}' for m, d in B.CHECK]
    out = []
    for pid, rs in by_p.items():
        c = BY.get(pid)
        if not c: continue
        i = next((j for j, s in enumerate(c['seasons']) if s['year'] == y), None)
        if i is None: continue
        meta = c['seasons'][i]
        srow = {k: meta.get(k) for k in ('year', 'team', 'conf', 'yr', 'hti', 'role', 'rec')}
        pre_cc = dict(c, seasons=c['seasons'][:i] + [srow])
        f_pre = F.features(pre_cc, i)
        if not f_pre['newcomer'] and f_pre.get('pxpm2') is not None:   # point in time, as the fit rows read it (cbb_fit.main)
            v = XH.get(c['pid'], c['seasons'][i - 1]['year'], 'px2')
            if v is not None: f_pre['pxpm2'] = v
        team_n = len(tg.get(rs[-1][L.C['team']], [])) or 1
        full = L.line(L.summed(rs, team_n), RECON, meta)
        f_full = F.features(L.next_career(pre_cc, full), i + 1)
        row = {'y': y, 'pid': pid, 'name': c['name'], 'team': meta['team'], 'yr': meta['yr'], 'brole': meta['role'], 'last': c['last'], 'new': bool(f_pre['newcomer']),
               'out': c['nba']['fvx'], 'outh': c['nba']['fvh'], 'draft': c['nba']['draft'], 'pick': c['nba']['pick'], 'final': i == len(c['seasons']) - 1,
               'x_pre': vec(f_pre, NEW if f_pre['newcomer'] else RET), 'x_full': vec(f_full, RET), 'ex_pre': vec(f_pre, EXTRA), 'ex_full': vec(f_full, EXTRA),
               'full_n': (full['mp'] or 0) * (full['gp'] or 0), 'dates': []}
        for cut in cuts:
            sub, tgd = B.to_date(rs, tg, cut)
            if not sub: row['dates'].append(None); continue
            a = L.summed(sub, max(1, tgd))
            ln = L.line(a, RECON, meta)
            gp_full = a['gp'] * full_games / max(1, tgd) if tgd < full_games else None
            f = F.features(L.next_career(pre_cc, ln, gp_full), i + 1)
            row['dates'].append({'n': a['mp'] * a['gp'], 'x': vec(f, RET), 'ex': vec(f, EXTRA), 'bpm_td': ln.get('bpm'), 'usg_td': ln.get('usg'), 'mp_td': a['mp']})
        out.append(row)
    print(y, len(out), flush=True)
    return out


if __name__ == '__main__':
    with Pool(int(os.environ.get('NP', '4'))) as p:
        rows = sum(p.map(season, list(B.SEASONS)), [])
    pickle.dump({'rows': rows, 'new': NEW, 'ret': RET, 'extra': EXTRA, 'check': B.CHECK}, gzip.open(OUT, 'wb'))
    print('rows', len(rows), '->', OUT)
