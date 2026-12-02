#!/usr/bin/env python3
"""Test A, second part: (1) A1b, added after the measure table (not in the first registration): the board's own two-map
form kept, both maps refit on the live arithmetic (the preseason map on simulated preseason boards with the off-board
branch, the season-end map on the blended season-end score), blended by each player's minutes weight as now;
(2) the forward boards 2017-20 on the six-season outcome, maps fit on all of 2010-16.

    python3 scripts/research/cbb_fvdist_dec02/test_a2.py   # -> test_a2.json
"""
import gzip, json, os, pickle, sys
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import common as K
import sim as S
import test_a as TA
F = K.F


def main():
    A = K.load()
    R = pickle.load(gzip.open(S.OUT, 'rb')); RF = pickle.load(gzip.open(S.OUT.replace('sim.', 'sim_fwd.'), 'rb'))
    rows = R['rows']; yr = A['y'][rows]; out = {'A1b two maps refit': {}, 'A1b vs A1': {}, 'forward': {}}
    A1 = pickle.load(gzip.open(os.path.join(K.D.CACHE, 'fvdist_a1.pkl.gz'), 'rb'))
    # season-held-out pre and end maps
    gp = {n: np.zeros_like(R[n]['E']) for n in TA.NAMES}; ge = {n: np.zeros_like(R[n]['E']) for n in TA.NAMES}
    for Y in K.BOARD_Y:
        tr = np.where(yr != Y)[0]; te = np.where(yr == Y)[0]
        Mp = F.emap_cal(TA.rows_for(A, rows[tr]), R['pre']['E'][:, tr]); Me = F.emap_cal(TA.rows_for(A, rows[tr]), R['june']['E'][:, tr])
        for n in TA.NAMES: gp[n][:, te] = K.gmap(Mp, R[n]['E'][:, te]); ge[n][:, te] = K.gmap(Me, R[n]['E'][:, te])
    for n in TA.NAMES:
        g = (1 - R[n]['w']) * gp[n] + R[n]['w'] * ge[n]
        h = np.array([K.mean_of(g[s], A['yr'][rows], A['new'][rows], A['pos'][rows]) for s in range(g.shape[0])])
        out['A1b two maps refit'][n] = TA.gate(A, R, n, h)
        out['A1b vs A1'][n] = TA.gate(A, R, n, h, base=A1[n])
        print(n, 'A1b vs shipped', out['A1b two maps refit'][n]); print(n, 'A1b vs A1     ', out['A1b vs A1'][n])
    # forward: maps fit on every 2010-16 board
    fr = RF['rows']
    Mp = F.emap_cal(TA.rows_for(A, rows), R['pre']['E']); Me = F.emap_cal(TA.rows_for(A, rows), R['june']['E'])
    for n in TA.NAMES:
        Md = F.emap_cal(TA.rows_for(A, rows), R[n]['E'])
        mean = lambda g: np.array([K.mean_of(g[s], A['yr'][fr], A['new'][fr], A['pos'][fr]) for s in range(g.shape[0])])
        h1 = mean(K.gmap(Md, RF[n]['E'])); h1b = mean((1 - RF[n]['w']) * K.gmap(Mp, RF[n]['E']) + RF[n]['w'] * K.gmap(Me, RF[n]['E']))
        out['forward'][n] = {'A1': TA.gate(A, RF, n, h1, key='outh', years=K.FWD_Y), 'A1b': TA.gate(A, RF, n, h1b, key='outh', years=K.FWD_Y)}
        print('forward', n, out['forward'][n])
    json.dump(out, open(os.path.join(HERE, 'test_a2.json'), 'w'), indent=1)


if __name__ == '__main__':
    main()
