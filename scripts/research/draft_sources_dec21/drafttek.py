# Copyright (c) 2025-2026 Noah Dengler. All rights reserved. See LICENSE.
"""DraftTek as an eleventh consensus board (prereg.md, test 1). Run pull.sh and espn_pull.py first, then
python3 scripts/research/draft_sources_dec21/drafttek.py -> scripts/research/draft_sources_dec21/drafttek.json"""
import csv, glob, html, json, math, os, re, sys, random
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))
sys.path.insert(0, os.path.join(ROOT, 'scripts'))
import names
C = os.path.join(ROOT, 'scripts', '.cache', 'draft_sources')
DRAFT_DAY = {2020: '2020-04-23', 2021: '2021-04-29', 2022: '2022-04-28', 2023: '2023-04-27', 2024: '2024-04-25', 2025: '2025-04-24', 2026: '2026-04-23'}
UNDRAFTED, AV_THROUGH = 290, 2025
K = names.key

def drafttek(D):
    out, seen = [], set()
    for f in sorted(glob.glob(os.path.join(C, f'dt_{D}_*.html'))):
        s = re.sub(r'<!--.*?-->', '', open(f, encoding='latin1').read(), flags=re.S)
        for tr in re.findall(r'<tr[^>]*>(.*?)</tr>', s, re.S):
            td = [html.unescape(re.sub('<[^>]+>', '', t)).strip() for t in re.findall(r'<td[^>]*>(.*?)</td>', tr, re.S)]
            if len(td) >= 8 and td[0].isdigit() and int(td[0]) not in seen:
                seen.add(int(td[0])); out.append((int(td[0]), td[2], td[4]))
    return out

def pff(D):
    best = None
    for f in glob.glob(os.path.join(C, f'pff_{D}_*.json')):
        try: d = json.load(open(f))
        except Exception: continue
        if d.get('players') and d.get('last_updated_at', '9')[:10] < DRAFT_DAY[D] and (not best or d['last_updated_at'] > best['last_updated_at']): best = d
    return [(p['pff_rank'], p['name'], p.get('position')) for p in (best or {}).get('players', []) if p.get('pff_rank')], (best or {}).get('last_updated_at', '')[:10]

def espn(D):
    rows = json.load(open(os.path.join(C, f'espn_{D}.json')))
    return [(int(r['at']['overall']), r['n'], r['pos']) for r in rows if r['at'].get('overall')], {K(r['n']): r['pick'] for r in rows if r['pick']}

picks = {}
for r in csv.DictReader(open(os.path.join(C, 'draft_picks.csv'))):
    y = int(r['season'])
    if y >= 2020: picks[(y, K(r['pfr_player_name']))] = (int(r['pick']), float(r['w_av'] or 0))

def median(xs):
    a = sorted(xs); m = len(a) // 2
    return a[m] if len(a) % 2 else (a[m - 1] + a[m]) / 2

def consensus(boards, players):
    """the live rule: median of the boards, a board's depth + 10 for a player it leaves off"""
    depth = {b: max(v.values()) for b, v in boards.items()}
    return {p: median([boards[b].get(p, depth[b] + 10) for b in boards]) for p in players}

def spear(a, b):
    ra = np.argsort(np.argsort(a)).astype(float); rb = np.argsort(np.argsort(b)).astype(float)
    return float(np.corrcoef(ra, rb)[0, 1])

def paired(g):
    g = np.array(g); se = g.std(ddof=1) / math.sqrt(len(g))
    return dict(mean=round(float(g.mean()), 4), t=round(float(g.mean() / se), 2) if se > 0 else None, won=f'{int((g > 0).sum())}/{len(g)}')

def main():
    res = {'drafts': {}, 'boards': {}}
    gp, ga = [], []
    single = {b: {'lnpick': [], 'av': []} for b in ('pff', 'espn', 'drafttek')}
    for D in sorted(DRAFT_DAY):
        dt = drafttek(D); pf, pdate = pff(D); es, epick = espn(D)
        boards = {'pff': {}, 'espn': {}, 'drafttek': {}}
        for b, rows in (('pff', pf), ('espn', es), ('drafttek', dt)):
            for rk, n, _ in rows: boards[b].setdefault(K(n), rk)
        uni = set(boards['pff']) | set(boards['espn'])
        def outcome(p):
            pk, av = picks.get((D, p), (epick.get(p), 0.0))
            return math.log(pk or UNDRAFTED), av / max(1, AV_THROUGH - D + 1)
        P = sorted(uni); Y = np.array([outcome(p) for p in P])
        base = consensus({b: boards[b] for b in ('pff', 'espn')}, P); full = consensus(boards, P)
        b0, b1 = np.array([base[p] for p in P]), np.array([full[p] for p in P])
        s0, s1 = spear(b0, Y[:, 0]), spear(b1, Y[:, 0])
        row = dict(n=len(P), pffDate=pdate, depth={b: len(v) for b, v in boards.items()}, lnpick=[round(s0, 4), round(s1, 4)])
        gp.append(s1 - s0)
        for b in single:
            v = np.array([boards[b].get(p, max(boards[b].values()) + 10) for p in P])
            single[b]['lnpick'].append(spear(v, Y[:, 0]))
        if D <= 2023:
            a0, a1 = -spear(b0, Y[:, 1]), -spear(b1, Y[:, 1])
            row['av'] = [round(a0, 4), round(a1, 4)]; ga.append(a1 - a0)
            for b in single: single[b]['av'].append(-spear(np.array([boards[b].get(p, max(boards[b].values()) + 10) for p in P]), Y[:, 1]))
        # drafted players DraftTek ranks that neither PFF nor ESPN does
        row['dtOnlyDrafted'] = sum(1 for p in set(boards['drafttek']) - uni if (D, p) in picks)
        row['drafted'] = sum(1 for (y, _) in picks if y == D)
        res['drafts'][D] = row
        print(D, row)
    random.seed(1)
    boot = lambda g: round(sum(np.mean(random.choices(g, k=len(g))) > 0 for _ in range(4000)) / 4000, 3)
    res['lnpick'] = {**paired(gp), 'boot': boot(gp)}
    res['av'] = {**paired(ga), 'boot': boot(ga)}
    res['boards'] = {b: {k: round(float(np.mean(v)), 4) for k, v in d.items()} for b, d in single.items()}
    res['pass'] = bool(res['lnpick']['t'] is not None and res['lnpick']['t'] >= 2 and res['av']['t'] is not None and res['av']['t'] > -1)
    print(json.dumps({k: res[k] for k in ('lnpick', 'av', 'boards', 'pass')}, indent=1))
    json.dump(res, open(os.path.join(HERE, 'drafttek.json'), 'w'), indent=1)


if __name__ == '__main__':
    main()
