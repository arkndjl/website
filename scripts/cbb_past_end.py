#!/usr/bin/env python3
# Copyright (c) 2025-2026 Noah Dengler. All rights reserved. See LICENSE.
"""Past College Basketball boards at season's end (static/data/cbb-past-end.json), the boards the season select shows.

A past season used to show the preseason board from the model alone (static/data/cbb-past.json: no draft boards, no
games of that season), which put returning centers over the freshmen who went at the top of the draft. This is each
season's last board instead, on the live board's own arithmetic at draft week: the blended score (preseason and the
whole season by minutes), the board stage on that June's draft boards, the two live maps (data/cbb_live_cal.json)
and the mean of the outcome odds. 2009-10 to 2015-16 hold out the player's college class; later seasons are forward
(the models were fit on 2009-16 boards). Each row keeps its preseason grade and rank (`preFv`, `preRk`). The
internationals of each draft class are ranked in at their draft-day grade (`intl`, `june` = June board rank).

On what players became, top 100 of either board (scripts/research/cbb_fvdist_dec02/past_end.py):
  2010-16, class held out      squared error -77.8 against the preseason board (t -12.19, 7 of 7 seasons);
                               the top 30 became 47.1 FV against 40.6
  2017-20, six-season outcome  -84.4 (t -17.91, 4 of 4); 47.3 against 42.2
static/data/cbb-past.json stays the preseason record (rookies.py, fv_mean_games.py and the calibration read it).

    python3 scripts/cbb_careers_kit.py        # once a container
    python3 scripts/cbb_past_end.py           # by hand, after cbb_live_cal.py (same caches; about 1 min with them)
"""
import json, os, subprocess, sys
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__))
RES = os.path.join(HERE, 'research', 'cbb_fvdist_dec02')
sys.path.insert(0, HERE); sys.path.insert(0, RES)
OUT = os.path.join(HERE, '..', 'static', 'data', 'cbb-past-end.json')
N = 300


def boards(A, K, S, years):
    """{year: (row index, season-end headline, grade, preseason headline)}"""
    C = json.load(open(os.path.join(HERE, '..', 'data', 'cbb_live_cal.json'))); M = K.FIT['emap']['model']
    out = {}
    for Y in years:
        ix = np.where(A['y'] == Y)[0]
        w = K.blend_w(A['full_n'][ix], A['new'][ix]); e = (1 - w) * A['e_pre'][ix] + w * A['e_full'][ix]
        fk = A['fold'][ix]; E = np.zeros(len(ix))
        for f in set(fk):
            m = fk == f; E[m] = K.board_e(e[m], A['lr_june'][ix][m], A['stage'][f if f >= 0 else 'full'], S.ATT_JUNE)[0]
        g = (1 - w) * K.gmap(C['pre'], E) + w * K.gmap(C['end'], E)
        out[Y] = (ix, K.mean_of(g, A['yr'][ix], A['new'][ix], A['pos'][ix]), g,
                  K.mean_of(K.gmap(M, A['e_pre'][ix]), A['yr'][ix], A['new'][ix], A['pos'][ix]))
    return out


def main():
    import cbb_data as D
    if not os.path.exists(os.path.join(D.CACHE, 'fvdist_rows.pkl.gz')):
        subprocess.run([sys.executable, os.path.join(RES, 'build.py')], check=True)
    import common as K
    import sim as S
    import fv_dist, fv_scale
    A = K.load()
    BY = {str(c['pid']): c for c in json.load(open(os.path.join(D.CACHE, 'careers.json')))}
    rows = []
    for Y, (ix, h, g, hp) in boards(A, K, S, range(2010, 2027)).items():
        prk = {int(i): k for k, i in enumerate(np.argsort(-hp, kind='stable'), 1)}
        for k, i in enumerate(np.argsort(-h, kind='stable')[:N], 1):
            j = ix[i]; c = BY[str(A['pid'][j])]; s = next(x for x in c['seasons'] if x['year'] == Y); nb = c['nba']
            y = A['out'][j]; y = None if y is None or np.isnan(float(y)) else float(y)
            scored = y is not None and (c['last'] <= 2020 or y > 20)
            cls, new, pos = str(A['yr'][j]), bool(A['new'][j]), str(A['pos'][j])
            d = fv_dist.fv_dist('cbb', float(g[i]), fv_dist.cbb_z(cls, new, pos, float(g[i])))
            draft = nb.get('draft'); pick = nb.get('pick')
            rows.append([Y, k, c['name'], s['team'], s['conf'], cls, s.get('ht'), fv_scale.fv_of('cbb', float(h[i])), False, round(float(h[i]), 2),
                         round(1 - d['tiers'][0], 4) if d else None, int(y) if scored else None,
                         ((('peak ARKPM %+.1f, ' % (round(nb['peakXpm'], 1) + 0.0)) if y > 20 and nb.get('peakXpm') is not None else '') + (nb.get('role') or '')) if scored else None,
                         draft, pick, 1 if new else 0, pos, s.get('role'), round(float(g[i]), 2),
                         fv_scale.fv_of('cbb', float(hp[i])), prk[int(i)]])
    # internationals of each draft class at their draft-day grade (cbb_draftday.intl_rows: the international model's
    # line on what its out-of-fold scores became, the same mean-outcome scale), ranked in with the college players
    import cbb_draftday as DD
    for r in DD.intl_rows():
        if not 2010 <= r['season'] <= 2026: continue
        rows.append([r['season'], 0, r['name'], r['team'], 'Intl', 'Intl', None, fv_scale.fv_of('cbb', r['fvx']), False, r['fvx'], None, r['out'], r['role'],
                     None, None, 0, r['pos'] if r['pos'] in ('G', 'F', 'C') else {'PG': 'G', 'SG': 'G', 'SF': 'F', 'PF': 'F'}.get(r['pos'], r['pos'] or 'F'), None, r['fvx'], None, None, 1, r['june']])
    for r in rows:
        if len(r) < 23: r.extend([0, None])
    rows.sort(key=lambda r: (r[0], -r[9]))
    k = {}
    for r in rows: k[r[0]] = k.get(r[0], 0) + 1; r[1] = k[r[0]]
    json.dump({'cols': ['season', 'rk', 'name', 'team', 'conf', 'cls', 'ht', 'fv', 'plus', 'fvx', 'nbaP', 'outcome', 'role', 'draft', 'pick', 'new', 'pos', 'role0', 'fvg', 'preFv', 'preRk', 'intl', 'june'],
               'when': 'end', 'rows': rows}, open(OUT, 'w'), separators=(',', ':'))
    print('wrote', os.path.normpath(OUT), len(rows), 'rows')
    for y in (2023, 2018, 2015):
        print(y, [(r[2], r[7]) for r in rows if r[0] == y][:8])


if __name__ == '__main__':
    main()
