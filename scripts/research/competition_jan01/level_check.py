#!/usr/bin/env python3
"""Same-season check: does summed PFN production leave a level gap in team SRS? (P4 vs G5 residual, schedule term)
    python3 scripts/research/competition_jan01/level_check.py"""
import importlib.util,sys,numpy as np
from collections import defaultdict
sys.argv=['x']
sp=importlib.util.spec_from_file_location('o',__import__('os').path.join(__import__('os').path.dirname(__import__('os').path.abspath(__file__)),'ovr.py'));o=importlib.util.module_from_spec(sp);sp.loader.exec_module(o)
c=o.c;P4={'SEC','Big Ten','Big 12','ACC','Pac-12'}
for y in range(2019,2026):
    by=defaultdict(float)
    for pid,r in c.R[y].items():
        if r['pos'] in c.P7: by[r['tid']]+=c.v(r['pos'],r['z'])*r['e']
    ts=[t for t in by if t in o.SRS[y]]
    x=np.array([by[t] for t in ts]);s=np.array([o.SRS[y][t] for t in ts]);sc=np.array([o.sched(t,y,y) or 0 for t in ts])
    p4=np.array([o.CONF[y].get(t) in P4 for t in ts])
    X=np.c_[np.ones(len(ts)),x];b=np.linalg.lstsq(X,s,rcond=None)[0];res=s-X@b
    X2=np.c_[X,sc];b2=np.linalg.lstsq(X2,s,rcond=None)[0]
    r2=lambda X:1-np.var(s-X@np.linalg.lstsq(X,s,rcond=None)[0])/np.var(s)
    print(y,len(ts),'resid P4 %.1f G5 %.1f'%(res[p4].mean(),res[~p4].mean()),'R2 rate %.3f +sched %.3f +P4 %.3f'%(r2(X),r2(X2),r2(np.c_[X,p4])),'sched coef %.2f'%b2[2])
