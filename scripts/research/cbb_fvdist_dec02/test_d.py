#!/usr/bin/env python3
"""Test D (prereg.md): the recruit boards' top five. The 2009-16 classes' top five became 51.0 against about 45 graded;
does the gap hold on the classes the fit never saw (2017-21, shipped drivers, fit on 2009-16)? D1 (a top-five term in
the value part) is tried only if it does (mean residual of the forward top five t >= 2).

    python3 scripts/research/cbb_fvdist_dec02/test_d.py   # -> test_d.json  (offline: scripts/data/cbb_recruit_hist.json.gz)
"""
import json, os, sys
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', '..')); sys.path.insert(0, HERE)
sys.argv.append('--offline')
import cbb_recruit_fit as RF
from common import tstat

FWD = [2017, 2018, 2019, 2020, 2021]


def main():
    H = RF.history(); smap = RF.slug_map(H); teams = H['teams']
    rows = [r for r in H['recruits'] if r['cls'] in RF.TRAIN + FWD]
    for r in rows: r['ts'] = float(r['rfv'] - 20)
    cls = np.array([r['cls'] for r in rows]); ts = np.array([r['ts'] for r in rows]); tr = np.isin(cls, RF.TRAIN)
    Ftr, ref = RF.frame([r for r, t in zip(rows, tr) if t], smap, teams)
    Ffw, _ = RF.frame([r for r, t in zip(rows, tr) if not t], smap, teams, ref=ref)
    cp, cv_ = ['lrk', 'old'], ['lrk']
    M = RF.Hurdle(cp, cv_).fit(Ftr, ts[tr])
    out = {}
    # held out by class on the training classes, forward on the rest
    _, _, Ecv = RF.cv(Ftr, ts[tr], cls[tr], cp, cv_, RF.TRAIN)
    Efw = M.ets(Ffw)
    for lab, E, y, c, years in (('2009-16 classes, class held out', Ecv, ts[tr], cls[tr], RF.TRAIN), ('2017-21 classes, forward', Efw, ts[~tr], cls[~tr], FWD)):
        res = {}
        for lo, hi in ((0, 5), (5, 10), (10, 25)):
            d = []; per = []
            for Y in years:
                m = np.where(c == Y)[0]; o = m[np.argsort(-E[m], kind='stable')][lo:hi]
                d += list(y[o] - E[o]); per.append(float((y[o] - E[o]).mean()))
            res[f'{lo + 1}-{hi}'] = {'given': round(float(20 + np.mean([E[m[np.argsort(-E[m], kind="stable")][lo:hi]].mean() for m in (np.where(c == Y)[0] for Y in years)])), 1),
                                    'gap': round(float(np.mean(d)), 2), 'tPlayers': round(tstat(d), 2), 'tClasses': round(tstat(per), 2), 'classesOver': int(sum(p > 0 for p in per)), 'of': len(per), 'n': len(d)}
        out[lab] = res
        print(lab); [print('  rank', k, v) for k, v in res.items()]
    json.dump(out, open(os.path.join(HERE, 'test_d.json'), 'w'), indent=1)


if __name__ == '__main__':
    main()
