#!/usr/bin/env python3
"""A check with no simulated boards: the 2021-22 to 2025-26 seasons on the real No Ceilings board nearest Dec 1 and
Feb 1. A calibrated grade is a fair bet on later calibrated grades, so each board's top 25 should average what the same
players grade at season's end on the all-time list's draft-day scale (scripts/cbb_draftday.py, whose own held-out
calibration is in its docstring). Shipped maps against the refit maps (fit on the 2010-16 simulated boards only).

    python3 scripts/research/cbb_fvdist_dec02/real_boards.py   # -> real_boards.json
"""
import datetime, gzip, json, os, pickle, sys
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import common as K
import sim as S
import test_a as TA
import cbb_draftday as DD
F = K.F; D = K.D


def draftday_all():
    """(pid, season) -> season-end grade on the draft-day scale (cbb_draftday.main's two maps)"""
    ex, tr, fwd, ft, fin, y, fit = DD.build()
    s = np.array([r['s'] for r in tr])
    for want in (True, False):
        on = fin == want
        for k in range(F.FOLDS):
            te = on & (ft == k); M = DD.calmap(s[on & (ft != k)], y[on & (ft != k)])
            for r, v in zip([r for r, t in zip(tr, te) if t], DD.apply_map(M, s[te])): r['fvx'] = float(v)
        M = DD.calmap(s[on], y[on])
        F_ = [r for r in fwd if r['final'] == want]
        for r, v in zip(F_, DD.apply_map(M, np.array([r['s'] for r in F_]))): r['fvx'] = float(v)
    return {(str(r['pid']), r['year']): r['fvx'] for r in ex}


def main():
    A = K.load()
    R = pickle.load(gzip.open(S.OUT, 'rb')); rows0 = R['rows']
    Mp = F.emap_cal(TA.rows_for(A, rows0), R['pre']['E']); Me = F.emap_cal(TA.rows_for(A, rows0), R['june']['E'])
    dd = draftday_all()
    nc, es = F.nc_espn()
    out = {}
    for lab, j, md in (('12/1', 1, (12, 1)), ('2/1', 5, (2, 1))):
        res = []
        for Y in range(2022, 2027):
            target = datetime.date(Y - 1 if md[0] >= 10 else Y, *md)
            ds = [(abs((datetime.date.fromisoformat(k) - target).days), k) for k in nc[Y] if len(nc[Y][k]) >= 44]
            if not ds or min(ds)[0] > 25: continue
            b = nc[Y][min(ds)[1]]
            ix = np.where(A['y'] == Y)[0]
            has = ~np.isnan(A['e_now'][ix, j]); w = np.where(has, K.blend_w(A['mins'][ix, j], A['new'][ix]), 0.0)
            e = np.where(has, (1 - w) * A['e_pre'][ix] + w * np.nan_to_num(A['e_now'][ix, j]), A['e_pre'][ix])
            cnt = {}
            for nm in A['name'][ix]: cnt[D.norm(nm)] = cnt.get(D.norm(nm), 0) + 1
            lr = np.array([-np.log(b[D.norm(nm)]) if D.norm(nm) in b and cnt[D.norm(nm)] == 1 else np.nan for nm in A['name'][ix]])
            E, _ = K.board_e(e, lr, A['stage']['full'], K.C0['att'])
            mean = lambda g: K.mean_of(g, A['yr'][ix], A['new'][ix], A['pos'][ix])
            h0 = mean((1 - w) * K.gmap(K.FIT['emap']['stage'], E) + w * K.gmap(K.ENDM, E))
            h1 = mean((1 - w) * K.gmap(Mp, E) + w * K.gmap(Me, E))
            end = np.array([dd.get((str(p), Y), np.nan) for p in A['pid'][ix]])
            for k in (10, 25, 60):
                o0 = np.argsort(-h0, kind='stable')[:k]; o1 = np.argsort(-h1, kind='stable')[:k]
                res.append({'season': Y, 'board': min(ds)[1], 'k': k, 'listed': int((~np.isnan(lr)).sum()), 'shipped': round(float(h0[o0].mean()), 2), 'refit': round(float(h1[o1].mean()), 2),
                            'end0': round(float(np.nanmean(end[o0])), 2), 'end1': round(float(np.nanmean(end[o1])), 2)})
        out[lab] = res
        for k in (10, 25, 60):
            rs = [r for r in res if r['k'] == k]
            d0 = [r['shipped'] - r['end0'] for r in rs]; d1 = [r['refit'] - r['end1'] for r in rs]
            print(lab, 'top', k, 'seasons', len(rs), 'shipped', round(np.mean([r['shipped'] for r in rs]), 1), 'season-end', round(np.mean([r['end0'] for r in rs]), 1),
                  'gap', round(np.mean(d0), 2), 't', round(K.tstat(d0), 2), '| refit', round(np.mean([r['refit'] for r in rs]), 1), 'gap', round(np.mean(d1), 2), 't', round(K.tstat(d1), 2))
    json.dump(out, open(os.path.join(HERE, 'real_boards.json'), 'w'), indent=1)


if __name__ == '__main__':
    main()
