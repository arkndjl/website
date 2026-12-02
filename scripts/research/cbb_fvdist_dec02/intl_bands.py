#!/usr/bin/env python3
"""Added after the registered tests (Noah, Dec 2: internationals look undergraded beside the regraded college boards).
The international draft-day grade (cbb_draftday.intl_rows, each player's fold held out, 2009-20 classes) against what
he became, by June board rank, and D-I players leaving school at the same ranks. Printed, nothing fit.

    python3 scripts/research/cbb_fvdist_dec02/intl_bands.py
"""
import sys,json,gzip,numpy as np
import os
sys.path.insert(0,os.path.join(os.path.dirname(os.path.abspath(__file__)),'..','..'))
import cbb_draftday as DD, cbb_fit as F
R=json.load(gzip.open(DD.INTL))['rows']; print(len(R), R[0].keys())
tr=[r for r in R if r['oof']]
e=np.array([r['e'] for r in tr]); y=np.array([r['y'] for r in tr],float); fo=np.array([F.fold_of(r['pid']) for r in tr]); jn=np.array([r['june'] for r in tr]); yr=np.array([r['year'] for r in tr])
b_of=lambda m: float(((e[m]-20)*(y[m]-20)).sum()/((e[m]-20)**2).sum())
g=np.array([20+b_of(fo!=k)*(ei-20) for ei,k in zip(e,fo)]).clip(20,80)
print('years',yr.min(),yr.max(),'b',round(b_of(np.ones(len(tr),bool)),3))
t=lambda v:np.mean(v)/(np.std(v,ddof=1)/np.sqrt(len(v))) if len(v)>2 else float('nan')
for lo,hi in ((1,5),(6,14),(15,30),(31,60),(61,999)):
    m=(jn>=lo)&(jn<=hi); d=y[m]-g[m]
    print(f'june {lo}-{hi}: n {m.sum()} graded {g[m].mean():.1f} became {y[m].mean():.1f} resid {d.mean():+.1f} t {t(d):+.2f}  raw E {e[m].mean():.1f}')
o=np.argsort(-g)
for k in (10,25,50):
    d=y[o[:k]]-g[o[:k]]; print('top',k,'by grade: graded',g[o[:k]].mean().round(1),'became',y[o[:k]].mean().round(1),'t',round(t(d),2))
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
import common as K
A=K.load(); out=np.array([np.nan if v is None else float(v) for v in A['out']])
m=(A['y']<=2020)&(A['y']>=2010)&np.array(A['final'],bool)&~np.isnan(A['lr_june'])&~np.isnan(out)
jr=np.exp(-A['lr_june'][m]); yy=out[m]
for lo,hi in ((1,5),(6,14),(15,30),(31,60)):
    q=(jr>=lo)&(jr<=hi); print('college, June rank',lo,hi,'n',int(q.sum()),'became',yy[q].mean().round(1))
