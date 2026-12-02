#!/usr/bin/env python3
"""Added after the registered tests (Noah, Dec 2): a past season's last board (scripts/cbb_past_end.py) against its
preseason model board (static/data/cbb-past.json), squared error on what players became, top 100 of either board.
  2010-16, class held out      -77.8 (t -12.19, 7 of 7); the top 30 became 47.1 against 40.6
  2017-20, six-season outcome  -84.4 (t -17.91, 4 of 4); 47.3 against 42.2

    python3 scripts/research/cbb_fvdist_dec02/past_end.py
"""
import sys,json,numpy as np
import os
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
import common as K, sim as S
A=K.load(); C=json.load(open('data/cbb_live_cal.json')); Mp,Me=C['pre'],C['end']; M=K.FIT['emap']['model']
def end_board(Y):
    ix=np.where(A['y']==Y)[0]
    wf=K.blend_w(A['full_n'][ix],A['new'][ix]); ef=(1-wf)*A['e_pre'][ix]+wf*A['e_full'][ix]
    fk=A['fold'][ix]; E=np.zeros(len(ix))
    for f in set(fk):
        m=fk==f; E[m]=K.board_e(ef[m],A['lr_june'][ix][m],A['stage'][f if f>=0 else 'full'],S.ATT_JUNE)[0]
    return ix,K.mean_of((1-wf)*K.gmap(Mp,E)+wf*K.gmap(Me,E),A['yr'][ix],A['new'][ix],A['pos'][ix])
ix,h=end_board(2026); o=np.argsort(-h)[:30]
hp=K.mean_of(K.gmap(M,A['e_pre'][ix]),A['yr'][ix],A['new'][ix],A['pos'][ix]); rp={j:k+1 for k,j in enumerate(np.argsort(-hp))}
for k,i in enumerate(o,1): print(k,A['name'][ix[i]],round(h[i],1),A['pos'][ix[i]],A['yr'][ix[i]],'pick',A['pick'][ix[i]] if A['draft'][ix[i]]==2026 else '-', 'pre rk',rp[i],round(hp[i],1))
# accuracy vs outcome: season-end vs preseason board, 2010-16 and fwd
t=lambda v:np.mean(v)/(np.std(v,ddof=1)/np.sqrt(len(v)))
for yrs,key in ((K.BOARD_Y,'out'),(K.FWD_Y,'outh')):
    d=[];r1=[]
    for Y in yrs:
        ix,h=end_board(Y); hp=K.mean_of(K.gmap(M,A['e_pre'][ix]),A['yr'][ix],A['new'][ix],A['pos'][ix])
        y=A[key][ix].astype(float); ok=~np.isnan(y)
        u=np.array(sorted(set(np.argsort(-np.where(ok,h,-99))[:100])|set(np.argsort(-np.where(ok,hp,-99))[:100])))
        d.append(np.mean((y[u]-h[u])**2)-np.mean((y[u]-hp[u])**2))
        r1.append((np.mean(y[np.argsort(-np.where(ok,hp,-99))[:30]]),np.mean(y[np.argsort(-np.where(ok,h,-99))[:30]])))
    print(key,'dMSE end vs pre',np.round(np.mean(d),2),'t',round(t(d),2),'wins',sum(x<0 for x in d),len(d),'top30 became pre/end',np.round(np.mean(r1,0),1))
