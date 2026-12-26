# Copyright (c) 2025-2026 Noah Dengler. All rights reserved. See LICENSE.
"""Family N (prereg.md): does WalterFootball's final NBA mock say more by naming the club?   python3 scripts/research/ext_needs_dec26/nba.py -> nba.json"""
import json, math, os, re, sys
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); R = os.path.dirname(HERE)
for p in (os.path.join(R, 'mocks_dec07'), os.path.join(R, 'nba_trades_nov26'), os.path.dirname(R)): sys.path.insert(0, p)
import common as K, parse as PA, nfl_needs_pub as S, nba_draft_trades as NT
YEARS = [y for y in range(2013, 2027) if y != 2020]
NICK = {'Hawks': 'ATL', 'Celtics': 'BOS', 'Nets': 'BKN', 'Hornets': 'CHA', 'Bobcats': 'CHA', 'Bulls': 'CHI', 'Cavaliers': 'CLE', 'Mavericks': 'DAL', 'Nuggets': 'DEN', 'Pistons': 'DET', 'Warriors': 'GSW',
        'Rockets': 'HOU', 'Pacers': 'IND', 'Clippers': 'LAC', 'Lakers': 'LAL', 'Grizzlies': 'MEM', 'Heat': 'MIA', 'Bucks': 'MIL', 'Timberwolves': 'MIN', 'Pelicans': 'NOP', 'Knicks': 'NYK', 'Thunder': 'OKC',
        'Magic': 'ORL', '76ers': 'PHI', 'Sixers': 'PHI', 'Suns': 'PHX', 'Trail Blazers': 'POR', 'Blazers': 'POR', 'Kings': 'SAC', 'Spurs': 'SAS', 'Raptors': 'TOR', 'Jazz': 'UTA', 'Wizards': 'WAS', 'Bullets': 'WAS'}
FULL = re.compile(r'\[\[(?:[^\]|]*\|)?[^\]]*?(' + '|'.join(NICK) + r')\]\]')


def mock(y):
    out = []
    for l in S.text(S.page(f'nba_{y}.html', f'https://walterfootball.com/nbadraft{y}.php')) + S.text(S.page(f'nba_{y}_1.html', f'https://walterfootball.com/nbadraft{y}_1.php')):
        m = re.match(r'^[A-Z][A-Za-z.0-9 ]*?\b(' + '|'.join(NICK) + r')\b[^:]{0,30}:\s*([^,]{4,40}),\s*(?:PG|SG|SF|PF|C|G|F)\b', l)
        if m and S.norm(m[2]) not in [n for n, _ in out]: out.append((S.norm(m[2]), NICK[m[1]]))
    return out[:30]


def real(y):
    """[(pick, club, player)] of round 1"""
    t = open(os.path.join(PA.C, f'w{y}.txt'), encoding='utf-8').read(); out = {}
    for row in re.split(r'\n\|-', t):
        c = [x.strip() for x in re.split(r'\n[!|]\s*|\|\|', '\n' + row)]; c = [re.sub(r'^[^\[\]{}|]*\|\s*(?!\|)', '', x) if '=' in x.split('|')[0] else x for x in c if x]
        n = [int(x) for x in c[:4] if re.fullmatch(r'\d{1,2}', x)]
        if len(n) < 2 or n[0] != 1: continue
        r = '\n'.join(c); m = re.search(r'\{\{\s*[Ss]ort\s*name\s*\|([^|}]+)\|([^|}]+)', r); nm = f'{m[1]} {m[2]}' if m else None
        if not nm: m = re.search(r'\[\[(?:[^\]|]*\|)?([^\]]+)\]\]', r); nm = m and m[1]
        club = FULL.search(r)
        if nm and club: out[n[1]] = (NICK[club[1]], S.norm(nm))
    return [(p, *out[p]) for p in sorted(out) if p <= 30]


if __name__ == '__main__':
    NT.fetch(); Z, info = [], {}
    for y in YEARS:
        M, D = mock(y), real(y); left = {n: (i + 1, t) for i, (n, t) in enumerate(M)}; k = 0
        for pk, club, nm in D:
            if nm in left and len(left) > 1:
                L = list(left); Z.append((y, np.array([[-math.log(left[n][0]), -abs(math.log(left[n][0] / pk)), float(left[n][1] == club)] for n in L]), L.index(nm))); k += left[nm][1] == club
            left.pop(nm, None)
        info[y] = (len(M), len(D), sum(1 for z in Z if z[0] == y), k)
    print(info); g, grp, w = [], [], []
    for y in YEARS:
        tr = lambda c: [(X[:, c], i) for u, X, i in Z if u != y]; te = lambda c: [(X[:, c], i) for u, X, i in Z if u == y]
        b1, b0 = K.clogit(tr([0, 1, 2]), 3), K.clogit(tr([0, 1]), 2); d = K.cll(te([0, 1, 2]), b1) - K.cll(te([0, 1]), b0); g += list(d); grp += [y] * len(d); w.append(b1[2])
    r = K.paired(g, grp); r['w'] = round(float(np.mean(w)), 3); r['n'] = len(g); r['years'] = info; print(r); json.dump(r, open(os.path.join(HERE, 'nba.json'), 'w'), indent=1)
