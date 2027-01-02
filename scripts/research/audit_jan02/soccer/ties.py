"""Ties on points in every final table ESPN holds: which first tiebreak the table used (prereg.md, part 2)."""
import sys,json,urllib.request
import os; sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), *['..'] * 3))
import numpy as np, soccer_data as D, soccer_games as G
from concurrent.futures import ThreadPoolExecutor
H=D.load(G.HIST)
from collections import defaultdict
by=defaultdict(list)
for r in H: by[(r['lg'],D.season_of(r['day'],r['lg']))].append(r)
lgs=[l for l in G.REL if l!='usa.1']; print(lgs)
def off(a):
    lg,S=a
    try: d=json.load(urllib.request.urlopen(f'https://site.api.espn.com/apis/v2/sports/soccer/{lg}/standings?season={S-(0 if lg in D.CAL else 1)}',timeout=20))
    except Exception as e: return a,None
    es=[e for g in (d.get('children') or []) for e in g['standings']['entries']]
    st=lambda e:{s['name']:s.get('value') for s in e['stats']}
    return a,[(e['team']['id'],int(st(e).get('rank') or 0),st(e).get('points'),st(e).get('gamesPlayed')) for e in es]
ask=[(l,S) for l in lgs for S in range(2012,2027)]
T=dict(ThreadPoolExecutor(12).map(off,ask))
for l in lgs:
    ng=nh=n=0;seas=0
    for S in range(2012,2027):
        o=T.get((l,S)); rs=[r for r in by.get((l,S),[]) if r.get('hs') is not None]
        if not o or len({x[0] for x in o})!=len(o) : continue
        rk={x[0]:x[1] for x in o};P={x[0]:x[2] for x in o}
        gd=defaultdict(int);gf=defaultdict(int);res=[]
        for r in rs:
            h,a=str(r['h']),str(r['a']); 
            gd[h]+=r['hs']-r['as'];gd[a]-=r['hs']-r['as'];gf[h]+=r['hs'];gf[a]+=r['as'];res.append((h,a,r['hs'],r['as']))
        if not set(rk)<=set(gd): continue
        seas+=1
        g=defaultdict(list)
        for t in rk: g[P[t]].append(t)
        for ts in g.values():
            if len(ts)!=2: continue
            x,y=ts; 
            hp=sum((3 if (hs>a_)==(h==x) else 0) if hs!=a_ else 1 for h,a,hs,a_ in res if {h,a}=={x,y}); hq=sum((3 if (hs>a_)==(h==y) else 0) if hs!=a_ else 1 for h,a,hs,a_ in res if {h,a}=={x,y})
            hd=sum((hs-a_)*(1 if h==x else -1) for h,a,hs,a_ in res if {h,a}=={x,y})
            k1=(hp-hq,hd,gd[x]-gd[y],gf[x]-gf[y]);k2=(gd[x]-gd[y],gf[x]-gf[y])
            f=lambda k:next((v for v in k if v),0)
            if f(k1)*f(k2)>=0: continue       # both rules agree
            n+=1; u=rk[x]<rk[y]; nh+=(f(k1)>0)==u; ng+=(f(k2)>0)==u
    print(l,'seasons',seas,'pairs where rules differ',n,'h2h right',nh,'gd right',ng)

a=b=n=0
for y in range(2012,2027):
    d=json.load(urllib.request.urlopen(f'https://site.api.espn.com/apis/v2/sports/soccer/usa.1/standings?season={y}',timeout=20))
    for g in d['children']:
        es=[({s['name']:s.get('value') for s in e['stats']},e['team']['abbreviation']) for e in g['standings']['entries']]
        for i,(x,p) in enumerate(es):
            for z,q in es[i+1:]:
                if x['points']!=z['points']: continue
                f=lambda *k: next(((x[c]-z[c])>0 for c in k if x[c]!=z[c]),None)
                w=f('wins','pointDifferential','pointsFor');gd=f('pointDifferential','pointsFor')
                if w is None or w==gd: continue
                n+=1;u=x['rank']<z['rank'];a+=w==u;b+=gd==u
print('mls differ',n,'wins right',a,'gd right',b)
