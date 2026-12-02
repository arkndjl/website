#!/usr/bin/env python3
"""The live board's headline on simulated in-season boards (prereg.md rows): for each date, draw and season, every
player's blended score, the board stage on a simulated draft board, the two maps and the mean. Cached for the tests.

    python3 scripts/research/cbb_fvdist_dec02/sim.py    # -> scripts/.cache/cbb/fvdist_sim.pkl.gz, and the measure table
"""
import gzip, json, os, pickle, sys
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common as K
import cbb_boards as CB

OUT = os.path.join(K.D.CACHE, 'fvdist_sim.pkl.gz')
SIMS = 5
STAGES = [('pre', None, (11, 5)), ('12/1', 1, (12, 1)), ('1/1', 3, (1, 1)), ('2/1', 5, (2, 1)), ('3/1', 7, (3, 1)), ('june', 'full', None)]
ATT_JUNE = CB.att_at(json.load(open(CB.ATT))['fit'], 3)


def run(A, years, sims=SIMS, seed=7, shift=None, att_by=None):
    """{stage: {'E','grade','head','w','lr' (sims x rows), 'e' (rows)}} for the rows of `years`.
    shift(stage, ix, e, lr_now) -> added to the June -ln rank forecast (test B); att_by: {stage: att} (test B3)"""
    rng = np.random.default_rng(seed)
    rows = np.where(np.isin(A['y'], years))[0]
    res = {'rows': rows}
    for name, j, md in STAGES:
        if j is None: w = np.zeros(len(rows)); e = A['e_pre'][rows].copy()
        elif j == 'full':
            w = K.blend_w(A['full_n'][rows], A['new'][rows]); e = (1 - w) * A['e_pre'][rows] + w * A['e_full'][rows]
        else:
            has = ~np.isnan(A['e_now'][rows, j]); w = np.where(has, K.blend_w(A['mins'][rows, j], A['new'][rows]), 0.0)
            e = np.where(has, (1 - w) * A['e_pre'][rows] + w * np.nan_to_num(A['e_now'][rows, j]), A['e_pre'][rows])
        att = (att_by or {}).get(name) or (ATT_JUNE if name == 'june' else K.C0['att'])
        pairs = None if name == 'june' else K.nc_pairs(md)
        E = np.zeros((sims, len(rows))); LR = np.full((sims, len(rows)), np.nan); P = np.zeros((sims, len(rows), 4))
        for s in range(sims if name != 'june' else 1):
            for y in years:
                m = np.where(A['y'][rows] == y)[0]; ix = rows[m]
                lr = A['lr_june'][ix] if name == 'june' else K.sim_board(rng, e[m], A['lr_june'][ix], pairs[0], pairs[1], pairs[2])
                LR[s, m] = lr
                sh = shift(name, ix, e[m], lr) if shift else None
                for fk in set(A['fold'][ix]):
                    f = A['fold'][ix] == fk
                    E[s, m[f]], P[s, m[f]] = K.board_e(e[m][f], lr[f], A['stage'][fk if fk >= 0 else 'full'], att, m_shift=sh[f] if sh is not None else None)
        if name == 'june': E[1:], LR[1:], P[1:] = E[0], LR[0], P[0]
        g_pre = K.gmap(K.FIT['emap']['stage'], E); g_end = K.gmap(K.ENDM, E)
        grade = (1 - w) * g_pre + w * g_end
        head = np.array([K.mean_of(grade[s], A['yr'][rows], A['new'][rows], A['pos'][rows]) for s in range(sims)])
        res[name] = {'e': e, 'w': w, 'E': E, 'lr': LR, 'grade': grade, 'g_pre': g_pre, 'g_end': g_end, 'head': head, 'P': P}
    return res


def measure(A, R, key='out'):
    rows = R['rows']; y = A[key][rows].astype(float); yr = A['y'][rows]
    print(f"{'stage':6s} {'top10':>13s} {'top25':>13s} {'top3':>13s} {'slope300':>8s} {'mse300':>7s} {'sd top60':>8s} {'50+':>5s} {'55+':>5s} {'60+':>5s} {'max':>5s}")
    out = {}
    for name, _, _ in STAGES:
        H = R[name]['head']; t = {3: [], 10: [], 25: []}; sl, mse, sd, c50, c55, c60, mx = [], [], [], [], [], [], []
        for s in range(H.shape[0]):
            for Y in sorted(set(yr)):
                m = np.where((yr == Y) & ~np.isnan(y))[0]; o = m[np.argsort(-H[s, m], kind='stable')]
                for k in t: t[k].append((H[s, o[:k]].mean(), y[o[:k]].mean()))
                o3 = o[:300]; sl.append(np.polyfit(H[s, o3], y[o3], 1)[0]); mse.append(((H[s, o3] - y[o3]) ** 2).mean()); sd.append(H[s, o[:60]].std())
                c50.append((H[s, m] >= 50).sum()); c55.append((H[s, m] >= 55).sum()); c60.append((H[s, m] >= 60).sum()); mx.append(H[s, m].max())
        f = lambda v: f'{np.mean([a for a, b in v]):5.1f} / {np.mean([b for a, b in v]):5.1f}'
        print(f'{name:6s} {f(t[10]):>13s} {f(t[25]):>13s} {f(t[3]):>13s} {np.mean(sl):8.3f} {np.mean(mse):7.1f} {np.mean(sd):8.2f} {np.mean(c50):5.1f} {np.mean(c55):5.1f} {np.mean(c60):5.1f} {np.mean(mx):5.1f}')
        out[name] = {'top3': [round(float(np.mean([a for a, b in t[3]])), 2), round(float(np.mean([b for a, b in t[3]])), 2)],
                     'top10': [round(float(np.mean([a for a, b in t[10]])), 2), round(float(np.mean([b for a, b in t[10]])), 2)],
                     'top25': [round(float(np.mean([a for a, b in t[25]])), 2), round(float(np.mean([b for a, b in t[25]])), 2)],
                     'slope300': round(float(np.mean(sl)), 3), 'mse300': round(float(np.mean(mse)), 2), 'sdTop60': round(float(np.mean(sd)), 2),
                     'n50': round(float(np.mean(c50)), 2), 'n55': round(float(np.mean(c55)), 2), 'n60': round(float(np.mean(c60)), 2), 'max': round(float(np.mean(mx)), 2)}
    return out


if __name__ == '__main__':
    A = K.load()
    R = run(A, K.BOARD_Y)
    pickle.dump(R, gzip.open(OUT, 'wb'))
    print('headline given / became, 2010-16 boards (class held out)')
    m = measure(A, R)
    yy = A['out'][R['rows']].astype(float); yr = A['y'][R['rows']]
    print('realized per board: 50+', np.mean([(yy[yr == Y] >= 50).sum() for Y in K.BOARD_Y]), '55+', np.mean([(yy[yr == Y] >= 55).sum() for Y in K.BOARD_Y]),
          '60+', np.mean([(yy[yr == Y] >= 60).sum() for Y in K.BOARD_Y]), '40+', np.mean([(yy[yr == Y] >= 40).sum() for Y in K.BOARD_Y]))
    RF = run(A, K.FWD_Y)
    pickle.dump(RF, gzip.open(OUT.replace('sim.', 'sim_fwd.'), 'wb'))
    print('forward 2017-20 boards, six-season outcome')
    mf = measure(A, RF, 'outh')
    json.dump({'boards': m, 'forward': mf}, open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'measure.json'), 'w'), indent=1)
