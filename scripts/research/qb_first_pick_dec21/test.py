# Copyright (c) 2025-2026 Noah Dengler. All rights reserved. See LICENSE.
"""Does a team with several first-round picks take its quarterback with the first of them (prereg.md)?

    python3 scripts/draft_backtest.py; python3 scripts/research/qb_first_pick_dec21/test.py   -> results.json
"""
import collections, csv, json, math, os, sys
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))
for p in ('scripts', 'scripts/research/mocks_dec07'): sys.path.insert(0, os.path.join(ROOT, p))
import common as K, nfl_qb_premium as Q, nfl_trade_ups as U
TR = list(csv.DictReader(open(os.path.join(Q.W, 'trades.csv'))))
DAYS = U.draft_days(TR, 2002, 2026)
R1 = collections.defaultdict(list)
for r in Q.dp:
    y = int(r['season'])
    if 2000 <= y <= 2026 and r['round'] == '1': R1[y].append((int(r['pick']), Q.tf(r['team']), r['position'] == 'QB', r['pfr_player_name']))
for y in R1: R1[y].sort()
bought, sold = set(), collections.defaultdict(set)      # on draft day
for r in TR:
    y = int(r['season'])
    if y in DAYS and r['trade_date'] in DAYS[y] and r['pick_season'] == r['season'] and r['pick_round'] == '1' and r['pick_number']:
        bought.add((y, int(r['pick_number']), Q.tf(r['received']))); sold[(y, Q.tf(r['gave']))].add(int(r['pick_number']))


def hand(y, pk, t):
    """(another first-round pick held and still to come, first-round picks already spent) for team t on the clock at pk"""
    own = [p for p, tt, _, _ in R1[y] if tt == t]
    later = {p for p in own if p > pk and (y, p, t) not in bought} | {p for p in sold[(y, t)] if p > pk and p not in own}
    return int(bool(later)), 0 if (y, pk, t) in bought else sum(p < pk for p in own)   # a pick bought to take him was never one of several held


def rows():
    out = []
    for y in sorted(R1):
        gone, done = 0, set()
        for pk, t, qb, nm in R1[y]:
            if t not in done:
                n = Q.need(y, t); first, spent = hand(y, pk, t); later = int(spent > 0)
                out.append(dict(y=y, pk=pk, t=t, qb=int(qb), nm=nm, need=n, first=n * first * (1 - later), later=n * later, contrast=n * (first * (1 - later) - later),
                                base=[1, n, math.log(pk), n * math.exp(-(pk - 1) / 4), gone]))
            if qb: gone += 1; done.add(t)
    return out


def fit(X, y, ridge=.5):
    b = np.zeros(X.shape[1]); R = np.eye(len(b)) * ridge; R[0, 0] = 1e-6
    for _ in range(60):
        p = 1 / (1 + np.exp(-X @ b)); s = np.linalg.solve((X * (p * (1 - p))[:, None]).T @ X + R, X.T @ (y - p) - R @ b); b += s
        if abs(s).max() < 1e-8: break
    return b


ll = lambda X, y, b: -np.logaddexp(0, np.where(y > 0, -1, 1) * (X @ b))


def history(S):
    T = []; Y = np.array([r['y'] for r in S]); q = np.array([r['qb'] for r in S]); B = np.array([r['base'] for r in S], float)
    for f in ('contrast', 'first', 'later'):
        X = np.column_stack([B, [r[f] for r in S]]); g = np.zeros(len(S))
        for y in sorted(set(Y)):
            tr, te = Y != y, Y == y
            g[te] = ll(X[te], q[te], fit(X[tr], q[tr])) - ll(B[te], q[te], fit(B[tr], q[tr]))
        b = fit(X, q); d = K.paired(list(g), list(Y)); d.update(test=f, coef=round(float(b[-1]), 3), n=int(sum(r[f] != 0 for r in S)), p=K.pnorm(d['tDraft'] or 0)); d.pop('perDraft', None); T.append(d)
    K.holm(T)
    return T


def count(S):
    """quarterbacks of teams with several picks, against the single-pick teams' rate at the same slot and need"""
    one = [r for r in S if len([1 for p, t, _, _ in R1[r['y']] if t == r['t']]) == 1]
    b = fit(np.array([r['base'] for r in one], float), np.array([r['qb'] for r in one])); out = dict(first=[0, 0, 0.], later=[0, 0, 0.])
    for r in S:
        k = 'first' if r['first'] else 'later' if r['later'] else None
        if k: out[k][0] += r['qb']; out[k][1] += 1; out[k][2] += 1 / (1 + math.exp(-np.dot(r['base'], b)))
    L = []
    for y in R1:
        for pk, t, qb, nm in R1[y]:
            own = [p for p, tt, _, _ in R1[y] if tt == t]
            if qb and len(own) > 1: L.append([y, t, nm, pk, own, Q.need(y, t), 'bought that day' if (y, pk, t) in bought else 'held'])
    return {k: dict(qb=v[0], picks=v[1], expected=round(v[2], 2)) for k, v in out.items()}, sorted(L)


def boards():
    """the player-level term on the quarterbacks left, round 1, four board sets"""
    BD = Q.boards(); G = {f: [] for f in ('contrast', 'first', 'later')}; C = {f: [] for f in G}
    for lab in ('pff fall', 'pff winter', 'pff final', 'drafttek final'):
        ys = sorted(y for l, y in BD if l == lab); D = []
        for y in ys:
            for s in Q.states(BD[(lab, y)][1], y, 32)[0]:
                if s['ch'] is None: continue
                X = Q.fmat(s, ['need x top']); q = np.array([x[1] for x in s['X']], float); first, sp = hand(y, s['pick'], s['team']); la = int(sp > 0); fi = first * (1 - la)
                qb1 = any(qb and t == s['team'] and p < s['pick'] for p, t, qb, _ in R1[y]); v = {'contrast': fi - la, 'first': fi, 'later': la}
                D.append((y, {f: np.column_stack([X, q * s['need'] * v[f] * (not qb1)]) for f in v}, Q.chosen_pos(s)))
        for f in G:
            for y in ys:
                tr = [(x[f], c) for yy, x, c in D if yy != y]; te = [(x[f], c) for yy, x, c in D if yy == y]; cut = lambda S: [(x[:, :2], c) for x, c in S]
                b1 = K.clogit(tr, 3, ridge=.5); b0 = K.clogit(cut(tr), 2, ridge=.5); G[f] += [(a, f'{lab} {y}') for a in K.cll(te, b1) - K.cll(cut(te), b0)]
            b = K.clogit([(x[f], c) for _, x, c in D], 3, ridge=.5); C[f].append(round(float(b[2] / b[0]), 3))
    out = {}
    for f in G: out[f] = {k: v for k, v in K.paired([a for a, _ in G[f]], [b for _, b in G[f]]).items() if k != 'perDraft'}; out[f]['lnBySet'] = C[f]
    return out


if __name__ == '__main__':
    S = rows(); c, L = count(S); H = history(S)
    print(len(S), json.dumps(c)); [print(*x) for x in L]; [print(h) for h in H]
    B = boards(); [print(k, v) for k, v in B.items()]
    json.dump({'_readme': 'prereg.md: does a team with several first-round picks take its quarterback with the first of them', 'n': len(S), 'count': c, 'qbs': L, 'history': H, 'boards': B}, open(os.path.join(HERE, 'results.json'), 'w'), indent=1)
