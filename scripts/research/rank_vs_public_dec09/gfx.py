#!/usr/bin/env python3
"""The ARK Ranking against the public ratings as a card a sport, 4:5 and 16:9, every number from
data/rank_vs_public_research.json.   python3 scripts/research/rank_vs_public_dec09/gfx.py <outdir> [tag] [sport ...]"""
import json, pathlib, subprocess, sys, tempfile
ROOT = pathlib.Path(__file__).resolve().parents[3]
LAB = {'ark': 'ARKRANK', 'arkNoMkt': 'ARK, no market', 'arkFpi': 'ARKRANK + FPI', 'arkRank': 'ARKRANK', 'model': 'ARK game model', 'close': 'Closing line',
       'standings': 'Standings', 'pointDiff': 'Point diff', 'srs': 'SRS', 'elo538': '538 Elo', 'carmelo538': '538 CARM-Elo', 'fpi': 'ESPN FPI',
       'fpiM': 'ESPN FPI', 'fpiAll': 'ESPN FPI', 'nfelo': 'nfelo', 'sp': 'SP+', 'sagarin': 'Sagarin', 'massey': 'Massey', 'fei': 'FEI',
       'billingsley': 'Billingsley', 'composite': 'Massey composite', 'ap': 'AP Poll', 'coaches': 'Coaches Poll', 'cfp': 'CFP ranking', 'moneypuck': 'MoneyPuck'}
OURS = ('ark', 'arkNoMkt', 'arkFpi', 'arkRank', 'model')
yy = lambda s: f'{int(s) - 1}-{str(s)[2:]}'          # a winter season by both years
# a card: title, the header's second line, two panels (table or 'forecast', title, systems or None = all) and the
# season table's columns as (label, [(table, key) by preference])
CARDS = {
    'nhl': dict(title='NHL ARKRANK', lab={'pointDiff': 'Goal diff'}, sub='games with a closing line', span=yy, panels=[
        ('lined', '{a} TO {b}', None), ('forecast', 'GAME FORECASTS', ['model', 'moneypuck', 'arkRank', 'close'])],
        cols=[('ARKRANK', 'lined', 'ark'), ('SRS', 'lined', 'srs'), ('Goal diff', 'lined', 'pointDiff'), ('Standings', 'lined', 'standings'), ('Close', 'lined', 'close')]),
    'nba': dict(title='NBA ARKRANK', sub='games with a closing line · ARKRANK holds a market rating', span=yy, panels=[
        ('lined', '{a} TO {b}', None), ('to2018', '{a} TO {b}, WITH 538', None)],
        cols=[('ARKRANK', 'lined', 'ark'), ('No market', 'lined', 'arkNoMkt'), ('CARM-Elo', 'to2018', 'carmelo538'), ('538 Elo', 'to2018', 'elo538'), ('SRS', 'lined', 'srs'),
              ('Standings', 'lined', 'standings')]),
    'nfl': dict(title='NFL ARKRANK', sub='games with a closing line · ARKRANK and nfelo both read the market', span=str, panels=[
        ('lined', '{a} TO {b}', None), ('to2017', '{a} TO {b}, WITH 538', None)],
        cols=[('ARKRANK', 'lined', 'ark'), ('nfelo', 'lined', 'nfelo'), ('No market', 'lined', 'arkNoMkt'), ('ESPN FPI', 'lined', 'fpi'), ('538 Elo', 'to2017', 'elo538'),
              ('SRS', 'lined', 'srs')]),
    'cfb': dict(title='CFB ARKRANK', sub='lined games between two FBS teams · ARKRANK on its own inputs, no market', span=str, panels=[
        ('to2021', '{a} TO {b}', ['ark', 'fpiM', 'sagarin', 'massey', 'composite', 'billingsley', 'ap', 'coaches', 'close']),
        ('from2023', '{a} TO {b}', ['arkFpi', 'ark', 'fpi', 'srs', 'ap', 'coaches', 'close'])],
        cols=[('ARKRANK', '*', 'ark'), ('ARK + FPI', 'from2023', 'arkFpi'), ('ESPN FPI', '*', 'fpiM|fpi'), ('SP+', 'sp', 'sp'), ('Sagarin', 'sp|to2021', 'sagarin'),
              ('AP Poll', '*', 'ap')], rows=['sp', 'to2021', 'from2023']),
}
CSS = """
@font-face { font-family: P; src: url('file://%s'); }
* { box-sizing: border-box; margin: 0; padding: 0; }
body { font-family: P, monospace; color: #c8c7ff; -webkit-font-smoothing: none; background: #4a3b6b;
  background-image: radial-gradient(#5b46c2 1px, transparent 1px); background-size: 4px 4px; padding: 20px; }
.w { background: #4a3b6b; border: 3px solid; border-color: #c8c7ff #241a3a #241a3a #c8c7ff; height: 100%%; display: flex; flex-direction: column; }
.t { background: #5b46c2; color: #fff; font-size: 22px; padding: 6px 10px; display: flex; justify-content: space-between; }
.t i { font-style: normal; letter-spacing: 6px; }
.hd { padding: 14px 22px 2px; display: flex; justify-content: space-between; align-items: baseline; gap: 16px; }
.hd h1 { font-weight: 400; color: #7fffd4; letter-spacing: 3px; text-shadow: 4px 4px 0 #241a3a; white-space: nowrap; }
.hd span { font-size: 19px; color: #c8c7ff; text-align: right; }
.g { flex: 1; display: grid; gap: 14px; padding: 10px 22px 12px; min-height: 0; }
.p { background: #3a2d56; border: 3px solid; border-color: #241a3a #c8c7ff #c8c7ff #241a3a; display: flex; flex-direction: column; min-height: 0; }
.pt { background: #241a3a; color: #7fffd4; font-size: 19px; padding: 5px 10px; display: flex; justify-content: space-between; }
.pt em { font-style: normal; color: #c8c7ff; }
.rows { flex: 1; display: flex; flex-direction: column; justify-content: space-around; padding: 6px 12px 8px; }
.r { display: grid; grid-template-columns: 26px 196px 1fr 82px 70px 76px; gap: 10px; align-items: center; font-size: 22px; color: #fff; white-space: nowrap; }
.r.h { font-size: 15px; color: #c8c7ff; } .r.h span:nth-child(n+4) { text-align: right; }
.r .k { color: #c8c7ff; font-size: 18px; } .r .n { text-align: right; } .r .n2 { text-align: right; color: #c8c7ff; }
.r.a span { color: #7fffd4; } .r.a .n2 { color: #7fffd4; }
.r.c span, .r.c .n2 { color: #9d93c4; } .r.c .bt i { background: #6f6590; }
.bt { height: 18px; background: #241a3a; } .bt i { display: block; height: 100%%; background: #c8c7ff; } .r.a .bt i { background: #7fffd4; }
table { width: 100%%; height: 100%%; border-collapse: collapse; font-size: 21px; color: #fff; }
th { font-weight: 400; color: #c8c7ff; font-size: 16px; text-align: right; padding: 3px 13px; height: 34px; border-bottom: 2px solid #241a3a; white-space: nowrap; }
td { text-align: right; padding: 0 6px; } th:first-child, td:first-child { text-align: left; color: #c8c7ff; }
td span { padding: 1px 7px; } td span.b { color: #241a3a; background: #7fffd4; } td.x { color: #6f6590; } td.c span { color: #9d93c4; }
.tb { flex: 1; padding: 6px 8px 8px; }
.ft { display: flex; justify-content: space-between; font-size: 16px; padding: 0 22px 10px; color: #c8c7ff; }
"""


