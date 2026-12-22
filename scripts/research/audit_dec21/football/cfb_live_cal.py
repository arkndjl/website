"""Retest live_cal_cross_sport, the CFB part: the headline the live board shows (the grade at its mean outcome, then the
headline scale) against what each season's top 10, 25 and 100 became, seasons whose players have all reached a mature draft.
  python3 scripts/research/audit_dec21/football/cfb_live_cal.py    # writes live_cal.json; reads no season past 2021"""
import json, os, sys
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(os.path.join(HERE, '..', '..', '..', '..'))
sys.path.insert(0, os.path.join(ROOT, 'scripts', 'research', 'fv_audit_dec07', 'cfb_players')); sys.path.insert(0, os.path.join(ROOT, 'scripts'))
from calib import load
import fv_scale
R = [dict(r, head=fv_scale.fv_of('cfb', r['fvx'])) for r in load() if r['s'] <= 2021]
out = {}
for nm, ys in (('all 2014-21', range(2014, 2022)), ('PFN era 2019-21', range(2019, 2022)), ('box era 2014-18', range(2014, 2019))):
    for lo, hi in ((0, 10), (10, 25), (0, 25), (25, 100), (0, 100), (0, 300)):
        g = []
        for y in ys:
            S = sorted((r for r in R if r['s'] == y), key=lambda r: -r['head'])[lo:hi]
            g.append((np.mean([r['head'] for r in S]), np.mean([r['out'] for r in S])))
        g = np.array(g); d = g[:, 1] - g[:, 0]
        out[f'{nm} | {lo + 1}-{hi}'] = dict(seasons=len(d), given=round(g[:, 0].mean(), 1), became=round(g[:, 1].mean(), 1), gap=round(d.mean(), 1),
                                            t=round(d.mean() / (d.std(ddof=1) / len(d) ** .5), 2), bySeason=d.round(1).tolist())
json.dump(out, open(os.path.join(HERE, 'live_cal.json'), 'w'), indent=1)
for k, v in out.items(): print(k, v)
