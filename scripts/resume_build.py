#!/usr/bin/env python3
"""Noah's two resumes (finance, baseball R&D) as one-page DOCX + PDF for /about/ (Dec 8 2026).

Sources: data/resume/header.json (name and contact lines, no phone) and data/resume/master.json, the one master copy of
every resume detail (Noah, Dec 8: nothing is ever lost, even what no one-pager carries). Each bullet holds its fullest text,
and `in` names the versions that carry it, with that version's own wording, label or `drop` rank where they differ; each
group's `order` lists its bullets by version and each item's `rank` its place. Three versions: finance and mlb_rd (one page
each, his order for that audience) and full (every detail, as many pages as it takes). Nothing here is written by the script. Numbers that move are placeholders
filled from the site's live files (VALUES below), floored to the hundred so a resume only changes when one is passed.

Layout copies his originals: scripts/data/resume/template.docx is his file with the body emptied (styles,
numbering, page and margins kept), and the body is written the way his was (Arial 9.5, bold label then text).
Fit: LibreOffice renders the PDF; if it runs past one page the Normal line spacing is tightened in steps down to
LINE_MIN, then the bullet with the highest `drop` (least important for that audience) is left out and the spacing
starts again from his value. Bullets with no `drop` are never left out.

  python3 scripts/resume_build.py          rebuild when the content or a live value changed (needs soffice)
  python3 scripts/resume_build.py --force  rebuild both
  python3 scripts/resume_build.py --need   exit 0 when a rebuild is due, 1 when not (no soffice needed)
  python3 scripts/resume_build.py --test   check the source files and the built files against them

Out: static/resume/<file>.docx and .pdf (three versions), data/resume/state.json (hash, date, spacing, bullets left out).
"""
import hashlib, html, json, math, os, re, shutil, subprocess, sys, tempfile, zipfile
from datetime import datetime, timezone

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, 'data', 'resume')
OUT = os.path.join(ROOT, 'static', 'resume')
TEMPLATE = os.path.join(ROOT, 'scripts', 'data', 'resume', 'template.docx')
STATE = os.path.join(SRC, 'state.json')
KINDS = ['finance', 'mlb_rd', 'full']
LINE_MIN, LINE_STEP = 228, 6
VERSION = 1  # bump when the layout code changes so both files rebuild


def _x_followers():
    s = json.load(open(os.path.join(ROOT, 'data', 'arkndjl_socials.json')))['series']
    n = max((r.get('x') or 0) for r in s[-20:])
    return n // 100 * 100 if n < 10000 else n // 500 * 500


def _tests():
    return json.load(open(os.path.join(ROOT, 'data', 'arklog.json')))['tests'] // 50 * 50


VALUES = {'x_followers': _x_followers, 'tests': _tests}


def values():
    out = {}
    for k, f in VALUES.items():
        v = f()
        out[k] = f'{v:,}'
    return out


def master():
    return json.load(open(os.path.join(SRC, 'master.json')))


def project(m, kind, ver):
    """one version's bullets from a group of the master, in that version's order"""
    by = {b['id']: b for b in m['bullets']}
    out = []
    for i in m['order'].get(kind, []):
        b = by[i]
        v = b['in'].get(kind, {}) if kind != 'full' else b['in'].get('full', {})
        if kind != 'full' and kind not in b['in']:
            continue
        o = {'label': v.get('label', b['label']), 'text': v.get('text', b['text'])}
        if v.get('drop'):
            o['drop'] = v['drop']
        out.append(o)
    return out


def load(kind):
    """the version `kind` of the master in the shape body() draws"""
    m = master()
    v = m['versions'][kind]
    doc = {'title': v['title'], 'file': v['file'], 'line': v['line'], 'pages': v['pages'], 'sections': []}
    for s in m['sections']:
        S = {'title': s['title']}
        if s.get('items'):
            its = [i for i in s['items'] if kind in i['rank']]
            S['items'] = []
            for it in sorted(its, key=lambda i: i['rank'][kind]):
                I = {'org': it['org'], 'sub': it.get('sub', ''), 'dates': it['dates']}
                I['lines'] = [ln['in'][kind].get('text', ln['text']) for ln in it.get('lines', []) if kind in ln['in']]
                I['bullets'] = project(it, kind, None)
                S['items'].append(I)
        if s.get('bullets'):
            S['bullets'] = project(s, kind, None)
        doc['sections'].append(S)
    return doc


def fill(s, vals):
    return re.sub(r'\{(\w+)\}', lambda m: vals[m.group(1)], s)


def esc(s):
    return html.escape(s, quote=False)


def run(t, bold=False, size=None):
    rp = '<w:b/>' if bold else '<w:b w:val="0"/>'
    rp += '<w:color w:val="000000"/>' + (f'<w:sz w:val="{size}"/>' if size else '')
    sp = ' xml:space="preserve"' if t != t.strip() else ''
    return f'<w:r><w:rPr>{rp}</w:rPr><w:t{sp}>{esc(t)}</w:t></w:r>'


