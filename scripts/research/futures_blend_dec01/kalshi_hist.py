# Copyright (c) 2025-2026 Noah Dengler. All rights reserved. See LICENSE.
"""Daily bid / ask history of settled Kalshi futures events (finished seasons only), for the blend test.
    python3 kalshi_hist.py            # fetches what kalshi_hist.json.gz lacks (about a call a second)
{event: {code: {'name', 'won', 'h': [[day, bid, ask], ...]}}}; asof(ev, day) -> {code: mid of the last day before `day`}.
Public endpoints, read only: /historical/markets and /historical/markets/<ticker>/candlesticks."""
import datetime as dt, gzip, json, os, subprocess, sys, time

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, 'kalshi_hist.json.gz')
K = 'https://api.elections.kalshi.com/trade-api/v2'
EVENTS = ['KXNFLPLAYOFF-26', 'KXNBAPLAYOFF-25', 'KXNBAPLAYOFF-26', 'KXNHL-25', 'KXNHL-26', 'KXNCAAFPLAYOFF-25']


def get(path):
    for k in range(6):
        r = subprocess.run(['curl', '-sS', '--compressed', '-m', '30', '-A', 'arkndjl.net arkboard (odds research)', K + path],
                           capture_output=True, text=True)
        try:
            j = json.loads(r.stdout)
        except ValueError:
            j = {'error': 1}
        if 'error' not in j:
            return j
        time.sleep(2 + 2 * k)
    return {}


def ts(s):
    return int(dt.datetime.fromisoformat(s.replace('Z', '+00:00')).timestamp())


def fetch(ev):
    out, cur = {}, ''
    ms = []
    while True:
        j = get(f'/historical/markets?event_ticker={ev}&limit=1000' + (f'&cursor={cur}' if cur else ''))
        ms += j.get('markets') or []
        cur = j.get('cursor') or ''
        if not cur or not j.get('markets'):
            break
        time.sleep(1.1)
    for m in ms:
        a, b = ts(m['open_time']), ts(m['close_time'])
        h = []
        lo = a
        while lo < b:
            hi = min(b, lo + 300 * 86400)
            j = get(f"/historical/markets/{m['ticker']}/candlesticks?start_ts={lo}&end_ts={hi}&period_interval=1440")
            for c in j.get('candlesticks') or []:
                bid, ask = (c.get('yes_bid') or {}).get('close'), (c.get('yes_ask') or {}).get('close')
                day = dt.datetime.fromtimestamp(c['end_period_ts'], dt.timezone.utc).date().isoformat()
                h.append([day, float(bid) if bid not in (None, '') else None, float(ask) if ask not in (None, '') else None])
            lo = hi
            time.sleep(1.1)
        out[m['ticker'].rsplit('-', 1)[-1]] = {'name': m.get('yes_sub_title'), 'won': m.get('result') == 'yes', 'h': h}
    return out


def load():
    return json.load(gzip.open(OUT, 'rt')) if os.path.exists(OUT) else {}


def asof(ev, day):
    """{code: mid} from the last candle that ended on or before `day` (a candle's end day is the next midnight UTC, so
    it holds only trades before `day`); both sides needed, inside 30 cents, or the edge rule of futures_markets.quote"""
    sys.path.insert(0, os.path.join(HERE, '..', '..'))
    import futures_markets as fm
    out = {}
    for code, m in ev.items():
        last = None
        for d, bid, ask in m['h']:
            if d <= day:
                last = (bid, ask)
        if last:
            q = fm.quote(*last)
            if q:
                out[code] = q[0]
    return out


if __name__ == '__main__':
    D = load()
    for ev in EVENTS:
        if ev in D and D[ev]:
            continue
        D[ev] = fetch(ev)
        print(ev, len(D[ev]), sum(len(m['h']) for m in D[ev].values()), flush=True)
        with gzip.open(OUT, 'wt') as f:
            json.dump(D, f, separators=(',', ':'))
