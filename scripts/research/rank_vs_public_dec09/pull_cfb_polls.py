#!/usr/bin/env python3
"""AP, Coaches and CFP rankings by week (ESPN core API), 2015-2025, for cfb.py."""
import os
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', '.cache', 'vs_public', 'cfb'); os.makedirs(OUT, exist_ok=True)
import json, subprocess, time, os
from concurrent.futures import ThreadPoolExecutor
B='https://sports.core.api.espn.com/v2/sports/football/leagues/college-football/seasons/{s}/types/{t}/weeks/{w}/rankings'
def get(u):
    for i in range(4):
        r=subprocess.run(['curl','-s','-m','40','-A','Mozilla/5.0',u.replace('http://','https://')],capture_output=True)
        try: return json.loads(r.stdout)
        except Exception: time.sleep(1+i)
    return {}
def week(a):
    s,t,w=a; out=[]
    d=get(B.format(s=s,t=t,w=w))
    for it in d.get('items',[]):
        r=get(it['$ref'])
        nm=(r.get('shortName') or r.get('name') or ''); ty=r.get('type')
        tid=lambda x: x['team']['$ref'].split('/teams/')[1].split('?')[0]
        out.append({'S':s,'t':t,'w':w,'name':nm,'type':ty,'date':r.get('date'),'lastUpdated':r.get('lastUpdated'),
                    'ranks':[[tid(x),x.get('current'),x.get('points')] for x in r.get('ranks',[])],
                    'others':[[tid(x),x.get('points')] for x in r.get('others',[])]})
    return out
jobs=[(s,t,w) for s in range(2015,2026) for t,ws in ((2,range(1,17)),(3,[1])) for w in ws]
with ThreadPoolExecutor(8) as ex: res=[x for L in ex.map(week,jobs) for x in L]
os.makedirs('/home/user/website/scripts/.cache/vs_public/cfb',exist_ok=True)
json.dump(res,open(os.path.join(OUT, 'polls.json'), 'w'))
import collections
print(len(res), collections.Counter((x['type'],x['name']) for x in res).most_common(12))
print([ (x['S'],x['w'],x['type'],x['date'],x['lastUpdated'],len(x['ranks']),len(x['others'])) for x in res if x['S'] in (2015,2024) and x['w'] in (1,2,10)][:14])
