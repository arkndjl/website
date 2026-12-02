#!/usr/bin/env python3
"""Added after the registered tests (Noah, Dec 2: last season's board put returning centers over the top freshmen).
The preseason model board (no draft boards) by group: outcome minus headline for newcomers and returners by position.
2010-16 (class held out) shows no gap; the 2017-20 boards, graded forward, do: returning centers -4.1 FV against the
board's mean miss, newcomer guards +1.9 (top 100, shrunk by 20 rows). Offsets by group, walk forward:
  2017-20, season held out   squared error top 100 -4.2 (t -2.06, 4 of 4), top 30 -12.3 (t -4.70)
  2021-26 boards on that June's draft, offsets from 2017-20
                             lottery AUC .833 to .854 (t 2.72, 6 of 6), first-round picks in the top 30 11.7 to 12.5
                             (t 2.71), first-round AUC .803 to .804 (t .20), rank correlation with the pick over the
                             top 300 .311 to .290 (t -2.36, 0 of 6)
Mixed, so nothing ships: retest cbb_pre_group_drift (a refit of the preseason models with the 2017-20 boards in the
training rows, on the six-season outcome).

    python3 scripts/research/cbb_fvdist_dec02/pos_class.py
"""
import sys,json,numpy as np
import os
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
import common as K
A=K.load(); M=K.FIT['emap']['model']
pos=np.array(A['pos']); new=np.array(A['new']).astype(bool)
grp=np.array([('N' if n else 'R')+p for n,p in zip(new,pos)])
G=sorted(set(grp))
H={}
for Y in range(2010,2027):
    ix=np.where(A['y']==Y)[0]
    H[Y]=(ix,K.mean_of(K.gmap(M,A['e_pre'][ix]),A['yr'][ix],A['new'][ix],A['pos'][ix]))
def offsets(years,key,top=100,k=20):
    r={g:[] for g in G}; allr=[]
    for Y in years:
        ix,h=H[Y]; ok=~np.isnan(A[key][ix].astype(float)); o=[i for i in np.argsort(-h) if ok[i]][:top]
        for i in o: r[grp[ix[i]]].append(A[key][ix[i]]-h[i]); allr.append(A[key][ix[i]]-h[i])
    mu=np.mean(allr)
    return {g:(np.sum(np.array(v)-mu))/(len(v)+k) for g,v in r.items()}
print('offsets fit on 2017-20 fwd top100:',{g:round(v,2) for g,v in offsets(K.FWD_Y,'outh').items()})
print('offsets on 2010-16:',{g:round(v,2) for g,v in offsets(K.BOARD_Y,'out').items()})
# LOSO within 2017-20 on outh, top 100 by base headline
d=[];d30=[]
for Y in K.FWD_Y:
    off=offsets([y for y in K.FWD_Y if y!=Y],'outh')
    ix,h=H[Y]; ok=~np.isnan(A['outh'][ix].astype(float)); o=np.array([i for i in np.argsort(-h) if ok[i]][:300])
    y=A['outh'][ix[o]].astype(float); h0=h[o]; h1=h0+np.array([off[g] for g in grp[ix[o]]])
    c=np.mean(y-h0)  # level removed for both
    e0=(y-h0-c)**2; e1=(y-h1-np.mean(y-h1))**2
    d.append(np.mean(e1[:100]-e0[:100])); d30.append(np.mean(e1[:30]-e0[:30]))
t=lambda v:np.mean(v)/(np.std(v,ddof=1)/np.sqrt(len(v)))
print('LOSO 2017-20 dMSE top100',np.round(d,2),'t',round(t(d),2),'top30',np.round(d30,2),'t',round(t(d30),2))
# forward 2021-26: draft outcome
off=offsets(K.FWD_Y,'outh')
class st:
    @staticmethod
    def rankdata(a):
        a=np.asarray(a,float); o=np.argsort(a,kind='stable'); r=np.empty(len(a)); r[o]=np.arange(1,len(a)+1)
        for v in np.unique(a):
            m=a==v
            if m.sum()>1: r[m]=r[m].mean()
        return r
    @staticmethod
    def spearmanr(a,b): return (np.corrcoef(st.rankdata(a),st.rankdata(b))[0,1],0)
res=[]
for Y in range(2021,2027):
    ix,h=H[Y]; o=np.argsort(-h)[:300]; j=ix[o]
    dr=np.array([A['draft'][q]==Y for q in j]); pk=np.array([A['pick'][q] if (A['draft'][q]==Y and A['pick'][q]) else np.nan for q in j],float)
    val=np.where(dr&~np.isnan(pk),-np.log(np.nan_to_num(pk,nan=61)),-np.log(90.))
    h0=h[o]; h1=h0+np.array([off[g] for g in grp[j]])
    fr=dr&(pk<=30); lot=dr&(pk<=14)
    def auc(s,yb):
        r=st.rankdata(s); n1=yb.sum(); n0=len(yb)-n1; return (r[yb].sum()-n1*(n1+1)/2)/(n1*n0)
    res.append((Y,st.spearmanr(h0,val)[0],st.spearmanr(h1,val)[0],auc(h0,fr),auc(h1,fr),auc(h0,lot),auc(h1,lot),
       sum(fr[np.argsort(-h0)[:30]]),sum(fr[np.argsort(-h1)[:30]])))
    print(Y,*[round(float(x),3) for x in res[-1][1:]])
R=np.array([r[1:] for r in res],float)
for a,b,n in ((0,1,'spearman'),(2,3,'auc R1'),(4,5,'auc lottery'),(6,7,'R1 in top30')):
    dd=R[:,b]-R[:,a]; print(n,'mean',round(R[:,a].mean(),3),'->',round(R[:,b].mean(),3),'t',round(t(dd),2),'wins',int((dd>0).sum()),'/6')