def block(R, name):
    return R['forecast'] if name == 'forecast' else R['tables'][name]


def panel(R, C, name, title, ks, prob, lo, hi):
    tb = block(R, name); b = tb['all']; m = 'll' if prob else 'mae'
    ks = [k for k in (ks or tb['systems']) if k in b and k in LAB]
    ks = sorted([k for k in ks if k != 'close'], key=lambda k: b[k][m]) + [k for k in ks if k == 'close']
    ss = sorted(tb['bySeason'], key=int); title = title.format(a=C['span'](ss[0]), b=C['span'](ss[-1]))
    h3 = ('LOG LOSS', 'WIN%', 'BRIER') if prob else ('MAE', 'WIN%', 'ATS%')
    out = [f'<div class="p"><div class="pt"><span>{title}</span><em>{b["n"]:,} games</em></div><div class="rows">',
           f'<div class="r h"><span></span><span></span><span></span><span>{h3[0]}</span><span>{h3[1]}</span><span>{h3[2]}</span></div>']
    for i, k in enumerate(ks):
        v = b[k]; w = max(3.0, (hi - v[m]) / (hi - lo) * 100)
        last = f'{v["brier"]:.4f}'[1:] if prob else (f'{v["ats"]["pct"] * 100:.1f}' if v.get('ats') else '')
        cls = ' a' if k in OURS else ' c' if k == 'close' else ''
        out.append(f'<div class="r{cls}"><span class="k">{"" if k == "close" else i + 1}</span><span>{C.get("lab", {}).get(k, LAB[k])}</span><span class="bt"><i style="width:{w:.1f}%"></i></span>'
                   f'<span class="n">{(f"{v[m]:.4f}"[1:] if prob else f"{v[m]:.3f}")}</span><span class="n2">{v["win"] * 100:.1f}</span><span class="n2">{last}</span></div>')
    return ''.join(out) + '</div></div>', len(ks)


