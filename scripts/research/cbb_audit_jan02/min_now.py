"""Full-season Min% from the preseason projection and the minutes to date (prereg.md, test A)
    python3 scripts/research/cbb_audit_jan02/min_now.py   -> res_min_now.json"""
import json, os, sys
import numpy as np, pandas as pd
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(H, '..', '..'))
import cbb_box_hist as B

TUNE, HELD = range(2019, 2023), range(2023, 2027)
COLS = ['athlete_id', 'team_id', 'game_id', 'game_date', 'minutes']


def season(y):
    d = B.frame(y)
    d = d.rename(columns={'date': 'game_date'}) if 'game_date' not in d.columns else d
    d = d[[c for c in COLS if c in d.columns]].copy()
    d['minutes'] = pd.to_numeric(d['minutes'], errors='coerce').fillna(0)
    day = d['game_date'].astype(str).str.replace('-', '').str[:8]
    n = d.groupby('team_id')['game_id'].nunique()
    d = d[d.team_id.isin(n[n >= 20].index)]            # D-I schedules
    def tab(x):
        g = x.groupby('team_id')['game_id'].nunique().rename('g')
        m = x.groupby(['athlete_id', 'team_id'])['minutes'].sum().rename('m').reset_index().join(g, on='team_id')
        m['p'] = (m.m / (40 * m.g)).clip(0, 1); return m.set_index(['athlete_id', 'team_id'])
    cut = f'{y}0102'
    full, early, late = tab(d), tab(d[day < cut]), tab(d[day >= cut])
    r = full[full.m >= 10][['p']].rename(columns={'p': 'y'})
    r = r.join(early[['p']].rename(columns={'p': 'e'})).join(late[['p']].rename(columns={'p': 'l'})).fillna(0)
    r = r.join(early.groupby('team_id')['g'].first().rename('g'), on='team_id').dropna(subset=['g']).reset_index()
    r['year'] = y; last = full.reset_index().groupby('athlete_id')['p'].sum()
    return r, last


rows, last = [], {}
for y in range(2018, 2027):
    r, l = season(y); r['prev'] = r.athlete_id.map(last) if len(last) else np.nan; last = l
    if y >= 2019: rows.append(r)
D = pd.concat(rows, ignore_index=True)
tu, he = D[D.year.isin(TUNE)], D[D.year.isin(HELD)]
k = tu.prev.notna(); b = np.polyfit(tu.prev[k], tu.y[k], 1); m0 = tu.y[~k].mean()
pre = lambda d: np.where(d.prev.notna(), b[0] * d.prev.fillna(0) + b[1], m0)
mix = lambda d, K: (K * pre(d) + d.g * d.e) / (K + d.g)
mse = lambda d, v, t='y': float(((d[t] - v) ** 2).mean())
grid = [0, .5, 1, 2, 3, 4, 6, 8, 12]
K = min(grid, key=lambda K: mse(tu, mix(tu, K))); KL = min(grid, key=lambda K: mse(tu, mix(tu, K), 'l'))
def t_of(d, a, c, tgt):
    e = (d[tgt] - a) ** 2 - (d[tgt] - c) ** 2
    z = pd.DataFrame({'e': e, 'k': d.team_id.astype(str) + d.year.astype(str)}).groupby('k').e.sum(); n = len(z)
    return float(e.sum() / np.sqrt(((z - z.mean()) ** 2).sum() * n / (n - 1)))
out = {'n': [len(tu), len(he)], 'K': K, 'K_rest': KL, 'team_games': round(float(he.g.mean()), 1)}
for tgt, kk in (('y', K), ('l', KL)):
    a, c = mix(he, kk), pre(he)
    out['full' if tgt == 'y' else 'rest'] = {'rmse_pre': round(mse(he, c, tgt) ** .5, 4), 'rmse_mix': round(mse(he, a, tgt) ** .5, 4), 't': round(t_of(he, a, c, tgt), 1),
                                            'r_pre': round(float(np.corrcoef(c, he[tgt])[0, 1]), 3), 'r_mix': round(float(np.corrcoef(a, he[tgt])[0, 1]), 3)}
json.dump(out, open(os.path.join(H, 'res_min_now.json'), 'w'), indent=1); print(json.dumps(out))
