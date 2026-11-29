#!/usr/bin/env python3
# Copyright (c) 2025-2026 Noah Dengler. All rights reserved. See LICENSE.
"""Pro team builder verdicts for players 34 and over (Nov 29, the Ravens extending Calais Campbell at 40): the read in use
against calling every 34-and-over player Let walk / Trade, on the same walk-forward rows and truth as replace.py.

    python3 scripts/research/pro_builder_nov28/old_ages.py

Tried on the same rows and failed overall too: an age term inside each age group (NFL .591 to .591, NBA .679 to .671) and a
walk-forward logistic calibration of the read with an age 32+ term (NFL .590 to .588, NBA .673 to .649 t -3.17)."""
import sys
import os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import replace as R
from collections import defaultdict
for lg in ('nfl','nba','nhl'):
    R.LINE='moved' if lg!='nba' else 'new'
    rows,last=R.rows_of(lg); years=sorted({r['s'] for r in rows}); first=years[5]
    LT,PT=R.lines(rows)
    for A in (34,):
        H={'raw':[],'neg':[]}; by=defaultdict(lambda:{'raw':[],'neg':[]}); pos=[0,0]; tp=0;n=0
        for y in years:
            if y<first: continue
            tr=[r for r in rows if r['s']+3<=y]; te=[r for r in rows if r['s']==y and r['age']>=A]
            if not te or len(tr)<200: continue
            L,Lp=R.lines(tr); W,xp=R.proj(tr)
            for r in te:
                rep=R.pred(L.get(r['pos'],Lp),[1,r['c']]); t=r['sum3']>=R.pred(LT.get(r['pos'],PT),[1,r['c']])
                p=R.pred(W[r['b']],xp(r))>=rep
                n+=1; tp+=t
                for m,v in (('raw',p),('neg',False)):
                    h=1.0 if v==t else 0.0; H[m].append(h); by[y][m].append(h)
        d=[a-b for a,b in zip(H['neg'],H['raw'])]
        won=sum(1 for y in by if sum(by[y]['neg'])>sum(by[y]['raw']))
        print(lg,A,'n',n,'beat line',round(tp/n,3),'acc raw',round(sum(H['raw'])/n,3),'all-neg',round(sum(H['neg'])/n,3),'t',round(R.tstat(d),2),f'{won}/{len(by)}')
