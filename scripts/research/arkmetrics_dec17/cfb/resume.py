#!/usr/bin/env python3
"""C1 (prereg.md): which one number describes a CFB team's season the way the committee reads it.

    python3 scripts/research/arkmetrics_dec17/cfb/resume.py     -> res_resume.json   (~1 min, repo files only)
Rows and the Plackett-Luce fit are scripts/cfb_cfp.py's own (CFP releases 2017-25, fit 2017-21, held 2022-25). Each
candidate is a one-input model; the score is the held-out log likelihood of each season's final release. Nothing from
2026 is read (cfb_cfp.py's seasons stop at 2025)."""
import json, math, os, sys
from collections import Counter, defaultdict
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(os.path.join(HERE, '..', '..', '..', '..'))
sys.path.insert(0, os.path.join(ROOT, 'scripts'))
import cfb_cfp as C   # noqa: E402

CAP, RIDGE = 35.0, 2.0     # the season-only rating: ridge SRS on capped margins, as the Nov 24 export


def srs(games, fbs, D):
    """season-only rating from results before D: every team that played (FCS too), home field its own column"""
    G = [g for g in games if C.pday(g['startDate']) < D]
    teams = sorted({str(g['homeId']) for g in G} | {str(g['awayId']) for g in G}); ix = {t: i for i, t in enumerate(teams)}
    n = len(teams); A = np.zeros((n + 1, n + 1)); b = np.zeros(n + 1)
    for g in G:
        h, a = ix[str(g['homeId'])], ix[str(g['awayId'])]
        z = np.zeros(n + 1); z[h] = 1; z[a] = -1; z[n] = 0 if g['neutralSite'] else 1
        m = max(-CAP, min(CAP, g['homePoints'] - g['awayPoints']))
        A += np.outer(z, z); b += z * m
    A[np.arange(n), np.arange(n)] += RIDGE; A[n, n] += 1e-6
    x = np.linalg.solve(A, b)
    mu = float(np.mean([x[ix[t]] for t in teams if t in fbs]))
    return {t: float(x[ix[t]] - mu) for t in teams}


def wab_split(games, rating, fbs, bub, fcs_r, D, half):
    """WAB on the odd or the even games of each team's schedule (reliability)"""
    seen = Counter(); out = Counter()
    for g in sorted(games, key=lambda g: g['startDate']):
        if C.pday(g['startDate']) >= D: continue
        h, a = str(g['homeId']), str(g['awayId']); hw = 1.0 if g['homePoints'] > g['awayPoints'] else 0.0
        hfa = 0 if g['neutralSite'] else 2.5
        for t, o, won, site in ((h, a, hw, hfa), (a, h, 1 - hw, -hfa)):
            if t not in fbs: continue
            seen[t] += 1
            if seen[t] % 2 != half: continue
            ro = rating.get(o, fcs_r if o not in fbs else 0.0)
            out[t] += won - C.phi((bub - ro + site) / C.GSD)
    return out


