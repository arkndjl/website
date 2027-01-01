#!/usr/bin/env python3
"""Opponent strength game by game (prereg.md, round 2): for each player-season, what his opponents allowed (offense) or
gained (defense) in his position's stat over their other games, z'd across FBS teams, averaged over his games by volume.
    python3 scripts/research/competition_jan01/difficulty.py  -> scripts/.cache/cfb/opp_difficulty.json"""
import glob, json, os, re, sys, unicodedata
from collections import defaultdict
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(os.path.join(HERE, '..', '..', '..'))
sys.path.insert(0, os.path.join(ROOT, 'scripts'))
import names  # noqa: E402
BOX = os.path.join(ROOT, 'scripts', '.cache', 'cfb', 'boxall'); AV = os.path.join(ROOT, 'scripts', '.cache', 'av')


def nm(s):   # cfb_fv_refit.mjs nm()
    s = unicodedata.normalize('NFKD', (s or '').lower()); s = re.sub(r'[^a-z ]', '', s)
    s = re.sub(r'\b(jr|sr|ii|iii|iv|v)\b', '', s); return re.sub(r'\s+', ' ', s).strip()


def school(s):   # cfb_fv_refit.mjs school()
    s = re.sub(r'\bstate\b', 'st', nm(s), count=1); s = re.sub(r'\buniversity\b|\bof\b', '', s)
    return re.sub(r'\s+', ' ', s).strip().split(' ')[0]


TEAMZ = {}
FAM = ('pass', 'rush', 'rec', 'sack', 'ypp')


def season(y):
    G = [g for g in json.load(open(os.path.join(AV, f'games{y}.json'))) if g['done']]
    cnt = defaultdict(int); tname = {}
    for g in G:
        for t, n in ((g['home'], g['homeName']), (g['away'], g['awayName'])): cnt[t] += 1; tname[t] = n
    fbs = {t for t, k in cnt.items() if k >= (3 if y == 2020 else 5)}
    B = {}
    for g in G:
        f = os.path.join(BOX, f"{g['id']}.json")
        if os.path.exists(f): B[g['id']] = (g, json.load(open(f))['teams'])
    # per game, per offense team: pass yds, att, rush yds, car, sacks taken (sacks by the other side's defenders)
    gl = defaultdict(dict)      # gl[team][gid] = offense line in that game
    for gid, (g, T) in B.items():
        for off, de in ((g['home'], g['away']), (g['away'], g['home'])):
            P, D = T.get(off, {}), T.get(de, {})
            py = sum(p.get('passing', {}).get('YDS', 0) for p in P.values()); pa = sum(p.get('passing', {}).get('att', 0) for p in P.values())
            ry = sum(p.get('rushing', {}).get('YDS', 0) for p in P.values()); rc = sum(p.get('rushing', {}).get('CAR', 0) for p in P.values())
            sk = sum(p.get('defensive', {}).get('SACKS', 0) for p in D.values())
            gl[off][gid] = np.array([py, pa, ry, rc, sk], float)
    tot = {t: sum(v.values()) for t, v in gl.items()}
    # allowance of team O (as a defence) = what its opponents did against it; as an offence = what it did
    against = defaultdict(dict)
    for gid, (g, T) in B.items():
        against[g['home']][gid] = gl[g['away']].get(gid); against[g['away']][gid] = gl[g['home']].get(gid)
    atot = {t: sum(x for x in v.values() if x is not None) for t, v in against.items()}

    def rates(a):   # pass ypa, rush ypc, sack rate, yards per play
        py, pa, ry, rc, sk = a
        return np.array([py / max(pa, 1), ry / max(rc, 1), sk / max(pa + sk, 1), (py + ry) / max(pa + rc, 1)])
    full_def = {t: rates(atot[t]) for t in fbs if t in atot}; full_off = {t: rates(tot[t]) for t in fbs if t in tot}
    md, sd_ = np.mean(list(full_def.values()), 0), np.std(list(full_def.values()), 0)
    mo, so = np.mean(list(full_off.values()), 0), np.std(list(full_off.values()), 0)
    out = {}
    for gid, (g, T) in B.items():
        for me, op in ((g['home'], g['away']), (g['away'], g['home'])):
            if op not in fbs or op not in atot or me not in T: continue
            ga = against[op].get(gid); go = gl[op].get(gid)
            zd = (rates(atot[op] - (ga if ga is not None else 0)) - md) / sd_      # what op's defence allowed elsewhere
            zo = (rates(tot[op] - (go if go is not None else 0)) - mo) / so        # what op's offence did elsewhere
            x = {'pass': -zd[0], 'rush': -zd[1], 'rec': -zd[0], 'sack': -zo[2], 'ypp': zo[3]}
            for aid, p in T[me].items():
                w = {'pass': p.get('passing', {}).get('att', 0), 'rush': p.get('rushing', {}).get('CAR', 0), 'rec': p.get('receiving', {}).get('REC', 0)}
                if 'defensive' in p: w['sack'] = w['ypp'] = p['defensive'].get('TOT', 0) + 1
                o = out.setdefault((me, aid), {'n': p['n'], 'tid': me, 'team': tname.get(me, ''), **{f: [0.0, 0.0] for f in FAM}})
                for f in FAM:
                    if w.get(f): o[f][0] += w[f] * x[f]; o[f][1] += w[f]
    tz = {t: {'pass': -float(((full_def[t] - md) / sd_)[0]), 'rush': -float(((full_def[t] - md) / sd_)[1]), 'rec': -float(((full_def[t] - md) / sd_)[0]),
              'sack': -float(((full_off[t] - mo) / so)[2]), 'ypp': float(((full_off[t] - mo) / so)[3])} for t in fbs if t in full_def and t in full_off}
    TEAMZ[y] = tz
    rows = []
    for (tid, aid), o in out.items():
        rows.append({'y': y, 'tid': tid, 'aid': aid, 'n': o['n'], 'team': o['team'],
                     **{f: (round(o[f][0] / o[f][1], 4), o[f][1]) for f in FAM if o[f][1] > 0}})
    return rows


if __name__ == '__main__':
    allr = []
    for y in range(2017, 2026):
        r = season(y); allr += r; print(y, len(r))
    refit, ovr, dup = {}, {}, set()
    for r in allr:
        k1 = f"{r['y']}|{nm(r['n'])}|{school(r['team'])}"; k2 = f"{r['y']}|{r['tid']}|{names.key(r['n'])}"
        for D, k in ((refit, k1), (ovr, k2)):
            if k in D: dup.add(k)
            D[k] = {f: r[f] for f in FAM if f in r}
    for k in dup: refit.pop(k, None); ovr.pop(k, None)
    json.dump({'refit': refit, 'ovr': ovr, 'teamz': TEAMZ}, open(os.path.join(ROOT, 'scripts', '.cache', 'cfb', 'opp_difficulty.json'), 'w'))
    print('players', len(refit), 'dropped dup keys', len(dup))
