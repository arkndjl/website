"""Kalshi's settled 2026 draft markets (players drafted top 3 / 5 / 10 / round 1): each market and its daily candles
from creation to the draft, cached in scripts/.cache/draft_sources/kalshi (slow on purpose: the API rate-limits)."""
import json, os, time, urllib.request, urllib.error
C = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', '.cache', 'draft_sources', 'kalshi')
API = 'https://api.elections.kalshi.com/trade-api/v2/historical'
def get(u):
    for i in range(8):
        try: return json.load(urllib.request.urlopen(urllib.request.Request(u, headers={'User-Agent': 'Mozilla/5.0'}), timeout=40))
        except urllib.error.HTTPError as e:
            if e.code != 429: raise
            time.sleep(10 * (i + 1))
    raise SystemExit('rate limited')
END = int(time.mktime(time.strptime('2026-04-24', '%Y-%m-%d')))
for ev in ('R1', '10', '5', '3'):
    f = os.path.join(C, f'h_{ev}.json')
    if not os.path.exists(f) or 'markets' not in json.load(open(f)):
        json.dump(get(f'{API}/markets?event_ticker=KXNFLDRAFTTOP-26-{ev}&limit=1000'), open(f, 'w')); time.sleep(3)
    for m in json.load(open(f))['markets']:
        g = os.path.join(C, f'c_{m["ticker"]}.json')
        if os.path.exists(g): continue
        st = int(time.mktime(time.strptime(m['created_time'][:10], '%Y-%m-%d')))
        json.dump(get(f'{API}/markets/{m["ticker"]}/candlesticks?start_ts={st}&end_ts={END}&period_interval=1440'), open(g, 'w'))
        time.sleep(3)
    print(ev, 'done', flush=True)