def main():
    hist, polls, wf = C.load()
    games = {int(S): g for S, g in hist['games'].items() if int(S) <= 2025}
    by_id = {str(g['id']): g for S in games for g in games[S]}
    wfr = C.wf_rows(wf, by_id)
    info = {S: C.season_info(games[S], S) for S in games}
    rels = defaultdict(list)
    for r in polls['releases']:
        if r['poll'] == 'cfp' and r['S'] in games and 2017 <= r['S'] <= 2025: rels[r['S']].append(r)
    FE = ['L', 'W', 'winpct', 'rating', 'srs', 'wab_model', 'wab_season']
    rows, rel_r = [], []
    for S, rs in sorted(rels.items()):
        rs.sort(key=lambda r: r['date'])
        for k, rel in enumerate(rs):
            base = C.release_rows(S, rel, info[S], wfr, k == len(rs) - 1)
            fbs, conf, ccg, reg = info[S]; D = C.pday(rel['date']); teams = base['teams']
            sr = srs(reg + ccg, fbs, D)
            fr = [v for t, v in sr.items() if t not in fbs]; fcs_r = float(np.mean(fr)) if fr else -25.0
            bub = sorted((sr.get(t, 0.0) for t in fbs), reverse=True)[11]
            ws = C.wab_of(reg + ccg, sr, fbs, bub, fcs_r, D)
            X0 = base['X']; L, W = X0[:, 0], X0[:, 1]
            X = np.column_stack([L, W, W / np.maximum(1, W + L), X0[:, 2], [sr.get(t, 0.0) for t in teams], X0[:, 3], [ws[t] for t in teams]])
            rows.append(dict(base, X=X))
            if base['final']:
                o, e = wab_split(reg + ccg, sr, fbs, bub, fcs_r, D, 1), wab_split(reg + ccg, sr, fbs, bub, fcs_r, D, 0)
                rel_r.append(float(np.corrcoef([o[t] for t in teams], [e[t] for t in teams])[0, 1]))
    tune = [r for r in rows if r['S'] in C.TUNE]; hold = [r for r in rows if r['S'] in C.HOLD]
    sets = {'losses': ['L'], 'wins and losses': ['L', 'W'], 'win %': ['winpct'], 'rating (game model)': ['rating'],
            'SRS (season only)': ['srs'], 'WAB on the model rating': ['wab_model'], 'WAB on the season-only SRS': ['wab_season']}
    out = {'tune': '2017-21', 'held': '2022-25', 'heldReleases': len(hold), 'score': 'Plackett-Luce log likelihood a release (higher is better)', 'models': {}}
    per = {}
    for name, fs in sets.items():
        cols = [FE.index(f) for f in fs]; b = C.pl_fit(tune, cols, 1.0)
        ll_all = [C.final_pl_ll(b, r, cols) for r in hold]
        fin = {r['S']: C.final_pl_ll(b, r, cols) for r in hold if r['final']}
        fint = [C.final_pl_ll(b, r, cols) for r in tune if r['final']]
        per[name] = (ll_all, fin)
        # top 25 overlap and rank agreement on the held final releases (no fit needed for a one-input model beyond its sign)
        ov, rho = [], []
        for r in hold:
            if not r['final']: continue
            s = r['X'][:, cols] @ b; top = set(np.argsort(-s)[:25]); ov.append(len(top & set(r['order'])) / 25)
            rk = np.argsort(np.argsort(-s[r['order']])); rho.append(float(np.corrcoef(rk, np.arange(len(rk)))[0, 1]))
        out['models'][name] = {'feats': fs, 'beta': [round(float(x), 4) for x in b], 'tuneFinalLL': round(float(np.mean(fint)), 3),
                               'heldFinalLL': round(float(np.mean(list(fin.values()))), 3), 'heldAllLL': round(float(np.mean(ll_all)), 3),
                               'heldFinalBySeason': {str(k): round(v, 2) for k, v in fin.items()},
                               'heldTop25Share': round(float(np.mean(ov)), 3), 'heldRankR': round(float(np.mean(rho)), 3)}
    base_names = ['losses', 'wins and losses', 'win %', 'rating (game model)', 'SRS (season only)']

    def versus(c):
        res = {}
        for bn in base_names:
            d = np.array(per[bn][0]) - np.array(per[c][0])           # baseline minus candidate: negative = candidate better
            t = float(d.mean() / (d.std(ddof=1) / math.sqrt(len(d))))
            k = sum(per[c][1][S] > per[bn][1][S] for S in per[c][1])
            res[bn] = {'t': round(t, 2), 'finalSeasonsBetter': f'{k}/{len(per[c][1])}'}
        best = max(base_names, key=lambda n: out['models'][n]['heldFinalLL'])
        ok = all(out['models'][c]['heldFinalLL'] > out['models'][bn]['heldFinalLL'] and int(res[bn]['finalSeasonsBetter'][0]) >= 3 for bn in base_names) and res[best]['t'] <= -2
        return {'vs': res, 'bestBaseline': best, 'pass': bool(ok)}
    out['C1a'] = versus('WAB on the model rating'); out['C1b'] = versus('WAB on the season-only SRS')
    out['splitHalfR'] = {'what': 'WAB on the season-only SRS, odd against even games of each team, final releases 2017-25', 'r': round(float(np.mean(rel_r)), 3), 'n': len(rel_r)}
    json.dump(out, open(os.path.join(HERE, 'res_resume.json'), 'w'), indent=1)
    print(json.dumps(out, indent=1))


if __name__ == '__main__':
    main()
