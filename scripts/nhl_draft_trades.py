#!/usr/bin/env python3
# Copyright (c) 2025-2026 Noah Dengler. All rights reserved. See LICENSE.
"""Draft-day trades for the hockey mock (hockey_mock.py): which picks change hands, held out by draft, 2008-26.

    python3 scripts/nhl_draft_trades.py     # fetch (cached) Wikipedia draft pages, parse, backtest, write data/nhl_trade_fit.json

The NBA mock's Trade% (scripts/nba_draft_trades.py) carried to hockey (scripts/research/mocks_dec07/prereg.md, family H).
Source: each "20XX NHL entry draft" Wikipedia page: the selections tables of rounds one and two (a pick's holder and
the chain it came through, "from A via B") and the dated trade notes under each round, newest trade first. A pick was
traded on a draft day when one of its notes carries a draft-day date; its holder before the draft is the team that
gave it up in the earliest of those trades.

Trade%: P(the pick changes hands on a draft day), logit on ln(pick), ln(pick)^2, round 2 and ln(picks its holder has
in the two rounds); leave-one-draft-out log loss against the slot alone (ln pick, round 2) and a flat rate. It ships
(`ship`) when it beats the flat rate at t <= -2 by draft and in more than half of the drafts. Rerun after each draft.
"""
import collections, datetime as dt, json, math, os, re, subprocess, sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
C = os.path.join(ROOT, 'scripts', '.cache', 'nhl_trades')
OUT = os.path.join(ROOT, 'data', 'nhl_trade_fit.json')
YEARS = range(2008, 2027)
KEYS = ['lnpick', 'ln2', 'r2', 'npk']
MONTH = {m: i for i, m in enumerate(['January', 'February', 'March', 'April', 'May', 'June', 'July', 'August', 'September', 'October', 'November', 'December'], 1)}
NICK = r'\s+(Maple Leafs|Red Wings|Blue Jackets|Golden Knights|Hockey Club|Mammoth|[A-Z][a-z]+)$'
SHORT = {'New York Islanders': 'NY Islanders', 'New York Rangers': 'NY Rangers'}


def fetch():
    os.makedirs(C, exist_ok=True)
    for y in YEARS:
        p = os.path.join(C, f'w{y}.txt')
        if os.path.exists(p) and os.path.getsize(p) > 20000:
            continue
        subprocess.run(['curl', '-s', '-m', '60', '-A', 'arkndjl.net research script', '-o', p,
                        f'https://en.wikipedia.org/w/index.php?title={y}_NHL_entry_draft&action=raw'], check=False)


def short(full):
    """'[[Arizona Coyotes|Phoenix Coyotes]]' or 'San Jose Sharks' -> the short name the notes use ('Phoenix', 'San Jose')"""
    s = re.sub(r'\[\[(?:[^\]|]*\|)?([^\]]*)\]\]', r'\1', full).strip()
    if s in SHORT:
        return SHORT[s]
    return re.sub(NICK, '', s).strip()


def draft_days(txt, y):
    m = re.search(r'\|\s*date\s*=\s*([A-Z][a-z]+)\s+(\d+)\s*(?:[–-]\s*(\d+))?,?\s*(\d{4})', txt) or \
        re.search(r'held on ([A-Z][a-z]+)\s+(\d+)\s*(?:[–-]\s*(\d+))?,\s*(\d{4})', txt)
    if not m:
        return set()
    mo, d1, d2, yr = MONTH[m.group(1)], int(m.group(2)), int(m.group(3) or m.group(2)), int(m.group(4))
    return {dt.date(yr, mo, d) for d in range(d1, d2 + 1)}


def dates_in(line):
    out = []
    for m in re.finditer(r'trade on ([A-Z][a-z]+) (\d+), (\d{4})', line):
        if m.group(1) in MONTH:
            out.append(dt.date(int(m.group(3)), MONTH[m.group(1)], int(m.group(2))))
    return out


def parse(y):
    """rounds one and two: [{y, pick, round, team (final holder), pre (holder before the draft), traded}]"""
    txt = open(os.path.join(C, f'w{y}.txt'), encoding='utf-8').read()
    days = draft_days(txt, y)
    out = []
    secs = re.split(r'\n===\s*Round (one|two|three)\s*===\n', txt)
    for i in range(1, len(secs) - 1, 2):
        rd = {'one': 1, 'two': 2}.get(secs[i])
        if not rd:
            continue
        body = secs[i + 1]
        body = re.split(r'\n==[^=]', body)[0]
        notes, cur = [], None
        for ln in body.split('\n'):
            if ln.startswith('#:') or ln.startswith('#*') or ln.startswith('##'):
                if cur is not None:
                    cur.append(ln)
            elif ln.startswith('#'):
                cur = [ln]; notes.append(cur)
        for row in re.split(r'\n\|-', body):
            m = re.search(r'\n[!|]\s*(?:scope="row"\s*\|\s*)?(\d+)\s*\n', row + '\n')
            if not m:
                continue
            cells = [c for c in row.split('\n') if c.startswith('|') and not re.fullmatch(r'\|\s*\d+\s*', c)]
            tc = next((c for c in cells if re.search(r'\(from |Sharks|Bruins|Kings|Flyers|Jets|Wild|Stars|Ducks|Blues|Devils|Oilers|Flames|Canucks|Sabres|Senators|'
                                                     r'Canadiens|Maple Leafs|Red Wings|Blackhawks|Predators|Avalanche|Coyotes|Lightning|Panthers|Hurricanes|'
                                                     r'Capitals|Penguins|Islanders|Rangers|Blue Jackets|Thrashers|Golden Knights|Kraken|Utah', c)
                       and 'flagicon' not in c and '(' not in c.split('(from')[0][-3:]), None)
            if tc is None or len(cells) < 3:
                continue
            tc = cells[2] if len(cells) >= 4 else tc
            pick = int(m.group(1))
            cell = re.sub(r'<ref.*?(/>|</ref>)', '', tc[1:]).strip()
            fm = re.search(r'\(from (.*?)\)', cell)
            sup = re.search(r'<sup>\s*(\d+)\s*</sup>', cell)
            team = short(re.split(r'\s*\(from', re.sub(r'<sup>.*', '', cell))[0])
            pre, traded = team, False
            if fm:
                chain = [x.strip() for x in re.split(r'\s+via\s+|,\s*|\s+and\s+', re.sub(r'\[\[(?:[^\]|]*\|)?([^\]]*)\]\]', r'\1', fm.group(1))) if x.strip()] + [team]
                L = notes[int(sup.group(1)) - 1] if sup and int(sup.group(1)) <= len(notes) else []
                hit = [j for j, ln in enumerate(L) if any(d in days for d in dates_in(ln))]
                if hit:
                    traded = True
                    j = max(hit)                       # the earliest draft-day trade (notes run newest first)
                    k = len(chain) - 2 - j
                    pre = chain[k] if len(L) == len(chain) - 1 and 0 <= k < len(chain) else chain[-2]
            out.append({'y': y, 'pick': pick, 'round': rd, 'team': team, 'pre': pre, 'traded': traded})
    return out


