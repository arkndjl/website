"""CBS Sports 2027 portal position prices (Dec 31 2026) against the board, and position offsets solved on them, scored
on the other anchors (CSC A4 / non-A4 pay percentiles, On3, reported deals, the ESPN Aug 2026 survey)."""
import math, collections, sys, os, numpy as np
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "nil_nov27"))
import full as F
from full import rows, byT, csc_score, on3, deals, starters, ST
from pos import tweak
from pos2 import err, total
g=lambda lo,hi: math.sqrt(lo*hi)
CBS={'QB':g(2.5e6,5e6),'RB':g(5e5,7.5e5),'WR':g(7e5,1.5e6),'TE':g(5e5,6.5e5),
     'OL':math.exp((2*math.log(g(1e6,1.6e6))+3*math.log(g(7.5e5,1.2e6)))/5),   # 2 tackles, 3 interior
     'EDGE':g(1e6,2e6),'DL':g(8e5,1.5e6),'LB':g(5e5,7e5),'CB':g(6.5e5,9e5),'S':g(5.5e5,7.5e5)}
ESPN={p:math.sqrt(lo*hi) for p,(lo,hi) in F.ESPN.items()}
def med_st(yn):
    o={}
    for p,n in ST.items():
        v=[]
        for (t,div),ps in byT.items():
            if not ps[0]['p4']: continue
            v+=[yn[id(r)] for r in sorted([r for r in ps if r['pos']==p and id(r) in yn], key=lambda r:-r['snaps'])[:n]]
        o[p]=float(np.median(v))
    return o
def vs(yn,A):
    m=med_st(yn); e={p:math.log(m[p]/A[p]) for p in ST}; mu=np.mean(list(e.values()))
    sh={p:round(v-mu,2) for p,v in e.items()}
    return round(float(mu),2), round(float(np.sqrt(np.mean([v**2 for v in sh.values()]))),3), sh
def solve(A,w=1.0,iters=60):
    off={}
    for _ in range(iters):
        mu,_,sh=vs(tweak(off),A)
        for p,v in sh.items(): off[p]=off.get(p,0.0)-.5*v
    return {p:w*v for p,v in off.items()}
def xtweak(off):
    """xNIL: each market (P4 / rest by row tier) keeps its total"""
    out={}; grp=collections.defaultdict(list)
    for r in rows:
        if r['x']: grp[r['p4']].append(r)
    for k,rr in grp.items():
        B=sum(r['x'] for r in rr); w=[r['x']*math.exp(off.get(r['pos'],0.0)) for r in rr]; s=sum(w)
        for r,x in zip(rr,w): out[id(r)]=B*x/s
    return out
def on3e(yn): return np.array([math.log(max(yn[id(r)],1e3)/r['nil']) for r in F.V])
def boot(a,b,n=4000,seed=1):
    rng=np.random.default_rng(seed); ea,eb=on3e(a),on3e(b); N=len(ea); d=[]
    for _ in range(n):
        i=rng.integers(0,N,N); d.append(np.sqrt((eb[i]**2).mean())-np.sqrt((ea[i]**2).mean()))
    d=np.array(d); return round(float(d.mean()),3), round(float(np.quantile(d,.05)),3), round(float(np.quantile(d,.95)),3), round(float((d<0).mean()),3)
def rep(nm,yn):
    print(f'{nm:26s} cscA4 {csc_score(yn,"A4")} cscN {csc_score(yn,"N")} grp {total(err(yn))} on3 {on3(yn)} deals {deals(yn)} espn {vs(yn,ESPN)[:2]} cbs {vs(yn,CBS)[:2]}')
if __name__=='__main__':
    print('CBS mids',{k:round(v/1e3) for k,v in CBS.items()})
    b=tweak({}); x=xtweak({})
    rep('yNIL now',b); print('  cbs shape',vs(b,CBS)[2]); print('  espn shape',vs(b,ESPN)[2])
    print('xNIL now  cbs',vs(x,CBS)); print('          espn',vs(x,ESPN)[:2]); print('          on3',on3(x))
    AV={p:math.sqrt(CBS[p]*ESPN[p]) for p in ST}
    for nm,A in (('CBS',CBS),('CBS+ESPN',AV)):
        for w in (1.0,.5):
            off=solve(A,w); y=tweak(off)
            rep(f'{nm} w{w}',y); print('  off',{k:round(v,2) for k,v in off.items()}); print('  on3 boot (d rmse, 5%, 95%, P better)',boot(b,y))
            xx=xtweak(off); print('  xNIL cbs',vs(xx,CBS)[:2],'on3',on3(xx),'on3 boot',boot(x,xx))
