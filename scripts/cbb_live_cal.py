#!/usr/bin/env python3
# Copyright (c) 2025-2026 Noah Dengler. All rights reserved. See LICENSE.
"""The live College Basketball board's two calibration maps, fit on the board's own arithmetic (data/cbb_live_cal.json).

The board grades a player in four steps: his blended score (preseason and season to date by minutes, cbb_live), the
board stage on today's draft boards (cbb_fit.board_e, with the off-board branch for a player no board lists), a map
from that score to a grade, and the mean of the grade's outcome odds (the headline). The two maps it read were fit on
other arithmetic: the preseason map (cbb_fit.json emap.stage) on simulated boards without the off-board branch (added
Nov 18), the season-end map (data/cbb_end_map.json) on the pure season-end score, where the live board still blends
in the preseason score at season's end. On the 2010-16 boards, every grade with the player's college class held out,
the live headline ran 4.1 to 4.6 FV under what each board's top 25 became on every date from preseason to draft week.

This refits both maps (cbb_fit.emap_cal, unchanged) on the live arithmetic:
    pre   simulated preseason boards (cbb_fit.preseason_sim's draw), the off-board branch on
    end   the blended season-end score on the real June boards at the draft-week spread
The board blends them by each player's minutes weight, as before.

    python3 scripts/cbb_careers_kit.py     # once a container
    python3 scripts/cbb_live_cal.py        # after cbb_fit.py or cbb_live_backtest.py change the model: about 3 min

Tests (scripts/research/cbb_fvdist_dec02/, prereg.md first; Dec 2 2026), squared error on each board's top 300:
  season held out, 2010-16 boards   Dec 1 -4.61 (t -5.76, 7 of 7), Feb 1 -6.21 (t -9.77, 7 of 7), draft week -5.57
                                    (t -12.29, 7 of 7); top-25 bias -4.59 to +0.18 on Dec 1
  forward, 2017-20 boards           Dec 1 -9.58 (t -14.28, 4 of 4), draft week -14.48 (t -10.80, 4 of 4)
  real dated boards 2022-26         the top 10 against their own season-end headline: -5.0 to -1.9 in December,
                                    -5.7 to -1.6 in February; ranks 25-60 in November +2.6 over (retest
                                    cbb_pre_map_real_boards)
"""
import gzip, json, os, pickle, sys, time
HERE = os.path.dirname(os.path.abspath(__file__))
RES = os.path.join(HERE, 'research', 'cbb_fvdist_dec02')
sys.path.insert(0, HERE); sys.path.insert(0, RES)
OUT = os.path.join(HERE, '..', 'data', 'cbb_live_cal.json')


def main():
    import subprocess
    import cbb_data as D
    for f in ('fvdist_rows.pkl.gz', 'fvdist_scored.pkl.gz', 'fvdist_sim.pkl.gz'):   # caches of an earlier model
        p = os.path.join(D.CACHE, f)
        if os.path.exists(p) and '--keep-cache' not in sys.argv: os.remove(p)
    if not os.path.exists(os.path.join(D.CACHE, 'fvdist_rows.pkl.gz')):
        subprocess.run([sys.executable, os.path.join(RES, 'build.py')], check=True)
    import common as K
    import sim as S
    import test_a as TA
    A = K.load()
    S.STAGES = [s for s in S.STAGES if s[0] in ('pre', 'june')]
    R = S.run(A, K.BOARD_Y)
    rows = R['rows']
    pre = K.F.emap_cal(TA.rows_for(A, rows), R['pre']['E']); end = K.F.emap_cal(TA.rows_for(A, rows), R['june']['E'][:1])
    pre['kind'] = 'calibration (simulated preseason boards 2010-16, the live board stage with the off-board branch)'
    end['kind'] = 'calibration (blended season-end score 2010-16, the real June boards at the draft-week spread)'
    test = {}
    for f in ('test_a2.json', 'real_boards2.json', 'measure.json'):
        try: test[f[:-5]] = json.load(open(os.path.join(RES, f)))
        except (OSError, ValueError): pass
    json.dump({'asof': time.strftime('%Y-%m-%d'), 'keep': True, 'boards': f'{K.BOARD_Y[0]}-{K.BOARD_Y[-1]}', 'rows': int(len(rows)), 'pre': pre, 'end': end,
               'fit': {'cbb_fit': K.FIT.get('asof'), 'cbb_live_fit': K.LF.get('asof')}, 'test': test}, open(OUT, 'w'), indent=1)
    print('wrote', os.path.normpath(OUT))
    for k, M in (('pre', pre), ('end', end)): print(k, list(zip(M['e'][-5:], M['g'][-5:])), 'top slope', M['topSlope'])


if __name__ == '__main__':
    main()
