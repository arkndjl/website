#!/usr/bin/env python3
"""ESPN's NFL FPI by week, each run with its own date (core API powerindex), 2015-2025, for nfl.py."""
import os
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', '.cache', 'vs_public', 'nfl'); os.makedirs(OUT, exist_ok=True)
import json, subprocess, sys, time
from concurrent.futures import ThreadPoolExecutor
U='https://sports.core.api.espn.com/v2/sports/football/leagues/nfl/seasons/{s}/types/{t}/weeks/{w}/powerindex?limit=40'
def one(a):
    s,t,w=a
    for i in range(3):
        r=subprocess.run(['curl','-s','-m','40','-A','Mozilla/5.0',U.format(s=s,t=t,w=w)],capture_output=True)
        try:
            d=json.loads(r.stdout); break
        except Exception: d=None; time.sleep(1+i)
    out={}
    key=None; lu=None
    for it in (d or {}).get('items',[]):
        tid=it['team']['$ref'].split('/teams/')[1].split('?')[0]
        v=[x['value'] for x in it.get('predictives',[]) if x['name']=='fpi']
        if v: out[tid]=v[0]; key=it.get('runDateTimeKey'); lu=it.get('lastUpdated')
    return (s,t,w,key,lu,out)
jobs=[(s,t,w) for s in range(2015,2026) for t,ws in ((1,[1]),(2,range(1,19)),(3,range(1,5))) for w in ws]
with ThreadPoolExecutor(8) as ex: res=list(ex.map(one,jobs))
json.dump([r for r in res if r[5]],open(os.path.join(OUT, 'fpi_weeks.json'), 'w'))
for r in res:
    if r[1]!=2 or r[2] in (1,2,10,18): print(r[:5],len(r[5]))