def seasons(R, C, prob):
    m = 'll' if prob else 'mae'; T = R['tables']; rows = {}
    for tn in C.get('rows') or [C['cols'][0][1]]:          # a season's row comes from one table, so it is one set of games
        for s, v in T[tn]['bySeason'].items():
            rows.setdefault(s, (tn, v))
    out = ['<div class="p"><div class="pt"><span>' + ('LOG LOSS' if prob else 'MAE') + ' BY SEASON</span><em>season best boxed</em></div><div class="tb"><table><tr><th></th>'
           + ''.join(f'<th>{c[0]}</th>' for c in C['cols']) + '</tr>']
    for s in sorted(rows, key=int):
        tn, v = rows[s]; cells = []
        for lab, tabs, keys in C['cols']:
            x = None
            if tabs == '*' or tn in tabs.split('|'):
                x = next((v[k][m] for k in keys.split('|') if k in v), None)
            elif not C.get('rows') and s in T[tabs]['bySeason']:          # a public system with a shorter history: its own table's row
                x = T[tabs]['bySeason'][s].get(keys, {}).get(m)
            cells.append((lab, x))
        best = min(x for lab, x in cells if x is not None and lab != 'Close')
        f = (lambda x: f'{x:.4f}'[1:]) if prob else (lambda x: f'{x:.2f}')
        out.append(f'<tr><td>{C["span"](s)}</td>' + ''.join(
            f'<td class="{"c" if lab == "Close" else ""}"><span class="{"b" if x == best and lab != "Close" else ""}">{f(x)}</span></td>' if x is not None else '<td class="x">.</td>'
            for lab, x in cells) + '</tr>')
    return ''.join(out) + '</table></div></div>', len(rows)


def main(outdir, tag='a', *sports):
    A = json.loads((ROOT / 'data/rank_vs_public_research.json').read_text())
    font = ROOT / 'static/fonts/mspgothic-pixel.woff2'
    outdir = pathlib.Path(outdir); outdir.mkdir(parents=True, exist_ok=True)
    for sp in sports or CARDS:
        R, C = A[sp], CARDS[sp]; prob = R['kind'] != 'margin' if isinstance(R.get('kind'), str) else 'll' in next(iter(R['tables'].values()))['all']['ark'] and 'mae' not in next(iter(R['tables'].values()))['all']['ark']
        m = 'll' if prob else 'mae'
        vals = [block(R, n)['all'][k][m] for n, t, ks in C['panels'] for k in (ks or block(R, n)['systems']) if k in block(R, n)['all'] and k in LAB]
        lo, hi = min(vals) - (max(vals) - min(vals)) * .9, max(vals) + (max(vals) - min(vals)) * .12
        ps = [panel(R, C, n, t, ks, prob, lo, hi) for n, t, ks in C['panels']]; p3, n3 = seasons(R, C, prob)
        (p1, n1), (p2, n2) = ps
        unit = 'log loss on the winner' if prob else 'points missed a game'
        for nm, (W, H, h1) in {'4x5': (1080, 1350, 50), '16x9': (1600, 900, 58)}.items():
            if nm == '4x5':
                grid = f'grid-template-rows: {n1 + 2.2}fr {n2 + 2.2}fr {n3 + 2.4}fr'; g = p1 + p2 + p3
            else:
                grid = f'grid-template-columns: 1fr 1fr; grid-template-rows: {n1 + 2.2}fr {n2 + 2.2}fr'
                g = p1 + '<div style="grid-row: span 2; display: flex">' + p3.replace('<div class="p"', '<div style="flex:1" class="p"', 1) + '</div>' + p2
            fs = '' if nm == '4x5' or n1 + n2 <= 13 else '.r { font-size: 20px; } .bt { height: 14px; }'
            page = (f'<!doctype html><html><head><meta charset="utf-8"><style>{CSS % font} body {{ width: {W}px; height: {H}px; }} .hd h1 {{ font-size: {h1}px; }} {fs}</style></head>'
                    f'<body><div class="w"><div class="t"><b style="font-weight:400">arkrank_vs_public.exe</b><i>_□×</i></div>'
                    f'<div class="hd"><h1>{C["title"]}</h1><span>{unit}, each rating read from its ranks alone<br>{C["sub"]}</span></div>'
                    f'<div class="g" style="{grid}">{g}</div>'
                    f'<div class="ft"><span>arkndjl.net/process</span><span>NOAH DENGLER ;;; @ARKNDJL</span></div></div></body></html>')
            with tempfile.TemporaryDirectory() as tmp:
                src = pathlib.Path(tmp) / 'c.html'; src.write_text(page); out = outdir / f'arkrank-vs-public-{sp}-{nm}-{tag}.png'
                js = ("const {chromium}=require('playwright');(async()=>{const b=await chromium.launch();"
                      f"const p=await b.newPage({{viewport:{{width:{W},height:{H}}},deviceScaleFactor:2}});"
                      f"await p.goto('file://{src}');await p.waitForTimeout(800);await p.screenshot({{path:'{out}'}});await b.close();}})();")
                subprocess.run(['node', '-e', js], check=True, cwd=tmp); print(out)


if __name__ == '__main__':
    main(*sys.argv[1:])