def link(t, rid):
    return (f'<w:hyperlink r:id="{rid}"><w:r><w:rPr><w:color w:val="000000"/><w:u w:val="none"/></w:rPr>'
            f'<w:t>{esc(t)}</w:t></w:r></w:hyperlink>')


def bullet(b, vals):
    lab = (run(b['label'] + ': ', True)) if b.get('label') else ''
    return f'<w:p><w:pPr><w:pStyle w:val="ListBullet"/></w:pPr>{lab}{run(fill(b["text"], vals))}</w:p>'


def body(header, doc, vals, skip):
    rels, ps = [], []
    ps.append(f'<w:p><w:pPr><w:spacing w:after="0"/><w:jc w:val="center"/></w:pPr>{run(header["name"], True, 36)}</w:p>')
    for line in header['contact']:
        parts = []
        for i, c in enumerate(line):
            if i: parts.append(run(' | '))
            if c.get('u'):
                rid = f'rId{100 + len(rels)}'; rels.append((rid, c['u'])); parts.append(link(c['t'], rid))
            else:
                parts.append(run(c['t']))
        ps.append(f'<w:p><w:pPr><w:jc w:val="center"/></w:pPr>{"".join(parts)}</w:p>')
    for s in doc['sections']:
        ps.append('<w:p><w:pPr><w:keepNext/><w:spacing w:before="100" w:after="40"/><w:pBdr><w:bottom w:val="single" '
                  f'w:sz="6" w:space="1" w:color="000000"/></w:pBdr></w:pPr>{run(s["title"], True, 21)}</w:p>')
        for it in s.get('items', []):
            ps.append('<w:p><w:pPr><w:keepNext/><w:tabs><w:tab w:pos="10800" w:val="right"/></w:tabs><w:spacing w:before="60"/>'
                      f'</w:pPr>{run(it["org"], True)}{run(" | " + it["sub"]) if it.get("sub") else ""}'
                      f'<w:r><w:rPr><w:b w:val="0"/><w:color w:val="000000"/></w:rPr><w:tab/><w:t>{esc(it["dates"])}</w:t></w:r></w:p>')
            for ln in it.get('lines', []):
                ps.append(f'<w:p><w:pPr><w:spacing w:after="0"/></w:pPr>{run(fill(ln, vals))}</w:p>')
            ps += [bullet(b, vals) for b in it.get('bullets', []) if b_id(s, it, b) not in skip]
        ps += [bullet(b, vals) for b in s.get('bullets', []) if b_id(s, None, b) not in skip]
    return ''.join(ps), rels


def b_id(s, it, b):
    return f'{(it or {}).get("org") or s["title"]} :: {b.get("label") or b["text"][:30]}'


def droppable(doc):
    out = []
    for s in doc['sections']:
        for it in s.get('items', []):
            out += [(b['drop'], b_id(s, it, b)) for b in it.get('bullets', []) if b.get('drop')]
        out += [(b['drop'], b_id(s, None, b)) for b in s.get('bullets', []) if b.get('drop')]
    return [i for _, i in sorted(out, reverse=True)]


def write_docx(path, header, doc, vals, skip, line):
    z = zipfile.ZipFile(TEMPLATE)
    xml_body, rels = body(header, doc, vals, skip)
    o = zipfile.ZipFile(path, 'w', zipfile.ZIP_DEFLATED)
    for n in z.namelist():
        b = z.read(n).decode('utf-8')
        if n == 'word/document.xml':
            b = b.replace('<w:body>', '<w:body>' + xml_body, 1)
        elif n == 'word/_rels/document.xml.rels':
            b = b.replace('</Relationships>', ''.join(
                f'<Relationship Id="{r}" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/hyperlink" '
                f'Target="{html.escape(u)}" TargetMode="External"/>' for r, u in rels) + '</Relationships>')
        elif n == 'word/styles.xml':
            b = re.sub(r'(w:styleId="Normal">.*?w:line=")\d+', lambda m: m.group(1) + str(line), b, count=1, flags=re.S)
        elif n == 'docProps/core.xml':
            b = re.sub(r'<dc:title/>', f'<dc:title>{esc(doc["file"].replace("_", " "))}</dc:title>', b)
            b = re.sub(r'<dc:creator>.*?</dc:creator>', '<dc:creator>Noah Dengler</dc:creator>', b)
            b = re.sub(r'<dc:description>.*?</dc:description>', '<dc:description/>', b)
        o.writestr(n, b)
    o.close()


def soffice():
    for c in ('soffice', 'libreoffice'):
        if shutil.which(c):
            return c
    sys.exit('resume_build: LibreOffice (soffice) is needed to render the PDF')


def pages(pdf):
    return len(re.findall(rb'/Type\s*/Page[^s]', open(pdf, 'rb').read()))


def render(docx, outdir):
    subprocess.run([soffice(), '--headless', '--convert-to', 'pdf', '--outdir', outdir, docx],
                   check=True, capture_output=True, timeout=180)
    return os.path.join(outdir, os.path.basename(docx)[:-5] + '.pdf')


