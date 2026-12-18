#!/usr/bin/env python3
# Copyright (c) 2025-2026 Noah Dengler. All rights reserved. See LICENSE.
"""NBA pARKPM round 6 (Nov 30 2026): the projection rebuilt (nba_xpm.py pxpm(): weights, shrink, role mean, aging as shipped)
on the board's team-adjusted numbers in place of the box blend, for defense alone and for both sides. Test and gate of
round5.py: next season's team offense, defense and net rating over nine pairs, P(better than live) >= .9, and the
player error against next season's ARKPM (250+ minutes). python3 scripts/research/dxpm_nov30/round6.py -> round6.json"""
import os
import sys, json, numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import round5 as R5
R=R5.R; R2=R5.R2; X=R.X
res = {}
rng = np.random.default_rng(0); pk = [rng.choice(R.TEAMPAIRS, len(R.TEAMPAIRS)) for _ in range(2000)]
def proj(n, dkey='dxpm', okey='oxpm'):
    P=R.S[n]['p']; out={}; g=R.S[n]['g']; cv=R.CV[n]
    for i,p in P.items():
        m=p['mp']; lm=np.log(1+m*82/max(g,1)/100); rows=[(X.PXPM_W[0],p)]
        for j,w in ((1,X.PXPM_W[1]),(2,X.PXPM_W[2])):
            q=R.S.get(n-j,{'p':{}})['p'].get(i)
            if q: rows.append((w,q))
        v=[]
        for side,key in (('o',okey),('d',dkey)):
            a,b=X.PXPM_MU[side]; num,den=X.PXPM_K*(a+b*lm),X.PXPM_K
            for w,q in rows:
                x=q.get(key) if q.get(key) is not None else q[key[-4:]]
                num+=w*q['mp']*x; den+=w*q['mp']
            v.append(num/den)
        ag=X.PXPM_AGE*cv(p['age']+1) if cv and p.get('age') else 0.0
        out[i]=(v[0]+ag*.75, v[1]+ag*.25)
    return out
def rmse(V, tk):
    rw=sum(([(V[n][pid], q[tk], q['mp']) for pid,q in R.S[n+1]['p'].items() if q['mp']>=250 and pid in V[n] and q.get(tk) is not None] for n in R.PLPAIRS), [])
    a=np.array(rw); return float(np.sqrt(np.average((a[:,0]-a[:,1])**2, weights=a[:,2])))
A={n: proj(n) for n in R.PLPAIRS}; B={n: proj(n,'tdxpm') for n in R.PLPAIRS}; C={n: proj(n,'tdxpm','toxpm') for n in R.PLPAIRS}
for name,V in (('live',A),('d',B),('both',C)):
    for sd,f in (('o',lambda v:v[0]),('d',lambda v:v[1]),('net',lambda v:v[0]+v[1])):
        Q={n: R5.rows({i:f(v) for i,v in V[n].items()}, n, sd) for n in R.TEAMPAIRS}; L={n: R5.rows({i:f(v) for i,v in A[n].items()}, n, sd) for n in R.TEAMPAIRS}
        res.setdefault(name, {})[sd] = R2.verdict(Q,L,pk); print(name, sd, res[name][sd])
    N={n:{i:v[0]+v[1] for i,v in V[n].items()} for n in V}
    res[name]['rmse'] = {'board': round(rmse(N,'txpm'),4), 'blend': round(rmse(N,'xpm'),4)}; print('   player rmse', res[name]['rmse'])
json.dump(res, open(os.path.join(HERE, 'round6.json'), 'w'), indent=1)
