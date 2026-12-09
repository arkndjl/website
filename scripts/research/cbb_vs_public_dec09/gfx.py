#!/usr/bin/env python3
"""The ARK Ranking against the public ratings as a card, 4:5 and 16:9, every number from `ranks` in
data/cbb_vs_public_research.json (massey.py).   python3 scripts/research/cbb_vs_public_dec09/gfx.py <outdir> [tag]"""
import json, pathlib, subprocess, sys, tempfile
ROOT = pathlib.Path(__file__).resolve().parents[3]
LAB = {'ark': 'ARKRANK', 'kenpom': 'KenPom', 'barttorvik': 'Barttorvik', 'evanmiya': 'EvanMiya', 'espnBpi': 'ESPN BPI',
       'haslametrics': 'Haslametrics', 'massey': 'Massey'}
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
.hd span { font-size: 20px; color: #c8c7ff; text-align: right; }
.g { flex: 1; display: grid; gap: 14px; padding: 10px 22px 12px; min-height: 0; }
.p { background: #3a2d56; border: 3px solid; border-color: #241a3a #c8c7ff #c8c7ff #241a3a; display: flex; flex-direction: column; min-height: 0; }
.pt { background: #241a3a; color: #7fffd4; font-size: 19px; padding: 5px 10px; display: flex; justify-content: space-between; }
.pt em { font-style: normal; color: #c8c7ff; }
.rows { flex: 1; display: flex; flex-direction: column; justify-content: space-around; padding: 6px 12px 8px; }
.r { display: grid; grid-template-columns: 26px 150px 1fr 78px 70px 70px; gap: 10px; align-items: center; font-size: 22px; color: #fff; }
.r.h { font-size: 15px; color: #c8c7ff; } .r.h span:nth-child(n+4) { text-align: right; }
.r .k { color: #c8c7ff; font-size: 18px; } .r .n { text-align: right; } .r .n2 { text-align: right; color: #c8c7ff; }
.r.a span { color: #7fffd4; } .r.a .n2 { color: #7fffd4; }
.bt { height: 18px; background: #241a3a; } .bt i { display: block; height: 100%%; background: #c8c7ff; } .r.a .bt i { background: #7fffd4; }
table { width: 100%%; height: 100%%; border-collapse: collapse; font-size: 21px; color: #fff; }
th { font-weight: 400; color: #c8c7ff; font-size: 17px; text-align: right; padding: 3px 15px; height: 34px; border-bottom: 2px solid #241a3a; }
td { text-align: right; padding: 0 8px; } th:first-child, td:first-child { text-align: left; color: #c8c7ff; }
td span { padding: 1px 7px; } td span.b { color: #241a3a; background: #7fffd4; } td.x { color: #6f6590; }
.tb { flex: 1; padding: 6px 8px 8px; }
.ft { display: flex; justify-content: space-between; font-size: 16px; padding: 0 22px 10px; color: #c8c7ff; }
"""


def panel(tb, title, lo, hi):
    b = tb['all']; ks = [k for k in tb['systems'] if k in LAB]
    ks = sorted(ks, key=lambda k: b[k]['mae'])
    out = [f'<div class="p"><div class="pt"><span>{title}</span><em>{b["n"]:,} games</em></div><div class="rows">',
           '<div class="r h"><span></span><span></span><span></span><span>MAE</span><span>WIN%</span><span>ATS%</span></div>']
    for i, k in enumerate(ks):
        w = (hi - b[k]['mae']) / (hi - lo) * 100
        out.append(f'<div class="r{" a" if k == "ark" else ""}"><span class="k">{i + 1}</span><span>{LAB[k]}</span><span class="bt"><i style="width:{w:.1f}%"></i></span>'
                   f'<span class="n">{b[k]["mae"]:.3f}</span><span class="n2">{b[k]["win"] * 100:.1f}</span><span class="n2">{b[k]["ats"]["pct"] * 100:.1f}</span></div>')
    return ''.join(out) + '</div></div>'


def seasons(R):
    a, b = R['from2016']['bySeason'], R['from2022']['bySeason']; ks = ['ark', 'kenpom', 'barttorvik', 'evanmiya', 'espnBpi']
    out = ['<div class="p"><div class="pt"><span>MAE BY SEASON</span><em>season best boxed</em></div><div class="tb"><table><tr><th></th>'
           + ''.join(f'<th>{LAB[k]}</th>' for k in ks) + '</tr>']
    for s in sorted(a, key=int):
        row = b.get(s) or a[s]          # from 2021-22 the games EvanMiya has too, so a row is one set of games
        v = {k: row.get(k, {}).get('mae') for k in ks}
        best = min(x for x in v.values() if x)
        out.append(f'<tr><td>{int(s) - 1}-{str(s)[2:]}</td>' + ''.join(
            f'<td><span class="{"b" if x == best else ""}">{x:.2f}</span></td>' if x else '<td class="x">.</td>' for x in v.values()) + '</tr>')
    return ''.join(out) + '</table></div></div>'


def main(outdir, tag='a'):
    R = json.loads((ROOT / 'data/cbb_vs_public_research.json').read_text())['ranks']
    lo = min(v['mae'] for t in ('from2016', 'from2022') for k, v in R[t]['all'].items() if k in LAB) - .12
    hi = max(v['mae'] for t in ('from2016', 'from2022') for k, v in R[t]['all'].items() if k in LAB) + .05
    lo, hi = hi, lo          # shorter miss = longer bar
    p1 = panel(R['from2016'], '2015-16 TO 2025-26', hi, lo); p2 = panel(R['from2022'], '2021-22 TO 2025-26', hi, lo); p3 = seasons(R)
    font = ROOT / 'static/fonts/mspgothic-pixel.woff2'
    outdir = pathlib.Path(outdir); outdir.mkdir(parents=True, exist_ok=True)
    for nm, (W, H, grid, h1) in {'4x5': (1080, 1350, 'grid-template-rows: 5fr 7fr 8.4fr', 50), '16x9': (1600, 900, 'grid-template-columns: 1fr 1fr; grid-template-rows: 5fr 7fr', 58)}.items():
        g = p1 + p2 + p3 if nm == '4x5' else (p1 + f'<div style="grid-row: span 2; display: flex">{p3.replace(chr(60) + "div class=" + chr(34) + "p" + chr(34), chr(60) + "div style=" + chr(34) + "flex:1" + chr(34) + " class=" + chr(34) + "p" + chr(34), 1)}</div>' + p2)
        page = (f'<!doctype html><html><head><meta charset="utf-8"><style>{CSS % font} body {{ width: {W}px; height: {H}px; }} .hd h1 {{ font-size: {h1}px; }}</style></head>'
                f'<body><div class="w"><div class="t"><b style="font-weight:400">arkrank_vs_public.exe</b><i>_□×</i></div>'
                f'<div class="hd"><h1>CBB ARKRANK</h1><span>points missed a game, each rating read from its ranks alone<br>lined games between two D-I teams</span></div>'
                f'<div class="g" style="{grid}">{g}</div>'
                f'<div class="ft"><span>arkndjl.net/process</span><span>NOAH DENGLER ;;; @ARKNDJL</span></div></div></body></html>')
        with tempfile.TemporaryDirectory() as tmp:
            src = pathlib.Path(tmp) / 'c.html'; src.write_text(page); out = outdir / f'arkrank-vs-public-{nm}-{tag}.png'
            js = ("const {chromium}=require('playwright');(async()=>{const b=await chromium.launch();"
                  f"const p=await b.newPage({{viewport:{{width:{W},height:{H}}},deviceScaleFactor:2}});"
                  f"await p.goto('file://{src}');await p.waitForTimeout(800);await p.screenshot({{path:'{out}'}});await b.close();}})();")
            subprocess.run(['node', '-e', js], check=True, cwd=tmp); print(out)


if __name__ == '__main__':
    main(*sys.argv[1:3])