def fit(kind, header, doc, vals):
    if not doc.get('pages'):
        tmp = tempfile.mkdtemp()
        dx = os.path.join(tmp, doc['file'] + '.docx')
        write_docx(dx, header, doc, vals, set(), doc['line'])
        return dx, render(dx, tmp), doc['line'], []
    order = droppable(doc)
    skip = []
    tmp = tempfile.mkdtemp()
    while True:
        line = doc['line']
        while True:
            dx = os.path.join(tmp, doc['file'] + '.docx')
            write_docx(dx, header, doc, vals, set(skip), line)
            pdf = render(dx, tmp)
            if pages(pdf) == 1:
                return dx, pdf, line, skip
            if line - LINE_STEP < LINE_MIN:
                break
            line -= LINE_STEP
        if not order:
            sys.exit(f'resume_build: {kind} runs past one page with every droppable bullet left out')
        skip.append(order.pop(0))


def digest(kind, header, doc, vals):
    used = {k: v for k, v in vals.items() if '{' + k + '}' in json.dumps(doc)}
    blob = json.dumps([VERSION, header, doc, used], sort_keys=True) + hashlib.sha1(open(TEMPLATE, 'rb').read()).hexdigest()
    return hashlib.sha1(blob.encode()).hexdigest()[:16], used


def state():
    return json.load(open(STATE)) if os.path.exists(STATE) else {}


def due(force=False):
    header, vals, st, out = json.load(open(os.path.join(SRC, 'header.json'))), values(), state(), []
    for k in KINDS:
        doc = load(k)
        h, _ = digest(k, header, doc, vals)
        files = [os.path.join(OUT, doc['file'] + e) for e in ('.pdf', '.docx')]
        if force or st.get(k, {}).get('hash') != h or not all(os.path.exists(f) for f in files):
            out.append(k)
    return out


def build(kinds):
    header, vals, st = json.load(open(os.path.join(SRC, 'header.json'))), values(), state()
    os.makedirs(OUT, exist_ok=True)
    for k in kinds:
        doc = load(k)
        h, used = digest(k, header, doc, vals)
        dx, pdf, line, skip = fit(k, header, doc, vals)
        shutil.copy(dx, os.path.join(OUT, doc['file'] + '.docx'))
        shutil.copy(pdf, os.path.join(OUT, doc['file'] + '.pdf'))
        st[k] = {'pages': pages(os.path.join(OUT, doc['file'] + '.pdf')), 'hash': h, 'built': datetime.now(timezone.utc).strftime('%Y-%m-%d'), 'title': doc['title'],
                 'file': doc['file'], 'line': line, 'left_out': skip, 'values': used}
        print(f'resume_build: {k} {st[k]["pages"]} page(s) at line {line}' + (f', left out {skip}' if skip else ''))
    json.dump(st, open(STATE, 'w'), indent=1)


BAD = [('—', 'em dash'), ('--', 'double hyphen as a dash')]


def test(quiet=False):
    errs = []
    header, vals = json.load(open(os.path.join(SRC, 'header.json'))), values()
    if re.search(r'\(\d{3}\)\s*\d{3}-\d{4}|\b\d{3}-\d{3}-\d{4}\b', json.dumps(header)):
        errs.append('header.json holds a phone number; the repo is public')
    m = master()
    for s in m['sections']:
        for g in s.get('items', []) + [s]:
            placed = {i for o in g.get('order', {}).values() for i in o}
            for b in g.get('bullets', []):
                if b['id'] not in placed:
                    errs.append(f'master: {b["id"]} in {g.get("org") or g["title"]} is in no version')
    st = state()
    for k in KINDS:
        doc = load(k)
        txt = json.dumps(doc, ensure_ascii=False)
        for ch, name in BAD:
            if ch in txt:
                errs.append(f'{k}: {name}')
        for m in re.findall(r'\{(\w+)\}', txt):
            if m not in vals:
                errs.append(f'{k}: unknown value {{{m}}}')
        if re.search(r'[\U0001F300-\U0001FAFF]', txt):
            errs.append(f'{k}: emoji')
        ids = droppable(doc)
        if len(ids) != len(set(ids)):
            errs.append(f'{k}: two droppable bullets share a label')
        for e in ('.pdf', '.docx'):
            if not os.path.exists(os.path.join(OUT, doc['file'] + e)):
                errs.append(f'{k}: static/resume/{doc["file"]}{e} missing')
        pdf = os.path.join(OUT, doc['file'] + '.pdf')
        if os.path.exists(pdf) and doc.get('pages') and pages(pdf) != doc['pages']:
            errs.append(f'{k}: the PDF is {pages(pdf)} pages')
        if k not in st:
            errs.append(f'{k}: not in data/resume/state.json')
    if not quiet:
        for e in errs:
            print('resume_build --test:', e)
        print('resume_build --test:', 'ok' if not errs else f'{len(errs)} problem(s)')
    return errs


if __name__ == '__main__':
    a = sys.argv[1:]
    if '--test' in a:
        sys.exit(1 if test() else 0)
    if '--need' in a:
        d = due()
        print('resume_build: due ' + ', '.join(d) if d else 'resume_build: both resumes current')
        sys.exit(0 if d else 1)
    d = due('--force' in a)
    if d:
        build(d)
    else:
        print('resume_build: both resumes current')
