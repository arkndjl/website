#!/usr/bin/env python3
"""Real dated boards 2021-22 to 2025-26, every No Ceilings version from November to March: each option's headline for
the board's rank bands against the same players' season-end headline (the refit season-end map on the real June
boards, the one piece fit on real outcomes with no simulated board). Added after real_boards.py showed the simulated
boards and the real December boards disagree below the top 10.

    python3 scripts/research/cbb_fvdist_dec02/real_boards2.py   # -> real_boards2.json
"""
import datetime, gzip, json, os, pickle, sys
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import common as K
import sim as S
import test_a as TA
F = K.F; D = K.D
BANDS = ((0, 10), (10, 25), (25, 60))
MONTHS = {11: 'Nov', 12: 'Dec', 1: 'Jan', 2: 'Feb', 3: 'Mar'}


def real_rows(A, Mp=None, Me=None):
    """one entry a (season, dated board): E after the stage on the real board, weights, and the season-end reference"""
    nc, es = F.nc_espn(); out = []
    for Y in range(2022, 2027):
        ix = np.where(A['y'] == Y)[0]
        cnt = {}
        for nm in A['name'][ix]: cnt[D.norm(nm)] = cnt.get(D.norm(nm), 0) + 1
        key = [D.norm(nm) for nm in A['name'][ix]]
        # season's end on the live arithmetic: blended score, real June boards, the draft-week map
        wf = K.blend_w(A['full_n'][ix], A['new'][ix]); ef = (1 - wf) * A['e_pre'][ix] + wf * A['e_full'][ix]
        Ej, _ = K.board_e(ef, A['lr_june'][ix], A['stage']['full'], S.ATT_JUNE)
        for date in sorted(nc[Y]):
            d = datetime.date.fromisoformat(date)
            if d.month not in MONTHS or len(nc[Y][date]) < 44: continue
            b = nc[Y][date]
            ymd = d.strftime('%Y%m%d')
            cuts = [f'{Y - 1 if m >= 11 else Y}{m:02d}{dd:02d}' for m, dd in K.CHECK]
            js = [j for j, c in enumerate(cuts) if c <= ymd]
            if js:
                j = js[-1]; has = ~np.isnan(A['e_now'][ix, j]); w = np.where(has, K.blend_w(A['mins'][ix, j], A['new'][ix]), 0.0)
                e = np.where(has, (1 - w) * A['e_pre'][ix] + w * np.nan_to_num(A['e_now'][ix, j]), A['e_pre'][ix])
            else: w = np.zeros(len(ix)); e = A['e_pre'][ix].copy()
            lr = np.array([-np.log(b[k]) if k in b and cnt[k] == 1 else np.nan for k in key])
            E, _ = K.board_e(e, lr, A['stage']['full'], K.C0['att'])
            out.append({'season': Y, 'date': date, 'month': MONTHS[d.month], 'ix': ix, 'w': w, 'E': E, 'lr': lr, 'wf': wf, 'Ej': Ej})
    return out


def head(A, r, Mp, Me, E=None, w=None):
    E = r['E'] if E is None else E; w = r['w'] if w is None else w
    return K.mean_of((1 - w) * K.gmap(Mp, E) + w * K.gmap(Me, E), A['yr'][r['ix']], A['new'][r['ix']], A['pos'][r['ix']])


def main():
    A = K.load()
    R = pickle.load(gzip.open(S.OUT, 'rb')); rows0 = R['rows']
    Mp = F.emap_cal(TA.rows_for(A, rows0), R['pre']['E']); Me = F.emap_cal(TA.rows_for(A, rows0), R['june']['E'])
    P0, E0 = K.FIT['emap']['stage'], K.ENDM
    RR = real_rows(A)
    opts = {'shipped': (P0, E0), 'both refit': (Mp, Me), 'end refit only': (P0, Me)}
    out = {}
    for mon in ('Nov', 'Dec', 'Jan', 'Feb', 'Mar'):
        rs = [r for r in RR if r['month'] == mon]
        if not rs: continue
        out[mon] = {'boards': [r['date'] for r in rs]}
        for lab, (mp, me) in opts.items():
            line = []
            for lo, hi in BANDS:
                g = []
                for r in rs:
                    h = head(A, r, mp, me); ref = head(A, r, Mp, Me, E=r['Ej'], w=r['wf'])
                    o = np.argsort(-h, kind='stable')[lo:hi]; g.append((h[o].mean(), ref[o].mean()))
                # one gap a season (boards of the same season averaged)
                by = {}
                for r, (a, b) in zip(rs, g): by.setdefault(r['season'], []).append(a - b)
                d = [np.mean(v) for v in by.values()]
                line.append({'band': f'{lo}-{hi}', 'given': round(float(np.mean([a for a, b in g])), 2), 'seasonEnd': round(float(np.mean([b for a, b in g])), 2),
                             'gap': round(float(np.mean(d)), 2), 't': round(K.tstat(d), 2), 'seasons': len(d)})
            out[mon][lab] = line
            print(mon, f'{lab:15s}', ' | '.join(f"{x['band']}: {x['given']:.1f} vs {x['seasonEnd']:.1f} gap {x['gap']:+.1f} (t {x['t']:.1f}, {x['seasons']})" for x in line))
    json.dump(out, open(os.path.join(HERE, 'real_boards2.json'), 'w'), indent=1)


if __name__ == '__main__':
    main()
