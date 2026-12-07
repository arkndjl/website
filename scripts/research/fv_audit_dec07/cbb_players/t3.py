#!/usr/bin/env python3
"""T3 (prereg.md): the draft-day map with freshman exits apart. python3 .../t3.py -> t3.json"""
import gzip, json, math, os, pickle, sys
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', '..', '..'))
import cbb_fit as F
import cbb_draftday as DD
R = pickle.load(gzip.open('/tmp/cbb_audit_rows.pkl.gz', 'rb'))['dd']
tstat = lambda d: float(np.mean(d) / (np.std(d, ddof=1) / math.sqrt(len(d)))) if len(d) > 1 and np.std(d, ddof=1) > 0 else 0.0
TR = [r for r in R if r['final'] and r['oof']]
FW = [r for r in R if r['final'] and not r['oof'] and 2017 <= r['year'] <= 2020 and r['last'] <= 2020 and r['yh'] is not None]
s = np.array([r['s'] for r in TR]); y = np.array([r['y'] for r in TR], float); fo = np.array([(r['last'] - 2009) % F.FOLDS for r in TR]); fr = np.array([r['yr'] == 'Fr' for r in TR])
sf = np.array([r['s'] for r in FW]); yf = np.array([r['yh'] for r in FW], float); frf = np.array([r['yr'] == 'Fr' for r in FW]); yrf = np.array([r['year'] for r in FW])
print('finals 2009-16', len(TR), 'freshmen', int(fr.sum()), '| forward', len(FW), 'freshmen', int(frf.sum()))


def arms(s_tr, y_tr, fr_tr, s_te, fr_te):
    M = DD.calmap(s_tr, y_tr); h0 = DD.apply_map(M, s_te); h0tr = DD.apply_map(M, s_tr)
    ha = h0.copy()
    ha[fr_te] = DD.apply_map(DD.calmap(s_tr[fr_tr], y_tr[fr_tr]), s_te[fr_te]); ha[~fr_te] = DD.apply_map(DD.calmap(s_tr[~fr_tr], y_tr[~fr_tr]), s_te[~fr_te])
    m = fr_tr & (h0tr > 45); x = h0tr[m] - 45
    b = float((x * (y_tr[m] - 45)).sum() / (x * x).sum()) if m.sum() > 5 else 1.0
    hb = h0.copy(); k = fr_te & (h0 > 45); hb[k] = 45 + b * (h0[k] - 45)
    return h0, ha, hb, b


H0 = np.zeros(len(TR)); HA = np.zeros(len(TR)); HB = np.zeros(len(TR)); bs = []
for k in range(F.FOLDS):
    te = fo == k; H0[te], HA[te], HB[te], b = arms(s[~te], y[~te], fr[~te], s[te], fr[te]); bs.append(round(b, 3))
F0, FA, FB, bfull = arms(s, y, fr, sf, frf)
RES = {'b by fold': bs, 'b all': round(bfull, 3)}
for nm, H, Ff in (('a split map', HA, FA), ('b freshman shrink above 45', HB, FB)):
    g = H0 >= 30; d = [float((((y - H) ** 2 - (y - H0) ** 2)[g & (fo == k)]).mean()) for k in range(F.FOLDS)]
    t45 = H0 >= 45; d45 = [float((((y - H) ** 2 - (y - H0) ** 2)[t45 & (fo == k)]).mean()) for k in range(F.FOLDS)]
    gf = F0 >= 30; dfw = [float((((yf - Ff) ** 2 - (yf - F0) ** 2)[gf & (yrf == Y)]).mean()) for Y in range(2017, 2021)]
    f45 = F0 >= 45; dfw45 = [float((((yf - Ff) ** 2 - (yf - F0) ** 2)[f45 & (yrf == Y)]).mean()) for Y in range(2017, 2021)]
    fz = fr & (H0 >= 45); fzf = frf & (F0 >= 45)
    RES[nm] = {'2009-16 graded 30+ dSE by fold': [round(x, 2) for x in d], 't': round(tstat(d), 2), 'wins': int(sum(x < 0 for x in d)), '45+ dSE by fold': [round(x, 2) for x in d45], 't45': round(tstat(d45), 2),
               'forward 2017-20 30+ dSE by season': [round(x, 2) for x in dfw], 't fwd': round(tstat(dfw), 2), 'forward 45+ dSE': [round(x, 2) for x in dfw45],
               'freshmen 45+ given/became (held out)': [int(fz.sum()), round(float(H0[fz].mean()), 1), round(float(H[fz].mean()), 1), round(float(y[fz].mean()), 1)],
               'freshmen 45+ given/became (forward)': [int(fzf.sum()), round(float(F0[fzf].mean()), 1), round(float(Ff[fzf].mean()), 1), round(float(yf[fzf].mean()), 1)]}
    print(nm); [print('   ', k, v) for k, v in RES[nm].items()]
print(RES['b by fold'], RES['b all'])
json.dump(RES, open(os.path.join(HERE, 't3.json'), 'w'), indent=1)