def feats(pick, rnd, held):
    lp = math.log(pick)
    return {'lnpick': lp, 'ln2': lp * lp, 'r2': float(rnd == 2), 'npk': math.log(max(held, 1))}


def trade_p(fit, pick, rnd, held):
    f = feats(pick, rnd, held)
    z = fit['b'][0] + sum(b * f[k] for b, k in zip(fit['b'][1:], fit['keys']))
    return 1 / (1 + math.exp(-z))


def logit_fit(X, y, ridge=1e-3):
    import numpy as np
    b = np.zeros(X.shape[1])
    for _ in range(60):
        p = 1 / (1 + np.exp(-(X @ b)))
        g = X.T @ (y - p) - ridge * b
        H = (X * (p * (1 - p))[:, None]).T @ X + ridge * np.eye(len(b))
        s = np.linalg.solve(H, g); b += s
        if np.abs(s).max() < 1e-9:
            break
    return b


def main():
    import numpy as np
    fetch()
    P = []
    for y in YEARS:
        L = parse(y)
        held = collections.Counter(p['pre'] for p in L)
        for p in L:
            p['f'] = feats(p['pick'], p['round'], held[p['pre']])
        P += L
    per = collections.Counter(p['y'] for p in P); tr = collections.Counter(p['y'] for p in P if p['traded'])
    print('picks a draft', dict(per)); print('traded a draft', dict(tr))
    ys = sorted(per)
    Y = np.array([float(p['traded']) for p in P]); yr = np.array([p['y'] for p in P])
    mk = lambda keys: np.array([[1.0] + [p['f'][k] for k in keys] for p in P])
    ll = {}
    for name, keys in [('flat', []), ('slot', ['lnpick', 'r2']), ('full', KEYS)]:
        X = mk(keys); v = np.zeros(len(P))
        for y in ys:
            b = logit_fit(X[yr != y], Y[yr != y])
            p = np.clip(1 / (1 + np.exp(-(X[yr == y] @ b))), 1e-9, 1 - 1e-9)
            v[yr == y] = -(Y[yr == y] * np.log(p) + (1 - Y[yr == y]) * np.log(1 - p))
        ll[name] = v

    def ct(a, b):       # clustered by draft: t of mean(a - b)
        d = a - b; e = np.array([(d[yr == y] - d.mean()).sum() for y in ys])
        return float(d.mean() / (math.sqrt(len(ys) / (len(ys) - 1) * (e ** 2).sum()) / len(d)))
    won = lambda a, b: int(sum(a[yr == y].mean() < b[yr == y].mean() for y in ys))
    b = logit_fit(mk(KEYS), Y)
    cal = {}
    for rd in (1, 2):
        sel = np.array([p['round'] == rd for p in P])
        cal[f'R{rd}'] = {'actual': round(float(Y[sel].sum() / len(ys)), 2)}
    tF, tS = ct(ll['full'], ll['flat']), ct(ll['full'], ll['slot'])
    tSF = ct(ll['slot'], ll['flat'])
    out = {'asof': dt.date.today().isoformat(), 'drafts': [ys[0], ys[-1]], 'picks': len(P), 'traded': int(Y.sum()), 'rate': round(float(Y.mean()), 3),
           'keys': KEYS, 'b': [round(float(x), 4) for x in b],
           'held': {'ll': round(float(ll['full'].mean()), 4), 'llSlot': round(float(ll['slot'].mean()), 4), 'llFlat': round(float(ll['flat'].mean()), 4),
                    'tSlot': round(tS, 2), 'tFlat': round(tF, 2), 'tSlotFlat': round(tSF, 2), 'wonSlot': won(ll['full'], ll['slot']), 'wonFlat': won(ll['full'], ll['flat']), 'of': len(ys)},
           'perRound': cal}
    out['ship'] = bool(tF <= -2 and out['held']['wonFlat'] > len(ys) / 2)
    print(json.dumps(out, indent=1))
    json.dump(out, open(OUT, 'w'), indent=1)


if __name__ == '__main__':
    main()
