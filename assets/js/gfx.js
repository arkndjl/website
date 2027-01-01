// Copyright (c) 2025-2026 Noah Dengler. All rights reserved. See LICENSE.
(function () {
  if (window.__arkGfx) return; window.__arkGfx = true;
  var W, H, PAD = 44;   // the backdrop margin around the window: enough to read as a window, no more
  var C = { bg: '#4a3b6b', face: '#4a3b6b', well: '#3a2d56', light: '#c8c7ff', dark: '#241a3a', title: '#5b46c2', teal: '#7fffd4', lilac: '#c8c7ff', white: '#ffffff', down: '#ff9ec7' };
  var PLAT = '#b9f2ff';   // ARK stars: flat platinum; 5-star+ adds the moving platinum sheen (plusStars)
  var FONT = '"MS PGothic Pixel", "MS PGothic", monospace';
  // college WAR a season per AV (scripts/cfb_av.mjs): team-builder values are AV at FV, drawn as WAR
  var WARK = {{ with site.Data.cfb_war_backtest }}{{ .constants.cwarPerAv }}{{ else }}0.0953{{ end }};
  // the sport's short link (static/_redirects): /cfb -> /arkboard/college-football/, the hash carried through
  var SITE = 'arkndjl.net/' + ([[/^\/1nt/i, '1nt'], [/^\/laursen_111/i, 'laursen_111'], [/college-football/, 'cfb'], [/college-basketball/, 'cbb'], [/arkboard\/nfl/, 'nfl'], [/arkboard\/nba/, 'nba'],
    [/arkboard\/nhl/, 'nhl'], [/hockey-prospects/, 'hockey'], [/soccer-prospects/, 'u22'], [/arkboard\/soccer/, 'soccer'], [/arkboard\/baseball/, 'baseball'], [/arkboard\/counter-strike/, 'cs2'],
    [/arkboard\/predictions/, 'picks'], [/arkboard\/arklist/, 'arklist'], [/arkboard\/process/, 'process'], [/^\/process/, 'process'],
    // a board with no short link (tennis, ARKRANKING, games) prints its own path, so the #tab on the card opens
    [/^\/arkboard\/[a-z0-9-]+\/?$/, location.pathname.replace(/^\/|\/$/g, '')], [/./, 'arkboard']].filter(function (x) { return x[0].test(location.pathname); })[0][1]);
  // the short link a graphic prints: the sport's short path plus the tab it came from (#<tab>), or a player (#<board>:p=<key>)
  function tabLink(win) { var t = win && win.closest('[data-tab]'); t = t && t.getAttribute('data-tab'); return SITE + (t && !/(1nt|laursen_111)$/.test(SITE) ? '#' + String(t).toLowerCase().replace(/[^a-z0-9]+/g, '-').replace(/^-|-$/g, '') : ''); }
  function txt(el) { return (el && el.textContent || '').replace(/\s+/g, ' ').trim(); }
  // HTML entities left in JSON a page carries (TA&amp;M) come out as their characters, in every string of the object
  function unent(o) {
    if (typeof o === 'string') return /&[#a-z0-9]+;/i.test(o) ? o.replace(/&(amp|lt|gt|quot|#39|apos);/g, function (m, e) { return { amp: '&', lt: '<', gt: '>', quot: '"', '#39': "'", apos: "'" }[e]; }) : o;
    if (Array.isArray(o)) return o.map(unent);
    if (o && typeof o === 'object') Object.keys(o).forEach(function (k) { o[k] = unent(o[k]); });
    return o;
  }
  // a photo from another site (ESPN, Wikimedia) loads with CORS so the canvas can still be saved
  // On3 recruit photos come through the site's own /api/photo (worker/site.js): On3's CDN sends CORS headers unreliably
  var IMG_WAIT = 8000;   // a photo or logo host that never answers: the card is drawn without it, not left waiting
  function loadPhoto(src) {
    // a source given as a whole URL (CBB class rows: .../format=auto/https://on3static.com/uploads/...) is cut to its path, the only form /api/photo serves
    if (src) src = src.replace(/(\/cdn-cgi\/image\/[^/]+\/)https?:\/\/on3static\.com\//, '$1').replace(/^https:\/\/on3static\.com\/(?=cdn-cgi\/image\/)/, '/api/photo/');
    return new Promise(function (res) { if (!src) return res(null); var i = new Image(); i.crossOrigin = 'anonymous'; i.onload = function () { res(i); }; i.onerror = function () { res(null); }; setTimeout(function () { res(null); }, IMG_WAIT); i.src = src; });
  }
  // an on-theme picture frame: raised bevel, a dark inner line, the photo cover-cropped from the top
  function photoFrame(g, img, x, y, w, h) {
    g.fillStyle = C.face; g.fillRect(x, y, w, h); bevel(g, x, y, w, h, true, 6);
    g.fillStyle = C.dark; g.fillRect(x + 12, y + 12, w - 24, h - 24);
    g.fillStyle = C.well; g.fillRect(x + 15, y + 15, w - 30, h - 30);
    if (img) {
      var iw = w - 30, ih = h - 30, s = Math.max(iw / img.width, ih / img.height), sw = iw / s, sh = ih / s;
      g.drawImage(img, (img.width - sw) / 2, 0, sw, sh, x + 15, y + 15, iw, ih);
    } else {   // the site's face.svg silhouette, drawn as its 16x16 pixel grid
      var u = Math.floor(Math.min(w - 30, h - 30) / 16), ox = x + (w - 16 * u) / 2, oy = y + h - 15 - 16 * u;
      g.fillStyle = 'rgba(154,140,196,0.55)';
      [[3, 6, 9], [4, 5, 10], [5, 5, 10], [6, 5, 10], [7, 5, 10], [8, 6, 9], [9, 7, 8], [10, 6, 9], [11, 4, 11], [12, 3, 12], [13, 3, 12], [14, 3, 12], [15, 3, 12]]
        .forEach(function (r) { g.fillRect(ox + r[1] * u, oy + r[0] * u, (r[2] - r[1] + 1) * u, u); });
    }
    // pixel corner studs
    g.fillStyle = C.teal; [[x + 4, y + 4], [x + w - 10, y + 4], [x + 4, y + h - 10], [x + w - 10, y + h - 10]].forEach(function (p) { g.fillRect(p[0], p[1], 6, 6); });
  }
  // team logos are drawn smooth at full resolution, as served; the rest of the card stays pixel-sharp
  // a logo keeps its own shape: fitted inside the w x h box and centred in it (a wide mark is never squashed square)
  function drawLogo(g, img, x, y, w, h) {
    var sm = g.imageSmoothingEnabled, iw = img.naturalWidth || img.width, ih = img.naturalHeight || img.height;
    if (iw && ih) { var r = Math.min(w / iw, h / ih), dw = iw * r, dh = ih * r; x += (w - dw) / 2; y += (h - dh) / 2; w = dw; h = dh; }
    g.imageSmoothingEnabled = true; g.imageSmoothingQuality = 'high';
    g.drawImage(img, x, y, w, h);
    g.imageSmoothingEnabled = sm;
  }
  // an image from another site loads with CORS, so a hotlinked logo can't taint the canvas and block the save (no CORS: no logo)
  // a dark team logo (data/dark_logos.json, assets/js/logorim.js) with a thin pale rim, as the pages draw it
  function rimLogo(i, src) {
    if (!i || !window.__arkDarkLogo || !window.__arkDarkLogo(src)) return i;
    var w = i.naturalWidth, h = i.naturalHeight, t = Math.max(1, Math.round(Math.max(w, h) * 0.034)), c = document.createElement('canvas'), m = document.createElement('canvas'), k;
    if (!w || !h) return i;
    c.width = m.width = w + 2 * t; c.height = m.height = h + 2 * t;
    var a = m.getContext('2d'), g = c.getContext('2d');
    for (k = 0; k < 16; k++) a.drawImage(i, t + Math.cos(k * Math.PI / 8) * t, t + Math.sin(k * Math.PI / 8) * t);
    a.globalCompositeOperation = 'source-in'; a.fillStyle = '#d7d5ff'; a.fillRect(0, 0, m.width, m.height);
    g.drawImage(m, 0, 0); g.drawImage(i, t, t); c.naturalWidth = c.width; c.naturalHeight = c.height;
    return c;
  }
  function loadImg(src) {
    return new Promise(function (res) { if (!src) return res(null); var i = new Image(); if (new URL(src, location.href).origin !== location.origin) i.crossOrigin = 'anonymous'; i.onload = function () { res(rimLogo(i, src)); }; i.onerror = function () { res(null); }; setTimeout(function () { res(null); }, IMG_WAIT); i.src = src; });
  }
  function capHead(h) { return /^x[A-Z]/.test(h) || /^NHLe$/.test(h) || /^p([OD]-)?(ARK|WAR|XP)/.test(h) ? h : h.toUpperCase(); }   // xNIL keeps its x, NHLe its e, pARKPM its p
  function bevel(g, x, y, w, h, raised, t) {
    t = t || 3;
    g.fillStyle = raised ? C.light : C.dark; g.fillRect(x, y, w, t); g.fillRect(x, y, t, h);
    g.fillStyle = raised ? C.dark : C.light; g.fillRect(x, y + h - t, w, t); g.fillRect(x + w - t, y, t, h);
  }

  // sets the font at the largest size from hi down to lo at which the text fits w, cut only past lo; returns the text
  function stepFit(g, s, w, hi, lo) { for (var z = hi; ; z -= 2) { g.font = z + 'px ' + FONT; if (z <= lo || g.measureText(s).width <= w) return fit(g, s, w); } }

  // mock draft trade tags, drawn after the team: a pick already traded is a solid lilac tag ("via GB"), a
  // projected trade a dashed teal outline ("⇅ NYJ"). Tag text is a step below the row's text.
  function tagSz(sz) { return sz >= 48 ? 32 : 24; }
  function tagsW(c, sz) {
    if (!c.tags) return 0; var f = g0font(sz), w = 0;
    c.tags.forEach(function (t) { w += t.kind === 'px' ? 12 + 9 * Math.max(2, Math.round(tagSz(sz) / 12)) : 12 + f.measure(t.t) + 16; }); return w;
  }
  var mctx = document.createElement('canvas').getContext('2d');
  function g0font(sz) { mctx.font = tagSz(sz) + 'px ' + FONT; return { measure: function (t) { return mctx.measureText(t).width; } }; }
  function tagBox(g, t, x, cy, ts) {
    if (t.kind === 'px') return stMark(g, t.px, x, cy, 9 * Math.max(2, Math.round(ts / 12)));   // a commitment mark, no box
    var w = g.measureText(t.t).width + 16, h = Math.round(ts * 1.25), y = Math.round(cy - h / 2);
    if (t.real || t.kind === 'value' || t.kind === 'lilac') {        // solid: lilac (traded pick, NBA contract) or teal (value, two-way)
      g.fillStyle = C.title; g.fillRect(x + 3, y + 3, w, h);        // pixel drop shadow
      g.fillStyle = t.real || t.kind === 'lilac' ? C.lilac : C.teal; g.fillRect(x, y, w, h);
      g.fillStyle = C.dark; g.fillText(t.t, x + 8, cy);
    } else if (t.kind === 'injl') {                                  // out long (injury tag, OUT chip): purple, lilac ink, as on the site
      g.fillStyle = C.dark; g.fillRect(x + 3, y + 3, w, h);
      g.fillStyle = '#5b46c2'; g.fillRect(x, y, w, h);
      g.fillStyle = C.lilac; g.fillText(t.t, x + 8, cy);
    } else if (t.kind === 'reach') {                                 // pink outline on dark, as on the site
      g.fillStyle = C.title; g.fillRect(x + 3, y + 3, w, h);
      g.fillStyle = C.dark; g.fillRect(x, y, w, h);
      g.fillStyle = C.down; g.fillRect(x, y, w, 3); g.fillRect(x, y + h - 3, w, 3); g.fillRect(x, y, 3, h); g.fillRect(x + w - 3, y, 3, h);
      g.fillText(t.t, x + 8, cy);
    } else {
      g.fillStyle = C.teal;                                          // dashed outline, 3 px pixels
      for (var dx = 0; dx < w; dx += 9) { g.fillRect(x + dx, y, Math.min(5, w - dx), 3); g.fillRect(x + dx, y + h - 3, Math.min(5, w - dx), 3); }
      for (var dy = 0; dy < h; dy += 9) { g.fillRect(x, y + dy, 3, Math.min(5, h - dy)); g.fillRect(x + w - 3, y + dy, 3, Math.min(5, h - dy)); }
      g.fillText(t.t, x + 8, cy);
    }
    return w;
  }
  // commitment marks (Noah, Dec 5; layouts/partials/recstatus.html): signed = a solid teal box with the check knocked out,
  // committed = a lilac outline box with a check in it, 9 x 9; returns the width drawn
  var RC_ST = { sg: ['#########', '#########', '#######.#', '######.##', '#.###.###', '##.#.####', '###.#####', '#########', '#########'],
    vb: ['#########', '#.......#', '#......##', '#.....#.#', '##...#..#', '#.#.#...#', '#..#....#', '#.......#', '#########'] };
  function stMark(g, k, x, cy, sz) {
    var P = RC_ST[k]; if (!P) return 0; var n = P.length, u = Math.max(2, Math.round(sz / 9)), y0 = Math.round(cy - n / 2 * u); x = Math.round(x);   // sz = the mark's size (9 cells)
    g.fillStyle = k === 'sg' ? C.teal : C.lilac;
    P.forEach(function (r, ry) { for (var cx = 0; cx < n; cx++) if (r[cx] === '#') g.fillRect(x + cx * u, y0 + ry * u, u, u); });
    return n * u;
  }
  // the key to the two marks, left to right from x at the middle line cy: filled "signed", hollow "committed"; returns its width
  function stKey(g, x, cy, sz, col) {
    var x0 = x; g.textBaseline = 'middle'; g.textAlign = 'left';
    [['sg', 'signed'], ['vb', 'committed']].forEach(function (it, i) {
      x += stMark(g, it[0], x, cy, sz) + Math.round(sz * .35); g.fillStyle = col || C.lilac; g.fillText(it[1], x, cy); x += g.measureText(it[1]).width + (i ? 0 : Math.round(sz * .9));
    });
    return x - x0;
  }
  function drawTags(g, tags, x, cy, sz) {
    var f = g.font; g.font = tagSz(sz) + 'px ' + FONT; x += 12;
    tags.forEach(function (t) { x += tagBox(g, t, x, cy, tagSz(sz)) + 16; });
    g.font = f;
  }
  // the key, right-aligned in the subtitle strip; returns its width
  function legend(g, right, cy, real, proj, st) {
    g.font = '32px ' + FONT;
    var items = [], x, sw = 0;
    if (st) {   // the signed / committed key (Noah, Dec 5), ahead of the trade keys
      sw = 27 + 9 + g.measureText('signed').width + 24 + 27 + 9 + g.measureText('committed').width + ((real || proj) ? 28 : 0);
    }
    if (real) items.push([{ t: 'via', real: true }, 'real trade']);
    if (proj) items.push([{ t: '⇅', real: false }, 'projected']);
    var w = items.reduce(function (a, it) { return a + g.measureText(it[0].t).width + 16 + 12 + g.measureText(it[1]).width + 28; }, 0);
    x = right - w - sw;
    if (st) { stKey(g, x, cy, 27); x += sw; }
    items.forEach(function (it) {
      x += tagBox(g, it[0], x, cy, 32) + 12;
      g.fillStyle = C.lilac; g.fillText(it[1], x, cy); x += g.measureText(it[1]).width + 28;
    });
    return w + sw + 24;
  }

  // ---- table graphics -----------------------------------------------------------------------------------
  // What's on screen (filters and sort included), as many rows as the "rows" picker next to the GFX button
  // asks for (default 30, up to 100). Layout by count: up to 13 rows one panel at 16:9; 14-34 one panel on a 4:5
  // portrait (34: a full mock round); past 34 one panel, two panels or a numbered set of 4:5 cards, whichever keeps every column
  // at 32 px or more on the fewest cards (the planner in build). Rows fill the canvas. A subtitle says what's shown:
  // how many, the filters in force and the sort.
  // The mock draft adds a round picker (a whole round, whatever the filters) and a trade list under the table.
  // A league table (one row per team: NHL/NFL 32, NBA 30, a soccer league 18-20) starts at "all", so every team is on it.
  var ROWS_DEFAULT = 30, ROWS_MAX = 100, ROWS_OPTS = [10, 15, 20, 25, 30, 40, 50, 60, 75, 100];
  function rowsWanted(win, btn) {
    var sel = btn.parentNode && btn.parentNode.querySelector('.gfx-rows select');
    if (btn.hasAttribute('data-gfx-all')) return Infinity;   // every row (the week's picks)
    if (sel && sel.value === 'all') return ROWS_MAX;
    return +(sel && sel.value) || ROWS_DEFAULT;
  }
  // name, position, class, team, FV and the sorted column stay on every graphic: when columns have to go for width, these go last
  var NAME_COL = /^(player|recruit|goalie|coach|qb|team|club|matchup|match|game|bet|lineup|unit)$/i, POS_COL = /^(pos|position)$/i, CLASS_COL = /^(class|cls|yr|year)$/i, TEAM_COL = /^(team|school|club|org)$/i, FV_COL = /^x?fv$/i;
  function isTeamTable(heads) {
    var key = heads.filter(function (h) { return !/^(rk|#|spot|lg)$/i.test(h.replace(/!$/, '')); })[0] || '';
    return /^(team|club)$/i.test(key);
  }
  // rookie and prospect boards (college, prospects pages, mocks, draft, rookie and recruit tabs): age sits beside the
  // name and position and is never dropped
  var AGE_COL = /^age$/i;
  function isYouth(win) {
    if (win.closest('[data-rookies], .cfbm, [data-cfb], [data-cbb], .rookies') || win.matches('[data-rookies], .cfbm, [data-cfb], [data-cbb], .rookies')) return true;
    if (/college-|prospects/.test(location.pathname)) return true;
    var t = txt(win.querySelector('.win__title-text')), tab = win.getAttribute('data-tab') || '';
    return /rookie|fresh|first-year|mock|draft|prospect|recruit|redshirt|young|under-2\d|class/i.test(t + ' ' + tab);
  }
  function filterSummary(win) {
    var bits = [], bar = win.querySelector('form');
    if (bar) {
      var chip = bar.querySelector('.cfb__chip.is-on[data-pos]'); if (chip && chip.dataset.pos) bits.push(chip.dataset.pos);
      // a view chip that changes what the rows are (lineups: 5-man, trios, pairs) names itself on the subtitle
      [].slice.call(bar.querySelectorAll('.cfb__chip.is-on[data-gfx-chip]')).forEach(function (c) { bits.push(c.getAttribute('data-gfx-chip') || txt(c)); });
      [].slice.call(bar.elements).forEach(function (el) {
        if (!el.name || el.type === 'button' || el.type === 'reset') return;
        if (el.type === 'checkbox') { if (el.checked) { var l = el.closest('label'); bits.push(l ? txt(l) : el.name); } return; }
        if (!el.value || el.hasAttribute('data-gfx-season')) return;   // a past season goes in the title, not the subtitle
        var lab = el.closest('label'), name = lab ? txt(lab.querySelector('span')).toLowerCase() : el.name;
        if (el.type === 'search') bits.push('"' + el.value + '"');
        else if (el.tagName === 'SELECT') { var o = el.options[el.selectedIndex]; if (o && /^(any|all)$/i.test(o.text.trim())) return; bits.push((/≤|≥/.test(name) ? name + ' ' : '') + (o ? o.text : el.value)); }
      });
    }
    var th = win.querySelector('th[aria-sort]'), sort = th ? txt(th).toLowerCase() : '';
    var tf = win.querySelector('th.is-sorted, th[data-sorted]'); if (!th && tf) sort = txt(tf).toLowerCase();
    return { filters: bits, sort: sort && sort !== 'rk' ? 'sorted by ' + sort + (th && th.getAttribute('aria-sort') === 'ascending' ? ' ↑' : '') : '' };
  }

  // index (in hcells) of the column the rows are ordered by, or -1 for the board's own order. A sort on RK means the board's
  // order, unless a "rank by" view drives it: then the view's column, marked is-key in the rows (VORA, ARKPM, WAR ...).
  function sortedCol(table, hcells) {
    var th = hcells.find(function (h) { return h.hasAttribute('aria-sort'); }) || hcells.find(function (h) { return h.matches('.is-sorted, [data-sorted]'); });
    var i = th ? hcells.indexOf(th) : -1;
    if (i >= 0 && !/^(rk|#|spot|pick)$/i.test(txt(th))) return i;
    var r = [].slice.call(table.tBodies[0].rows).find(function (r) { return !r.classList.contains('cfb__detail') && r.cells.length > 2; });
    var kc = r && [].slice.call(r.cells).findIndex(function (c) { return c.classList.contains('is-key'); });
    return kc >= 0 && r.cells.length === hcells.length ? kc : -1;
  }

  // index (in hcells) of the weekly move column, or -1: a ± / Δ header whose cells are weekly move cells (cfb__wk) or whose
  // hover says it counts from last week / the last post / a date (not a standard error, a pick delta or an outcome gap)
  function weekCol(table, hcells) {
    var r = [].slice.call(table.tBodies[0].rows).find(function (r) { return !r.classList.contains('cfb__detail') && r.cells.length === hcells.length; });
    return hcells.findIndex(function (h, i) {
      if (h.hidden || !/^[±Δ]$/.test(txt(h))) return false;
      if (r && r.cells[i] && r.cells[i].classList.contains('cfb__wk')) return true;
      return /since|last (week|7 days)|over the last week/i.test(h.getAttribute('title') || '');
    });
  }

  // what a table GFX column holds, for its cell tint: 'id' (text, logos: no cell), 'delta' (a move), 'rate' (%, per game),
  // 'count' (games, minutes, age, size, records) or 'value' (every other number)
  var COUNT_COL = /^(age|g|gp|gs|mp|min|mpg|toi|snaps|ht|wt|yrs?|n|w|l|t|d|otl|w-l|record|rec|starts|maps|rounds|matches|played|pl|att|commits|pick|pk|rd|seed|exp|nhl gp|wt\. gp|ip|pa|ab|poss|sample)$/i;
  var RATE_COL = /%|\/|^per |pct|rate$|^p\(|^odds|^prob|^usg|^ts$|^efg$|share/i;
  function colKind(head, cells, first, wk, age) {
    if (first || NAME_COL.test(head) || POS_COL.test(head) || CLASS_COL.test(head) || TEAM_COL.test(head)) return 'id';
    var f = cells.filter(function (c) { return c.t && !/^[-–—]$/.test(c.t); });
    if (cells.filter(function (c) { return c.img || c.flag; }).length * 2 > cells.length) return 'id';
    var numb = f.filter(function (c) { return /^[#~≈˜+−\-$<>]{0,2}\.?\d[\d,.:'"\/\-–]*\s*(%|[kKmMbB]|st|nd|rd|th|pp)?$/.test(c.t) || /^[▲▼]\s*\d/.test(c.t); }).length;
    if (wk || /^[±Δ]|Δ$|^chg$|^move$/i.test(head)) return f.length && numb * 2 < f.length && !wk ? 'id' : 'delta';
    if (!f.length || numb * 10 < f.length * 6) return 'id';
    if (age || COUNT_COL.test(head) || f.filter(function (c) { return /^\d+-\d+(-\d+)?$/.test(c.t); }).length * 2 > f.length) return 'count';
    if (RATE_COL.test(head) || f.filter(function (c) { return /%$/.test(c.t) || /^[+−-]?\.\d+$/.test(c.t); }).length * 2 > f.length) return 'rate';
    return 'value';
  }
  async function build(win, btn) {
    var table = win.querySelector('table'); if (!table) return null;
    if (table.querySelector('tbody tr[data-cr]')) return buildClassRank(win, btn);
    var hcells = [].slice.call(table.tHead.rows[0].cells), vis = hcells.filter(function (h) { return !h.hidden; });
    // a board that renders only its shown columns (the basketball board swaps xARKPM/Age for Outcome on past seasons): headers by what's shown
    var row0 = [].slice.call(table.tBodies[0].rows).find(function (r) { return !r.classList.contains('cfb__detail') && r.cells.length > 2; });
    if (row0 && vis.length < hcells.length && row0.cells.length === vis.length) hcells = vis;
    var heads = hcells.map(txt);
    // a column name ending in "!" draws only its logo; "name=Label" draws that column under another header
    var iconOnly = {}, relabel = {};
    var want = (win.getAttribute('data-gfx-cols') || '').split(',').map(function (s) { s = s.trim(); var e = s.indexOf('=');
                 if (e > 0) { relabel[s.slice(0, e).trim().toLowerCase()] = s.slice(e + 1).trim(); s = s.slice(0, e).trim(); } return s.toLowerCase(); }).filter(Boolean);
    heads = heads.map(function (h) { return relabel[h.toLowerCase()] || h; });
    want = want.map(function (n) { return (relabel[n.replace(/!$/, '')] || n.replace(/!$/, '')).toLowerCase() + (/!$/.test(n) ? '!' : ''); });
    var idx = want.length ? want.map(function (n) { var io = /!$/.test(n); n = n.replace(/!$/, '');
                              var i = heads.findIndex(function (h) { return h.toLowerCase() === n; }); if (io) iconOnly[i] = 1; return i; }).filter(function (i) { return i >= 0; })
                          : heads.slice(0, 6).map(function (_, i) { return i; });
    // the board's position, class, team and FV columns join the graphic beside the name when the preset leaves them out
    var nameAt = idx.findIndex(function (i) { return NAME_COL.test(heads[i]); });
    if (nameAt >= 0 && !/^(team|club|matchup|match|game|bet)$/i.test(heads[idx[nameAt]])) {
      [POS_COL, CLASS_COL, TEAM_COL, FV_COL].forEach(function (re) {
        if (idx.some(function (i) { return re.test(heads[i]); })) return;
        var j = heads.findIndex(function (h) { return re.test(h); }); if (j < 0) return;
        // only a column the board fills in: at least half of the first rows carry a value
        var body = [].slice.call(table.tBodies[0].rows).filter(function (r) { return r.cells.length > j && !r.classList.contains('cfb__detail'); }).slice(0, 30);
        var filled = body.filter(function (r) { return /[\w\d]/.test(txt(r.cells[j]).replace(/^[-–—]$/, '')); }).length;
        if (body.length && filled * 2 >= body.length) idx.splice(++nameAt, 0, j);
      });
    }
    var youth = isYouth(win), ageI = youth ? heads.findIndex(function (h) { return AGE_COL.test(h); }) : -1;
    if (ageI >= 0 && nameAt >= 0) {
      var ageBody = [].slice.call(table.tBodies[0].rows).filter(function (r) { return r.cells.length > ageI && !r.classList.contains('cfb__detail'); }).slice(0, 30);
      var ageFilled = ageBody.filter(function (r) { return /\d/.test(txt(r.cells[ageI])); }).length;
      if (ageBody.length && ageFilled * 2 >= ageBody.length) {
        var ak = idx.indexOf(ageI); if (ak >= 0) { idx.splice(ak, 1); if (ak < nameAt) nameAt--; }
        var aAt = nameAt + 1;
        while (aAt < idx.length && (FV_COL.test(heads[idx[aAt]]) || POS_COL.test(heads[idx[aAt]]) || /^(if nba|y1 fv)$/i.test(heads[idx[aAt]]))) aAt++;
        idx.splice(aAt, 0, ageI);
      } else ageI = -1;
    } else ageI = -1;
    // the column the table is sorted by (a header click, or the "rank by" view when the order is RK) is on every graphic and
    // never auto-dropped, like FV: added after the name's columns when the preset leaves it out
    var sortI = sortedCol(table, hcells), sortDir = sortI >= 0 && hcells[sortI] ? hcells[sortI].getAttribute('aria-sort') : null;
    if (sortI >= 0 && idx.indexOf(sortI) < 0) {
      var fvAt = idx.findIndex(function (i) { return FV_COL.test(heads[i]); });
      var at0 = fvAt >= 0 ? fvAt + 1 : nameAt >= 0 ? nameAt + 1 : idx.length;
      while (at0 < idx.length && ([POS_COL, CLASS_COL, TEAM_COL, FV_COL].some(function (re) { return re.test(heads[idx[at0]]); }) || idx[at0] === ageI)) at0++;
      idx.splice(at0, 0, sortI);
    }
    // the weekly move column (± rank change / Δ FV change since the last post day, scripts/board_moves.py; ± on the ARK
    // Rankings) rides beside the sorted column on every graphic and is never auto-dropped
    var wkI = weekCol(table, hcells);
    if (wkI >= 0 && idx.indexOf(wkI) < 0) {
      var wAt = sortI >= 0 ? idx.indexOf(sortI) + 1 : nameAt >= 0 ? nameAt + 1 : idx.length;
      while (sortI < 0 && wAt < idx.length && ([POS_COL, CLASS_COL, TEAM_COL, FV_COL].some(function (re) { return re.test(heads[idx[wAt]]); }) || idx[wAt] === ageI)) wAt++;
      idx.splice(wAt, 0, wkI);
    }
    var teamK = idx.findIndex(function (i) { return TEAM_COL.test(heads[i]); });
    var all =[].slice.call(table.tBodies[0].rows).filter(function (r) { return !r.hidden && getComputedStyle(r).display !== 'none' && !r.classList.contains('cfb__detail') && r.cells.length > 2; });
    var need = rowsWanted(win, btn), rows = all.slice(0, need), moreTb = null;
    // a board that renders one page of a longer list (50 rows) hands over the rows past it (table.__gfxRows, set by the board's
    // script); they sit in a hidden tbody while the graphic reads them, so chips keep their colours
    if (isFinite(need) && all.length < need && table.__gfxRows) {
      try { moreTb = document.createElement('tbody'); moreTb.hidden = true; moreTb.innerHTML = table.__gfxRows(need); table.appendChild(moreTb);
        var mr = [].slice.call(moreTb.rows).filter(function (r) { return !r.classList.contains('cfb__detail') && r.cells.length > 2; }).slice(0, need);
        if (mr.length > rows.length) rows = mr; } catch (e) { console.error('gfx rows', e); }
    }
    // the round picker (tables with an Rd column, e.g. the mock draft): every pick of that round, whatever the filters
    var rdPick = btn.parentNode && btn.parentNode.querySelector('.gfx-round select'), rdWant = rdPick && rdPick.value;
    if (rdWant) {
      var rdC = heads.findIndex(function (h) { return h.toLowerCase() === 'rd'; });
      rows = [].slice.call(table.tBodies[0].rows).filter(function (r) { return !r.classList.contains('cfb__detail') && r.cells.length > 2 && txt(r.cells[rdC]) === rdWant; })
        .sort(function (a, b) { return parseFloat(txt(a.cells[0])) - parseFloat(txt(b.cells[0])); });
    }
    // trade list under the table (mock draft): one line per trade among the rows shown, real first, by pick
    var deals = [], seenDeal = {};
    rows.forEach(function (r, ri) { [].slice.call(r.querySelectorAll('.cfbm__trade[data-gd]')).forEach(function (e) {
      var k = e.getAttribute('data-gk'), t = e.getAttribute('data-gd'); if (!t || seenDeal[k]) return; seenDeal[k] = 1;
      deals.push({ real: e.classList.contains('is-real'), t: t, at: parseInt(k.slice(1), 10), row: ri });
    }); });
    deals.sort(function (a, b) { return (b.real - a.real) || a.at - b.at; });
    if (!rows.length) return null;
    var data = await Promise.all(rows.map(async function (r) {
      return Promise.all(idx.map(async function (i) {
        var c = r.cells[i], chip = c && c.querySelector('.fv-chip'), img = c && c.querySelector('img.cfb__logo:not(.gfx-off), img:not(.pxframe img):not(.flag):not(.gfx-off)');
        // text only: the board's marks (ARKLIST star, riser arrow, injury and RB role tags, photos) stay off
        var cc = c && c.cloneNode(true); if (cc) cc.querySelectorAll('.gfx-off, .cfb__star, .cfb__carried, .cfb__warin, .cfb__riser, .cfb__injchip, .injtag, .cfb__rbrole, .cfb__medals, .cfb__upchip, .cfb__movechip, .cfb__multichip, .cfb__valuechip, .cfb__reachchip, .cfb__divtag, .pxframe, .cfbst__more, .nflwar__col, .nflwar__tm, .nflwar__rook, .esea-flag, .nbaxpm__tm, .nbaxpm__od, .brk__meta').forEach(function (e) { e.remove(); });
        var cell = { t: txt(cc).replace(/[▾▴▸★↗]/g, '').trim() };
        // ARK stars (recruit tabs): pixel stars, 5-star+ in platinum with a plus
        var ark = c && c.querySelector('.cfbrc__ark[data-n]');
        if (ark) { var an = +ark.getAttribute('data-n'); cell.t = new Array(Math.floor(Math.min(an, 5)) + 1).join('✦') + (an % 1 ? '✧' : '') + (an > 5 ? '+' : ''); cell.color = PLAT; cell.glow = an > 5; }
        // mock draft trade tags: a pick already traded (solid) or a projected trade (dashed, ⇅)
        var tags = c ? [].slice.call(c.querySelectorAll('.cfbm__trade[data-g], .nbagl__ct[data-g]')) : [];
        // G League contract tags: two-way teal, NBA contract lilac (solid, no legend)
        if (tags.length) cell.tags = tags.map(function (e) { var g = e.getAttribute('data-g'); return e.classList.contains('nbagl__ct') ? { t: g, kind: g === 'TW' ? 'value' : 'lilac' } : { t: g, real: e.classList.contains('is-real') }; });
        // recruit tables: the signed box (filled) or the committed box (hollow) after the school, as on the board
        var stE = c && c.querySelector('.rcst[data-st]'); if (stE) (cell.tags = cell.tags || []).push({ kind: 'px', px: stE.getAttribute('data-st'), t: '' });
        // OVR boards: the injury tag after the name (teal may play, lilac out, purple out long) and the OUT chip, as on the board
        if (c && table.classList.contains('ovr__table')) [].slice.call(c.querySelectorAll('.injtag, .ovr__out')).forEach(function (e) {
          var t = txt(e); if (!t) return; (cell.tags = cell.tags || []).push({ t: t, kind: e.classList.contains('injtag--mid') ? 'value' : e.classList.contains('injtag--long') || e.classList.contains('ovr__out') ? 'injl' : 'lilac' });
        });
        if (img) cell.t = cell.t.replace(/ State$/, ' St.').replace(/^Mississippi /, 'Miss. ');
        if (iconOnly[i] && img) cell.t = '';
        if (chip) { var cs = getComputedStyle(chip); cell.chip = cs.backgroundColor; cell.ink = cs.color; }
        if (img) cell.img = await loadImg(img.currentSrc || img.src);
        // a matchup cell with a logo a side: the second one goes in front of the second team
        var two = img && [].slice.call(c.querySelectorAll('img.cfb__logo')).filter(function (e) { return !e.closest('.pxframe') && !e.classList.contains('gfx-off'); }), sp2 = two && two.length === 2 && /^(.+? (?:vs\.?|at|@) )(.+)$/.exec(cell.t);
        if (sp2 && cell.img) { cell.img2 = await loadImg(two[1].currentSrc || two[1].src); cell.cut = sp2[1].length; }
        // nationality flag beside the name: a pixel sprite (hockey, CS, tennis) or the small flag image (soccer)
        var fl = c && c.querySelector('svg.esea-flag'), fi = c && c.querySelector('img.flag');
        if (fl) cell.flag = await flagImg(fl.getAttribute('data-flag') || (fl.getAttribute('aria-label') || '').toLowerCase());
        else if (fi) cell.flag = await loadImg(fi.currentSrc || fi.src);
        var col = c && (c.querySelector('.cfb__up, .cfb__down') || (c.classList.contains('cfb__up') || c.classList.contains('cfb__down') ? c : null));
        if (col && !ark) cell.color = col.classList.contains('cfb__up') ? C.teal : C.down;
        return cell;
      })).then(async function (cells) {
        // every row carries its team logo: a logo elsewhere in the row, or the window's logo path for the team's code
        if (cells.some(function (c) { return c.img; })) return cells;
        var lg = [].slice.call(r.querySelectorAll('img.cfb__logo')).find(function (e) { return !e.closest('.pxframe'); }), src = lg && (lg.currentSrc || lg.src);
        var tpl = win.getAttribute('data-gfx-logo'), tc = teamK >= 0 ? cells[teamK] : null;
        var sp = r.querySelector('.nbaxpm__tm, .nflwar__tm'), code = tc && tc.t ? tc.t : sp ? txt(sp).split(/[\s·]/)[0] : '';
        if (!src && tpl && code) src = tpl.replace('{}', code.split('/').pop().trim().toLowerCase());
        var at = tc || cells[Math.max(0, nameAt)];
        if (src && at && !at.chip) at.img = await loadImg(src);
        return cells;
      });
    }));
    if (moreTb) moreTb.remove();
    // one logo per row: when the team column carries it, the name goes without
    var nameK = idx.findIndex(function (i) { return NAME_COL.test(heads[i]) && !TEAM_COL.test(heads[i]); });
    if (teamK >= 0 && nameK >= 0 && nameK !== teamK) data.forEach(function (r) { if (r[teamK].img && r[nameK].img) delete r[nameK].img; });
    try { await document.fonts.load('48px "MS PGothic Pixel"'); } catch (e) {}   // draw only once the site face is in; never a fallback face
    await document.fonts.ready;
    var logo = await loadImg('{{ "img/logo-glyph-lilac.svg" | relURL }}');
    var title = txt(win.querySelector('.win__title-text')).replace(/_$/, '').trim(), base = title.split('::')[0].trim();
    // a board showing a past season (the basketball board's season select): that season in the title
    var seas = win.querySelector('select[data-gfx-season]');
    if (seas && seas.value) { var st = seas.options[seas.selectedIndex].text; base = /\d{4}-\d{2}/.test(base) ? base.replace(/\d{4}-\d{2}/, st) : base + ' ' + st; title = title.replace(/^[^:]*/, base + ' '); }
    // title by what it shows: "top 30", "top 14 QB" filtered to one position, or the mock draft's round(s)
    var posCol = heads.findIndex(function (h) { return h.toLowerCase() === 'pos'; });
    var poss = posCol < 0 ? [] : rows.map(function (r) { return (txt(r.cells[posCol]).match(/^[A-Z\/]+/) || [''])[0]; }).filter(function (v, i, a) { return v && a.indexOf(v) === i; });
    if (btn.hasAttribute('data-gfx-top')) title = base + ' :: top ' + rows.length + (poss.length === 1 ? ' ' + poss[0] : '');
    var rdCol = heads.findIndex(function (h) { return h.toLowerCase() === 'rd'; });
    if (rdCol >= 0) { var rds = rows.map(function (r) { return txt(r.cells[rdCol]); }).filter(function (v, i, a) { return a.indexOf(v) === i; });
      title = base + ' :: round' + (rds.length > 1 ? 's ' + rds[0] + '-' + rds[rds.length - 1] : ' ' + rds[0]); }
    var fs = rdWant ? { filters: [], sort: '' } : filterSummary(win);
    var cnt = win.querySelector('[data-cfb-count], [data-cbb-count], [data-tf-count], [data-gfx-count]'), total = cnt ? (/([\d,]+)\s*(?:of\s*([\d,]+))?/.exec(txt(cnt)) || []) : [];
    var tot = total[2] || total[1], noun = win.hasAttribute('data-gfx-noun') ? ' ' + win.getAttribute('data-gfx-noun') : cnt && /players/.test(txt(cnt)) ? ' players' : '';
    // no count line to read the noun from: the table's own name column says what a row is (a bare "30" said nothing)
    if (!noun) { var hl = heads.map(function (h) { return h.toLowerCase(); }); noun = hl.indexOf('player') >= 0 || hl.indexOf('name') >= 0 ? ' players' : hl.indexOf('recruit') >= 0 ? ' recruits' : hl.indexOf('goalie') >= 0 && !(hl.indexOf('team') >= 0 && hl.indexOf('team') < hl.indexOf('goalie')) ? ' goalies' : hl.indexOf('coach') >= 0 ? ' coaches' : hl.indexOf('team') >= 0 ? ' teams' : hl.indexOf('agency') >= 0 ? ' agencies' : ' rows'; }
    if (rows.length === 1) noun = ({ ' players': ' player', ' recruits': ' recruit', ' goalies': ' goalie', ' coaches': ' coach', ' teams': ' team', ' rows': ' row' })[noun] || noun;
    var sub = [rows.length + (tot && +String(tot).replace(/,/g, '') > rows.length ? ' of ' + tot + noun : noun)].concat(fs.filters).concat(fs.sort ? [fs.sort] : []).join(' · ');

    // the sport leads the title when the window's own name leaves it out ("payrolls" -> "NHL :: payrolls")
    var lgn = { cfb: 'CFB', cbb: 'CBB', nfl: 'NFL', nba: 'NBA', nhl: 'NHL', soccer: 'soccer', cs2: 'CS2', hockey: 'hockey prospects', u22: 'soccer prospects', 'arkboard/tennis': 'tennis', 'arkboard/tennis-prospects': 'tennis prospects' }[SITE.replace('arkndjl.net/', '')];
    if (lgn && !/\b(cfb|cbb|nfl|nba|nhl|mlb|mls|uefa|epl|atp|wta|chl|ahl|ncaa|cfp|cs2|esea|vrs|college|football|basketball|hockey|soccer|tennis|counter-strike|premier league|champions league|world cup|g league|la liga|serie a|bundesliga|ligue 1)\b/i.test(title)) title = lgn + ' :: ' + title;

    // layout: every column the one-panel card holds is on the graphic at any row count. Up to 34 rows: one panel (16:9 to 13
    // rows, then 4:5). Past 34 the planner tries one panel and two panels side by side on one 4:5 card, then two cards, three ...
    // and takes the fewest cards on which no column goes, no name is cut to an initial and the text stays at 32 px or more;
    // between one panel and two on the same number of cards, the larger text. A set of cards is numbered in its subtitle.
    var n = data.length, tall = win.hasAttribute('data-gfx-tall');
    var HEAD = TBAR + 20, SUB = 60, FOOT = 64, PADI = 24;
    var sum = function (a) { return a.reduce(function (x, y) { return x + y; }, 0); };
    function geom(per, groups, portrait) {
      var W0 = portrait ? 2160 : 2400, rowTarget = portrait ? (groups === 2 ? 72 : 76) : 80;   // data-gfx-tall: a short table on the 4:5 card
      var H0 = tall ? 2700 : portrait ? Math.min(2700, Math.max(1600, 2 * PAD + HEAD + SUB + (per + 1) * rowTarget + 2 * PADI + FOOT)) : 1350;
      var ih0 = H0 - 2 * PAD - FOOT - HEAD - SUB - 24;
      return { W: W0, H: H0, groups: groups, per: per, gw: (W0 - 2 * PAD - 48 - 2 * PADI - (groups - 1) * 40) / groups,
               rowH: Math.min(tall ? 200 : groups === 1 && !portrait ? 92 : 104, (ih0 - 2 * PADI) / (per + 1)) };
    }
    // the largest size (64 down to 32 px, steps of 4) that fits the row height and the width. When none fits, the rightmost
    // column goes, but never the rank, name, position, class, team or FV (or any column with logos). With nothing left to
    // drop: first names to initials, then the team as its logo alone, then 24 px; text is cut short only past all of that.
    // sq counts what it took (0: nothing, 1-3: the squeezes, 4: 24 px).
    function fitTable(gw, rowH) {
      var cols = idx.slice(), cdata = data.map(function (r) { return r.map(function (c) { var o = {}; for (var q in c) o[q] = c[q]; return o; }); });
      function widths(sz) {
        mctx.font = sz + 'px ' + FONT;
        return cols.map(function (ci, k) {
          var m = mctx.measureText(capHead(heads[ci])).width;
          cdata.forEach(function (row) { var c = row[k], tw = tagsW(c, sz); mctx.font = sz + 'px ' + FONT; m = Math.max(m, mctx.measureText(c.t).width + (c.img ? sz * 0.95 + Math.round(sz * 0.3) : 0) + (c.img2 ? sz * 1.25 : 0) + (c.flag ? sz + 10 : 0) + (c.chip ? 24 : 0) + tw); });
          return m + sz * 0.7;
        });
      }
      var keep = function (k) { var h = heads[cols[k]]; return k === 0 || cols[k] === sortI || cols[k] === wkI || (ageI >= 0 && cols[k] === ageI) || NAME_COL.test(h) || POS_COL.test(h) || CLASS_COL.test(h) || TEAM_COL.test(h) || FV_COL.test(h) || cdata.some(function (r) { return r[k].img; }); };
      var size, colW, sq = 0, SIZES = [64, 60, 56, 52, 48, 44, 40, 36, 32];
      var fits = function (sizes) {
        for (var si = 0; si < sizes.length; si++) { size = sizes[si]; if (rowH < size * 1.3) continue; colW = widths(size); if (sum(colW) <= gw) return true; }
        return false;
      };
      var squeezes = [
        function () {   // "Connor McDavid" -> "C. McDavid"
          var k = cols.findIndex(function (ci) { return NAME_COL.test(heads[ci]) && !/^(team|club|matchup|match|game|bet|lineup|unit)$/i.test(heads[ci]); });
          if (k >= 0) cdata.forEach(function (r) { r[k].t = r[k].t.replace(/^([A-Z])[\w'’.-]*\s+(?=\S)/, '$1. '); });
        },
        function () { cdata.forEach(function (r) { r.forEach(function (c, k) { if (c.img && TEAM_COL.test(heads[cols[k]])) c.t = ''; }); }); },
        function () { cdata.forEach(function (r) { r.forEach(function (c) { delete c.flag; }); }); }   // flags go last, before 24 px
      ];
      for (;;) {
        if (fits(SIZES)) break;
        var drop = -1; for (var dk = cols.length - 1; dk >= 0; dk--) if (!keep(dk)) { drop = dk; break; }
        if (cols.length > 4 && drop >= 0) { cols.splice(drop, 1); cdata.forEach(function (r) { r.splice(drop, 1); }); continue; }
        var done = false;
        for (var q = 0; q < squeezes.length && !done; q++) { squeezes[q](); sq = q + 1; done = fits(SIZES); }
        if (!done) { sq = 4; if (!fits([24])) { size = 24; colW = widths(24); } }
        break;
      }
      return { cols: cols, cdata: cdata, size: size, colW: colW, sq: sq };
    }
    var G, T, pageN = 1, perPage = n;
    if (n <= 34 || tall) { G = geom(n, 1, n > 13 || tall); T = fitTable(G.gw, G.rowH); }
    else {
      var ref = fitTable(geom(1, 1, true).gw, 42), floor = Math.min(32, ref.size);   // what one panel holds at the 32 px floor
      for (var pg = 1; pg <= 8 && !T; pg++) {
        var pp = Math.ceil(n / pg);
        [1, 2].forEach(function (gr) {
          var G1 = geom(Math.ceil(pp / gr), gr, true); if (G1.rowH < floor * 1.3) return;
          var T1 = fitTable(G1.gw, G1.rowH);
          if (T1.cols.length < ref.cols.length || T1.sq > ref.sq || T1.size < floor) return;
          if (!T || T1.size > T.size) { G = G1; T = T1; pageN = pg; perPage = pp; }
        });
      }
      if (!T) { pageN = Math.ceil(n / 50); perPage = Math.ceil(n / pageN); G = geom(perPage, 1, true); T = fitTable(G.gw, Math.max(G.rowH, 42)); }
    }
    var groups = G.groups, per = G.per, gw = G.gw, rowH = G.rowH, cols = T.cols, size = T.size, colW = T.colW;
    W = G.W;
    var hasReal = data.some(function (r) { return r.some(function (c) { return (c.tags || []).some(function (t) { return t.real; }); }); }),
        hasProj = data.some(function (r) { return r.some(function (c) { return (c.tags || []).some(function (t) { return !t.real && !t.kind; }); }); }),
        hasSt = data.some(function (r) { return r.some(function (c) { return (c.tags || []).some(function (t) { return t.kind === 'px'; }); }); });
    var DL = 46, weekTab = tabLabel(win, title, heads, rows, seas);
    var pages = [];
    for (var pi = 0; pi < pageN; pi++) pages.push(drawPage(pi));
    pages[0]._pages = pages;
    return pages[0];

    function drawPage(pi) {
    var from = pi * perPage, cdata = T.cdata.slice(from, from + perPage);
    var pdeals = deals.filter(function (d) { return d.row >= from && d.row < from + perPage; });
    var DETH = pdeals.length ? 40 + 56 + pdeals.length * DL : 0;   // the trade list's height
    H = G.H + DETH;
    var canvas = document.createElement('canvas'); canvas.width = W; canvas.height = H;
    var g = pixelGlyphs(canvas.getContext('2d')); g.imageSmoothingEnabled = false; g.textBaseline = 'middle';
    // backdrop: pixel grid and a lilac border band
    g.fillStyle = C.bg; g.fillRect(0, 0, W, H);
    g.fillStyle = 'rgba(200,199,255,0.06)';
    for (var gx = 0; gx < W; gx += 16) for (var gy = 0; gy < H; gy += 16) g.fillRect(gx, gy, 2, 2);
    // window with title bar
    var wx = PAD, wy = PAD, ww = W - 2 * PAD, wh = H - 2 * PAD - FOOT;
    g.fillStyle = C.face; g.fillRect(wx, wy, ww, wh); bevel(g, wx, wy, ww, wh, true);
    titleBar(g, wx, wy, ww, title, weekTab, logo);
    // subtitle strip: what is shown (a card of a set: its rows and its number)
    var psub = pageN > 1 ? sub.replace(/^\d+/, (from + 1) + '-' + (from + cdata.length)) + ' · card ' + (pi + 1) + ' of ' + pageN : sub;
    var legW = hasReal || hasProj || hasSt ? legend(g, wx + ww - 28, wy + HEAD + SUB / 2 - 8, hasReal, hasProj, hasSt) : 0;
    g.font = '40px ' + FONT; g.fillStyle = C.teal; g.fillText(fit(g, psub, ww - 60 - legW), wx + 28, wy + HEAD + SUB / 2 - 8);
    // the table well
    var ix = wx + 24, iy = wy + HEAD + SUB, iw = ww - 48, ih = wh - HEAD - SUB - 24 - DETH;
    if (pdeals.length) {   // trades: a header, then each deal behind its tag (solid: already traded, dashed: projected)
      var dy0 = iy + ih + 40, dx0 = ix + 8;
      g.font = '32px ' + FONT; g.fillStyle = C.lilac; g.fillText('TRADES', dx0, dy0 + 20);
      pdeals.forEach(function (d, i) {
        var cy = dy0 + 56 + i * DL + DL / 2;
        g.font = '24px ' + FONT;
        var tw = tagBox(g, { t: d.real ? 'real' : '⇅ proj', real: d.real }, dx0, cy, 24);
        g.font = '32px ' + FONT; g.fillStyle = d.real ? C.white : C.teal;
        g.fillText(fit(g, d.t, iw - Math.max(136, tw + 24) - 24), dx0 + Math.max(136, tw + 24), cy);
      });
    }
    g.fillStyle = C.well; g.fillRect(ix, iy, iw, ih); bevel(g, ix, iy, iw, ih, false);
    var colW = T.colW;
    // every number sits in its own cell under a centred header. Columns are grouped by meaning and each group has its own
    // tint: counts (games, minutes, age, records), rates (%, per game), value (the metrics), delta (moves). The lead metric
    // (the sorted column, else FV, else the first value column) gets the dark cell with the teal underline. Identity columns
    // (rank, name, position, class, team) stay plain text at the left.
    var kinds = cols.map(function (ci, k) { return colKind(heads[ci], T.cdata.map(function (r) { return r[k]; }), k === 0, ci === wkI, ci === ageI); });
    var sk = cols.indexOf(sortI), lead = sk > 0 && kinds[sk] !== 'id' ? sk : -1;
    if (lead < 0) lead = cols.findIndex(function (ci, k) { return FV_COL.test(heads[ci]) && kinds[k] !== 'id'; });
    if (lead < 0) lead = kinds.indexOf('value');
    // spare width: the number cells take a little, the identity columns the rest, so the table runs edge to edge
    var spare = gw - sum(colW), numK = kinds.filter(function (q) { return q !== 'id'; }).length, idK = kinds.length - numK;
    if (spare > 0) {
      var each = numK ? Math.min(spare / kinds.length, size * 1.1) : 0, rest = spare - each * numK;
      colW = colW.map(function (w, k) { return w + (kinds[k] !== 'id' ? each + (idK ? 0 : rest / numK) : rest / idK); });
    }
    // numbers of a column line up on their decimal point; the lead column's underline is a bar: each value's share of the longest
    var NUMRE = /^([+−-]?[$#]?[\d,]*)((?:\.\d+)?)\s?([%KkMB]?)$/, FACT = { K: 1e3, k: 1e3, M: 1e6, B: 1e9 };
    g.font = size + 'px ' + FONT;
    var align = cols.map(function (ci, k) {
      if (kinds[k] === 'id') return null;
      var L = 0, R = 0, n = 0; T.cdata.forEach(function (r) { var c = r[k], m = !c.img && !c.chip && !c.tags && c.t && NUMRE.exec(c.t); if (!m || !/\d/.test(c.t)) return; n++; L = Math.max(L, g.measureText(m[1]).width); R = Math.max(R, g.measureText(c.t.slice(m[1].length)).width); });
      return n > 1 && L + R <= colW[k] - size * 0.7 ? { L: L, w: L + R } : null;
    });
    function numOf(c) { var m = c.t && NUMRE.exec(c.t); return m && /\d/.test(c.t) && !/#/.test(m[1]) ? parseFloat((m[1] + m[2]).replace(/[$,]/g, '').replace('−', '-')) * (FACT[m[3]] || 1) : null; }
    var barMax = 0;
    if (lead >= 0 && !(lead === sk && sortDir === 'ascending')) {
      var lv = T.cdata.map(function (r) { return r[lead]; }).filter(function (c) { return !/^[-–—·]?$/.test(c.t); }), ln = lv.map(numOf);
      if (lv.length && !lv.some(function (c) { return c.chip; }) && ln.every(function (v) { return v != null; })) {
        var la = ln.map(Math.abs); barMax = Math.max.apply(null, la); if (Math.min.apply(null, la) > barMax * 0.85) barMax = 0;   // all but level: a plain underline
        var dn = ln.filter(function (v, i) { return i && v <= ln[i - 1]; }).length; if (ln.length > 1 && dn < (ln.length - 1) * 0.8) barMax = 0;   // not ranked high to low (a seed, a rank): plain too
      }
    }
    var TINT = { count: 'rgba(200,199,255,0.10)', rate: 'rgba(91,70,194,0.30)', value: 'rgba(127,255,212,0.15)', delta: 'rgba(36,26,58,0.75)' };
    g.font = size + 'px ' + FONT;
    for (var gi = 0; gi < groups; gi++) {
      var x0 = ix + PADI + gi * (gw + 40), y0 = iy + PADI;
      g.fillStyle = C.face; g.fillRect(x0, y0, gw, rowH - 6); bevel(g, x0, y0, gw, rowH - 6, true, 3);
      var cx = x0;
      g.font = Math.max(24, size - 8) + 'px ' + FONT;
      cols.forEach(function (ci, k) {
        var hy = y0 + (rowH - 6) / 2, ht = capHead(heads[ci]), hw = g.measureText(ht).width, srt = k === sk && k > 0;
        var u = Math.max(3, Math.round(size / 16)), aw = srt ? 10 + 5 * u : 0;
        var hx = kinds[k] === 'id' ? cx + size * 0.45 : Math.round(cx + (colW[k] - hw - aw) / 2);
        g.fillStyle = k === lead || srt ? C.teal : C.lilac; g.fillText(ht, hx, hy);
        if (srt) { var ax = hx + hw + 10, up = sortDir === 'ascending';
          for (var ar = 0; ar < 3; ar++) g.fillRect(ax + ar * u, hy + (up ? 1 - ar : ar - 1) * u - u / 2, (5 - 2 * ar) * u, u); }   // pixel arrow: the sort's direction
        cx += colW[k]; });
      g.font = size + 'px ' + FONT;
      var cm = Math.max(3, Math.round(size / 12)), cv = Math.max(3, Math.round((rowH - size * 1.2) / 2) - 1), ul = Math.max(3, Math.round(size / 14));
      cdata.slice(gi * per, gi * per + per).forEach(function (row, r) {
        var y = y0 + rowH * (r + 1);
        if (r % 2) { g.fillStyle = 'rgba(36,26,58,0.45)'; g.fillRect(x0, y, gw, rowH); }
        g.fillStyle = 'rgba(200,199,255,0.08)'; g.fillRect(x0, y + rowH - 2, gw, 2);
        var x = x0;
        row.forEach(function (c, k) {
          var tx = x + size * 0.45, cy = y + rowH / 2, kd = kinds[k], num = kd !== 'id';
          var blank = /^[-–—·]?$/.test(c.t) && !c.img && !c.chip && !c.tags;
          if (num && blank && k !== lead) { x += colW[k]; return; }   // nothing to show: no empty box, the row stays quiet
          if (num) {   // the cell
            var bx = Math.round(x + cm), bw = Math.round(colW[k] - 2 * cm), by = Math.round(y + cv), bh = Math.round(rowH - 2 * cv);
            g.fillStyle = k === lead ? C.dark : TINT[kd]; g.fillRect(bx, by, bw, bh);
            if (k === lead) {
              var bv = barMax ? numOf(c) : null, bu = barMax ? Math.round(ul * 1.6) : ul;
              g.fillStyle = barMax ? 'rgba(127,255,212,0.16)' : C.teal; g.fillRect(bx, by + bh - bu, bw, bu);
              if (bv != null) { g.fillStyle = bv < 0 ? C.down : C.teal; g.fillRect(bx, by + bh - bu, Math.max(2, Math.round(bw * Math.abs(bv) / barMax)), bu); }
              cy -= ul / 2;
            }
            var cw0 = g.measureText(c.t).width + (c.img ? size * 0.95 + Math.round(size * 0.3) : 0) + tagsW(c, size);
            tx = Math.round(x + (colW[k] - Math.min(cw0, bw - 4)) / 2);
            var am = align[k] && !c.img && !c.chip && !c.tags && NUMRE.exec(c.t);
            if (am) tx = Math.round(x + (colW[k] - align[k].w) / 2 + align[k].L - g.measureText(am[1]).width);
          }
          if (c.chip) {
            var tw = g.measureText(c.t).width + 24, ch = Math.min(size * 1.2, rowH - 2 * cv - (k === lead ? ul + 4 : 4));
            g.fillStyle = c.chip; g.fillRect(tx - 12, cy - ch / 2, tw, ch);
            g.fillStyle = 'rgba(0,0,0,0.35)'; g.fillRect(tx - 12, cy + ch / 2 - 3, tw, 3);
            g.fillStyle = c.ink; g.fillText(c.t, tx, cy);
          } else {
            if (c.img) { var s = size * 0.95; drawLogo(g, c.img, tx, cy - s / 2, s, s); tx += s + Math.round(size * 0.3); }
            if (c.flag) { var fh = Math.round(size * 0.69); g.save(); g.imageSmoothingEnabled = false; g.drawImage(c.flag, tx, Math.round(cy - fh / 2), size, fh); g.restore(); tx += size + 10; }
            // names white, the rest of the identity lilac; numbers white, the lead metric teal, a value below zero pink
            var neg = /^[−-]\.?\d/.test(c.t) && !c.img, nameCol = NAME_COL.test(heads[cols[k]]) || (k === 1 && !num);
            g.fillStyle = c.color || (!num ? (nameCol ? C.white : C.lilac) : neg ? C.down : k === lead ? C.teal : /^[-–—]?$/.test(c.t) ? 'rgba(200,199,255,0.45)' : C.white);
            var tw0 = tagsW(c, size), ft = fit(g, c.t, colW[k] - (tx - x) - (num ? cm + 2 : 2) - tw0 - (c.img2 ? size * 1.25 : 0));
            if (c.glow) {   // 5-star+: dark pixel outline, platinum glow and fill
              g.save(); g.fillStyle = C.dark; [[-2, 0], [2, 0], [0, -2], [0, 2]].forEach(function (d) { g.fillText(ft, tx + d[0], cy + d[1]); });
              g.shadowColor = PT[1]; g.shadowBlur = 12; g.fillStyle = PT[1]; g.fillText(ft, tx, cy); g.restore();
              g.fillStyle = aurora(g, tx, Math.max(1, g.measureText(ft).width), 0);
            }
            if (c.img2 && ft === c.t) {
              var h1 = c.t.slice(0, c.cut), x2 = tx + g.measureText(h1).width; g.fillText(h1, tx, cy);
              drawLogo(g, c.img2, x2, cy - size * 0.475, size * 0.95, size * 0.95); g.fillText(c.t.slice(c.cut), x2 + size * 1.2, cy);
            } else g.fillText(ft, tx, cy);
            if (tw0) drawTags(g, c.tags, tx + g.measureText(c.t).width, cy, size);
          }
          x += colW[k];
        });
      });
    }
    // footer
    g.font = '32px ' + FONT; g.fillStyle = C.lilac;
    g.fillText(tabLink(win), PAD, H - PAD - 16);
    var stamp = win.getAttribute('data-gfx-date') || '';
    var right = '@ARKNDJL' + (stamp ? ' · ' + stamp : '');
    g.fillText(right, W - PAD - g.measureText(right).width, H - PAD - 16);
    return canvas;
    }
  }
  // the rows picker beside each table GFX button (graphics of a table, not cards or match graphics)
  function addPickers() {
    document.querySelectorAll('[data-gfx]').forEach(function (btn) {
      if (btn.getAttribute('data-gfx-mode') || btn.hasAttribute('data-gfx-all') || btn.dataset.gfxPicker) return;
      var win = btn.closest('.win'); if (!win || !win.querySelector('table')) return;
      btn.dataset.gfxPicker = '1';
      // a table with a round column (the mock draft) starts at its data-gfx-max (32: all of round 1)
      var heads0 = [].slice.call(win.querySelector('table').tHead.rows[0].cells).map(function (c) { return txt(c).toLowerCase(); });
      var gmax = +win.getAttribute('data-gfx-max'), def = heads0.indexOf('rd') >= 0 && gmax ? gmax : ROWS_DEFAULT;
      // a league table (up to 40 teams, or not built yet) starts at all of it
      var wantH = (win.getAttribute('data-gfx-cols') || '').split(',').map(function (s) { return s.trim(); }).filter(Boolean);
      var nBody = win.querySelector('table').tBodies[0].rows.length;
      if (isTeamTable(wantH.length ? wantH : heads0) && nBody <= 40) def = 'all';
      var opts = ROWS_OPTS.indexOf(def) < 0 ? ROWS_OPTS.concat([def]).sort(function (a, b) { return (a === 'all') - (b === 'all') || a - b; }) : ROWS_OPTS;
      var lab = document.createElement('label'); lab.className = 'cfb__field gfx-rows'; lab.title = 'rows on the graphic';
      lab.innerHTML = '<span>rows</span><select>' + opts.map(function (o) { return '<option' + (o === def ? ' selected' : '') + '>' + o + '</option>'; }).join('') + '</select>';
      btn.insertAdjacentElement('afterend', lab);
      // tables with a round column (the mock draft): pick a round to draw all of it
      var rdI = [].slice.call(win.querySelector('table').tHead.rows[0].cells).findIndex(function (c) { return txt(c).toLowerCase() === 'rd'; });
      if (rdI < 0) return;
      var rds = {}; [].slice.call(win.querySelector('table').tBodies[0].rows).forEach(function (r) { var c = r.cells[rdI]; if (c && /^\d+$/.test(txt(c))) rds[txt(c)] = 1; });
      var rl = document.createElement('label'); rl.className = 'cfb__field gfx-round'; rl.title = 'one full round on the graphic';
      rl.innerHTML = '<span>round</span><select><option value="">on screen</option>' + Object.keys(rds).sort(function (a, b) { return a - b; }).map(function (o) { return '<option>' + o + '</option>'; }).join('') + '</select>';
      lab.insertAdjacentElement('afterend', rl);
    });
  }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', addPickers); else addPickers();
  document.addEventListener('ark:lazy', addPickers);   // a tab built on first open (lazytab.html)

  // no emoji on the graphics: icon glyphs (riser arrow, star, triangles, arrows) are drawn as 7x7 pixel sprites in the
  // text's colour, sized to the font, wherever they appear in a string a graphic draws (pixelGlyphs wraps fillText)
  var GLYPH = {
    '▲': ['.......', '...#...', '..###..', '.#####.', '#######', '.......', '.......'],
    '▼': ['.......', '.......', '#######', '.#####.', '..###..', '...#...', '.......'],
    '★': ['...#...', '...#...', '#######', '.#####.', '..###..', '.##.##.', '#.....#'],
    '⟁': ['...#...', '..###..', '.##.##.', '#######', '.#.#.#.', '#..#..#', '##.#.##'],   // the site glyph: the ARKLIST mark
    '↗': ['...####', '.....##', '....#.#', '...#..#', '..#....', '.#.....', '#......'],
    '⇄': ['..#....', '.######', '..#....', '.......', '....#..', '######.', '....#..'],
    '→': ['.......', '....#..', '.....#.', '#######', '.....#.', '....#..', '.......'],
    '↑': ['...#...', '..###..', '.#.#.#.', '...#...', '...#...', '...#...', '...#...'],
    '›': ['.......', '..#....', '...#...', '....#..', '...#...', '..#....', '.......'],
    '◆': ['...#...', '..###..', '.#####.', '#######', '.#####.', '..###..', '...#...'],
    '◇': ['...#...', '..#.#..', '.#...#.', '#.....#', '.#...#.', '..#.#..', '...#...'],
    '⇅': ['.#...#.', '###..#.', '.#...#.', '.#...#.', '.#...#.', '.#..###', '.#...#.']
  };
  GLYPH['▴'] = GLYPH['▲']; GLYPH['▾'] = GLYPH['▼']; GLYPH['✦'] = GLYPH['★']; GLYPH['✧'] = GLYPH['★'].map(function (r) { return r.slice(0, 4) + '...'; });   // ARK half star
  var GLYPH_RE = /[▲▼★↗⇄⇅◆◇→↑›▴▾✦✧⟁]/;
  function pixelGlyphs(g) {
    var fill = g.fillText.bind(g);
    g.fillText = function (t, x, y, max) {
      t = String(t);
      if (!GLYPH_RE.test(t)) return fill(t, x, y, max);
      var al = g.textAlign, w = g.measureText(t).width, px = parseFloat((/(\d+(?:\.\d+)?)px/.exec(g.font) || [0, 40])[1]);
      var cx = al === 'center' ? x - w / 2 : al === 'right' || al === 'end' ? x - w : x;
      g.textAlign = 'left';
      t.split(/([▲▼★↗⇄⇅◆◇→↑›▴▾✦✧⟁])/).forEach(function (seg) {
        if (!seg) return;
        var sw = g.measureText(seg).width, sp = GLYPH[seg];
        if (!sp) { fill(seg, cx, y); cx += sw; return; }
        var u = Math.max(1, Math.floor(Math.min(sw, px * 0.75) / 7)), ox = cx + (sw - 7 * u) / 2, oy = y - 3.5 * u;
        sp.forEach(function (row, j) { for (var i = 0; i < 7; i++) if (row[i] === '#') g.fillRect(Math.round(ox + i * u), Math.round(oy + j * u), u, u); });
        cx += sw;
      });
      g.textAlign = al;
    };
    return g;
  }

  // ---- shared frame for the custom graphics: backdrop, window with title bar, footer ----
  // the week of the season a graphic is made in (New York date), by the page's sport. The phase and the season year come
  // from the season calendar (data/seasons/<sport>.json, read at build time): CFB/NFL count official weeks inside it
  // (Tue-Mon, week 1 holds Labor Day / its Thursday), the fall-to-spring sports Mon-Sun weeks from the week their regular
  // phase starts, tennis and CS2 calendar weeks; outside the season a preseason / postseason / offseason tag.
  // Multi-sport pages get none.
  var SEASON_CAL = {{ $c := dict }}{{ range $s, $v := site.Data.seasons }}{{ $c = merge $c (dict $s (dict "phase" $v.keys.phase "season" $v.keys.season)) }}{{ end }}{{ $c | jsonify | safeJS }};
  function seasonWeek(now) {
    var iso = new Intl.DateTimeFormat('en-CA', { timeZone: 'America/New_York', year: 'numeric', month: '2-digit', day: '2-digit' }).format(now || new Date()), p = iso.split('-');
    var y = +p[0], t = Date.UTC(y, +p[1] - 1, +p[2]), DAY = 864e5;
    function d(yy, m, dd) { return Date.UTC(yy, m - 1, dd); }
    function on(yy, m, dd, wd) { var x = d(yy, m, dd); return x + ((wd - new Date(x).getUTCDay() + 7) % 7) * DAY; }   // first weekday wd on/after
    function mon(x) { return x - ((new Date(x).getUTCDay() + 6) % 7) * DAY; }   // that week's Monday
    function wk(x0) { return Math.floor((t - x0) / (7 * DAY)) + 1; }
    function W(n) { return 'WEEK ' + n; }
    function ut(s) { var q = s.split('-'); return d(+q[0], +q[1], +q[2]); }
    var path = location.pathname;
    var sp = /college-football|cfb/.test(path) ? 'cfb' : /arkboard\/nfl/.test(path) ? 'nfl'
      : /college-basketball/.test(path) ? 'cbb' : /arkboard\/nba/.test(path) ? 'nba'
      : /arkboard\/nhl|hockey-prospects/.test(path) ? 'nhl' : /arkboard\/soccer/.test(path) ? 'soccer'
      : /arkboard\/tennis/.test(path) ? 'tennis' : /arkboard\/(cs2|counter)/.test(path) ? 'cs2'
      : /arkboard\/baseball/.test(path) ? 'mlb' : '';
    if (sp === 'mlb') {   // no calendar file for baseball yet
      var od = on(y, 3, 25, 4);
      return t < mon(od) ? (t >= d(y, 2, 20) ? 'SPRING TRAINING' : 'OFFSEASON') : t < d(y, 9, 30) ? W(wk(mon(od))) : t < d(y, 11, 5) ? 'POSTSEASON' : 'OFFSEASON';
    }
    var cal = SEASON_CAL[sp];
    if (!cal) return '';
    function key(es) { var v = null, a = null; (es || []).forEach(function (e) { if (e[0] <= iso) { v = e[1]; a = e[0]; } }); return [v, a]; }
    var ph = key(cal.phase)[0] || 'regular', yr = key(cal.season)[0];
    if (sp === 'tennis' || sp === 'cs2') {   // calendar weeks: week 1 = the Mon-Sun week holding Jan 1
      var a = mon(d(y + 1, 1, 1)), x1 = t >= a ? a : mon(d(y, 1, 1));
      if (sp === 'tennis' && ph === 'offseason') return 'OFFSEASON';
      return W(wk(x1));
    }
    if (ph === 'offseason') return 'OFFSEASON';
    if (sp === 'cfb' || sp === 'nfl') {
      var ld = on(yr, 9, 1, 1);   // Labor Day of the calendar's season
      if (sp === 'cfb') { var w0 = ld - 6 * DAY, n = Math.floor((t - w0) / (7 * DAY)) + 1;
        if (ph === 'preseason' && t < w0 - 14 * DAY) return 'PRESEASON';
        return n <= 0 ? 'WEEK 0' : n <= 15 ? W(n) : 'POSTSEASON'; }
      var n2 = Math.floor((t - (ld + DAY)) / (7 * DAY)) + 1;
      return n2 < 1 ? 'PRESEASON' : n2 <= 18 ? W(n2) : ['WILD CARD', 'DIVISIONAL', 'CONF CHAMPIONSHIPS', 'SUPER BOWL', 'SUPER BOWL'][n2 - 19] || 'SUPER BOWL';
    }
    // fall-to-spring seasons: weeks from the Monday of the week the regular phase starts, then the postseason tag
    var TAG = { cbb: 'NCAA TOURNAMENT', nba: 'PLAYOFFS', nhl: 'PLAYOFFS', soccer: '' }[sp];
    if (TAG == null) return '';
    if (ph === 'postseason') return TAG || 'OFFSEASON';
    // the regular phase in force, or the one starting later this week (its week counts from Monday)
    var r0 = null; (cal.phase || []).forEach(function (e) { if (e[1] === 'regular' && mon(ut(e[0])) <= t) r0 = e[0]; });
    if (ph === 'preseason' && !(r0 && r0 > iso)) return 'PRESEASON';
    return r0 ? W(wk(mon(ut(r0)))) : 'PRESEASON';
  }
  // the sport's ball, 16x16 pixel sprites in site colours only (d dark, p purple, l lilac, m mid, t teal,
  // w white): football (CFB, NFL), basketball (CBB, NBA), puck (NHL, hockey prospects), soccer ball, tennis ball, baseball and
  // a frag grenade for CS2 (1NT and LAURSEN_111 too). Multi-sport pages draw none.
  var BALL_INK = { d: C.dark, p: C.title, l: C.lilac, m: '#9a8cc4', t: C.teal, w: C.white };
  var BALL = {
    football: ['................', '................', '................', '.....dddddd.....', '...ddppppppdd...', '.ddlppwpwpwplpdd', '.dplpwwwwwwwplpd', 'dpplppwpwpwplppd', 'dpplppppppppplpd', '.dplpppppppplpd.', '.ddlppppppppldd.', '...ddppppppdd...', '.....dddddd.....', '................', '................', '................'],
    basketball: ['.....dddddd.....', '...ddllpllldd...', '..dplllpllllpd..', '.dlpwllpllllpld.', '.dlwpllplllplld.', 'dlllpllplllpllld', 'dlllpllplllpllld', 'dppppppppppppppd', 'dlllpllplllpllld', 'dlllpllplllpllld', 'dlllpllplllpllld', '.dlplllpllllpld.', '.dpplllpllllppd.', '..dllllpllllld..', '...ddllpllldd...', '.....dddddd.....'],
    puck: ['................', '.....dddddd.....', '..dddlmmmmlddd..', '.dlmmmmmmmmmmld.', 'dlmmmmmmmmmmmmld', 'dlmmmmmmmmmmmmld', 'dlmmmmmmmmmmmmld', 'dlmmmmmmmmmmmmld', 'dpllmmmmmmmmllpd', 'dppllllllllllppd', 'dppppppppppppppd', 'dppppppppppppppd', '.dppppppppppppd.', '..dddppppppddd..', '.....dddddd.....', '................'],
    soccer: ['.....dddddd.....', '...ddwppppwdd...', '..dwwwwppwwwwd..', '.dwwwwwwwwwwwwd.', '.dwwwwwmmwwwwwd.', 'dwwwwwwwwwwwwwwd', 'dpwwwwwppwwwwwpd', 'dppwmwppppwmwppd', 'dpwwwwppppwwwwpd', 'dwwwwwppppwwwwwd', 'dwwwwwwwwwwwwwwd', '.dwwwmwwwwmwwwd.', '.dpwwwwwwwwwwpd.', '..dppwwwwwwppd..', '...ddpwwwwpdd...', '.....dddddd.....'],
    tennis: ['.....dddddd.....', '...ddttwtttdd...', '..dtttwwtttttd..', '.dttttwtttttttd.', '.dtttwwtttttttd.', 'dtttwwtttttttttd', 'dtwwwttttttttttd', 'dwwttttttttttttd', 'dttttttttttttwwd', 'dttttttttttwwwtd', 'dtttttttttwwtttd', '.dtttttttwwtttd.', '.dtttttttwttttd.', '..dtttttwwtttd..', '...ddtttwttdd...', '.....dddddd.....'],
    baseball: ['.....dddddd.....', '...ddwwwwwwdd...', '..dwwwwwwwwwwd..', '.dwtwwwwwwwwtwd.', '.dttwwwwwwwwttd.', 'dwwwtwwwwwwtwwwd', 'dwwttwwwwwwttwwd', 'dwwwtwwwwwwtwwwd', 'dwwttwwwwwwttwwd', 'dwwwtwwwwwwtwwwd', 'dwtttwwwwwwtttwd', '.dwtwwwwwwwwtwd.', '.dttwwwwwwwwttd.', '..dwwwwwwwwwwd..', '...ddwwwwwwdd...', '.....dddddd.....'],
    cs2: ['...t............', '..t.t.dddd......', '...tttdlld.ll...', '......dlldd..l..', '.....dddddd...l.', '....dmmmpmmmd.l.', '...dmwmmpmmmmdl.', '..dmwmmmpmmmmmd.', '..dmmmmmpmmmmmd.', '..dpppppppppppd.', '..dmmmmmpmmmmmd.', '..dmmmmmpmmmmmd.', '...dmmmmpmmmmd..', '....dmmmpmmmd...', '.....ddddddd....', '................']
  };
  // a page that holds every sport (Predictions, ARKBOARD home): the ball comes from the graphic's own tab names and window title
  var GFX_WIN = null;
  function sportBall() {
    var p = location.pathname, k = pageBall(p);
    if (k || !GFX_WIN) return k;
    var bits = [txt(GFX_WIN.querySelector('.win__title-text'))], n = GFX_WIN;
    while (n && n !== document.body) { if (n.getAttribute && n.getAttribute('data-tab')) bits.push(n.getAttribute('data-tab')); n = n.parentElement; }
    var t = ' ' + bits.join(' ').toLowerCase().replace(/[^a-z0-9]+/g, ' ') + ' ';
    return / (cfb|nfl|college football) /.test(t) ? 'football' : / (cbb|nba|college basketball) /.test(t) ? 'basketball' : / (nhl|hockey) /.test(t) ? 'puck'
      : / (soccer|epl|ucl|mls) /.test(t) ? 'soccer' : / (tennis|atp|wta) /.test(t) ? 'tennis' : / (mlb|baseball) /.test(t) ? 'baseball' : / (cs2|esea|counter strike) /.test(t) ? 'cs2' : '';
  }
  function pageBall(p) {
    return /college-football|arkboard\/nfl/.test(p) ? 'football' : /college-basketball|arkboard\/nba/.test(p) ? 'basketball'
      : /arkboard\/nhl|hockey-prospects/.test(p) ? 'puck' : /arkboard\/soccer/.test(p) ? 'soccer' : /arkboard\/tennis/.test(p) ? 'tennis'
      : /arkboard\/baseball/.test(p) ? 'baseball' : /arkboard\/(cs2|counter)|^\/1nt|^\/laursen_111/i.test(p) ? 'cs2' : '';
  }
  function drawBall(g, k, x, y, u) {
    var sp = BALL[k]; if (!sp) return;
    sp.forEach(function (row, j) { for (var i = 0; i < row.length; i++) { var c = BALL_INK[row[i]]; if (c) { g.fillStyle = c; g.fillRect(x + i * u, y + j * u, u, u); } } });
  }
  // the title bar of every graphic (tables and cards): 112 px iris bar (C.title, #5b46c2 since Noah Nov 29); ARK logo (64), the title in 64 px (4x the pixel
  // face), then at the right a sunken 80 px tab holding the sport's ball (64, 4 px a pixel) and the season week (48 px text),
  // and the three window buttons (48). Everything shares the bar's centre line; the ball's 8 px inset in the tab matches on
  // every side.
  var TBAR = 112;
  var WBTN = [[[0, 6, 8, 2]], [[0, 0, 8, 2], [0, 2, 1, 6], [7, 2, 1, 6], [1, 7, 6, 1]],
    [[0, 0, 2, 1], [6, 0, 2, 1], [1, 1, 2, 1], [5, 1, 2, 1], [2, 2, 4, 1], [3, 3, 2, 2], [2, 5, 4, 1], [1, 6, 2, 1], [5, 6, 2, 1], [0, 7, 2, 1], [6, 7, 2, 1]]];   // [x, y, w, h] rects
  function titleBar(g, wx, wy, ww, title, week, logo, word) {
    var cy = wy + 6 + TBAR / 2, k = sportBall();
    g.fillStyle = C.title; g.fillRect(wx + 6, wy + 6, ww - 12, TBAR);
    if (logo) g.drawImage(logo, wx + 22, cy - 32, 64, 64);
    var bx0 = wx + ww - 26 - 3 * 48 - 2 * 12;   // the window buttons, right-aligned 26 px in
    for (var b = 0; b < 3; b++) {
      var bx = bx0 + b * 60; g.fillStyle = C.face; g.fillRect(bx, cy - 24, 48, 48); bevel(g, bx, cy - 24, 48, 48, true, 3);
      // the site's own title-bar glyphs (--px-min / --px-max / --px-close in style.css), their 8x8 grid at 4 px, centred
      g.fillStyle = C.light; WBTN[b].forEach(function (r) { g.fillRect(bx + 8 + r[0] * 4, cy - 16 + r[1] * 4, r[2] * 4, r[3] * 4); });
    }
    var tabR = bx0 - 20, tw = 0;
    if (k || week) {
      g.font = '48px ' + FONT;
      tw = (k ? 8 + 64 : 0) + (week ? (k ? 16 : 20) + g.measureText(week).width + 24 : 8);
      var tx = tabR - tw;
      g.fillStyle = C.well; g.fillRect(tx, cy - 40, tw, 80); bevel(g, tx, cy - 40, tw, 80, false, 4);
      if (k) drawBall(g, k, tx + 8, cy - 32, 4);
      if (week) { g.fillStyle = C.teal; g.fillText(week, tx + (k ? 8 + 64 + 16 : 20), cy + 1); }
      tw += 28;
    }
    // a long title steps down (64, 56, 48 px, the pixel face's whole steps) before anything is cut
    var room = tabR - tw - (wx + 108) - 40, ts = 64;
    var tx0 = wx + 108;
    if (word) {   // a lettered name before the title (the ST. CLAIRE banner lettering on the catalogue cards), drawn pixel for pixel
      g.drawImage(word, tx0, Math.round(cy - word.naturalHeight / 2), word.naturalWidth, word.naturalHeight);
      tx0 += word.naturalWidth + 4; room -= word.naturalWidth + 4;
    }
    g.font = ts + 'px ' + FONT; while (ts > 48 && g.measureText(title + '_').width > room) { ts -= 8; g.font = ts + 'px ' + FONT; }
    g.fillStyle = C.white; g.fillText(fit(g, title, room - g.measureText('_').width) + '_', tx0, cy + 1);
  }
  // what the tab beside the ball says on a table graphic: the season week on a live board; on a board of past
  // seasons (all-time, past boards, history, a past season picked in its season select) the season or year it shows:
  // the year filter in force, else the one year every drawn row shares, else the span of the rows' years, else the
  // year span in its title, else nothing (the ball alone)
  var HIST = /all-?time|past|history|historic|archive|career|draft-day|record book|hall of/i, YEAR = /^(19|20)\d{2}(-\d{2}(\d{2})?)?$/;
  function endYear(y) { var p = y.split('-'); return p[1] ? (p[1].length === 2 ? p[0].slice(0, 2) + p[1] : p[1]) : p[0]; }   // 2026-27 -> 2027
  function tabLabel(win, title, heads, rows, seas) {
    if (seas && seas.value && seas.selectedIndex > 0) return seas.options[seas.selectedIndex].text;
    var tabs = [], n = win; while (n && n !== document.body) { if (n.getAttribute && n.getAttribute('data-tab')) tabs.push(n.getAttribute('data-tab')); n = n.parentElement; }
    if (!HIST.test(title + ' ' + tabs.join(' '))) return seasonWeek();
    var form = win.querySelector('form'), pick = form && [].slice.call(form.querySelectorAll('select')).filter(function (el) {
      var o = el.options[el.selectedIndex]; return el.value && o && YEAR.test(o.text.trim());
    })[0];
    if (pick) return pick.options[pick.selectedIndex].text.trim();
    var yc = heads.findIndex(function (h) { return /^(season|year|draft|class)$/i.test(h); });
    var ys = yc < 0 ? [] : rows.map(function (r) { return r.cells[yc] ? txt(r.cells[yc]) : ''; }).filter(function (v) { return YEAR.test(v); });
    if (ys.length) { ys.sort(); return ys[0] === ys[ys.length - 1] ? ys[0] : ys[0].slice(0, 4) + '-' + endYear(ys[ys.length - 1]); }
    var m = title.match(/\b(19|20)\d{2}(-(19|20)?\d{2})?\b/); return m ? m[0] : '';
  }
  async function frame(w, h, title, stamp, link, tab, o) {
    o = o || {};
    W = w; H = h;
    try { await document.fonts.load('48px "MS PGothic Pixel"'); } catch (e) {}   // draw only once the site face is in; never a fallback face
    await document.fonts.ready;
    var logo = await loadImg('{{ "img/logo-glyph-lilac.svg" | relURL }}');
    var canvas = document.createElement('canvas'); canvas.width = W; canvas.height = H;
    var g = pixelGlyphs(canvas.getContext('2d')); g.imageSmoothingEnabled = false; g.textBaseline = 'middle';
    g.fillStyle = C.bg; g.fillRect(0, 0, W, H);
    g.fillStyle = 'rgba(200,199,255,0.06)';
    for (var gx = 0; gx < W; gx += 16) for (var gy = 0; gy < H; gy += 16) g.fillRect(gx, gy, 2, 2);
    var wx = PAD, wy = PAD, ww = W - 2 * PAD, wh = H - 2 * PAD - 56;
    g.fillStyle = C.face; g.fillRect(wx, wy, ww, wh); bevel(g, wx, wy, ww, wh, true);
    titleBar(g, wx, wy, ww, title, tab || seasonWeek(), logo, o.word);
    g.font = '32px ' + FONT; g.fillStyle = C.lilac;
    var lx = PAD;
    if (o.glyph && logo) { g.drawImage(logo, lx, H - PAD - 8 - 16, 32, 32); lx += 44; }   // the site glyph before the link
    g.fillText(link || SITE, lx, H - PAD - 8);
    var right = (o.right || '@ARKNDJL') + (stamp ? ' · ' + stamp : '');
    g.fillText(right, W - PAD - g.measureText(right).width, H - PAD - 8);
    return { canvas: canvas, g: g, x: wx + 24, y: wy + TBAR + 24, w: ww - 48, h: wh - TBAR - 48 };
  }
  function fit(g, t, max) { t = String(t); if (g.measureText(t).width <= max) return t; while (t.length > 1 && g.measureText(t + '…').width > max) t = t.slice(0, -1); return t + '…'; }
  function wrap(g, t, max) {
    var words = String(t).split(' '), lines = [], cur = '';
    words.forEach(function (w) { var n = cur ? cur + ' ' + w : w; if (g.measureText(n).width > max && cur) { lines.push(cur); cur = w; } else cur = n; });
    if (cur) lines.push(cur); return lines;
  }
  // shares of one whole as whole percents that add to 100 (.495 / .505 printed 50 and 51): the largest remainders round up
  function pct100(ps) {
    var tot = ps.reduce(function (a, p) { return a + p; }, 0) || 1, ex = ps.map(function (p) { return 100 * p / tot + 1e-9; }), fl = ex.map(Math.floor), left = 100 - fl.reduce(function (a, v) { return a + v; }, 0);
    ex.map(function (v, i) { return [v - fl[i], i]; }).sort(function (a, b) { return b[0] - a[0]; }).slice(0, left).forEach(function (q) { fl[q[1]]++; });
    return fl;
  }
  function well(g, x, y, w, h) { g.fillStyle = C.well; g.fillRect(x, y, w, h); bevel(g, x, y, w, h, false); }
  function chip(g, x, cy, t, size, fv) {   // an FV chip in the site's colours (read from a live chip)
    var probe = document.createElement('span'); probe.className = 'fv-chip'; probe.setAttribute('data-fv', String(Math.floor(fv / 5) * 5)); probe.style.position = 'absolute'; probe.style.left = '-999px';
    document.body.appendChild(probe); var cs = getComputedStyle(probe), bg = cs.backgroundColor, ink = cs.color; probe.remove();
    g.font = size + 'px ' + FONT; var tw = g.measureText(t).width + size * 0.6;
    g.fillStyle = bg; g.fillRect(x, cy - size * 0.65, tw, size * 1.3);
    g.fillStyle = C.dark; g.fillRect(x, cy + size * 0.65 - 3, tw, 3);
    g.fillStyle = ink; g.fillText(t, x + size * 0.3, cy);
    return tw;
  }
  function money(n) { return n >= 1e6 ? '$' + (n / 1e6).toFixed(n >= 1e7 ? 0 : 1) + 'M' : (n >= 1e3 || !n ? '$' + Math.round(n / 1e3) + 'K' : '$' + Math.round(n)); }

  // ---- player card: from a scouting report (button carries data-gfx-i, the record index) ----
  // ---- coach card: photo, role and team, score, the role's numbers and scheme percentiles (staff tab) ----
  async function buildCoach(win, btn) {
    var c = (window.__arkCoaches || [])[+btn.getAttribute('data-gfx-i')]; if (!c) return null;
    var F = await frame(2160, 2700, 'staff :: ' + c.name, win.getAttribute('data-gfx-date'), tabLink(win));
    var g = F.g, x = F.x + 40, y = F.y + 70, w = F.w - 80, s = c.scheme || {}, d = c.detail || {};
    well(g, F.x, F.y, F.w, F.h);
    var photo = await loadPhoto(c.photo), logo = await loadImg(c.logo);
    photoFrame(g, photo, x, y - 30, 560, 680);
    // no photo: the team logo alone in the frame (the silhouette is cleared, not drawn under it)
    if (!photo && logo) { g.fillStyle = C.well; g.fillRect(x + 15, y - 15, 530, 650); drawLogo(g, logo, x + 120, y + 130, 320, 320); }
    var tx = x + 600, tw = w - 600;
    if (logo) drawLogo(g, logo, tx, y, 96, 96);
    g.font = '96px ' + FONT; g.fillStyle = C.white; wrap(g, c.name, tw).slice(0, 2).forEach(function (l, i) { g.fillText(l, tx, y + 190 + i * 110); });
    var yy = y + 190 + (wrap(g, c.name, tw).length > 1 ? 220 : 110);
    g.font = '56px ' + FONT; g.fillStyle = C.teal; g.fillText(fit(g, [c.role, c.team, c.conf].filter(Boolean).join(' · '), tw), tx, yy); yy += 120;
    g.font = '40px ' + FONT; g.fillStyle = C.lilac; g.fillText('SCORE (100 = AVERAGE ' + c.role + ')', tx, yy); yy += 120;
    g.font = '144px ' + FONT; g.fillStyle = c.score >= 100 ? C.teal : C.down; g.fillText(String(c.score), tx, yy);
    g.font = '56px ' + FONT; g.fillStyle = C.lilac; g.fillText('#' + c.rk + ' ' + c.role, tx + g.measureText(String(c.score)).width * 2.6 + 40, yy);
    y += 720;
    var tiles = c.role === 'HC' ? [['ELO', (d.elo || '—') + (d.eloRk ? ' #' + d.eloRk : '')], ['TvE', d.tve == null ? '—' : (d.tve > 0 ? '+' : '') + d.tve.toFixed(2)], ['RECORD', d.rec ? d.rec.w + '-' + d.rec.l : '—']]
      : [['OVER TALENT', c.over == null ? '—' : (c.over > 0 ? '+' : '') + c.over.toFixed(2)], ['DEVELOPMENT', c.dev == null ? '—' : (c.dev > 0 ? '+' : '') + c.dev.toFixed(1)], ['GROUPS', (c.groups || []).join(' ')]];
    var cw = (w - 48) / 3, th = 210;
    tiles.forEach(function (t, i) { var bx = x + i * (cw + 24); g.fillStyle = C.face; g.fillRect(bx, y, cw, th); bevel(g, bx, y, cw, th, true, 3);
      g.font = '40px ' + FONT; g.fillStyle = C.lilac; g.fillText(t[0], bx + 24, y + 56);
      var ts = 80; g.font = ts + 'px ' + FONT; while (ts > 44 && g.measureText(t[1]).width > cw - 48) { ts -= 4; g.font = ts + 'px ' + FONT; }   // a long value (five position groups) steps down before it is cut
      g.fillStyle = C.white; g.fillText(fit(g, t[1], cw - 48), bx + 24, y + 150); });
    y += th + 90;
    var bars = c.role === 'HC' ? [['4th-down go rate', s.go == null ? '—' : Math.round(s.go * 100) + '%', s.goP]]
      : c.role === 'OC' ? [['tempo', s.tempo ? s.tempo + ' plays/g' : '—', s.tempoP], ['run rate', s.run == null ? '—' : Math.round(s.run * 100) + '%', s.runP]]
      : [['havoc', s.havoc == null ? '—' : Math.round(s.havoc * 100) + '%', s.havocP], ['stuff rate', s.stuff == null ? '—' : Math.round(s.stuff * 100) + '%', s.stuffP], ['explosiveness allowed', s.xpl == null ? '—' : s.xpl.toFixed(2), s.xplP]];
    g.font = '56px ' + FONT; g.fillStyle = C.teal; g.fillText('scheme · FBS percentile', x, y); y += 100;
    bars.forEach(function (b) {
      g.font = '48px ' + FONT; g.fillStyle = C.lilac; g.fillText(b[0], x, y);
      g.fillStyle = C.white; g.fillText(b[1], x + 620, y);
      g.fillStyle = C.dark; g.fillRect(x + 1000, y - 34, w - 1180, 40);
      if (b[2] != null) { g.fillStyle = C.teal; g.fillRect(x + 1000, y - 34, (w - 1180) * b[2] / 100, 40); g.fillStyle = C.lilac; g.fillText(String(b[2]), x + w - 140, y); }
      y += 90;
    });
    if ((c.risers || []).length) {
      y += 40; g.font = '56px ' + FONT; g.fillStyle = C.teal; g.fillText('risers (HS grade → now)', x, y); y += 90;
      g.font = '48px ' + FONT;
      c.risers.slice(0, 6).forEach(function (r) { if (y > F.y + F.h - 60) return; g.fillStyle = C.white; g.fillText(r.name, x, y); g.fillStyle = C.lilac; g.fillText(r.pos + '  ' + r.hs + ' → ' + r.now, x + 760, y); y += 72; });
    }
    return pcTrim(F.canvas, y, F.y + F.h - 24);   // a coach with one scheme line and no risers: no empty lower half
  }
  // ---- team builder plan, college basketball (cbbbuilder.html sets window.__arkCbbBuilder): the program's offseason on a
  // 4:5 card: header, team rating now / returning / after the plan, the NIL budget bar, next season's rotation by BPM
  // (FR class, NEW signing, KEEP tags), the signings with where they come from, and who leaves and why
  // ---- team builder cards, college (cfbbuilder.html, cbbbuilder.html; 4:5) ----
  // shared pieces: the season plaque in the head, the strength band (boxed groups of tiles: now, next season,
  // the seasons after, value), small tags (DECT, why, kind) and the boxed list columns
  // the team verdict (scripts/team_verdict.py): its plaque colour, and the rank path line under it
  var TV_COL = { CONTENDER: C.teal, 'LAST CALL': '#ffd34d', ASCENDING: '#c0b0ff', HOLDING: C.lilac, REBUILD: C.down };
  function tvPath(tv, years) { return tv && tv[1] ? tv[1].map(function (r, i) { return years[i] + ' #' + r; }).join(' · ') : ''; }
  var TB_ROS = {}, TB_DECT = { D: ['DECLARE', '#ff9ad5'], E: ['EVEN', '#c0b0ff'], C: ['COLLEGE', '#7fffd4'], T: ['TRANSFER', '#ffd34d'] };
  var TB_WHY = { draft: '#ffd34d', transfer: C.down, eligibility: C.lilac, 'priced out': C.teal, 'leaves D-I': '#ffd34d' };
  function tbTag(g, t, x, cy, col, size) {
    size = size || 24; g.font = size + 'px ' + FONT; var ww = Math.round(g.measureText(t).width + size * 0.6), hh = Math.round(size * 1.35);
    g.fillStyle = col; g.fillRect(x, Math.round(cy - hh / 2), ww, hh); g.fillStyle = C.dark; g.fillText(t, x + Math.round(size * 0.3), cy + 1); return ww;
  }
  function tbDect(g, d, x, cy, size) { return d && TB_DECT[d[0]] ? tbTag(g, 'DECT ' + TB_DECT[d[0]][0], x, cy, TB_DECT[d[0]][1], size) : 0; }
  function tbHead(g, x, y, w, logo, name, line, plaque) {
    var LS = 160; if (logo) drawLogo(g, logo, x, y, LS, LS);
    var pw = plaque.w || 470, ph = LS, px = x + w - pw, tw = w - LS - 32 - pw - 32;
    g.fillStyle = plaque.col; g.fillRect(px, y, pw, ph); bevel(g, px, y, pw, ph, true, 6);
    g.fillStyle = C.dark; g.textAlign = 'center'; g.font = '32px ' + FONT; g.fillText(plaque.h, px + pw / 2, y + 30);
    var bs = 76; g.font = bs + 'px ' + FONT; while (bs > 44 && g.measureText(plaque.t).width > pw - 32) { bs -= 4; g.font = bs + 'px ' + FONT; }
    g.fillText(plaque.t, px + pw / 2, y + 88); g.font = '28px ' + FONT; g.fillText(fit(g, plaque.sub, pw - 24), px + pw / 2, y + 134); g.textAlign = 'left';
    var ns = 88; g.font = ns + 'px ' + FONT; while (ns > 56 && g.measureText(name).width > tw) { ns -= 4; g.font = ns + 'px ' + FONT; }
    g.fillStyle = C.white; g.fillText(fit(g, name, tw), x + LS + 32, y + 52);
    g.font = '38px ' + FONT; g.fillStyle = C.lilac; wrap(g, line, tw).slice(0, 2).forEach(function (l, i) { g.fillText(l, x + LS + 32, y + 116 + i * 44); });
    return y + LS + 28;
  }
  // groups: [{ l: label, tint, cells: [{ h, t, sub, color }] }], widths by cell count, one dark tab label a group
  function tbBand(g, x, y, w, h, groups) {
    var n = groups.reduce(function (a, G) { return a + G.cells.length; }, 0), gap = 20, inner = 12, cw = (w - gap * (groups.length - 1) - groups.length * 2 * inner - (n - groups.length) * 10) / n, gx = x;
    groups.forEach(function (G) {
      var gw = Math.round(G.cells.length * cw + (G.cells.length - 1) * 10 + 2 * inner);
      g.fillStyle = G.tint || 'rgba(200,199,255,0.10)'; g.fillRect(gx, y, gw, h); bevel(g, gx, y, gw, h, false, 3);
      g.font = '26px ' + FONT; var lw = g.measureText(G.l).width + 20;
      g.fillStyle = G.lc || C.lilac; g.fillRect(gx, y, lw, 36); g.fillStyle = C.dark; g.fillText(G.l, gx + 10, y + 19);
      G.cells.forEach(function (c, k) {
        var cx = Math.round(gx + inner + k * (cw + 10)), cy = y + 48, ch = h - 48 - inner, cwi = Math.round(cw);
        g.fillStyle = C.face; g.fillRect(cx, cy, cwi, ch); bevel(g, cx, cy, cwi, ch, true, 3);
        g.font = '26px ' + FONT; g.fillStyle = c.hc || C.lilac; for (var hs = 26; hs > 20 && g.measureText(c.h).width > cwi - 20;) { hs -= 2; g.font = hs + 'px ' + FONT; } g.fillText(fit(g, c.h, cwi - 20), cx + 12, cy + 22);
        var vs = 60; g.font = vs + 'px ' + FONT; while (vs > 32 && g.measureText(c.t).width > cwi - 24) { vs -= 4; g.font = vs + 'px ' + FONT; }
        g.fillStyle = c.color || C.white; g.fillText(c.t, cx + 12, cy + ch / 2 + 4);
        if (c.sub) { g.font = '24px ' + FONT; g.fillStyle = C.lilac; g.fillText(fit(g, c.sub, cwi - 24), cx + 12, cy + ch - 20); }
      });
      gx += gw + gap;
    });
  }
  // a boxed list column: tinted box, title in a tab, then rows from draw(row, x, y, w) at rh each; returns rows drawn
  function tbCol(g, x, y, w, h, title, right, tint, rows, rh, draw) {
    g.fillStyle = tint; g.fillRect(x, y, w, h); bevel(g, x, y, w, h, false, 3);
    g.font = '32px ' + FONT; var lw = g.measureText(title).width + 24;
    g.fillStyle = C.title; g.fillRect(x, y, w, 48); g.fillStyle = C.white; g.fillText(title, x + 12, y + 25);
    if (right) { g.font = '26px ' + FONT; g.fillStyle = C.teal; var rt = fit(g, right, w - lw - 24); g.fillText(rt, x + w - 12 - g.measureText(rt).width, y + 25); }
    var ry = y + 56, k = 0;
    rows.forEach(function (r) { if (ry + rh > y + h - 4) return; if (k % 2) { g.fillStyle = 'rgba(36,26,58,0.35)'; g.fillRect(x + 4, ry, w - 8, rh); } draw(r, x + 12, ry, w - 24); ry += rh; k++; });
    if (!rows.length) { g.font = '30px ' + FONT; g.fillStyle = C.lilac; g.fillText('none', x + 12, ry + rh / 2); }
    return k;
  }
  function tbYr(sp, y) { return sp === 'cbb' ? y + '-' + String(y + 1).slice(2) : String(y); }
  function tbPct(p) { return p == null ? '—' : p < 0.01 ? '<1%' : Math.min(99, Math.round(p * 100)) + '%'; }
  function tbSg(v, d) { if (v == null) return '—'; var a = Math.abs(v).toFixed(d == null ? 1 : d); return (+a === 0 ? '' : v > 0 ? '+' : '−') + a; }
  // a budget bar in pixel segments with its key on the line above, right-aligned
  function tbBudget(g, x, y, w, title, segs, total) {
    g.font = '38px ' + FONT; g.fillStyle = C.teal; g.fillText(title, x, y);
    g.font = '28px ' + FONT; var kx = x + w;
    segs.slice().reverse().forEach(function (s) { var t = s[2] + ' ' + money(Math.abs(s[0])); kx -= g.measureText(t).width; g.fillStyle = C.white; g.fillText(t, kx, y); kx -= 40; g.fillStyle = s[1]; g.fillRect(kx, y - 13, 26, 26); bevel(g, kx, y - 13, 26, 26, true, 2); kx -= 28; });
    var by = y + 30, bh = 44, bx = x; g.fillStyle = C.dark; g.fillRect(x, by, w, bh);
    segs.forEach(function (s) { var sw = Math.max(0, s[0]) / (total || 1) * w; if (sw < 1) return; sw = Math.min(sw, x + w - bx);
      g.fillStyle = s[1]; g.fillRect(bx, by, sw, bh); g.fillStyle = 'rgba(0,0,0,0.3)'; for (var q = bx + 14; q < bx + sw; q += 16) g.fillRect(q, by, 2, bh); bx += sw; });
    bevel(g, x, by, w, bh, false, 4);
    return by + bh;
  }
  async function buildCbbPlan(win) {
    var B = window.__arkCbbBuilder, T = B && B.current, D = B && B.data; if (!T) return null;
    var SY = tbYr('cbb', D.season), N = T.nx || null, nT = D.teams.length;
    var F = await frame(2160, 2700, 'team builder :: ' + T.t + ' · ' + SY + ' plan', B.stamp || '', SITE + '#builder:' + encodeURIComponent(T.t), SY + ' PLAN');
    var g = F.g, x = F.x + 32, w = F.w - 64, i;
    well(g, F.x, F.y, F.w, F.h);
    var lg = await loadImg(T.logo);
    var y = tbHead(g, x, F.y + 28, w, lg, T.t, [T.conf, T.coach, 'ARK #' + T.rk + ' now'].filter(Boolean).join(' · '),
      T.tv ? { col: TV_COL[T.tv[0]], h: 'VERDICT · ' + SY + ' ON', t: T.tv[0], sub: tvPath(T.tv, [0, 1, 2].map(function (j) { return tbYr('cbb', D.season + j).slice(2); })) }
        : { col: C.teal, h: SY + ' SEASON', t: N ? '#' + N.ret.rk : tbSg(T.ret), sub: N ? 'roster · of ' + nT + ' · ' + N.ret.xw.toFixed(1) + ' xW' : 'roster rating' });
    // strength: now, next season (roster, with targets), the two after it (roster chain), value
    if (N) {
      var cell = function (h, r, col) { return { h: h, t: tbSg(r.r), sub: '#' + r.rk + ' · ' + r.xw.toFixed(1) + ' xW', color: col }; };
      var G = [{ l: 'NOW ' + tbYr('cbb', D.season - 1), cells: [cell('ARK rating', N.now)] },
               { l: SY, tint: 'rgba(127,255,212,0.12)', lc: C.teal, cells: [cell('roster', N.ret, C.teal), cell('w/ targets', N.plan)] }];
      if (N.y2) G.push({ l: 'ROSTER CHAIN', cells: [cell(tbYr('cbb', D.season + 1), N.y2), cell(tbYr('cbb', D.season + 2), N.y3)] });
      G.push({ l: 'VALUE ' + SY, tint: 'rgba(255,211,77,0.08)', lc: '#ffd34d', cells: [{ h: 'wins over repl', t: T.war != null ? T.war.toFixed(1) : '—', sub: 'vs a 10th-pct team' }, { h: 'NIL $ a win', t: T.eff ? money(T.eff) : '—', sub: T.effRk ? '#' + T.effRk + ' of ' + nT : '' }] });
      tbBand(g, x, y, w, 210, G); y += 240;
    }
    var left = T.budget - T.spend;
    var bTitle = 'NIL ' + SY + ' ' + money(T.budget) + (T.bud ? ' · reported ' + money(T.bud[0]) + '-' + money(T.bud[1]).slice(1) : '');
    y = tbBudget(g, x, y + 16, w, bTitle, [[T.spend, C.teal, 'targets'], [Math.max(0, left), C.lilac, left < 0 ? 'over' : 'left']], Math.max(T.budget, T.spend)) + 32;
    // left: the rotation (returners and the class only, best pARKPM first); right: targets, leaving, recruits
    var bottom = F.y + F.h - 24, lw = Math.round(w * 0.5), rx = x + lw + 24, rw = w - lw - 24;
    // P(on this roster) in each of the next three seasons from the roster chain (static/data/cbb-builder-ros.json)
    var RS = {}, rsrc = win && win.closest('[data-tb-ros]') ? win.closest('[data-tb-ros]').getAttribute('data-tb-ros') : (document.querySelector('[data-cbbtb]') || { getAttribute: function () { return null; } }).getAttribute('data-tb-ros');
    if (rsrc) { try { var RJ = await (TB_ROS[rsrc] || (TB_ROS[rsrc] = fetch(rsrc).then(function (r) { return r.json(); }))); var rc = RJ.cols;
      ((RJ.teams || {})[T.t] || []).forEach(function (a) { var o = {}; rc.forEach(function (k, j) { o[k] = a[j]; }); RS[o.name] = o; }); } catch (e) { TB_ROS[rsrc] = null; } }
    var rot = T.back.map(function (p) { return { n: p.name, pos: p.pos, fv: p.fv, v: p.bpm, p: p.p, d: p.dect, cls: p.cls }; })
      .concat((T.commits || []).map(function (c) { return { n: c.name, pos: c.pos, fv: c.fv, v: c.bpm, k: 'FR', ark: c.ark, p: 1 }; }))
      .sort(function (a, b) { return b.v - a.v; });
    rot.forEach(function (o) { var r = RS[o.n]; o.ps = [r && r.p1 != null ? r.p1 : o.p, r ? r.p2 : null, r ? r.p3 : null]; });
    var lvN = Math.max(1, (T.leave || []).length), hLvL = 56 + lvN * 60 + 8;
    var RH = Math.max(52, Math.min(88, Math.floor((bottom - y - hLvL - 16 - 60) / (rot.length + 1)))), hRot = 60 + (rot.length + 1) * RH;
    if (bottom - y - hRot - 16 < hLvL) hRot = bottom - y - hLvL - 16;
    var CX = [0, 46, Math.round(lw * 0.42), Math.round(lw * 0.49), Math.round(lw * 0.56), Math.round(lw * 0.665), Math.round(lw * 0.755), Math.round(lw * 0.845)];
    tbCol(g, x, y, lw, hRot, 'ROTATION ' + SY, rot.length + ' of ' + D.roster + ' · returners + class', 'rgba(127,255,212,0.06)', [{ hd: 1 }].concat(rot), RH, function (o, cx, cy0, cw) {
      var cy = cy0 + RH / 2;
      if (o.hd) {
        g.fillStyle = 'rgba(127,255,212,0.14)'; g.fillRect(cx + CX[5] - 10, cy0 + 4, CX[7] + 92 - CX[5], RH - 8);
        g.font = '24px ' + FONT; g.fillStyle = C.lilac; [['POS', 2], ['FV', 3], ['pARKPM', 4]].forEach(function (h) { g.fillText(h[0], cx + CX[h[1]], cy); });
        g.fillStyle = C.teal; [0, 1, 2].forEach(function (j) { g.fillText(tbYr('cbb', D.season + j).slice(2), cx + CX[5 + j], cy - 12); });
        g.font = '20px ' + FONT; g.fillText('P(ON ROSTER)', cx + CX[5], cy + 16); return;
      }
      var k = rot.indexOf(o);
      if (k === 5) { g.fillStyle = C.teal; g.fillRect(cx - 8, cy0, cw + 16, 3); }
      g.font = '32px ' + FONT; g.fillStyle = C.lilac; g.fillText(String(k + 1), cx, cy);
      var tg = o.k ? 'FR' + (o.ark ? ' ARK ' + o.ark : '') : o.d && TB_DECT[o.d[0]] ? 'DECT ' + TB_DECT[o.d[0]][0] : '';
      g.font = '20px ' + FONT; var tgw = tg ? g.measureText(tg).width + 22 : 0;
      g.font = '32px ' + FONT; g.fillStyle = C.white; var nm = fit(g, o.n, CX[2] - CX[1] - 16 - (tgw ? tgw + 8 : 0)); g.fillText(nm, cx + CX[1], cy);
      if (tg) { var nx = cx + CX[1] + g.measureText(nm).width + 10; if (o.k) tbTag(g, tg, nx, cy, C.lilac, 20); else tbDect(g, o.d, nx, cy, 20); }
      g.font = '28px ' + FONT; g.fillStyle = C.lilac; g.fillText(o.pos || '', cx + CX[2], cy);
      if (o.fv != null) chip(g, cx + CX[3], cy, String(Math.round(o.fv)), 26, o.fv);
      g.font = '30px ' + FONT; g.fillStyle = o.v >= 0 ? C.teal : C.down; g.fillText(tbSg(o.v), cx + CX[4], cy);
      o.ps.forEach(function (q, j) { if (q == null) return; var a = Math.max(0, Math.min(1, q));
        g.fillStyle = 'rgba(127,255,212,' + (0.08 + 0.42 * a).toFixed(2) + ')'; g.fillRect(cx + CX[5 + j] - 8, cy - 20, 84, 40);
        g.font = '26px ' + FONT; g.fillStyle = C.white; g.fillText(tbPct(q), cx + CX[5 + j], cy); });
    });
    // right: transfer targets (P(signs here)), leaving (why, DECT), recruits (the class, then targets)
    var plan = T.plan || [], lv = T.leave || [], po = T.pot || {}, rec = (T.commits || []).map(function (c) { return { c: c, k: 'commit' }; })
      .concat((po.next || []).map(function (c) { return { c: c, k: 'tgt' }; })).concat((po.later || []).map(function (c) { return { c: c, k: 'later' }; }));
    var R2 = 80, R1 = 60, hPlan = 56 + Math.max(1, Math.min(plan.length, 8)) * R2 + 8, y2 = y;
    var nk = plan.filter(function (s) { return s.kind === 'keep'; }).length;
    var logos = await Promise.all(plan.map(function (s) { return s.kind === 'keep' ? null : loadImg(s.logo); }));
    tbCol(g, rx, y2, rw, hPlan, 'TRANSFER TARGETS', (plan.length - nk) + ' sign' + (nk ? ' · ' + nk + ' keep' : '') + ' · ' + money(T.spend), 'rgba(127,255,212,0.10)', plan, R2, function (s, cx, cy0, cw) {
      var cy = cy0 + 26, li = logos[plan.indexOf(s)];
      if (li) drawLogo(g, li, cx, cy - 18, 36, 36); else tbTag(g, 'KEEP', cx, cy, '#ffd34d', 18);
      var cwid = s.fv != null ? chip(g, cx + 52, cy, String(Math.round(s.fv)), 26, s.fv) : 0;
      g.font = '32px ' + FONT; g.fillStyle = C.white; g.fillText(fit(g, s.pos + ' ' + s.name, cw - 52 - cwid - 200), cx + 52 + cwid + 12, cy);
      g.fillStyle = C.teal; var od = s.kind === 'keep' ? '' : 'P ' + tbPct(s.odds); g.fillText(od, cx + cw - g.measureText(od).width, cy);
      g.font = '24px ' + FONT; g.fillStyle = C.lilac;
      g.fillText(fit(g, [s.kind === 'keep' ? 'kept at market' : s.team, s.cls, 'pARKPM ' + tbSg(s.bpm), '+' + s.gain.toFixed(1) + ' rating', money(s.cost), 'Xfer ' + tbPct(s.tp)].filter(Boolean).join(' · '), cw - 52), cx + 52, cy + 34);
    });
    y2 += hPlan + 16;
    var hL = bottom - y - hRot - 16, RL = Math.max(R1, Math.min(108, Math.floor((hL - 64) / Math.max(1, lv.length))));   // a short list takes taller rows, its two lines centred in each
    tbCol(g, x, y + hRot + 16, lw, hL, 'LEAVING', lv.length + ' · ' + money(lv.reduce(function (a, p) { return a + (p.x || 0); }, 0)) + ' xNIL', 'rgba(255,158,199,0.08)', lv, RL, function (p, cx, cy0, cw) {
      var two = RL >= 74, cy = cy0 + (two ? Math.round(RL / 2 - 17) : RL / 2), cwid = p.fv != null ? chip(g, cx, cy, String(Math.round(p.fv)), 26, p.fv) : 0;
      var tags = 0; g.font = '22px ' + FONT;
      var wt = String(p.why).toUpperCase(), dw = p.dect && TB_DECT[p.dect[0]] ? g.measureText('DECT ' + TB_DECT[p.dect[0]][0]).width + 22 : 0;
      tags = g.measureText(wt).width + 14 + (dw ? dw + 8 : 0);
      g.font = '30px ' + FONT; g.fillStyle = C.white; g.fillText(fit(g, p.pos + ' ' + p.name, cw - cwid - tags - 30), cx + cwid + 12, cy);
      var tx = cx + cw - tags; tx += tbTag(g, wt, tx, cy, TB_WHY[p.why] || C.lilac, 20) + 8; if (dw) tbDect(g, p.dect, tx, cy, 20);
      if (two) { g.font = '24px ' + FONT; g.fillStyle = C.lilac; g.fillText(fit(g, [p.cls, 'back ' + tbPct(p.back), 'Xfer ' + tbPct(p.tp), p.bpm != null ? 'pARKPM ' + tbSg(p.bpm) : '', p.x ? money(p.x) + ' xNIL' : '', p.dect && p.dect[1] != null ? 'staying edge ' + (p.dect[1] < 0 ? '−' : '+') + '$' + Math.abs(p.dect[1]).toFixed(1) + 'M' : ''].filter(Boolean).join(' · '), cw), cx, cy + 34); }
    });
    var nC = (T.commits || []).length, nTg = (po.next || []).length + (po.later || []).length;
    var RR = Math.max(R1, Math.min(160, Math.floor((bottom - y2 - 64) / Math.max(1, rec.length))));
    tbCol(g, rx, y2, rw, bottom - y2, 'RECRUITS', nC + ' committed · ' + nTg + ' targets', 'rgba(200,199,255,0.08)', rec, RR, function (o, cx, cy0, cw) {
      var c = o.c, two = RR >= 74, cy = cy0 + (two ? Math.round(RR / 2 - 17) : RR / 2), cwid = c.fv != null ? chip(g, cx, cy, String(Math.round(c.fv)), 26, c.fv) : 0;
      var right = o.k === 'commit' ? (c.yr || D.season) + ' · Y1 ' + (c.y1 == null ? '—' : Math.round(c.y1)) : (c.yr || D.season) + ' · P ' + tbPct(c.p);
      g.font = '26px ' + FONT; var rwid = g.measureText(right).width;
      g.fillStyle = o.k === 'commit' ? C.teal : C.lilac; g.fillText(right, cx + cw - rwid, cy);
      var tw = tbTag(g, o.k === 'commit' ? 'IN' : 'TGT', cx + cwid + 10, cy, o.k === 'commit' ? C.teal : C.lilac, 20);
      g.font = '30px ' + FONT; g.fillStyle = C.white; g.fillText(fit(g, (c.pos || '') + ' ' + c.name + (c.ark ? '  ARK ' + c.ark : ''), cw - cwid - tw - rwid - 40), cx + cwid + tw + 20, cy);
      if (two) { g.font = '24px ' + FONT; g.fillStyle = C.lilac; g.fillText(fit(g, [c.rk ? 'No. ' + c.rk : '', c.stars ? c.stars + '-star industry' : '', o.k === 'commit' ? '' : 'Y1 ' + (c.y1 == null ? '—' : Math.round(c.y1)), c.bpm != null ? 'pARKPM ' + tbSg(c.bpm) : '', c.x ? money(c.x) + ' xNIL' : '', c.lean != null ? 'lean ' + c.lean + '%' : '', c.rpm != null ? 'RPM ' + c.rpm + '%' : '', c.ov ? 'official visit' : c.uv ? 'unofficial visit' : ''].filter(Boolean).join(' · '), cw), cx, cy + 34); }
    });
    return F.canvas;
  }
  // ---- team builder plan (cfbbuilder.html): the program's next season on one 4:5 card: the season plaque and mode,
  // strength now / next season / the roster chain, value, the NIL budget, next season's 22 on a pixel field with
  // backups, units against the bar, then the portal, who leaves (why, DECT) and the recruits ----
  function surname(n) { var w = String(n).split(' ').filter(function (x) { return !/^(jr\.?|sr\.?|ii|iii|iv|v)$/i.test(x); }); return w[w.length - 1] || n; }
  async function buildBuilder(win, btn) {
    var B = window.__arkBuilder, T = B && B.current; if (!T) return null;
    var D = B.data, SY = String(D.next), N = T.nx || null, nT = D.teams.length, M = B.mode[T.mode];
    var F = await frame(2160, 2700, 'team builder :: ' + T.team + ' · ' + SY + ' plan', win.querySelector('[data-tb-asof]') ? txt(win.querySelector('[data-tb-asof]')) : '', SITE + '#team-builder', SY + ' PLAN');
    var g = F.g, x = F.x + 32, w = F.w - 64;
    well(g, F.x, F.y, F.w, F.h);
    var lg = await loadImg(T.logo);
    var modeCol = { squeeze: C.down, reload: '#ffd34d', retool: C.lilac, reinforce: C.teal }[T.mode] || C.lilac;
    var y = tbHead(g, x, F.y + 28, w, lg, T.full || T.team, [T.conf, T.level, T.hc, T.rec ? T.rec.w + '-' + T.rec.l + ' in ' + D.season : null, T.buyer ? 'buyer: 40%+ open' : null].filter(Boolean).join(' · '),
      T.tv ? { col: TV_COL[T.tv[0]], h: 'VERDICT · PLAN ' + M[0], t: T.tv[0], sub: tvPath(T.tv, [SY, String(D.next + 1), String(D.next + 2)]) }
        : { col: modeCol, h: SY + ' SEASON', t: M[0], sub: N ? '#' + N.ret.rk + ' of ' + nT + ' · ' + N.ret.xw.toFixed(1) + ' xW roster' : '' });
    // strength (Elo, rank, xW): now, next season three ways, the two seasons after on the roster chain, then value
    if (N) {
      var cell = function (h, r, col) { return { h: h, t: String(r.e), sub: '#' + r.rk + ' · ' + r.xw.toFixed(1) + ' xW', color: col }; };
      var nxt = [cell('roster', N.ret, C.teal)]; if (N.exp) nxt.push(cell('usual portal', N.exp)); nxt.push(cell('w/ targets', N.plan));
      var G = [{ l: 'NOW ' + D.season, cells: [cell('Elo', N.now)] }, { l: SY + ' ELO', tint: 'rgba(127,255,212,0.12)', lc: C.teal, cells: nxt }];
      if (N.y2) G.push({ l: 'ROSTER CHAIN', cells: [cell(String(D.next + 1), N.y2), cell(String(D.next + 2), N.y3)] });
      G.push({ l: 'VALUE ' + SY, tint: 'rgba(255,211,77,0.08)', lc: '#ffd34d', cells: [{ h: 'college WAR', t: (T.av27 * WARK).toFixed(1), sub: 'now ' + (T.av26 * WARK).toFixed(1) }, { h: 'wins over repl', t: T.war != null ? T.war.toFixed(1) : '—', sub: 'vs 10th pct' }, { h: 'NIL $ a win', t: T.eff ? money(T.eff) : '—', sub: T.effRk ? '#' + T.effRk + ' of ' + nT : '' }] });
      tbBand(g, x, y, w, 200, G); y += 226;
    }
    var tot = Math.max(T.budget, T.reserve + T.keepCost + Math.max(0, T.spend) + Math.max(0, T.left)) || 1;
    y = tbBudget(g, x, y + 16, w, 'NIL ' + SY + ' ' + money(T.budget) + (T.bud ? ' · reported ' + money(T.bud[0]) + '-' + money(T.bud[1]).slice(1) : ''),
      [[T.reserve, C.lilac, 'class'], [T.keepCost, C.title, 'keep'], [T.spend, C.teal, 'sign'], [T.left, C.well, T.left < 0 ? 'over' : 'left']], tot) + 24;
    // the field: defense on top, offense below, each starter a pixel tile with his full name, filled in the
    // depth chart's FV ramp (B.tier) with the FV large in the corner; signings get a teal frame and a NEW tab,
    // open spots a dashed pink frame. Names wrap to two lines (three for the longest), the font stepping down
    var fh = 880, fx = x, fw = w;
    g.fillStyle = '#2f2550'; g.fillRect(fx, y, fw, fh); bevel(g, fx, y, fw, fh, false, 4);
    g.fillStyle = 'rgba(200,199,255,0.16)'; for (var yl = y + 40; yl < y + fh; yl += 80) g.fillRect(fx + 8, yl, fw - 16, 3);
    g.fillStyle = C.teal; g.fillRect(fx + 8, y + Math.round(fh * 0.495) - 3, fw - 16, 6);   // line of scrimmage
    var P = {}; T.positions.forEach(function (p) { P[p.g] = B.lineup(T, p); });
    // seven columns across (the five OL plus a WR each side), rows in field units (0-1 down)
    var bw = Math.floor((fw - 40 - 6 * 14) / 7), bhh = 100, tier = B.tier || function () { return [0, C.lilac, C.dark]; };
    var X = [0, 1, 2, 3, 4, 5, 6].map(function (i) { return (20 + bw / 2 + i * (bw + 14)) / fw; });
    var L = { CB: [[X[0], 0.095], [X[6], 0.095], [X[6], 0.26]], S: [[X[2], 0.095], [X[4], 0.095]], LB: [[X[2], 0.26], [X[4], 0.26]], EDGE: [[X[1], 0.415], [X[5], 0.415]], DL: [[X[2], 0.415], [X[4], 0.415]],
              OL: [[X[1], 0.57], [X[2], 0.57], [X[3], 0.57], [X[4], 0.57], [X[5], 0.57]], WR: [[X[0], 0.57], [X[6], 0.57], [X[1], 0.715]], TE: [[X[5], 0.715]], QB: [[X[3], 0.715]], RB: [[X[3], 0.86]] };
    function nameFit(n) {
      n = String(n).replace(/\s*["\u201c][^"\u201d]*["\u201d]\s*/g, ' ').trim();   // a quoted nickname gives way to the name
      var tw = bw - 20, hy = n.replace(/-/g, '- ');   // a hyphenated surname may break after the hyphen
      for (var pass = 1; pass <= 2; pass++) for (var fs = 32; fs >= 22; fs -= 2) {
        g.font = fs + 'px ' + FONT;
        for (var v = 0; v < 2; v++) {
          var t = v ? hy : n;
          if (t.split(' ').some(function (wd) { return g.measureText(wd).width > tw; })) continue;
          var ls = wrap(g, t, tw).map(function (l) { return l.replace(/- /g, '-'); }); if (ls.length <= pass) return { fs: fs, ls: ls };
        }
      }
      g.font = '22px ' + FONT; return { fs: 22, ls: wrap(g, n, tw).slice(0, 2).map(function (l) { return fit(g, l, tw); }) };
    }
    // the second string: next season's chart (returners, the class, redshirts) past the starters, one under each tile
    var Q = {}; T.positions.forEach(function (p) {
      var on = (P[p.g] || []).map(function (o) { return o.name; });
      Q[p.g] = (p.chart || []).filter(function (o) { return o.kind !== 'open' && o.kind !== 'new' && (o.p == null || o.p >= 0.5) && on.indexOf(o.name) < 0; });
    });
    var lab = B.lab || function (g) { return g; }, was = B.was || function () { return ''; }, OLS = ['LT', 'LG', 'C', 'RG', 'RT'];
    Object.keys(L).forEach(function (pos) { (P[pos] || []).forEach(function (o, i) {
      var at = L[pos][o.at ? OLS.indexOf(o.at) : i]; if (!at) return;
      var cx = Math.round(fx + at[0] * fw - bw / 2), cy = Math.round(y + at[1] * fh - bhh / 2), q;
      var t = tier(o.fv), ink = o.kind === 'open' ? C.down : t[2];
      if (o.kind === 'open') {
        g.fillStyle = C.dark; g.fillRect(cx, cy, bw, bhh); g.fillStyle = C.down;
        for (q = 0; q < bw; q += 16) { g.fillRect(cx + q, cy, 8, 4); g.fillRect(cx + q, cy + bhh - 4, 8, 4); }
        for (q = 0; q < bhh; q += 16) { g.fillRect(cx, cy + q, 4, 8); g.fillRect(cx + bw - 4, cy + q, 4, 8); }
      } else {
        if (o.kind === 'new') { g.fillStyle = C.teal; g.fillRect(cx - 6, cy - 6, bw + 12, bhh + 12); }
        g.fillStyle = C.dark; g.fillRect(cx - 2, cy - 2, bw + 4, bhh + 4);
        g.fillStyle = t[1]; g.fillRect(cx, cy, bw, bhh); bevel(g, cx, cy, bw, bhh, true, 3);
      }
      g.font = '24px ' + FONT; g.fillStyle = ink; g.fillText(o.at || lab(pos), cx + 10, cy + 28);
      var wz = o.kind !== 'new' && o.kind !== 'open' ? was(o) : '';
      if (wz) {   // a moved starter: a FROM tab on the tile's top edge (a position change, a slide on the line, a spare filling in)
        g.font = '20px ' + FONT; var zw = g.measureText('FROM ' + wz).width + 12;
        g.fillStyle = C.dark; g.fillRect(cx + bw - zw - 12, cy - 16, zw + 4, 26); g.fillStyle = C.lilac; g.fillRect(cx + bw - zw - 10, cy - 14, zw, 22);
        g.fillStyle = C.dark; g.fillText('FROM ' + wz, cx + bw - zw - 4, cy - 3);
      }
      if (o.kind === 'new') {   // a NEW tab on the tile's top edge, over the teal frame
        g.font = '20px ' + FONT; var nw = g.measureText('NEW').width + 12;
        g.fillStyle = C.dark; g.fillRect(cx + bw - nw - 12, cy - 16, nw + 4, 26); g.fillStyle = C.teal; g.fillRect(cx + bw - nw - 10, cy - 14, nw, 22);
        g.fillStyle = C.dark; g.fillText('NEW', cx + bw - nw - 4, cy - 3);
      }
      g.font = '44px ' + FONT; g.fillStyle = ink; var fvs = String(Math.round(o.fv)); g.fillText(fvs, cx + bw - 10 - g.measureText(fvs).width, cy + 44);
      var nf = o.kind === 'open' ? { fs: 28, ls: ['OPEN'] } : nameFit(o.name), lh = nf.fs + (nf.ls.length > 1 ? 0 : 4);
      g.font = nf.fs + 'px ' + FONT; g.fillStyle = ink;   // middle baseline: centre the lines in the space under the label
      var ny = cy + 56 + (bhh - 58 - nf.ls.length * lh) / 2 + lh / 2;
      nf.ls.forEach(function (l, k) { g.fillText(l, cx + 10, ny + k * lh); });
      var b2 = (Q[pos] || [])[i];   // his backup: a dark strip under the tile, full name and FV in its tier colour
      if (b2) {
        var by = cy + bhh + 4, nm2 = String(b2.name).replace(/\s*["\u201c][^"\u201d]*["\u201d]\s*/g, ' ').trim(), t2 = tier(b2.fv);
        g.fillStyle = C.dark; g.fillRect(cx, by, bw, 30);
        g.font = '22px ' + FONT; var f2 = String(Math.round(b2.fv)), fw2 = g.measureText(f2).width + 12;
        g.fillStyle = t2[1]; g.fillRect(cx + bw - fw2 - 2, by + 2, fw2, 26); g.fillStyle = t2[2]; g.fillText(f2, cx + bw - fw2 + 4, by + 16);
        g.fillStyle = C.lilac; g.fillText(fit(g, '2 ' + nm2 + (b2.kind === 'recruit' ? ' FR' : ''), bw - fw2 - 16), cx + 8, by + 16);
      }
    }); });
    // the tile key along the field's bottom edge, under the back: the FV ramp, then returning / signing / open
    var TS = B.tiers || [], sw = 66, ky = y + fh - 34, kx = fx + 24;
    g.font = '28px ' + FONT; g.fillStyle = C.teal; g.fillText('FV', kx, ky); kx += 52;
    TS.forEach(function (t, i) {
      g.fillStyle = t[1]; g.fillRect(kx + i * sw, ky - 22, sw, 44);
      g.font = '24px ' + FONT; g.fillStyle = t[2]; var lab = (i ? String(t[0]) : '<' + TS[1][0]) + (i === TS.length - 1 ? '+' : '');
      g.fillText(lab, kx + i * sw + (sw - g.measureText(lab).width) / 2, ky);
    });
    bevel(g, kx, ky - 22, sw * TS.length, 44, false, 3);
    g.font = '26px ' + FONT; var kw = 0;
    var KEY = [['back', 'returning'], ['new', 'signing'], ['open', 'open'], ['two', 'backup']];
    KEY.forEach(function (k) { kw += 44 + g.measureText(k[1]).width; }); kw += 28 * (KEY.length - 1);
    kx = fx + fw - 24 - kw;
    KEY.forEach(function (k) {
      if (k[0] === 'new') { g.fillStyle = C.teal; g.fillRect(kx - 4, ky - 18, 36, 36); }
      if (k[0] === 'two') { g.fillStyle = C.dark; g.fillRect(kx, ky - 8, 28, 16); g.fillStyle = C.lilac; g.fillRect(kx + 4, ky - 2, 12, 4); }
      else if (k[0] === 'open') { g.fillStyle = C.down; for (var q = 0; q < 28; q += 8) { g.fillRect(kx + q, ky - 14, 4, 3); g.fillRect(kx + q, ky + 11, 4, 3); g.fillRect(kx, ky - 14 + q, 3, 4); g.fillRect(kx + 25, ky - 14 + q, 3, 4); } }
      else { g.fillStyle = C.dark; g.fillRect(kx - 1, ky - 15, 30, 30); g.fillStyle = C.lilac; g.fillRect(kx + 1, ky - 13, 26, 26); }
      g.fillStyle = k[0] === 'open' ? C.down : k[0] === 'new' ? C.teal : C.white; g.fillText(k[1], kx + 44, ky); kx += 44 + g.measureText(k[1]).width + 28;
    });
    // right of the field: value by position against the bar, then value now -> plan
    // under the field: each unit against the contender bar in one row, then WAR a season now / no adds / plan
    var uy = y + fh + 56;
    g.font = '40px ' + FONT; g.fillStyle = C.teal; g.fillText('UNITS VS BAR', x, uy);
    var uw = g.measureText('UNITS VS BAR').width; g.font = '26px ' + FONT; g.fillStyle = C.lilac; g.fillText('(tick = contender bar)', x + uw + 20, uy);
    var wl = [['now', T.av26, C.lilac], T.avExp != null ? ['expected', T.avExp, C.white] : ['no adds', T.av27, C.down], ['plan', T.avPlan, C.teal]], wx = x + w;
    g.font = '32px ' + FONT;
    wl.slice().reverse().forEach(function (b, k) {
      var s1 = (b[1] * WARK).toFixed(2); g.fillStyle = b[2]; wx -= g.measureText(s1).width; g.fillText(s1, wx, uy);
      g.fillStyle = C.lilac; wx -= g.measureText(b[0] + ' ').width; g.fillText(b[0] + ' ', wx, uy); wx -= 36;
    });
    g.fillStyle = C.teal; wx -= g.measureText('WAR A SEASON ').width; g.fillText('WAR A SEASON ', wx, uy);
    var cwu = w / T.positions.length;
    T.positions.forEach(function (p, k) {
      var after = p.nextAv + (T.plan || []).filter(function (s) { return s.slot === p.g; }).reduce(function (a, s) { return a + s.gain; }, 0);
      var f = Math.min(1, after / Math.max(p.bar, 0.1) * 0.5), col = after >= p.bar ? C.teal : after >= p.bar * 0.7 ? C.lilac : C.down;
      var ux = x + k * cwu, bwu = cwu - 24;
      g.font = '28px ' + FONT; g.fillStyle = C.white; g.fillText(lab(p.g), ux, uy + 64); var lw = 76; bwu -= lw;
      g.fillStyle = C.dark; g.fillRect(ux + lw, uy + 50, bwu, 28);
      g.fillStyle = col; g.fillRect(ux + lw, uy + 50, bwu * f, 28);
      g.fillStyle = C.white; g.fillRect(ux + lw + bwu * 0.5 - 2, uy + 44, 4, 40);
    });
    y += fh + 56 + 84 + 36;
    // the foot: keep, move and let walk, one line each
    var olMv = ((T.positions.filter(function (p) { return p.g === 'OL'; })[0] || {}).lineup || []).filter(function (o) { return o.shift && o.name; });
    var mvs = (T.moves || []).map(function (m) { return lab(m.pos) + ' ' + m.name + ' to ' + lab(m.to); }).concat(olMv.map(function (o) { return o.shift + ' ' + o.name + ' to ' + o.at; }));
    var foot = [];
    if ((T.keep || []).length) foot.push(['KEEP', C.teal, T.keep.slice(0, 3).map(function (p) { return lab(p.pos) + ' ' + p.name + ' (' + Math.round(p.tp * 100) + '% xfer' + (p.raise ? ', +' + money(p.raise) : '') + ')'; }).join('  ·  ')]);
    if (mvs.length) foot.push(['MOVE', C.lilac, mvs.slice(0, 3).join('  ·  ')]);
    if ((T.walk || []).length) foot.push(['WALK', C.down, T.walk.slice(0, 2).map(function (wk) { return lab(wk.pos) + ' ' + wk.name + ' for ' + lab(wk.forPos) + ' ' + wk.for + ' (frees ' + money(wk.freed) + ')'; }).join('  ·  ')]);
    var bottom = F.y + F.h - 20 - foot.length * 46, colH = bottom - y - 12, cw3 = Math.floor((w - 40) / 3), R2 = 78;
    foot.forEach(function (f, k) { var fy = bottom + 16 + k * 46; g.font = '34px ' + FONT; g.fillStyle = f[1]; g.fillText(f[0], x, fy); g.font = '28px ' + FONT; g.fillStyle = C.white; g.fillText(fit(g, f[2], w - 130), x + 120, fy); });
    // three boxed columns: the portal (the plan's signings, then the best unsigned target at each need), leaving, recruits
    var signed = {}; (T.plan || []).forEach(function (p) { signed[p.name + '|' + p.team] = 1; });
    var port = (T.plan || []).slice().sort(function (a, b) { return b.gain - a.gain; }).map(function (p) { return { p: p, k: 'SIGN', at: p.slot || p.pos }; });
    var order = (T.needs || []).concat(T.positions.map(function (p) { return p.g; }).filter(function (q) { return (T.needs || []).indexOf(q) < 0; }));
    order.forEach(function (gp) { var c = ((T.targets || {})[gp] || []).filter(function (p) { return !signed[p.name + '|' + p.team]; })[0]; if (c) port.push({ p: c, k: 'TGT', at: gp }); });
    tbCol(g, x, y, cw3, colH, 'PORTAL', (T.plan || []).length + ' sign · ' + money(T.spend), 'rgba(127,255,212,0.10)', port, R2, function (o, cx, cy0, cw) {
      var p = o.p, cy = cy0 + 24, cwid = chip(g, cx, cy, String(Math.round(p.fv)), 26, p.fv);
      var tw = tbTag(g, o.k, cx + cw - (o.k === 'SIGN' ? 70 : 58), cy, o.k === 'SIGN' ? C.teal : C.lilac, 20);
      g.font = '30px ' + FONT; g.fillStyle = C.white; g.fillText(fit(g, (p.as ? lab(p.pos) + '>' + lab(p.as) : lab(o.at)) + ' ' + p.name, cw - cwid - 100), cx + cwid + 10, cy);
      g.font = '24px ' + FONT; g.fillStyle = C.lilac;
      g.fillText(fit(g, [p.team + (p.div ? ' (FCS)' : ''), money(p.cost || p.xnil), '+' + (p.gain * WARK).toFixed(2) + ' WAR', p.land != null ? 'land ' + tbPct(p.land) : ''].filter(Boolean).join(' · '), cw), cx, cy + 34);
    });
    var lv = T.leaving || [];
    tbCol(g, x + cw3 + 20, y, cw3, colH, 'LEAVING', lv.length + ' · ' + money(lv.reduce(function (a, p) { return a + (p.xnil || 0); }, 0)) + ' xNIL', 'rgba(255,158,199,0.08)', lv, R2, function (p, cx, cy0, cw) {
      var cy = cy0 + 24, cwid = chip(g, cx, cy, String(Math.round(p.fv)), 26, p.fv);
      g.font = '26px ' + FONT; var gt = tbPct(p.gone) + ' gone', gw = g.measureText(gt).width; g.fillStyle = C.lilac; g.fillText(gt, cx + cw - gw, cy);
      g.font = '30px ' + FONT; g.fillStyle = C.white; g.fillText(fit(g, lab(p.pos) + ' ' + p.name, cw - cwid - gw - 24), cx + cwid + 10, cy);
      var tx = cx, ty = cy + 34; tx += tbTag(g, String(p.why).toUpperCase(), tx, ty, TB_WHY[p.why] || C.lilac, 20) + 8;
      if (p.dect) tx += tbDect(g, p.dect, tx, ty, 20) + 8;
      g.font = '24px ' + FONT; g.fillStyle = C.lilac; g.fillText(fit(g, [p.cls, p.xnil ? money(p.xnil) : ''].filter(Boolean).join(' · '), cx + cw - tx), tx, ty);
    });
    var po = T.pot || {}, cls = (T.cls || []).slice().sort(function (a, b) { return (b.fv || 0) - (a.fv || 0); });
    var rec = cls.map(function (c) { return { c: c, k: 'IN', yr: D.next }; }).concat((po.next || []).concat(po.later || []).map(function (c) { return { c: c, k: 'TGT', yr: c.yr }; }));
    tbCol(g, x + 2 * (cw3 + 20), y, w - 2 * (cw3 + 20), colH, 'RECRUITS', cls.length + ' in ' + D.next + ' · ' + ((po.next || []).length + (po.later || []).length) + ' targets', 'rgba(200,199,255,0.08)', rec, R2, function (o, cx, cy0, cw) {
      var c = o.c, cy = cy0 + 24, cwid = c.fv != null ? chip(g, cx, cy, String(Math.round(c.fv)), 26, c.fv) : 0;
      tbTag(g, o.k + ' ' + o.yr, cx + cw - 110, cy, o.k === 'IN' ? C.teal : C.lilac, 20);
      g.font = '30px ' + FONT; g.fillStyle = C.white; g.fillText(fit(g, (c.pos || '') + ' ' + c.name, cw - cwid - 130), cx + cwid + 10, cy);
      g.font = '24px ' + FONT; g.fillStyle = C.lilac;
      g.fillText(fit(g, [c.ark ? 'ARK ' + c.ark : '', c.rk ? 'No. ' + c.rk : '', c.y1 != null ? 'Y1 ' + Math.round(c.y1) : '', o.k === 'TGT' ? 'P ' + tbPct(c.p) : c.on != null ? 'on ' + tbPct(c.on) : '', c.x ? money(c.x) : ''].filter(Boolean).join(' · '), cw), cx, cy + 34);
    });
    return F.canvas;
  }
  // player badges as pixel-art medals: a purple-and-teal ribbon over a medal in the tier's colour, one
  // fillRect per pixel (o outline, h/m/s the tier's highlight, base and shade; r ribbon, t its teal stripe)
  var MEDAL = ['rrt.....trr', '.rrt...trr.', '..rrt.trr..', '...rrtrr...', '...ooooo...', '..ohhmmmo..', '.ohhmmmmso.',
               '.ohmmmmmso.', '.ommmmmmso.', '.ommmmmsso.', '..omsssso..', '...ooooo...'];
  var TIERS = { b: ['BRONZE', '#f0b27a', '#cd7f32', '#8a5222'], s: ['SILVER', '#ffffff', '#c9d1d9', '#8b93a6'],
                g: ['GOLD', '#fff1a8', '#ffd34d', '#c99a1c'], p: ['PLATINUM', '#ffffff', '#b9f2ff', '#5fb8d6'] };
  function medal(g, x, y, tier, u) {
    var t = TIERS[tier], col = { o: C.dark, h: t[1], m: t[2], s: t[3], r: C.title, t: C.teal };
    MEDAL.forEach(function (row, j) { for (var i = 0; i < row.length; i++) { var c = col[row[i]]; if (c) { g.fillStyle = c; g.fillRect(x + i * u, y + j * u, u, u); } } });
    if (tier === 'p') { g.fillStyle = C.white; [[10, 4], [9, 5], [11, 5], [10, 6], [0, 9]].forEach(function (q) { g.fillRect(x + q[0] * u, y + q[1] * u, u, u); }); }
  }
  // the top three badges in a row: medal, then tier over name
  function badgeRows(g, badges, x, y, w) {
    var list = (badges || []).slice(0, 3), cw = w / 3, u = 8;
    list.forEach(function (b, i) {
      var bx = x + (i % 3) * cw, by = y + Math.floor(i / 3) * 130;
      medal(g, bx, by, b[1], u);
      g.font = '36px ' + FONT; g.fillStyle = TIERS[b[1]][2]; g.fillText(TIERS[b[1]][0], bx + 12 * u + 20, by + 30);
      g.font = '44px ' + FONT; g.fillStyle = C.white; g.fillText(fit(g, b[0].toUpperCase(), cw - 12 * u - 40), bx + 12 * u + 20, by + 76);
    });
    return list.length ? Math.ceil(list.length / 3) * 130 + 20 : 0;
  }
  async function buildCard(win, btn) {
    if (window.__arkCfbDetail) await window.__arkCfbDetail();   // role, strengths, concerns and FV inputs (cfb-detail.json)
    var r = (window.__arkCfbRecs || [])[+btn.getAttribute('data-gfx-i')]; if (!r) return null;
    var head = txt(win.querySelector('.win__title-text')).replace(/_$/, '').split('::')[0].trim();
    var F = await frame(2160, 2700, head + ' :: ' + r.name, win.getAttribute('data-gfx-date'),
      window.__arkCfbPid && win.getAttribute('data-cfb') ? SITE + '#' + win.getAttribute('data-cfb') + ':p=' + window.__arkCfbPid(r) : SITE);
    var g = F.g, x = F.x + 40, y = F.y + 70, w = F.w - 80, rep = r.report || {};
    well(g, F.x, F.y, F.w, F.h);
    // photo (framed) at the left, the name line (logo, name), the FV plaque with his place on the board at the right
    var photo = await loadPhoto(r.photo ? 'https://a.espncdn.com/combiner/i?img=' + encodeURIComponent(r.photo.replace(/^https?:\/\/a\.espncdn\.com/, '')) + '&w=700&h=509&scale=crop' : null);
    var px = 400, top = y, PW = 350, PH = 290, tcol = w - px - (r.fv != null ? PW + 36 : 0), bottom = F.y + F.h - 30, dash = '—';
    photoFrame(g, photo, x, y - 60, 370, 400);
    var all = window.__arkCfbRecs || [], peers = all.filter(function (o) { return o.pos === r.pos && o.div === r.div; });
    if (r.fv != null) fvPlaque(g, x + w - PW, y - 60, PW, PH, String(r.fv) + (r.plus ? '+' : ''), r.fv, ['#' + r.ovr + ' of ' + all.length, r.posRank ? r.pos + ' #' + r.posRank + ' of ' + peers.length : '']);
    if (r.fv != null) movePill(g, x + w - PW / 2, y - 60 + PH + 14, typeof r.delta === 'number' ? r.delta : null, PW);
    var logo = await loadImg(r.logo);
    if (logo) drawLogo(g, logo, x + px, y - 48, 96, 96);
    var nx = x + px + (logo ? 120 : 0), ns = 96, nroom = x + px + tcol - nx;
    g.font = ns + 'px ' + FONT; while (ns > 68 && g.measureText(r.name).width > nroom) { ns -= 4; g.font = ns + 'px ' + FONT; }
    g.fillStyle = C.white; g.fillText(fit(g, r.name, nroom), nx, y);
    y += 110;
    g.font = '48px ' + FONT; g.fillStyle = C.teal;
    var ageS = r.age != null ? 'age ' + r.age.toFixed(1) : r.ageEst != null ? 'age ~' + r.ageEst.toFixed(1) : null;
    g.fillText(fit(g, [r.pos + (r.spot ? ' · ' + r.spot : ''), ageS, r.team, r.conf, r.cls].filter(Boolean).join(' · '), tcol), x + px, y);
    y += 76;
    // size and snaps: a fact strip (label lilac, value white)
    var facts = [['HT / WT', r.ht || r.wt ? (r.ht || dash) + ' / ' + (r.wt || dash) : null], ['BMI', r.bmi ? r.bmi.toFixed(1) : null], ['SNAPS', r.snaps ? String(r.snaps) : null],
                 ['SHARE', r.snapShare != null ? Math.round(Math.min(1, r.snapShare) * 100) + '%' : null], ['DRAFT', r.draft27 ? '2027' : null]].filter(function (f) { return f[1]; });
    g.font = '44px ' + FONT; var ix0 = x + px;
    facts.forEach(function (f) {
      var lw = g.measureText(f[0] + ' ').width, vw = g.measureText(f[1]).width; if (ix0 + lw + vw > x + px + tcol) return;
      g.fillStyle = C.lilac; g.fillText(f[0], ix0, y); g.fillStyle = C.white; g.fillText(f[1], ix0 + lw, y); ix0 += lw + vw + 48;
    });
    if (facts.length) y += 66;
    if (rep.role) { g.font = '40px ' + FONT; g.fillStyle = C.lilac; wrap(g, rep.role + (r.arch ? ' · ' + r.arch : ''), tcol).slice(0, 2).forEach(function (l) { g.fillText(l, x + px, y); y += 54; }); }
    // flags: RB role, ARKLIST, riser, availability, position change, FCS move-up, as outlined pills
    var ROLE = { every: 'EVERY DOWN BACK', early: 'EARLY DOWN BACK', third: '3RD DOWN BACK' };
    var multi = (r.multi || []).filter(function (m) { return m.pos !== r.move && !(r.move === 'IOL' && (m.pos === 'G' || m.pos === 'C')); }).map(function (m) { return m.pos; });
    var flags = [[ROLE[r.rbRole], C.teal], [r.star && '⟁ ARKLIST', C.teal], [r.riser && '↗ RISER', '#7dffb0'], [r.inj && r.inj.toUpperCase(), C.down],
                 [r.move && '⇄ ' + r.move, C.lilac], [multi.length && '+ ' + multi.join('/'), C.teal], [r.moveUp && '▲ FBS ' + Math.round(r.up * 100) + '%', C.teal]].filter(function (f) { return f[0]; });
    if (flags.length && y + 30 < top + 340) {
      g.font = '36px ' + FONT; var fx = x + px; y += 6;
      flags.forEach(function (f) { var fw = g.measureText(f[0]).width + 32; if (fx + fw > x + px + tcol) return;
        g.strokeStyle = f[1]; g.lineWidth = 3; g.strokeRect(fx + 1.5, y - 26, fw - 3, 52); g.fillStyle = f[1]; g.fillText(f[0], fx + 16, y + 2); fx += fw + 16; });
    }
    y = top + 360 + 34;
    // the numbers in bands of cells; value columns carry his percentile among the board's players at his position
    function pp(k, v) {
      if (v == null) return { pct: null, good: null };
      var vals = peers.map(function (o) { return o[k]; }).filter(function (q) { return q != null && isFinite(q); }); if (vals.length < 5) return { pct: null, good: null };
      var p = pcPct(vals, v); return { pct: p, good: p };
    }
    function cell(h, t, k, v, sub, color) { var q = k ? pp(k, v) : { pct: null, good: null }; return { h: h, t: t, sub: sub || '', color: color || null, pct: q.pct, good: q.good }; }
    var sg = function (n, dgt) { return (n > 0 ? '+' : n < 0 ? '−' : '') + Math.abs(n).toFixed(dgt); }, pc = function (p) { return Math.round(p * 100) + '%'; };
    var zm = function (n) { return (n < 0 ? '−' : '+') + money(Math.abs(n)); };
    var bands = [
      ['VALUE', [r.xv != null && cell('ARKV', (+r.xv).toFixed(2), 'xv', r.xv), r.statPlus != null && cell('Stat+', String(r.statPlus), 'statPlus', r.statPlus, r.pfn != null ? (r.pfnLabel || 'PFN') + ' ' + r.pfn.toFixed(1) : ''),
                 r.war != null && cell('WAR', (+r.war).toFixed(2), 'war', r.war), r.waa != null && cell('WAA', sg(+r.waa, 2), 'waa', r.waa)]],
      ['OUTLOOK', [r.on3 != null && cell('On3', String(r.on3), 'on3', r.on3), r.cons != null && cell('Consensus', '#' + r.consRk, null, null, 'avg ' + r.cons.toFixed(1) + ' · ' + r.consN + ' of 10'),
                   r.draftP != null && pcProb(cell('Draft%', pc(r.draftP))), r.transferP != null && pcProb(cell('Xfer%', pc(r.transferP)))]],
      ['NIL', [r.xnil ? cell('xNIL', money(r.xnil), 'xnil', r.xnil) : null, r.ynil != null && cell('yNIL', money(r.ynil)), r.znil != null && cell('zNIL', zm(r.znil), null, null, '', r.znil >= 0 ? C.teal : C.down)]]
    ].map(function (b) { return [b[0], b[1].filter(Boolean)]; }).filter(function (b) { return b[1].length; });
    // what the bottom holds: position change, badges, strengths and concerns, FV inputs
    // the composite's seven feeders, as in the dropdown (the 8th part, frame, is a step in FV, not in the composite);
    // ESPN backups and K/P have no composite
    var comp = r.parts && r.src !== 'espn' && r.pos !== 'K' && r.pos !== 'P';
    var labels = [r.div === 'FCS' ? 'level' : 'talent', 'production', 'age + class', 'breakout', 'stats', 'pedigree', 'context'];
    var parts = comp ? r.parts.slice(0, 7).map(function (v, i) { return [labels[i], v || 0]; }) : [];
    var steps = window.__arkCfbSteps ? window.__arkCfbSteps(r) : null, partsH = inputBarsH(parts.length), half2 = (w - 60) / 2;
    var moveOn = r.move && r.moveWhy, bdg = r.badges && r.badges.length;
    function listH(items) { g.font = '40px ' + FONT; var n = 0; (items || []).forEach(function (it) { n += wrap(g, it, half2 - 56).length * 54 + 14; }); return n; }
    var repH = 86 + Math.min(520, Math.max(listH(rep.plus), listH(rep.minus), 54)) + 10;
    var room = bottom - y - partsH - repH - (moveOn ? 230 : 0) - (bdg ? 200 : 0), U = Math.max(150, Math.min(250, Math.floor((room - bands.length * 80) / Math.max(1, bands.length))));
    var legend = false;
    bands.forEach(function (b) {
      var lg = !legend && b[1].some(function (it) { return it.pct != null; }); if (lg) legend = true;
      cardRule(g, x, y, w, b[0], lg ? 'PCTL OF ' + peers.length + ' ' + (r.div === 'FCS' ? 'FCS ' : '') + r.pos : ''); y += 50;
      y += cellGrid(g, b[1], x, y, w, b[1].length, U, 20) + 30;
    });
    // position change: the projected spot and the model's reason, in a panel under the numbers
    if (moveOn) {
      cardRule(g, x, y, w, 'POSITION CHANGE'); y += 44;
      g.font = '72px ' + FONT; var lab = r.pos + ' → ' + r.move, tx2 = x + 24 + g.measureText(lab).width + 48;
      g.font = '36px ' + FONT;
      var why = wrap(g, r.moveWhy.charAt(0).toUpperCase() + r.moveWhy.slice(1) + '.', x + w - 24 - tx2).slice(0, 3), ph = Math.max(120, 48 + why.length * 48);
      g.fillStyle = C.face; g.fillRect(x, y, w, ph); bevel(g, x, y, w, ph, true, 3);
      g.font = '72px ' + FONT; g.fillStyle = C.white; g.fillText(r.pos, x + 24, y + ph / 2);
      var aw = g.measureText(r.pos + ' ').width; g.fillStyle = C.teal; g.fillText('→ ' + r.move, x + 24 + aw, y + ph / 2);
      g.font = '36px ' + FONT; g.fillStyle = C.lilac;
      why.forEach(function (l, i) { g.fillText(l, tx2, y + ph / 2 - (why.length - 1) * 24 + i * 48); });
      y += ph + 36;
    }
    if (bdg) { cardRule(g, x, y, w, 'BADGES'); y += 50; y += badgeRows(g, r.badges, x, y, w); }
    // strengths and concerns, side by side
    function list(label, items, color, lx, cw, lim) {
      var ly = y + 10;
      g.font = '52px ' + FONT; g.fillStyle = color; g.fillText(label, lx, ly); ly += 72;
      g.font = '40px ' + FONT;
      (items || []).forEach(function (it) {
        var lines = wrap(g, it, cw - 56); if (ly + lines.length * 54 > lim) return;
        g.fillStyle = color; g.fillText(label[0], lx + 4, ly);
        g.fillStyle = C.lilac; lines.forEach(function (l) { g.fillText(l, lx + 56, ly); ly += 54; }); ly += 14;
      });
      if (!(items || []).length) { g.fillStyle = C.lilac; g.fillText('none', lx + 56, ly); }
    }
    list('+ strengths', rep.plus, C.teal, x, half2, bottom - partsH);
    list('− concerns', rep.minus, C.down, x + half2 + 60, half2, bottom - partsH);
    // what drives the grade: each feeder's weighted pull on the composite, pinned to the bottom; at the right the grade
    // the composite gives and the headline after the steps (frame, years, consensus, injury, mean outcome, returns, scale)
    if (parts.length) inputBars(g, x, bottom - partsH + 40, w, 'FV INPUTS', steps && steps.length ? 'GRADE ' + (+steps[0][1]).toFixed(0) + ' → FV ' + r.fv : '', parts, 2, 2, 300);
    return F.canvas;
  }

  // ---- player card for any board (every sport but the CFB board, which has its own): read from the player's table row
  // and, where the board has one, its dropdown (photo, role lines, strengths and concerns, FV inputs, badges). The header
  // carries photo, logo, flag, name, position, team, class and FV; the sorted column is the featured tile with the player's
  // place in the view; every other column is a tile with where the value sits among the rows in view (pNN, 0 = lowest).
  // context columns a card shows as a fact strip under the name (no percentile tile)
  var PC_INFO = /^(age|g|gp|gs|mp|min|toi|snaps|ht|wt|ht \/ wt|yrs|salary|contract|nhl gp|wt\. gp|starts|w-l)$/i;
  // a signed Contract is the contract surplus (NBA contract value), a graded number: it stays a tile, never a fact under the name
  function pcFact(h, t) { return PC_INFO.test(h) && !(/^contract$/i.test(h) && /^[+−-]\d/.test(t)); }
  // a percentile bar in pixel blocks: 20 cells of 5 points, lit to the value
  function pxBar(g, x, y, w, h, pct, col) {
    var n = 20, gap = Math.max(3, Math.round(h / 4)), cw = (w - (n - 1) * gap) / n, lit = Math.round(pct / 5);
    for (var k = 0; k < n; k++) { g.fillStyle = k < lit ? col : C.dark; g.fillRect(Math.round(x + k * (cw + gap)), y, Math.ceil(cw), h); }
  }
  // percentile tiers, judged the good way round (lower-is-better columns flipped): 90+, 70-89, 30-69, 10-29, under 10.
  // Neutral columns (age, minutes, contract) have no tier: lilac bar, no accent
  var PTIER = [[90, '#7fffd4'], [70, '#3fc6a0'], [30, '#c8c7ff'], [10, '#d887b4'], [0, '#ff9ec7']];
  function tierCol(good) { if (good == null) return null; for (var k = 0; k < PTIER.length; k++) if (good >= PTIER[k][0]) return PTIER[k][1]; return PTIER[PTIER.length - 1][1]; }
  function tierAcc(good) { return good == null || (good >= 30 && good < 70) ? null : tierCol(good); }
  // never on a player card: GAP / xGAP (value minus market or starter, read as noise on a card) and the weekly move
  var PC_DROP = /^(gap|xgap|±|\+\/-|δ|Δ)$/i;
  var PC_SKIP = /^(rk|#|pick|spot|tm)$/i, PC_SUB = /^(pos|position|team|school|club|org|league|lg|conf|class|cls|yr|year|season|plays|tag|stage)$/i;
  var PC_NOPCT = /^(rank|pos\s*rk|cons|xslot|vrs|ht|wt|ht \/ wt|hand-ht\/wt|eta|acq\/\$|stat|range|w-l|rec|season line|plays|tag|contract|yrs|last|form|roster|stage)$/i;   // baseball's mixed cells (S-6'1/180, an ETA year, DRFT/$8.2m, 128 wRC+ beside a 3.20 ERA) are not numbers to rank
  var PC_MARKS = '.gfx-off, .cfb__star, .cfb__carried, .cfb__warin, .cfb__riser, .cfb__injchip, .injtag, .cfb__rbrole, .cfb__medals, .cfb__upchip, .cfb__movechip, .cfb__multichip, .cfb__valuechip, .cfb__reachchip, .cfb__divtag, .pxframe, .cfbst__more, .nflwar__col, .nflwar__tm, .nflwar__rook, .esea-flag, .nbaxpm__tm, svg, img';
  function pcRows(table) { return [].slice.call(table.tBodies[0].rows).filter(function (r) { return !r.hidden && getComputedStyle(r).display !== 'none' && !r.classList.contains('cfb__detail') && r.cells.length > 2; }); }
  // boards that render one page of a longer list hand over every filtered row (table.__gfxAll, built off the page by the
  // board's shortcode) so percentiles and "#k of N" read the whole view, not the 50 rows on screen
  function pcAll(table) { try { if (table.__gfxAll) { var a = table.__gfxAll().filter(function (r) { return !r.classList.contains('cfb__detail') && r.cells.length > 2; }); if (a.length) return a; } } catch (e) {} return pcRows(table); }
  function pcAt(table, rows, row) { var i = pcRows(table).indexOf(row); return table.__gfxAll && i >= 0 && rows.length > pcRows(table).length ? (table.__gfxOff || 0) + i : rows.indexOf(row) >= 0 ? rows.indexOf(row) : i; }
  // share of the other rows below a value, ties at their middle rank
  function pcPct(vals, n) { var b = 0, t = 0; vals.forEach(function (v) { if (v < n) b++; else if (v === n) t++; }); return Math.round(100 * (b + 0.5 * Math.max(0, t - 1)) / Math.max(1, vals.length - 1)); }
  function pcHeads(table) {
    var hc = [].slice.call(table.tHead.rows[0].cells), vis = hc.filter(function (h) { return !h.hidden; }), r0 = pcRows(table)[0];
    return r0 && vis.length < hc.length && r0.cells.length === vis.length ? vis : hc;
  }
  // a position cell down to the position: the small print and the rank at position (G3) go; a span that only wraps
  // the position (a recruit QB's "QB ·pro") stays
  function pcPosTrim(c) { c.querySelectorAll('.cfb__dim').forEach(function (e) { e.remove(); }); c.querySelectorAll('span').forEach(function (e) { if (!/[a-z]/i.test(e.textContent)) e.remove(); }); }
  // a team table's QB or Goalie column is a team number or the team's starter, never a player row: no player card from it
  function pcNameAt(heads) { return isTeamTable(heads.filter(function (h) { return h !== "±"; })) ? -1 : heads.findIndex(function (h) { return /^(player|goalie|qb|recruit|prospect|name)$/i.test(h); }); }
  // a cell's main text and its small print (the dim splits: raw ARKPM, 80% range, position rank)
  function pcCell(c) {
    if (!c) return { t: '', sub: '' };
    var cc = c.cloneNode(true); cc.querySelectorAll(PC_MARKS).forEach(function (e) { e.remove(); });
    var subs = [].slice.call(cc.querySelectorAll('.nbaxpm__od, .cfb__dim')).map(function (e) { var s = txt(e); e.remove(); return s; }).filter(Boolean);
    var t = txt(cc).replace(/[▾▴▸★↗]/g, '').trim(), sub = subs.join(' · ');
    // a cell that shows only a logo and a dim share (the portal's 2nd / 3rd school): the school is its data-v
    var dv = c.getAttribute('data-v');
    if (!t && sub && dv && !isFinite(+dv) && c.querySelector('img.cfb__logo')) t = dv;
    else if (!t && sub) { t = sub; sub = ''; }
    var col = c.querySelector('.cfb__up, .cfb__down') || (c.classList.contains('cfb__up') || c.classList.contains('cfb__down') ? c : null);
    return { t: t || '—', sub: sub, color: col ? (col.classList.contains('cfb__up') ? C.teal : C.down) : null };
  }
  function pcNum(c, t) {
    // a cell that reads as a label (T1, <=Jul 24, S-6'1/180, DRFT/$8.2m) is no number to rank, whatever it sorts by
    if (t && !/^\s*[<>~≤≥#]?\s*[+−–-]?\s*[$€£]?\.?\d/.test(t)) return null;
    var v = c && c.getAttribute('data-v');
    if (v != null && v !== '' && isFinite(+v)) return +v;
    if (!t || /\d\s*-\s*\d/.test(t)) return null;
    var m = String(t).replace(/−/g, '-').replace(/,/g, '').match(/[-+]?\d+(\.\d+)?/); if (!m) return null;
    var n = +m[0], s = String(t).toLowerCase();
    if (/\d\s*m\b/.test(s)) n *= 1e6; else if (/\d\s*k\b/.test(s)) n *= 1e3;
    return n;
  }
  // a bigger copy of a row thumbnail: ESPN combiner, NFL Cloudinary, Transfermarkt, Wikimedia
  function pcBig(src) {
    if (!src || /\/img\/face\.svg/.test(src)) return null;
    if (/on3static\.com\/cdn-cgi\/image\//.test(src)) return src.replace(/\/cdn-cgi\/image\/[^/]+\//, '/cdn-cgi/image/height=640,width=560,quality=85,fit=cover,gravity=top,format=auto/');   // On3 recruit photos: portrait crop at card size
    return src.replace(/([?&])w=\d+&h=\d+/, '$1w=700&h=509').replace(/([\/,])w_\d+\//, '$1w_600/').replace(/\/portrait\/(medium|small)\//, '/portrait/big/').replace(/([?&])width=\d+/, '$1width=600');
  }
  function pcBadges(els) {
    var out = [], seen = {};
    els.forEach(function (el) {
      if (!el) return;
      // [[name, tier]] on the row (data-badges), or the dropdown's chips (span.cfb__bdg--<tier>, name in data-n)
      var raw = el.getAttribute && el.getAttribute('data-badges');
      if (raw) { try { JSON.parse(raw).forEach(function (b) { if (!seen[b[0]]) { seen[b[0]] = 1; out.push([b[0], b[1]]); } }); } catch (e) {} }
      [].slice.call(el.querySelectorAll('.cfb__bdg')).forEach(function (s) {
        var m = s.className.match(/cfb__bdg--([bsgp])\b/); if (!m) return;
        var n = s.getAttribute('data-n') || txt(s).replace(/^\S+\s+/, ''); if (n && !seen[n]) { seen[n] = 1; out.push([n, m[1]]); }
      });
    });
    var rank = { p: 0, g: 1, s: 2, b: 3 };
    return out.sort(function (a, b) { return rank[a[1]] - rank[b[1]]; });
  }
  // the row's dropdown: open it for the card when it is closed (the name button toggles it), and close it after
  function isDet(el) { return !!el && /(^|\s)\w+__detail(\s|$)/.test(el.className); }
  async function pcDetail(row) {
    var nx = row.nextElementSibling, table = row.closest('table');
    if (isDet(nx)) return { el: nx, opened: false };
    if (!pdOwn(table)) { var el = pdOpen(row); return { el: el, opened: true, close: function () { el.remove(); } }; }
    var who = row.querySelector('button.cfb__who');
    if (!who && table.matches('.cfbm:not(.cbbm), .cfbrc')) who = row.cells[1];   // the mock and recruit tables open on a row click
    if (!who) return { el: null };
    who.click();
    for (var k = 0; k < 40; k++) { nx = row.nextElementSibling; if (isDet(nx)) break; await new Promise(function (r) { setTimeout(r, 50); }); }
    return isDet(nx) ? { el: nx, opened: true, close: function () { if (row.nextElementSibling === nx) who.click(); } } : { el: null };
  }
  var NBAX = null;
  // OVR (scripts/ovr.py -> static/data/ovr/<sport>.json): the 0-99 pro grade for cards, by page
  var OVRD = {};
  function ovrSports() { var m = location.pathname.match(/\/arkboard\/(nba|nhl|nfl|soccer|tennis|counter-strike|college-football|college-basketball)\//); if (!m) return []; return m[1] === 'tennis' ? ['atp', 'wta'] : [m[1] === 'counter-strike' ? 'cs2' : m[1] === 'college-football' ? 'cfb' : m[1] === 'college-basketball' ? 'cbb' : m[1]]; }
  function ovrData(sp) { return OVRD[sp] || (OVRD[sp] = fetch('/data/ovr/' + sp + '.json').then(function (r) { return r.ok ? r.json() : null; }).catch(function () { return null; })); }
  // a predictive card: the tab is a projection or OVR view, or the sorted header is a predictive number
  var PRED_TAB = /(projection|ovr|overall|prospect|next up|mock)/i, PRED_HEAD = /^(p[A-Z0-9]|x[A-Z]|Proj|3Y|1Y|OVR|Pos OVR|FV|Y1 FV|ARK|Elo|Rating|ARKRWA|BO%|EDGE|P\d\d)/;
  function pcPredCtx(win, head) {
    var tab = win.getAttribute('data-tab') || (win.closest('[data-tab]') || { getAttribute: function () { return ''; } }).getAttribute('data-tab') || '';
    return PRED_TAB.test(tab) || PRED_HEAD.test(String(head || '').trim());
  }
  async function pcOvr(name, team) {
    var nm = pdNorm(name), tmU = String(team || '').split('/').pop().trim().toUpperCase(), sps = ovrSports();
    for (var k = 0; k < sps.length; k++) {
      var D = await ovrData(sps[k]); if (!D) continue;
      var hits = D.p.filter(function (p) { return pdNorm(p[0]) === nm; }); if (!hits.length) continue;
      var p = hits.length > 1 && tmU ? hits.find(function (q) { return String(q[1]).toUpperCase() === tmU; }) || hits[0] : hits[0];
      var below = D.p.filter(function (q) { return q[2] < p[2]; }).length;
      return { ovr: p[2], pct: Math.round(100 * below / Math.max(1, D.p.length - 1)), label: D.label };
    }
    return null;
  }
  async function teamOvr(team) {
    var sps = ovrSports(), tmU = String(team || '').trim().toUpperCase();
    var AL = { UTAH: 'UTA', WSH: 'WAS', PHX: 'PHO', BKN: 'BRK', CHA: 'CHO', SA: 'SAS', GS: 'GSW', NY: 'NYK', NO: 'NOP' };
    for (var k = 0; k < sps.length; k++) {
      var D = await ovrData(sps[k]); if (!D || !D.t) continue;
      var t = D.t[tmU] || D.t[AL[tmU]] || D.t[String(team || '').trim()];
      if (!t && tmU.length >= 2) { var ks = Object.keys(D.t).filter(function (q) { return q.toUpperCase().indexOf(tmU) === 0; }); if (ks.length === 1) t = D.t[ks[0]]; }   // ESPN's SA, TB, NJ against SAS, TBL, NJD
      if (t) return { ovr: t[0], rk: t[1], N: t[2] };
    }
    return null;
  }
  function nbaXpm(w) { return NBAX || (NBAX = fetch(w.getAttribute('data-src') + w.getAttribute('data-cur') + '.json').then(function (r) { return r.json(); }).catch(function () { NBAX = null; return null; })); }
  // ---- a sparse card's spare room: the season line as stat cells, the player's row on the page's other tables, FV outlook
  // a stat in a line of text: "1793 pass yds", "25 mpg" (number, label) or "BPM +2.0 (−0.4 O, +2.3 D)", "3P 33.3% on 3"
  var PC_NUMS = '[-+−~]?\\d[\\d,]*(?:\\.\\d+)?%?';
  var PC_ST1 = new RegExp('^(' + PC_NUMS + ')\\s+([A-Za-z][A-Za-z/%+.\' -]{0,15})$');
  var PC_ST2 = new RegExp('^([A-Za-z0-9][\\w/%+.\'-]{0,11}(?: [A-Za-z/%+.-]{1,8})?)\\s+(' + PC_NUMS + ')(?:\\s+(.{1,24}))?$');
  var PC_STNO = /^(age|lbs?|in|cm|kg)$|\bno\.?$/i;   // size and age are in the header already; "No. 1" is a rank in prose
  function pcStats(s) {
    var prot = String(s).replace(/\([^)]*\)/g, function (m) { return m.replace(/,/g, '\u0001'); });
    var parts = prot.split(/(\s+·\s+|,\s+|;\s+)/), items = [], keep = [], run = '', back = function (t) { return String(t || '').replace(/\u0001/g, ','); };
    for (var i = 0; i < parts.length; i += 2) {
      var p = parts[i].trim(), m1 = p.match(PC_ST1), m2 = !m1 && p.match(PC_ST2), it = null;
      if (m1 && !PC_STNO.test(m1[2].trim())) it = { h: m1[2].trim(), t: m1[1] };
      else if (m2 && /[a-z]/i.test(m2[1]) && !PC_STNO.test(m2[1])) it = { h: m2[1], t: m2[2], sub: back(m2[3]).replace(/^\((.*)\)$/, '$1') };
      if (it) { items.push(it); if (run) { keep.push(back(run)); run = ''; } }
      else if (p) run += (run ? parts[i - 1] : '') + parts[i];
    }
    if (run) keep.push(back(run));
    return { items: items, rest: keep.join(' · ') };
  }
  // the first sentence of a line that reads as three or more stats: a group of cells, and what is left of the line
  function pcStatText(text, title) {
    var ss = String(text || '').split(/\.\s+/), sen = [];
    ss.forEach(function (s) { if (sen.length && /\bNo$/i.test(sen[sen.length - 1])) sen[sen.length - 1] += '. ' + s; else sen.push(s); });
    var group = null, rest = [];
    sen.forEach(function (s) {
      s = s.replace(/\.$/, '');
      if (!group) {
        var m = s.match(/^([^:·]{2,40}):\s+(.+)$/), st = pcStats(m ? m[2] : s);
        if (st.items.length >= 3) { group = { title: m ? m[1] : title || 'stats', items: st.items }; if (st.rest) rest.push(st.rest); return; }
      }
      if (s) rest.push(s);
    });
    return { group: group, rest: rest.length ? rest.join('. ') + (/\.\s*$/.test(text) ? '.' : '') : '' };
  }
  var PC_XSKIP = /mock|backup|arklist|breakout|standout|next up|past|^v\d+$|game|ranking|odds|lineup|on\/off|fv model/i;
  // the player's row on the page's other player tables (same name by the shared rules, same team): its columns the card lacks
  function pcXGroups(table, name, team, pos, shown) {
    var nk = window.arkName ? window.arkName.key : pdNorm, key = nk(name), tk = function (s) { return String(s || '').toUpperCase().split('/').map(function (x) { return x.trim(); }).filter(Boolean); };
    var mine = tk(team), seen = {}, out = [];
    if (!key) return out;
    document.querySelectorAll('.win table').forEach(function (t) {
      if (t === table || !t.tHead || !t.tHead.rows[0] || !t.tBodies[0]) return;
      var w2 = t.closest('.win'), tab = (t.closest('[data-tab]') || w2 || { getAttribute: function () { return ''; } }).getAttribute('data-tab') || '';
      var title = txt(w2 && w2.querySelector('.win__title-text')).replace(/_$/, '').split('::')[0].trim();
      if (PC_XSKIP.test(tab) || PC_XSKIP.test(title) || !title || seen[title]) return;
      var hc = pcHeads(t), hs = hc.map(txt), k = pcNameAt(hs); if (k < 0) return;
      var rs = t.__gfxN > 5000 ? pcRows(t) : pcAll(t), r = rs.find(function (x) { return nk(pcName(x, k)) === key; }); if (!r) return;   // every row, not the page on screen (a board past 5,000 rows is too slow to build for a side band)
      var ti = hs.findIndex(function (h) { return TEAM_COL.test(h); });
      if (ti >= 0 && mine.length) { var th = tk(pcCell(r.cells[ti]).t); if (th.length && !th.some(function (x) { return mine.indexOf(x) >= 0; })) return; }
      var items = [];
      hs.forEach(function (h, i) {
        var lc = h.toLowerCase();
        if (i === k || i === ti || !h || shown[lc] || PC_SKIP.test(h) || PC_DROP.test(h) || PC_SUB.test(h) || FV_COL.test(h) || (hc[i] && hc[i].hidden) || !r.cells[i] || r.cells[i].hidden) return;
        var c = pcCell(r.cells[i]); if (c.t === '—' || c.t.length > 12) return;
        var n = PC_NOPCT.test(h) || pcFact(h, c.t) ? null : pcNum(r.cells[i], c.t), pct = null;
        if (n != null) {
          var vals = pcAll(t).map(function (x) { var cc = x.cells[i]; return cc ? pcNum(cc, pcCell(cc).t) : null; }).filter(function (v) { return v != null; });
          if (vals.length >= 5) pct = pcPct(vals, n);
        }
        items.push({ h: h, t: c.t, color: c.color, pct: pct, good: pct == null || PD_NEUTRAL.test(h) ? null : PD_LOWER.test(h) ? 100 - pct : pct });
      });
      if (items.length < 2) return;
      items.forEach(function (it) { shown[it.h.toLowerCase()] = 1; });
      // a table named for his position (QB value, goalies) comes first
      var pk = String(pos || '').replace(/[^A-Z]/g, ''), pw = pk && new RegExp('(^|[^A-Z])' + pk + '([^A-Z]|$)');
      seen[title] = 1; out.push({ title: title, items: items, pri: pw && (pw.test(hs[k]) || pw.test(title)) ? 1 : 0 });
    });
    return out;
  }
  // the dropdown's FV outlook (fvoutlook.html): 80% range, then each tier's odds
  function pcFvo(d) {
    var f = d && d.querySelector('.fvo'); if (!f) return null;
    var items = [], rg = f.querySelector('.fvo__head b');
    if (rg) items.push({ h: '80% range', t: txt(rg) });
    [].slice.call(f.querySelectorAll('.fvo__key li')).forEach(function (li) {
      var b = txt(li.querySelector('b')), lab = txt(li).replace(b, '').trim().split(' '), p = parseFloat(b.replace(/[<>]/g, ''));
      items.push({ h: lab[0], t: b, sub: lab.slice(1).join(' '), pct: isFinite(p) ? p : null });
    });
    return items.length >= 3 ? { title: 'FV outlook', items: items } : null;
  }
  // ---- pieces the player, CFB and team cards share ----
  // a band's rule: label, a dark line, a small label at the right end
  function cardRule(g, x, y, w, label, right) {
    var lw = 0, rw = 0;
    if (label) { g.font = '40px ' + FONT; g.fillStyle = C.lilac; g.fillText(label, x, y); lw = g.measureText(label).width + 24; }
    if (right) { g.font = '28px ' + FONT; g.fillStyle = C.lilac; rw = g.measureText(right).width + 24; g.fillText(right, x + w - rw + 24, y); }
    g.fillStyle = C.dark; g.fillRect(x + lw, y - 1, w - lw - rw, 3);
  }
  // a diverging bar in pixel blocks: n cells each side of the middle, lit outward to |v| / max
  function pxDiv(g, x, cy, w, h, v, max, n) {
    n = n || 10; var gap = 4, mid = Math.round(x + w / 2), cw = (w / 2 - 8 - (n - 1) * gap) / n, lit = v ? Math.max(1, Math.round(Math.min(1, Math.abs(v) / (max || 1)) * n)) : 0, top = Math.round(cy - h / 2);
    for (var k = 0; k < n; k++) {
      g.fillStyle = v < 0 && k < lit ? C.down : C.dark; g.fillRect(Math.round(mid - 8 - (k + 1) * cw - k * gap), top, Math.ceil(cw), h);
      g.fillStyle = v > 0 && k < lit ? C.teal : C.dark; g.fillRect(Math.round(mid + 8 + k * (cw + gap)), top, Math.ceil(cw), h);
    }
    g.fillStyle = C.lilac; g.fillRect(mid - 2, top - 6, 4, h + 12);
  }
  // inputs (FV drivers, rating inputs): label, diverging pixel bar, signed value, in two columns under a rule
  function inputBars(g, x, by, w, title, right, ps, max, dec, labW) {
    var cw2 = (w - 80) / 2, perCol = Math.ceil(ps.length / 2);
    cardRule(g, x, by, w, title, right);
    ps.forEach(function (p, i) {
      var cx = x + Math.floor(i / perCol) * (cw2 + 80), yy = by + 76 + (i % perCol) * 60, v = p[1];
      g.font = '36px ' + FONT; g.fillStyle = C.lilac; g.fillText(fit(g, p[0], labW - 20), cx, yy);
      pxDiv(g, cx + labW, yy, cw2 - labW - 150, 24, v, max);
      var lab = (v > 0 ? '+' : v < 0 ? '−' : '') + Math.abs(v).toFixed(dec); g.fillStyle = v < 0 ? C.down : v > 0 ? C.white : C.lilac; g.fillText(lab, cx + cw2 - g.measureText(lab).width, yy);
    });
  }
  function inputBarsH(n) { return n ? 96 + Math.ceil(n / 2) * 60 : 0; }
  // one stat cell: label (pNN at its right, in the tier's colour), value, small print, a pixel bar. A probability column
  // (it.prob) draws its own value on the bar, in lilac; the sorted column (it.key) is outlined teal.
  function statCell(g, it, x, y, w, h) {
    var s = Math.max(0.6, Math.min(1.5, h / 200)), pad = Math.round(20 + 4 * Math.min(1, s)), tc = tierCol(it.good) || C.lilac;
    g.fillStyle = C.face; g.fillRect(x, y, w, h); bevel(g, x, y, w, h, true, 3);
    if (it.key) { g.strokeStyle = C.teal; g.lineWidth = 4; g.strokeRect(x + 6, y + 6, w - 12, h - 12); }
    var ls = Math.round(Math.max(26, 34 * Math.min(s, 1.15))), pw = 0; g.font = ls + 'px ' + FONT;
    if (it.pct != null && it.prob == null) { var pt = 'p' + it.pct; pw = g.measureText(pt).width + 16; g.fillStyle = tc; g.fillText(pt, x + w - pad - pw + 16, y + pad + ls / 2); }
    g.fillStyle = it.key ? C.teal : C.lilac; g.fillText(fit(g, capHead(it.h), w - 2 * pad - pw), x + pad, y + pad + ls / 2);
    var bar = it.pct != null || it.prob != null, bh = bar ? Math.max(10, Math.round(14 * s)) : 0, ss = it.sub ? Math.round(Math.max(24, 28 * Math.min(s, 1.15))) : 0;
    var top = y + pad + ls + 4, bot = y + h - pad - (bar ? bh + 8 : 0) - (ss ? ss + 6 : 0) - (it.reserve || 0), vs = Math.max(30, Math.min(Math.round(84 * s), Math.round((bot - top) * 0.95)));
    g.font = vs + 'px ' + FONT; while (vs > 30 && g.measureText(it.t).width > w - 2 * pad) { vs -= 4; g.font = vs + 'px ' + FONT; }
    g.fillStyle = it.color || C.white; g.fillText(fit(g, it.t, w - 2 * pad), x + pad, Math.round((top + bot) / 2) + 2);
    if (ss) { g.font = ss + 'px ' + FONT; g.fillStyle = C.lilac; g.fillText(fit(g, it.sub, w - 2 * pad), x + pad, bot + ss / 2 + 4); }
    if (bar) pxBar(g, x + pad, y + h - pad - bh, w - 2 * pad, bh, it.prob != null ? it.prob : it.pct, it.prob != null ? C.lilac : tc);
  }
  // a row-major grid of stat cells: the last row's cells widen to fill it
  function cellGrid(g, items, x, y, w, cols, h, gap) {
    var rows = Math.ceil(items.length / cols);
    items.forEach(function (it, k) {
      var r = Math.floor(k / cols), n = r === rows - 1 ? items.length - r * cols : cols, cw = (w - (n - 1) * gap) / n;
      statCell(g, it, Math.round(x + (k % cols) * (cw + gap)), y + r * (h + gap), Math.round(cw), h);
    });
    return rows * (h + gap) - gap;
  }
  // FV outlook: the 80% range, then each tier's odds as a column of pixel blocks (the likeliest tier teal)
  function fvoBand(g, gp, x, y, w, h) {
    var rg = gp.items[0] && /range/i.test(gp.items[0].h) ? gp.items[0] : null, tiers = rg ? gp.items.slice(1) : gp.items, lw = rg ? Math.round(w * 0.2) : 0;
    if (rg) statCell(g, { h: rg.h, t: rg.t }, x, y, lw - 16, h);
    var n = tiers.length, cw = (w - lw - (n - 1) * 16) / n, top = Math.max.apply(null, tiers.map(function (t) { return t.pct || 0; })) || 1, mx = Math.max(top, gp.max || 0), NB = gp.max ? 8 : 6;
    tiers.forEach(function (t, k) {
      var cx = Math.round(x + lw + k * (cw + 16)), hot = (t.pct || 0) === top, pad = 22, cwi = Math.round(cw);
      g.fillStyle = C.face; g.fillRect(cx, y, cwi, h); bevel(g, cx, y, cwi, h, true, 3);
      g.font = '32px ' + FONT; g.fillStyle = C.lilac; g.fillText(capHead(t.h), cx + pad, y + pad + 16);
      g.font = '44px ' + FONT; g.fillStyle = hot ? C.teal : C.white; g.fillText(t.t, cx + cwi - pad - g.measureText(t.t).width, y + pad + 18);
      var sy = y + pad + 52, sb = y + h - pad - (t.sub ? 38 : 0), bh = Math.floor((sb - sy - (NB - 1) * 5) / NB), lit = t.pct ? Math.max(1, Math.round(t.pct / mx * NB)) : 0;
      for (var b = 0; b < NB; b++) { g.fillStyle = NB - b <= lit ? (hot ? C.teal : C.lilac) : C.dark; g.fillRect(cx + pad, sy + b * (bh + 5), cwi - 2 * pad, bh); }
      if (t.sub) { g.font = '26px ' + FONT; g.fillStyle = C.lilac; g.fillText(fit(g, t.sub, cwi - 2 * pad), cx + pad, y + h - pad - 10); }
    });
  }
  // the FV plaque at a card's top right: the chip in the site's colours, then up to two small lines (place on the board)
  function fvPlaque(g, qx, qy, PW, PH, fvT, fvN, ls) {
    var qc = qx + PW / 2; ls = ls.filter(Boolean);
    g.fillStyle = C.face; g.fillRect(qx, qy, PW, PH); bevel(g, qx, qy, PW, PH, true, 6);
    g.textAlign = 'center'; g.font = '36px ' + FONT; g.fillStyle = C.lilac; g.fillText('FV', qc, qy + 40);
    g.textAlign = 'left'; g.font = '104px ' + FONT; var cw0 = g.measureText(fvT).width + 104 * 0.6; chip(g, Math.round(qc - cw0 / 2), qy + 134, fvT, 104, fvN);
    g.textAlign = 'center'; g.font = '32px ' + FONT; g.fillStyle = C.lilac;
    ls.slice(0, 2).forEach(function (l, i) { g.fillText(fit(g, l, PW - 30), qc, qy + (ls.length > 1 ? 226 + i * 36 : 240)); });
    g.textAlign = 'left';
  }
  // the weekly move under a plaque: a raised tab with a pixel arrow, teal up, pink down; nothing without a prior snapshot or a change
  function movePill(g, cx, y, d, pw) {
    if (typeof d !== 'number' || !isFinite(d) || !d) return;
    var up = d > 0, col = up ? C.teal : C.down, n = String(Math.abs(d)), u = 7, ph = 68, qx = Math.round(cx - pw / 2);
    g.fillStyle = C.face; g.fillRect(qx, y, pw, ph); bevel(g, qx, y, pw, ph, true, 6);
    g.font = '52px ' + FONT; var nw = g.measureText(n).width, cw = 7 * u + 16 + nw, ax = Math.round(cx - cw / 2), ay = y + Math.round((ph - 4 * u) / 2);
    g.fillStyle = col;
    for (var i = 0; i < 4; i++) { var k = up ? i : 3 - i; g.fillRect(ax + (3 - k) * u, ay + i * u, (2 * k + 1) * u, u); }
    var ta = g.textAlign; g.textAlign = 'left'; g.fillText(n, ax + 7 * u + 16, y + ph / 2 + 3); g.textAlign = ta;
  }
  // a board row's weekly move (scripts/board_moves.py, partials/wkfv.html / wkrk.html: the ± or Δ cell's data-v); null when the
  // column is hidden (past seasons), the player is new or the board has no week yet
  function pcMove(row) {
    var t = row && row.closest('table'); if (!t || !t.tHead) return null;
    var hc = pcHeads(t), i = hc.findIndex(function (h) { return !h.hidden && /^(±|Δ)$/.test(txt(h)); }), c = i >= 0 && row.cells[i];
    if (!c || c.hidden) return null;
    var v = c.getAttribute('data-v'); return v != null && v !== '' && isFinite(+v) && +v ? +v : null;
  }
  // a bare dash is an empty cell; a probability column ("NBA%": 99%) is its own bar
  var PC_ORD = /^(rd|round|blend|conv|pred|pick|str|role)$/i;   // picks, rounds and depth-chart strings: no percentile
  function pcDash(t) { return /^[—–−-]$/.test(String(t).trim()); }
  function pcProb(it) { if (/%$/.test(it.h) && /^[<>~]?\d+(\.\d+)?%$/.test(it.t)) { it.prob = parseFloat(it.t.replace(/[<>~]/g, '')); it.good = null; } return it; }
  // a card's tiles in bands by what they measure; a column no band claims stays in the board's own band
  var PC_CATS = [['VALUE', /^(war|waa|war\/17|vorx|gar|par|tgar|xv|av|st|ark|elo|rank|13wk|peak|[rp]?xpm|x?bpm|dpm|hpm|\/90|[rp]xp\/60|gar\/90|war\/1k|nhle|stat\+|pts \/ gsax|gsax\/gp|pts\/g|rating|epa\/play|on xgd|waa\/fs|gar\/60|p\/90|r?pa|raa)$/i],
                 ['SPLITS', /^(o-xpm|d-xpm|off|def|hard|clay|grass|spw\+|rpw\+)$/i], ['PROJECTION', /^(proj|1y|3y|pwar|next|6m)$/i],
                 ['ODDS', /%$/], ['MARKET', /^(salary|xaav|surplus|apy|cap hit|xmv|tm|value|xnil|ynil|znil|contract|yrs)$/i]];
  function pcBands(tiles) {
    var by = {}, rest = [];
    tiles.forEach(function (t) { var c = PC_CATS.find(function (c) { return c[1].test(t.h) && (c[0] !== 'ODDS' || t.prob != null); }); if (c) (by[c[0]] = by[c[0]] || []).push(t); else rest.push(t); });
    var out = [];
    PC_CATS.forEach(function (c) { var l = by[c[0]]; if (!l) return; if (l.length < 2) rest = rest.concat(l); else out.push({ title: c[0], items: l, wgt: 1 }); });
    if (!out.length) return rest.length ? [{ title: '', items: tiles, wgt: 1 }] : [];
    if (rest.length === 1) { out[0].items = out[0].items.concat(rest); rest = []; }
    if (rest.length) { rest.sort(function (a, b) { return a.i - b.i; }); out.push({ title: '', items: rest, wgt: 1 }); }
    return out;
  }
  function pcCols(n, compact) { return compact ? (n <= 6 ? Math.max(n, 3) : n <= 8 ? 4 : 6) : n <= 5 ? n : n === 6 ? 3 : n <= 8 ? 4 : n <= 10 ? 5 : 6; }
  // a subset table's own columns (pick, drafting team, salary ...) as cells, with their place among its rows
  function pcOwn(row, shown) {
    var t = row.closest('table'), hc = pcHeads(t), hs = hc.map(txt), k = pcNameAt(hs), items = [], two = hs.some(function (h) { return /^(school|club|org)$/i.test(h); });
    hs.forEach(function (h, i) {
      var lc = h.toLowerCase(), isTeam = /^team$/i.test(h) && two;
      if (i === k || !h || (shown[lc] && !isTeam) || /^(rk|#|tm)$/i.test(h) || PC_DROP.test(h) || (PC_SUB.test(h) && !isTeam) || FV_COL.test(h) || (hc[i] && hc[i].hidden) || !row.cells[i] || row.cells[i].hidden) return;
      var c = pcCell(row.cells[i]); if (c.t === '—' || pcDash(c.t) || c.t.length > 16) return;
      var n = PC_NOPCT.test(h) || pcFact(h, c.t) || PC_SKIP.test(h) || PC_ORD.test(h) || isTeam ? null : pcNum(row.cells[i], c.t), pct = null;
      if (n != null) {
        var vals = pcAll(t).map(function (x) { var cc = x.cells[i]; return cc ? pcNum(cc, pcCell(cc).t) : null; }).filter(function (v) { return v != null; });
        if (vals.length >= 5) pct = pcPct(vals, n);
      }
      items.push(pcProb({ i: i, h: h, t: c.t, sub: /\d/.test(c.sub) && c.sub.length <= 18 ? c.sub : '', color: c.color, pct: pct, good: pct == null || PD_NEUTRAL.test(h) ? null : PD_LOWER.test(h) ? 100 - pct : pct }));
    });
    return items;
  }
  // numbers a line of text carries, for telling when it only repeats what the card already shows
  function pcNumsIn(s) { return (String(s).replace(/−/g, '-').match(/\d[\d,]*(?:\.\d+)?/g) || []).map(function (n) { return String(parseFloat(n.replace(/,/g, ''))); }); }
  // CBB comps (cbb.js fillComps, static/data/cbb-comps.json; internationals cbb-comps-intl.json): the 100-nearest mix and the 3 nearest who reached the NBA
  async function pcComps(win, d) {
    var el = d && d.querySelector('[data-comps]'), src = win.getAttribute('data-cbb-src'); if (!el || !src || !window.__arkJson) return null;
    var cd = await window.__arkJson(src.replace(/cbb-all\.json.*$/, el.hasAttribute('data-comps-intl') ? 'cbb-comps-intl.json' : 'cbb-comps.json')).catch(function () { return null; });
    var e = cd && cd.players[el.getAttribute('data-comps')]; if (!e || !e.length) return null;
    var lg = {}; (window.__arkCbbRecs || []).forEach(function (r) { if (r.logo && r.team && !lg[r.team]) lg[r.team] = r.logo; });
    var near = e.slice(0, -1).map(function (x) { return cd.pool[x[0]]; }).filter(Boolean).slice(0, 3);
    var logos = await Promise.all(near.map(function (c) { return lg[c[1]] ? loadImg(lg[c[1]]) : null; }));
    return { mix: e[e.length - 1], near: near, logos: logos };
  }
  var COMP_H = 156, COMP_ROLE = { 'reached the NBA': 'NBA', 'bench, 100+ games': 'bench', 'rotation, 3+ seasons': 'rotation', '2+ seasons as a starter': 'starter', '4+ seasons as a starter': 'starter 4+', 'All-Star or 6+ seasons as a starter': 'All-Star' };
  function pcCompsH(cp) { return cp ? 50 + COMP_H + 30 : 0; }
  // the comps strip: three share cells (NBA, starter FV 45+, All-Star level FV 60+), then the nearest NBA comps
  function compStrip(g, cp, x, y, w) {
    var m = cp.mix, gap = 20, h = COMP_H, sw = 200, shares = [['NBA', m[1]], ['FV 45+', m[2]], ['FV 60+', m[3]]];
    cardRule(g, x, y, w, 'COMPS', m[0] + ' NEAREST'); y += 50;
    shares.forEach(function (s, k) { var v = Math.round(s[1] * 100); statCell(g, { h: s[0], t: v + '%', prob: v }, x + k * (sw + gap), y, sw, h); });
    var cx0 = x + 3 * (sw + gap), n = cp.near.length; if (!n) return;
    var cw = Math.floor((x + w - cx0 - (n - 1) * gap) / n);
    cp.near.forEach(function (c, k) {
      var cx = cx0 + k * (cw + gap), pad = 22, img = cp.logos[k], tx = cx + pad + (img ? 84 : 0), tw = cx + cw - pad - tx;
      g.fillStyle = C.face; g.fillRect(cx, y, cw, h); bevel(g, cx, y, cw, h, true, 3);
      if (img) drawLogo(g, img, cx + pad, y + pad, 64, 64);
      g.font = '40px ' + FONT; g.fillStyle = C.white; g.fillText(fit(g, c[0], tw), tx, y + pad + 18);
      g.font = '28px ' + FONT; g.fillStyle = C.lilac; g.fillText(fit(g, [c[1], String(c[2] - 1).slice(2) + '-' + String(c[2]).slice(2), c[3]].filter(Boolean).join(' '), tw), tx, y + 76);
      var by = y + h - 40, fvT = String(Math.round(c[4])); g.font = '40px ' + FONT; var chw = chip(g, cx + pad, by, fvT, 40, c[4]), rx = cx + pad + chw + 16;
      var pk = c[6] ? '#' + c[6] + " '" + String(c[7]).slice(2) : 'undrafted'; g.font = '32px ' + FONT; g.fillStyle = C.white; g.fillText(pk, rx, by); rx += g.measureText(pk).width + 16;
      g.font = '28px ' + FONT; g.fillStyle = C.lilac; g.fillText(fit(g, COMP_ROLE[c[5]] || c[5], cx + cw - pad - rx), rx, by);
    });
  }
  // recruit card: ARK stars, industry stars and the destination calls (On3/Rivals expert picks, ARK lean, CBB On3 RPM)
  // from the row's data-rc (layouts/partials/rcgfx.html)
  var RC_H = 210;   // the STARS · PICKS band's height: fixed, so a full card squeezes the other bands, not this one
  var STAR7 = ['...#...', '...#...', '#######', '.#####.', '..###..', '.##.##.', '.#...#.'];
  function pxStar(g, x, y, sz, fill, col) {   // fill: 0 empty, .5 left half, 1 full
    var u = Math.max(2, Math.floor(sz / 7));
    STAR7.forEach(function (r, j) { for (var i = 0; i < 7; i++) if (r[i] === '#') { g.fillStyle = fill >= 1 || (fill > 0 && i < 4) ? col : C.dark; g.fillRect(x + i * u, y + j * u, u, u); } });
    return 7 * u;
  }
  // 5-star+ (ARK): platinum (the badge platinum), ice to white, moving a step at a time; a dark pixel outline and a
  // white glint that hops from star to star. Still frame = phase 0; the preview animates it (canvas._anim).
  var PLUS_STEPS = 12, PT = ['#7fcbe6', '#b9f2ff', '#8fd9ef'];   // platinum: shade, sheen, mid
  function aurora(g, x, w, ph) {
    var off = ((ph || 0) % PLUS_STEPS) / PLUS_STEPS * w, gr = g.createLinearGradient(x - w + off, 0, x + w + off, 0);
    [[0, PT[0]], [0.11, PT[0]], [0.18, C.white], [0.23, PT[1]], [0.31, PT[1]], [0.38, PT[2]], [0.5, PT[0]], [0.61, PT[0]], [0.68, C.white], [0.73, PT[1]], [0.81, PT[1]], [0.88, PT[2]], [1, PT[0]]].forEach(function (p) { gr.addColorStop(p[0], p[1]); });
    return gr;
  }
  function plusStars(g, x, sy, sz, ph, gp) {
    gp = gp == null ? 10 : gp;
    var u = Math.max(2, Math.floor(sz / 7)), o = Math.max(2, Math.round(u / 2)), w = 5 * (sz + gp), i;
    for (i = 0; i < 5; i++) [[-o, 0], [o, 0], [0, -o], [0, o]].forEach(function (d) { pxStar(g, x + i * (sz + gp) + d[0], sy + d[1], sz, 1, C.dark); });
    var gr = aurora(g, x, w, ph); for (i = 0; i < 5; i++) pxStar(g, x + i * (sz + gp), sy, sz, 1, gr);
    g.save(); g.font = Math.round(sz * 1.1) + 'px ' + FONT; g.textBaseline = 'middle'; g.textAlign = 'left'; g.fillStyle = C.dark;
    [[-o, 0], [o, 0], [0, -o], [0, o]].forEach(function (d) { g.fillText('+', x + w - 2 + d[0], sy + sz / 2 + 2 + d[1]); });
    g.fillStyle = C.white; g.fillText('+', x + w - 2, sy + sz / 2 + 2); g.restore();
    if ((ph || 0) % 3 !== 2) { var k = Math.floor((ph || 0) / 3) % 5, gx = x + k * (sz + gp) + 5 * u + Math.floor(u / 2), gy = sy + Math.floor(u / 2); g.fillStyle = C.white; g.fillRect(gx, gy - o, o, 3 * o); g.fillRect(gx - o, gy, 3 * o, o); }
  }
  async function rcItems(rc) {
    if (!rc) return null;
    var items = [], logo = function (id) { return id ? loadImg('{{ "img/cfb/logos/" | relURL }}' + id + '.png') : Promise.resolve(null); };
    if (rc.a) items.push({ h: 'ARK', stars: rc.a, col: PLAT });
    items.push({ h: 'INDUSTRY', stars: rc.s || 0, plus: !!rc.p, col: C.lilac });
    if (rc.e) items.push({ h: 'EXPERTS', t: rc.e[0], sub: rc.e[1] + ' of ' + rc.e[2], prob: rc.e[1] / rc.e[2] * 100, img: await logo(rc.e[3]) });
    if (rc.r) items.push({ h: 'ON3 RPM', t: rc.r[0], sub: Math.round(rc.r[1]) + '%', prob: rc.r[1], img: await logo(rc.r[2] || (rc.l && rc.l[0] === rc.r[0] && rc.l[2]) || (rc.e && rc.e[0] === rc.r[0] && rc.e[3])) });   // CBB's RPM leader carries no logo id: the lean's or the experts' when they name the same school
    if (rc.l) items.push({ h: 'ARK LEAN', t: rc.l[0], sub: rc.l[1] + '%', prob: rc.l[1], img: await logo(rc.l[2]) });
    return items;
  }
  function rcBand(g, items, x, y, w, h, gap) {
    var n = items.length, cw = (w - (n - 1) * gap) / n;
    items.forEach(function (it, k) {
      var cx = Math.round(x + k * (cw + gap)), cwi = Math.round(cw), pad = 22;
      g.fillStyle = C.face; g.fillRect(cx, y, cwi, h); bevel(g, cx, y, cwi, h, true, 3);
      g.font = '34px ' + FONT; g.fillStyle = C.lilac; g.fillText(it.h, cx + pad, y + pad + 17);
      if (it.stars != null) {
        var five = Math.min(it.stars, 5), plus = it.stars > 5 || it.plus, room = cwi - 2 * pad - (plus ? 40 : 0);
        var sz = Math.min(Math.floor((room - 4 * 10) / 5 / 7) * 7, Math.floor((h - 2 * pad - 50) / 7) * 7, 70), sy = Math.round(y + 50 + (h - 50 - sz) / 2);
        if (!it.stars) { g.font = Math.min(84, h - 90) + 'px ' + FONT; g.fillStyle = C.lilac; g.fillText('NR', cx + pad, sy + sz / 2); return; }
        if (it.h === 'ARK' && it.stars > 5) {
          var px0 = cx + pad, uu = Math.max(2, Math.floor(sz / 7)), rx = px0 - uu, ry = sy - 2 * uu, rw = cx + cwi - 6 - rx, rh = sz + 4 * uu;
          plusStars(g, px0, sy, sz, 0);
          (g.canvas._anim = g.canvas._anim || []).push(function (ph) { g.fillStyle = C.face; g.fillRect(rx, ry, rw, rh); plusStars(g, px0, sy, sz, ph); });
          return;
        }
        for (var i = 0; i < 5; i++) pxStar(g, cx + pad + i * (sz + 10), sy, sz, five - i >= 1 ? 1 : five - i > 0 ? 0.5 : 0, it.col);
        if (plus) { g.font = Math.round(sz * 1.1) + 'px ' + FONT; g.fillStyle = C.lilac; g.fillText('+', cx + pad + 5 * (sz + 10) - 2, sy + sz / 2 + 2); }
        return;
      }
      var bh = 14, ly = y + h - pad - bh, lz = Math.min(96, h - 2 * pad - 50 - bh - 50), tx = cx + pad;
      if (it.img && lz >= 40) { drawLogo(g, it.img, tx, y + 50 + (ly - 44 - y - 50 - lz) / 2, lz, lz); tx += lz + 18; }
      var vs = Math.min(64, Math.max(34, lz)); g.font = vs + 'px ' + FONT; while (vs > 34 && g.measureText(it.t).width > cx + cwi - pad - tx) { vs -= 4; g.font = vs + 'px ' + FONT; }
      g.fillStyle = C.white; g.fillText(fit(g, it.t, cx + cwi - pad - tx), tx, y + 50 + (ly - 44 - y - 50) / 2);
      g.font = '36px ' + FONT; g.fillStyle = C.teal; g.fillText(it.sub, cx + pad, ly - 26);
      pxBar(g, cx + pad, ly, cwi - 2 * pad, bh, it.prob, C.lilac);
    });
  }
  // ---- the player's NIL agency (scripts/agencies.py -> static/data/agencies.json): name key -> [team key, agency, confidence, kind]
  var AG_DATA = {};
  async function pcAgency(name, team, recruit) {
    var sp = MV_SPORT[SITE.split('/').pop()], nk = window.arkName; if ((sp !== 'cfb' && sp !== 'cbb') || !nk || !name) return '';
    var d = await (AG_DATA[sp] || (AG_DATA[sp] = fetch('{{ "data/agencies.json" | relURL }}').then(function (r) { return r.ok ? r.json() : null; }).catch(function () { return null; })));
    var L = d && d[sp] && d[sp][nk.key(name)]; if (!L) return '';
    var tk = team ? nk.teamKey(String(team).split('/').pop().trim()) : '';
    var hit = L.filter(function (e) { return (recruit ? e[3] === 'recruit' : e[3] !== 'recruit') && (!tk || !e[0] || e[0] === tk); });
    return hit.length === 1 ? hit[0][1] + (hit[0][2] === 'low' ? ' (?)' : '') : '';
  }
  // ---- moves (scripts/player_moves.py -> static/data/moves/<sport>.json): commitments, flips, visits, portal moves and pro
  // transactions, fetched on the first card. A recruit keeps the rows of his class; anyone else the chain of teams ending at his.
  var MV_DATA = {}, MV_SPORT = { cfb: 'cfb', cbb: 'cbb', nfl: 'nfl', nba: 'nba', nhl: 'nhl', hockey: 'nhl', soccer: 'soccer', u22: 'soccer' };
  var MV_H = 190, MV_MON = ['jan', 'feb', 'mar', 'apr', 'may', 'jun', 'jul', 'aug', 'sep', 'oct', 'nov', 'dec'];
  var MV_LAB = { nil: ['NIL DEAL', 'teal'], commit: ['COMMIT', 'teal'], decommit: ['DECOMMIT', 'down'], flip: ['FLIP', 'white'], sign: ['SIGNED', 'teal'], resign: ['RE-SIGNED', 'teal'], extend: ['EXTENSION', 'teal'], reclass: ['RECLASS', 'lilac'],
                 visit: ['OFFICIAL VISIT', 'lilac'], unofficial: ['VISIT', 'lilac'], portal: ['PORTAL', 'down'], transfer: ['TRANSFER', 'white'], trade: ['TRADE', 'white'], release: ['RELEASED', 'down'], claim: ['CLAIMED', 'teal'] };
  function mvDate(d) { var m = String(d || '').match(/^(\d{4})(?:-(\d\d)-(\d\d))?/); return !m ? '' : m[2] ? MV_MON[+m[2] - 1] + ' ' + (+m[3]) + ' \'' + m[1].slice(2) : m[1]; }
  async function pcMoves(win, name, o) {
    var sp = MV_SPORT[SITE.split('/').pop()], nk = window.arkName; if (!sp || !nk || !name) return [];
    var d = await (MV_DATA[sp] || (MV_DATA[sp] = fetch('{{ "data/moves/" | relURL }}' + sp + '.json').then(function (r) { return r.ok ? r.json() : null; }).catch(function () { return null; })));
    var ev = d && d.p && d.p[nk.key(name)]; if (!ev) return [];
    var tk = function (i) { return i >= 0 ? nk.teamKey(d.t[i]) : ''; }, vis = /^(visit|unofficial)$/, out = [];
    if (o.cls) {
      var from = (o.cls - 4) + '-01-01';
      out = ev.filter(function (e) { return (e[4] ? e[4] === o.cls : /^(commit|decommit|flip|sign|reclass)$/.test(e[1]) && (e[0] || '') >= from) && vis.test(e[1]) === !!o.vis; });
      if (o.vis) {   // the visits strip: his officials first, then the latest unofficial ones, six in all, by date
        var off = out.filter(function (e) { return e[1] === 'visit'; }).slice(-6), un = out.filter(function (e) { return e[1] !== 'visit'; });
        out = off.concat(un.slice(un.length - Math.min(un.length, 6 - off.length))).sort(function (a, b) { return (a[0] || '') < (b[0] || '') ? -1 : 1; });
      }
    } else if (o.team) {
      var cur = nk.teamKey(String(o.team).split('/').pop().trim());
      for (var i = ev.length - 1; i >= 0 && cur; i--) {
        var e = ev[i]; if (vis.test(e[1])) continue;
        if (e[3] >= 0 && tk(e[3]) === cur) { out.unshift(e); cur = e[2] >= 0 ? tk(e[2]) : e[1] === 'commit' ? '' : cur; }
        else if (e[3] < 0 && e[2] >= 0 && tk(e[2]) === cur) out.unshift(e);
      }
    }
    out = out.slice(-6);
    var tpl = win.getAttribute('data-gfx-logo'), side = async function (i) {
      if (i < 0) return null; var n = d.t[i], src = d.l[i] || (tpl && /^[A-Za-z]{2,4}$/.test(n) ? tpl.replace('{}', n.toLowerCase()) : '');
      return { n: n, img: src ? await loadImg(src) : null };
    };
    return Promise.all(out.map(async function (e) { return { d: e[0], k: e[1], fr: await side(e[2]), to: await side(e[3]) }; }));
  }
  function pcMovesH(mv) { return mv && mv.length ? 50 + MV_H + 30 : 0; }
  // the strip: one chip a move, oldest at the left: kind, date, then the logos (from, a pixel arrow, to) or the school's name
  function movesStrip(g, mv, x, y, w) {
    cardRule(g, x, y, w, mv.every(function (e) { return /visit|unofficial/.test(e.k); }) ? 'VISITS' : 'MOVES'); y += 50;
    var n = Math.max(mv.length, 3), gap = 20, cw = Math.floor((w - (n - 1) * gap) / n), pad = 20, lz = 64;
    mv.forEach(function (e, k) {
      var cx = x + k * (cw + gap), L = MV_LAB[e.k] || [String(e.k).toUpperCase(), 'lilac'], room = cw - 2 * pad;
      g.fillStyle = C.face; g.fillRect(cx, y, cw, MV_H); bevel(g, cx, y, cw, MV_H, true, 3);
      g.font = '34px ' + FONT; g.fillStyle = C[L[1]]; g.fillText(fit(g, L[0], room), cx + pad, y + pad + 17);
      g.font = '28px ' + FONT; g.fillStyle = C.lilac; g.fillText(mvDate(e.d), cx + pad, y + 76);
      var ly = y + 102, cy = ly + lz / 2, tx = cx + pad, end = cx + cw - pad, both = e.fr && e.to;
      var put = function (s, max) {
        if (s.img) { drawLogo(g, s.img, tx, ly, lz, lz); tx += lz + 14; return true; }
        g.font = '34px ' + FONT; g.fillStyle = C.white; var t = fit(g, s.n, max); g.fillText(t, tx, cy); tx += g.measureText(t).width + 14; return false;
      };
      if (both) {
        put(e.fr, (room - 64) / 2);
        g.fillStyle = C.lilac; g.fillRect(tx, cy - 3, 18, 6); g.fillRect(tx + 18, cy - 9, 6, 18); g.fillRect(tx + 24, cy - 6, 6, 12); g.fillRect(tx + 30, cy - 3, 6, 6); tx += 50;
        if (put(e.to, end - tx) && end - tx >= 110) { g.font = '34px ' + FONT; g.fillStyle = C.white; g.fillText(fit(g, e.to.n, end - tx), tx, cy); }
      } else {
        var s = e.to || e.fr; if (!s) return;
        if (put(s, room) && end - tx >= 60) { g.font = '34px ' + FONT; g.fillStyle = e.to ? C.white : C.lilac; g.fillText(fit(g, s.n, end - tx), tx, cy); }
      }
    });
  }
  // ---- recruit card (CFB and CBB class tabs: rows with a class year in data-rc). A projection card, so every band is
  // what he is expected to become: grades (ARK and industry stars, each service's rank), the FV scale (10th-90th range,
  // FV and the year-1 or NBA-conditional FV), the path (CFB years 1-3; CBB the odds of each NBA role), year-1 college
  // odds and xNIL, the destination calls while he is uncommitted, his moves or visits, and the FV inputs.
  function rcScale(g, x, y, w, h, o) {
    var pad = 28, tx = x + pad, n = 61, bw = (w - 2 * pad) / n, ty = y + 112, th = 40, at = function (v) { return Math.round(tx + (Math.max(20, Math.min(80, Math.round(v))) - 20) * bw); };
    g.fillStyle = C.face; g.fillRect(x, y, w, h); bevel(g, x, y, w, h, true, 3);
    g.font = '32px ' + FONT; g.fillStyle = C.lilac; g.fillText('10TH-90TH', tx, y + 42);
    var lw = g.measureText('10TH-90TH  ').width; g.fillStyle = C.white; g.fillText(Math.round(o.lo) + '-' + Math.round(o.hi), tx + lw, y + 42);
    for (var v = 20; v <= 80; v++) { g.fillStyle = v >= Math.round(o.lo) && v <= Math.round(o.hi) ? C.lilac : C.dark; g.fillRect(at(v), ty, Math.max(4, Math.floor(bw) - 4), th); }
    var bwi = Math.max(4, Math.floor(bw) - 4), same = o.alt && Math.round(o.alt[1]) === Math.round(o.fv);
    if (o.alt && !same) { g.fillStyle = C.white; g.fillRect(at(o.alt[1]), ty - 12, bwi, th + 24); }
    g.fillStyle = C.teal; g.fillRect(at(o.fv), ty - 12, bwi, th + 24);
    g.font = '40px ' + FONT;
    var ft = 'FV ' + Math.round(o.fv), fw = g.measureText(ft).width, fx = Math.max(tx + lw + 200 > at(o.fv) + bwi - fw ? tx : tx, Math.min(at(o.fv) + bwi - fw, x + w - pad - fw));
    if (fx < tx) fx = tx;
    g.fillStyle = C.teal; g.fillText(ft, fx, y + 84);
    if (o.alt) { var t2 = o.alt[0] + ' ' + Math.round(o.alt[1]), w2 = g.measureText(t2).width, ax = Math.max(at(o.alt[1]), fx + fw + 28); if (ax + w2 > x + w - pad) ax = x + w - pad - w2; g.fillStyle = C.white; g.fillText(t2, ax, y + 84); }
    g.font = '28px ' + FONT; g.fillStyle = C.lilac; g.textAlign = 'center';
    for (var t = 20; t <= 80; t += 10) g.fillText(String(t), at(t) + bwi / 2, y + h - pad - 8);
    g.textAlign = 'left';
  }
  async function buildRCard(win, row, rc) {
    var table = row.closest('table'), hcells = pcHeads(table), heads = hcells.map(txt), cells = [].slice.call(row.cells);
    var rows = pcAll(table), at = pcAt(table, rows, row), nameI = pcNameAt(heads);
    var gi = function (re) { return heads.findIndex(function (h) { return re.test(h); }); };
    var cv = function (re) { var i = gi(re), c = i >= 0 && cells[i]; return c && !c.hidden && !(hcells[i] && hcells[i].hidden) ? c : null; };
    var ct = function (re) { var c = cv(re), t = c ? pcCell(c).t : ''; return t === '—' || pcDash(t) ? '' : t; };
    var cn = function (re) { var c = cv(re), v = c ? parseFloat(c.getAttribute('data-v')) : NaN; return isFinite(v) ? v : null; };
    var D = null, why = null; try { D = JSON.parse(row.getAttribute('data-d') || 'null'); why = D ? D.why : JSON.parse(row.getAttribute('data-why') || 'null'); } catch (e) {}
    var cbb = !!D, open = !!rc.o, nameC = cells[nameI >= 0 ? nameI : 1], name = nameC && nameC.querySelector('button.cfb__who, b') ? pcName(row, nameI >= 0 ? nameI : 1) : nameC ? pcCell(nameC).t : '';
    var posI = gi(POS_COL), pOf = function (r) { var c = r.cells[posI]; if (!c) return ''; c = c.cloneNode(true); pcPosTrim(c); return txt(c); };
    var posT = posI >= 0 ? pOf(row) : '', team = open ? '' : ct(TEAM_COL), conf = open ? '' : ct(/^conf$/i);
    var fv = cbb ? D.fv : cn(/^fv$/i) != null ? cn(/^fv$/i) : cn(/^xfv/i), alt = cbb ? (D.y1fv != null ? ['Y1 FV', D.y1fv] : D.fvIf != null ? ['IF NBA', D.fvIf] : null) : (cn(/^y1 fv$/i) != null ? ['Y1 FV', cn(/^y1 fv$/i)] : null);
    if (fv == null) return null;
    var lo = cbb ? D.q10 : rc.g && rc.g[0], hi = cbb ? D.ceil : rc.g && rc.g[1];
    var home = (cbb ? D.home : ct(/^home$/i)) || '', hs = cbb && D.hs ? D.hs : '', age = rc.ag != null ? rc.ag : cbb ? D.age : null, ar = typeof rc.ar === 'number' ? rc.ar : null;
    var th0 = row.querySelector('.pxframe img'), photo = await loadPhoto(pcBig(th0 && (th0.currentSrc || th0.src)));
    var lg = [].slice.call(row.querySelectorAll('img.cfb__logo')).find(function (e) { return !e.closest('.pxframe'); }), logo = open ? null : await loadImg(lg && (lg.currentSrc || lg.src));
    var fi = row.querySelector('img.flag'), flag = fi ? await loadImg(fi.currentSrc || fi.src) : null;
    var items = await rcItems(rc), starI = items.filter(function (it) { return it.stars != null; }), destI = items.filter(function (it) { return it.stars == null; });
    var mv = await pcMoves(win, name, { cls: rc.c }), vs = await pcMoves(win, name, { cls: rc.c, vis: true });
    // each service's rank
    var rk = function (h, v, sub, raw) { return v == null || v === '' ? null : { h: h, t: !raw && /^\d+$/.test(String(v)) ? '#' + v : String(v), sub: sub || '' }; }, ranks;
    if (cbb) ranks = [rk('CONS', D.rk), rk('ON3', D.svc && D.svc.on3), rk('247', D.svc && D.svc['247']), rk('ESPN', D.svc && D.svc.espn), rk('RIVALS', D.svc && D.svc.rivals)];
    else { var gr = ct(/^grade$/i), src = ct(/^source$/i), nat = ct(/^nat$/i); ranks = [nat ? rk('ESPN', nat, gr ? 'grade ' + gr : '') : rk(src && src !== 'ESPN' ? 'GRADE, ' + src.toUpperCase() : 'ESPN GRADE', gr, '', true), rk('247 COMP', ct(/^247$/), '', true), rk('RIVALS', ct(/^riv$/i))]; }
    ranks = ranks.filter(Boolean);
    // CFB FV and year-1 FV (no year 2-3 projection for recruits: Noah, Nov 26), CBB the odds of each NBA role
    var pp = function (x) { return x < 0.005 ? '<1%' : Math.min(99, Math.round(x * 100)) + '%'; }, cols, stats, y1 = cbb && D.path && D.path[0];
    if (cbb) {
      cols = [['NBA', D.p, 'played a game'], ['40+', D.p40, 'rotation'], ['50+', D.p50, 'starter'], ['60+', D.p60, 'All-Star']].filter(function (c) { return c[1] != null; }).map(function (c) { return { h: c[0], t: pp(c[1]), pct: Math.max(0.5, c[1] * 100), sub: c[2] }; });
      stats = y1 ? [{ h: 'D-I% Y1', t: pp(y1.on), prob: y1.on * 100 }, { h: 'MIN% Y1', t: String(Math.round(y1.min)), prob: y1.min }, { h: 'BPM Y1', t: (y1.bpm > 0 ? '+' : y1.bpm < 0 ? '−' : '') + Math.abs(y1.bpm).toFixed(1) }] : [];
      if (D.xnil) stats.push({ h: 'xNIL Y1', t: ct(/^xnil$/i) });
    } else {
      cols = [['FV', fv], alt && [alt[0], alt[1]]].filter(function (c) { return c && isFinite(c[1]); }).map(function (c) { return { h: c[0], t: String(Math.round(c[1])), pct: Math.max(0.5, c[1] - 20) }; });
      var on = cn(/^on%$/i), pc = cn(/^pct$/i); stats = [];
      if (on != null) stats.push({ h: 'ON% Y1', t: Math.round(on * 100) + '%', prob: on * 100 });
      if (pc != null) stats.push({ h: 'Y1 BOARD PCTL', t: String(pc), prob: pc });
      if (ct(/^xnil$/i)) stats.push({ h: 'xNIL Y1', t: ct(/^xnil$/i) });
    }
    var agR = await pcAgency(name, team, true); if (agR) stats.push({ h: 'AGENCY', t: agR });
    var parts = why && why.rows ? why.rows.map(function (r) { return [r[0], +r[1]]; }).filter(function (p) { return p[0] && isFinite(p[1]) && Math.abs(p[1]) >= 0.05; }).sort(function (a, b) { return Math.abs(b[1]) - Math.abs(a[1]); }).slice(0, 10) : [];
    var wt = txt(win.querySelector('.win__title-text')).replace(/_$/, '').trim(), base = wt.split('::')[0].trim(); if (/^[a-z0-9]/.test(base)) base = SITE.split('/').pop().toUpperCase() + ' ' + base;
    var F = await frame(2160, 2700, base + ' :: ' + name, win.getAttribute('data-gfx-date'), tabLink(win));
    var g = F.g, x = F.x + 40, y = F.y + 70, w = F.w - 80, top = y, bottom = F.y + F.h - 30;
    well(g, F.x, F.y, F.w, F.h);
    var px = 400, PW = 350, PH = 400, tcol = w - px - PW - 36, qx = x + w - PW, qy = y - 60, qc = qx + PW / 2;
    photoFrame(g, photo, x, y - 60, 370, 400);
    // the plaque: FV to the whole number, the year-1 (CFB) or NBA-conditional (CBB) FV under it, then his place
    var place = '#' + (at + 1) + ' of ' + rows.length, posPlace = '';
    if (posT && at >= 0) { var pk0 = 0, pn = 0; rows.forEach(function (r, k) { if (pOf(r) === posT) { pn++; if (k < at) pk0++; } }); if (pn >= 3 && pn < rows.length) posPlace = posT + ' #' + (pk0 + 1) + ' of ' + pn; }
    g.fillStyle = C.face; g.fillRect(qx, qy, PW, PH); bevel(g, qx, qy, PW, PH, true, 6);
    g.textAlign = 'center'; g.font = '36px ' + FONT; g.fillStyle = C.lilac; g.fillText('FV', qc, qy + 40);
    var fvT = String(Math.round(fv)); g.textAlign = 'left'; g.font = '104px ' + FONT; var cw0 = g.measureText(fvT).width + 104 * 0.6; chip(g, Math.round(qc - cw0 / 2), qy + 134, fvT, 104, Math.round(fv));
    if (alt) {
      g.font = '44px ' + FONT; var a1 = alt[0] + ' ', a2 = String(Math.round(alt[1])), aw = g.measureText(a1 + a2).width, ax = Math.round(qc - aw / 2);
      g.fillStyle = C.lilac; g.fillText(a1, ax, qy + 244); g.fillStyle = C.white; g.fillText(a2, ax + g.measureText(a1).width, qy + 244);
    }
    g.fillStyle = C.dark; g.fillRect(qx + 30, qy + 284, PW - 60, 3);
    g.textAlign = 'center'; g.font = '32px ' + FONT; g.fillStyle = C.lilac;
    [place, posPlace].filter(Boolean).forEach(function (l, i, a) { g.fillText(fit(g, l, PW - 30), qc, qy + (a.length > 1 ? 322 + i * 38 : 340)); });
    g.textAlign = 'left';
    // name, the line under it, then facts: size and age, home (high school), age against the class
    if (logo) drawLogo(g, logo, x + px, y - 48, 96, 96);
    var nx = x + px + (logo ? 120 : 0);
    if (flag) { g.imageSmoothingEnabled = false; g.drawImage(flag, nx, y - 33, 96, 66); nx += 120; }
    var ns = 96, nroom = x + px + tcol - nx; g.font = ns + 'px ' + FONT; while (ns > 64 && g.measureText(name).width > nroom) { ns -= 4; g.font = ns + 'px ' + FONT; }
    g.fillStyle = C.white; g.fillText(fit(g, name, nroom), nx, y); y += 110;
    // signed or a verbal commitment: the word and its mark (a filled teal box, a hollow lilac box), as on the board
    var stE = open ? null : row.querySelector('.rcst[data-st]'), sk = stE ? stE.getAttribute('data-st') : cbb && D.signed ? 'sg' : '', st = sk === 'sg' ? 'signed' : sk === 'vb' ? 'committed' : '';
    g.font = '48px ' + FONT; g.fillStyle = C.teal; var tl = fit(g, [posT, open ? 'uncommitted' : team || (cbb && D.school) || '', conf, st].filter(Boolean).join(' · '), tcol - (sk ? 60 : 0));
    g.fillText(tl, x + px, y); if (sk) stMark(g, sk, x + px + g.measureText(tl).width + 14, y, 45); y += 74;
    var facts = function (list, size) {
      g.font = size + 'px ' + FONT; var ix = x + px, any = false;
      list.forEach(function (f) { if (!f[1]) return; var lw = g.measureText(f[0] + ' ').width, vw = g.measureText(f[1]).width; if (ix + lw + vw > x + px + tcol) { if (any) return; f[1] = fit(g, f[1], tcol - lw); vw = g.measureText(f[1]).width; }
        g.fillStyle = C.lilac; g.fillText(f[0], ix, y); g.fillStyle = C.white; g.fillText(f[1], ix + lw, y); ix += lw + vw + 52; any = true; });
      if (any) y += size + 22;
    };
    var size = cbb ? [D.ht, D.wt].filter(Boolean).join(', ') : ct(/^size$/i);
    facts([['CLASS', rc.c ? String(rc.c) : ''], ['SIZE', size], ['AGE', age != null ? (Math.round(age * 10) / 10).toString() : '']], 44);
    facts([['HOME', home + (hs ? ' (' + hs + ')' : '')]], 44);
    if (ar != null) {   // years against the class median: young at the right in teal, old at the left in pink
      g.font = '44px ' + FONT; g.fillStyle = C.lilac; g.fillText('AGE FOR CLASS', x + px, y); var lw0 = g.measureText('AGE FOR CLASS  ').width;
      pxDiv(g, x + px + lw0, y, 360, 24, -ar, 1.5, 8);
      var at0 = Math.abs(ar) < 0.05 ? 'median' : Math.abs(ar).toFixed(1) + ' yr ' + (ar < 0 ? 'young' : 'old');
      g.fillStyle = Math.abs(ar) < 0.05 ? C.lilac : ar < 0 ? C.teal : C.down; g.fillText(fit(g, at0, tcol - lw0 - 384), x + px + lw0 + 384, y);
    }
    // the bands: room left by the fixed ones goes to the projection
    var gap = 20, GH = 210, SH = 230, partsH = inputBarsH(parts.length), mvH = pcMovesH(mv), vsH = pcMovesH(vs), destH = destI.length ? 50 + RC_H + 30 : 0, yb = top + 394;
    // every band at once (predictions, moves and visits): the FV inputs give up rows before the projection runs short
    while (parts.length > 4 && bottom - yb - partsH - mvH - vsH - destH - (50 + GH + 30) < 80 + SH + gap + 220) { parts = parts.slice(0, parts.length - 2); partsH = inputBarsH(parts.length); }
    var room = bottom - yb - partsH - mvH - vsH - destH - (50 + GH + 30), hasScale = lo != null && hi != null;
    var colsH = Math.max(220, Math.min(560, room - 80 - (hasScale ? SH + gap : 0))), projH = 80 + (hasScale ? SH + gap : 0) + colsH;
    var slack = Math.max(0, room - projH), nb = 2 + (destH ? 1 : 0) + (mvH ? 1 : 0) + (vsH ? 1 : 0) + (partsH ? 1 : 0), lead = Math.min(64, Math.floor(slack / nb));
    y = yb + lead;
    cardRule(g, x, y, w, 'GRADES'); y += 50;
    var sw = ranks.length ? Math.round(w * (ranks.length >= 4 ? 0.44 : 0.56)) : w;
    rcBand(g, starI, x, y, sw, GH, gap);
    if (ranks.length) cellGrid(g, ranks, x + sw + gap, y, w - sw - gap, ranks.length, GH, gap);
    y += GH + 30 + lead;
    cardRule(g, x, y, w, 'PROJECTION'); y += 50;
    if (hasScale) { rcScale(g, x, y, w, SH, { lo: lo, hi: hi, fv: fv, alt: alt }); y += SH + gap; }
    var lw2 = stats.length ? Math.round(w * 0.56) : w;
    if (cols.length) fvoBand(g, { items: cols, max: cbb ? 100 : Math.max(20, (hi || 40) - 20) }, x, y, lw2, colsH);
    if (stats.length) { var sc = stats.length > 2 ? 2 : 1, sr = Math.ceil(stats.length / sc); cellGrid(g, stats, cols.length ? x + lw2 + gap : x, y, cols.length ? w - lw2 - gap : w, sc, Math.floor((colsH - (sr - 1) * gap) / sr), gap); }
    y += colsH + 30 + lead;
    if (destH) { cardRule(g, x, y, w, 'PREDICTIONS'); y += 50; rcBand(g, destI, x, y, w, RC_H, gap); y += RC_H + 30 + lead; }
    if (mvH) { movesStrip(g, mv, x, y, w); y += mvH + lead; }
    if (vsH) { movesStrip(g, vs, x, y, w); y += vsH + lead; }
    if (parts.length) inputBars(g, x, bottom - partsH + 40, w, 'FV INPUTS', '', parts, Math.max(1, Math.max.apply(null, parts.map(function (p) { return Math.abs(p[1]); }))), 1, 470);
    return F.canvas;
  }
  async function buildPCard(win, row) {
    var table = row.closest('table'); if (!table) return null;
    var rc0 = null; try { rc0 = JSON.parse(row.getAttribute('data-rc') || 'null'); } catch (e) {}
    if (rc0 && rc0.c && !pcMain(row)) { var rcv = await buildRCard(win, row, rc0); if (rcv) return rcv; }
    var mainR = pcMain(row), subRow = mainR ? row : null, mv = pcMove(mainR || row);
    if (mv == null && mainR) mv = pcMove(row);
    if (mainR) { row = mainR; table = row.closest('table'); }
    var hcells = pcHeads(table), heads = hcells.map(txt), cells = [].slice.call(row.cells);
    var rows = pcAll(table), at = pcAt(table, rows, row), nameI = pcNameAt(heads);
    var det = await pcDetail(row), d = det.el;
    var comps = await pcComps(win, d), compH = pcCompsH(comps), mvs = [];   // the comps strip adds its own height, so no band gives way
    var gi = function (re) { return heads.findIndex(function (h) { return re.test(h); }); };
    var nameC = cells[nameI >= 0 ? nameI : 1];
    var name = nameC && nameC.querySelector('button.cfb__who, b') ? pcName(row, nameI >= 0 ? nameI : 1) : nameC ? pcCell(nameC).t : txt(d && d.querySelector('.cfb__dhead b'));
    var teamI = gi(TEAM_COL), posI = gi(POS_COL), clsI = gi(CLASS_COL), fvI = gi(FV_COL), lgI = gi(/^(league|lg|conf)$/i);
    var tm = row.querySelector('.nbaxpm__tm, .nflwar__tm');
    var team = teamI >= 0 ? pcCell(cells[teamI]).t : tm ? txt(tm).split('·')[0].trim() : '';
    var rc = null; try { rc = JSON.parse(row.getAttribute('data-rc') || 'null'); } catch (e) {}
    if (rc && rc.o) team = 'uncommitted';   // the team cell holds a lean, which the STARS · PICKS band draws
    var rcI = await rcItems(rc);
    var posC = posI >= 0 && cells[posI] && cells[posI].cloneNode(true); if (posC) pcPosTrim(posC);
    var ageI = isYouth(win) ? gi(AGE_COL) : -1, ageT = ageI >= 0 && cells[ageI] ? pcCell(cells[ageI]).t : '';
    if (!/\d/.test(ageT)) { ageI = -1; ageT = ''; }
    var playsI = gi(/^plays$/i);
    var sub = [posC ? txt(posC) : '', ageT ? 'age ' + ageT : '', team, lgI >= 0 ? pcCell(cells[lgI]).t : tm ? (txt(tm).split('·')[1] || '').trim() : '', clsI >= 0 ? pcCell(cells[clsI]).t : '', playsI >= 0 && !/\d/.test(pcCell(cells[playsI]).t) ? pcCell(cells[playsI]).t : ''].filter(function (s) { return s && s !== '—'; });
    var fvChip = fvI >= 0 && cells[fvI] && cells[fvI].querySelector('.fv-chip'), fvT = fvI >= 0 ? pcCell(cells[fvI]).t : '';
    var fvN = fvChip ? parseFloat(fvChip.getAttribute('data-fv')) : parseFloat(fvT);
    // photo: the dropdown's card photo, else the row thumbnail upsized; logo: the row's team logo or the window's path
    var ph = d && d.querySelector('.pxframe--card img'), th0 = row.querySelector('.pxframe img');
    var photo = await loadPhoto(pcBig(ph && (ph.currentSrc || ph.src)) || pcBig(th0 && (th0.currentSrc || th0.src)));
    if (!photo && ph) photo = await loadPhoto(ph.currentSrc || ph.src);
    var lg = [].slice.call(row.querySelectorAll('img.cfb__logo')).find(function (e) { return !e.closest('.pxframe'); }), lsrc = lg && (lg.currentSrc || lg.src);
    var tpl = win.getAttribute('data-gfx-logo'); if (!lsrc && tpl && team) lsrc = tpl.replace('{}', team.split('/').pop().trim().toLowerCase());
    var logo = rc && rc.o ? null : await loadImg(lsrc);
    var fl = row.querySelector('svg.esea-flag'), fi = row.querySelector('img.flag');
    var flag = fl ? await flagImg(fl.getAttribute('data-flag') || (fl.getAttribute('aria-label') || '').toLowerCase()) : fi ? await loadImg(fi.currentSrc || fi.src) : null;
    // the featured stat: the sorted column (or the rank-by view's key column), else the first number after the name
    var sortI = sortedCol(table, hcells), desc = (hcells[sortI] || { getAttribute: function () {} }).getAttribute('aria-sort') !== 'ascending';
    var tiles = [], lines = [], info = [], rateI = gi(/^pxp\/60$/i);
    heads.forEach(function (h, i) {
      if (i === nameI || i === fvI || i === ageI || (rc && /^(ark|stars)$/i.test(h)) || (rc && rc.o && /^status$/i.test(h)) || PC_SKIP.test(h) || PC_DROP.test(h) || PC_SUB.test(h) || !h || (hcells[i] && hcells[i].hidden) || !cells[i] || cells[i].hidden) return;
      var c = pcCell(cells[i]); if ((c.t === '—' || pcDash(c.t)) && !c.sub) return;
      if (/^nat$/i.test(h) && flag) return;      // the flag beside his name says it
      if (/^pct$/i.test(h) && rateI >= 0) return;   // the percentile of the column beside it, which draws its own
      if (c.t.length > 18) { lines.push([h, c.t + (c.sub ? ' · ' + c.sub : '')]); return; }
      var n = PC_NOPCT.test(h) || PC_ORD.test(h) ? null : pcNum(cells[i], c.t), pct = null;
      if (n != null) {
        var vals = rows.map(function (r) { var cc = r.cells[i]; return cc ? pcNum(cc, pcCell(cc).t) : null; }).filter(function (v) { return v != null; });
        if (vals.length >= 5) pct = pcPct(vals, n);
      }
      // context columns (age, games, minutes, size, contract) are facts, not grades: a strip under the name, no percentile
      if (pcFact(h, c.t)) { info.push([capHead(h), c.t]); return; }
      var good = pct == null || PD_NEUTRAL.test(h) ? null : PD_LOWER.test(h) ? 100 - pct : pct;
      tiles.push(pcProb({ i: i, h: h, t: c.t, sub: c.sub, color: c.color, pct: pct, good: good, tip: hcells[i] ? hcells[i].getAttribute('title') : '' }));
    });
    // NBA: every player card carries VORA; tables without the column borrow it from the ARKPM board's current season
    var xw = document.querySelector('[data-nbaxpm][data-src][data-cur]');
    if (xw && !heads.some(function (h) { return /^vorx$/i.test(h); })) {
      var xd = await nbaXpm(xw), nm = pdNorm(name), tmU = (team.split('/').pop() || '').trim().toUpperCase();
      var hits = xd ? xd.players.filter(function (p) { return pdNorm(p.n) === nm; }) : [];
      var xp = hits.length > 1 && tmU ? hits.find(function (p) { return p.tm === tmU; }) || hits[0] : hits[0];
      if (xp && xp.vorx != null) {
        var vs = xd.players.filter(function (p) { return p.mp >= 100 && p.vorx != null; }).map(function (p) { return p.vorx; });
        var vp = vs.length >= 5 ? pcPct(vs, xp.vorx) : null;
        // a descriptive count: first on a descriptive card, after the lead tiles on a predictive one (Dec 17 2026)
        var vt = { i: -1, h: 'VORA', t: xp.vorx.toFixed(1), pct: vp, good: vp, tip: 'wins over replacement on ARKPM, ' + xd.label };
        if (pcPredCtx(win, sortI >= 0 ? heads[sortI] : '')) tiles.splice(Math.min(tiles.length, 2), 0, vt); else tiles.unshift(vt);
      }
    }
    // OVR shows only in a predictive context (Noah, Nov 28 2026): a projections or OVR tab, or the card sorted by a predictive
    // number (pARKPM, Proj, 3Y, xFoo, FV, OVR, a rating); on a descriptive sort (ARKPM, WAR, ARKSVAR) its tile comes off
    var predCtx = pcPredCtx(win, sortI >= 0 ? heads[sortI] : '');
    if (!predCtx) tiles = tiles.filter(function (t) { return !/^(pos )?ovr$/i.test(t.h); });
    // a predictive card on a table without the column borrows it from the sport's OVR board, after the lead tiles
    if (predCtx && !heads.some(function (h) { return /^ovr$/i.test(h); }) && !(rc && rc.c)) {
      var ov = await pcOvr(name, team);
      if (ov) tiles.splice(Math.min(tiles.length, 2), 0, { i: -1, h: 'OVR', t: String(ov.ovr), pct: ov.pct, good: ov.pct, tip: 'overall 0-99 on one line: the 4th-best player on an average team 80, rank 0.8 x teams 86, soft cap above 90' });
    }
    // the headline: the board's FV, else the sorted column (or the first graded number), in a plaque at the top right
    var hasFv = !!(fvT && !pcDash(fvT));   // any dash (soccer's seniors carry "–"): the sorted stat takes the plaque
    var feat = tiles.find(function (t) { return t.i === sortI; }) || (!hasFv ? tiles.find(function (t) { return t.pct != null && t.prob == null; }) : null);
    if (feat && !hasFv) tiles.splice(tiles.indexOf(feat), 1); else if (feat) feat.key = true;
    var wt = txt(win.querySelector('.win__title-text')).replace(/_$/, '').trim();
    var base = wt.split('::')[0].trim(); if (/^[a-z0-9]/.test(base)) base = SITE.split('/').pop().toUpperCase() + ' ' + base;
    var pk = row.getAttribute('data-pk'), link = tabLink(win);
    if (pk && /#/.test(link)) link += ':p=' + pk;
    else if (win.getAttribute('data-cbb') && window.__arkCbbPid && row.hasAttribute('data-i') && window.__arkCbbRecs) { var rec = window.__arkCbbRecs[+row.getAttribute('data-i')]; if (rec) link = SITE + '#' + win.getAttribute('data-cbb') + ':p=' + window.__arkCbbPid(rec); }
    var agy = await pcAgency(name, rc && rc.o ? '' : team, !!(rc && rc.c)); if (agy) info.push(['Agency', agy]);
    mvs = await pcMoves(win, name, { team: rc && rc.o ? '' : team }); var mvH = pcMovesH(mvs); compH += mvH;
    var F = await frame(2160, 2700 + compH, base + ' :: ' + name, win.getAttribute('data-gfx-date'), link);
    var g = F.g, x = F.x + 40, y = F.y + 70, w = F.w - 80, top = y, bottom = F.y + F.h - 30;
    well(g, F.x, F.y, F.w, F.h);
    var px = 400, PW = 350, PH = 290, plq = hasFv || !!feat, tcol = w - px - (plq ? PW + 36 : 0);
    photoFrame(g, photo, x, y - 60, 370, 400);   // no headshot: the frame keeps its place with the pixel silhouette
    // his place in the view, and among the rows at his position
    var posT = posC ? txt(posC) : '', place = '#' + (at + 1) + ' of ' + rows.length, posPlace = '';
    if (posT && posI >= 0 && rows.length <= 30000 && at >= 0) {
      var pk0 = 0, pn = 0, pOf = function (r) { var c = r.cells[posI]; if (!c) return ''; c = c.cloneNode(true); pcPosTrim(c); return txt(c); };
      rows.forEach(function (r, k) { if (pOf(r) === posT) { pn++; if (k < at) pk0++; } });
      if (pn >= 3 && pn < rows.length) posPlace = posT + ' #' + (pk0 + 1) + ' of ' + pn;
    }
    if (plq) {
      var qx = x + w - PW, qy = y - 60, qc = qx + PW / 2;
      g.textAlign = 'center';
      if (hasFv) {
        g.textAlign = 'left'; fvPlaque(g, qx, qy, PW, PH, fvT, isFinite(fvN) ? fvN : 20, [place, posPlace]); g.textAlign = 'center';
      } else {
        g.fillStyle = C.teal; g.fillRect(qx, qy, PW, PH); bevel(g, qx, qy, PW, PH, true, 6);
        g.fillStyle = C.dark; g.font = '36px ' + FONT; g.fillText(fit(g, capHead(feat.h), PW - 40), qc, qy + 44);
        var fs = 124; g.font = fs + 'px ' + FONT; while (fs > 56 && g.measureText(feat.t).width > PW - 44) { fs -= 4; g.font = fs + 'px ' + FONT; }
        g.fillText(feat.t, qc, qy + 132);
        g.font = '32px ' + FONT; g.fillText(place, qc, qy + (posPlace ? 216 : 236)); if (posPlace) g.fillText(fit(g, posPlace, PW - 30), qc, qy + 256);
      }
      movePill(g, qc, qy + PH + 14, mv, PW);
      g.textAlign = 'left';
    }
    if (logo) drawLogo(g, logo, x + px, y - 48, 96, 96);
    var nx = x + px + (logo ? 120 : 0);
    if (flag) { g.imageSmoothingEnabled = false; g.drawImage(flag, nx, y - 33, 96, 66); nx += 120; }
    var ns = 96, nroom = x + px + tcol - nx; g.font = ns + 'px ' + FONT; while (ns > 68 && g.measureText(name).width > nroom) { ns -= 4; g.font = ns + 'px ' + FONT; }
    g.fillStyle = C.white; g.fillText(fit(g, name, nroom), nx, y);
    y += 110;
    g.font = '48px ' + FONT; g.fillStyle = C.teal; g.fillText(fit(g, sub.join(' · '), tcol), x + px, y); y += 76;
    // the dropdown's role / outlook lines, a few, under the name
    // a built dropdown's lines (place in view, ranges, season line) repeat the tiles below
    var auto = !!(d && d.classList.contains('pd__auto'));
    var roles = d && !auto ? [].slice.call(d.querySelectorAll('.cfb__role')).map(txt).filter(Boolean) : [];
    info = info.filter(function (f) { return !new RegExp('(^|[ ·])' + f[1].replace(/[.*+?^${}()|[\]\\\/]/g, '\\$&') + ' ').test(sub.join(' · ') + ' '); });   // "250 MP", "415 min" already in the line above
    // the reserve at the bottom for the dropdown (badges, strengths and concerns, FV inputs)
    var plus = d && !auto ? [].slice.call(d.querySelectorAll('.cfb__report li.is-plus')).map(txt) : [], minus = d && !auto ? [].slice.call(d.querySelectorAll('.cfb__report li.is-minus')).map(txt) : [];
    var parts = d ? [].slice.call(d.querySelectorAll('.cfb__parts:not(.pd__pct) li:not(.cfb__step)')).map(function (li) { return [txt(li.querySelector('.cfb__bk')), parseFloat(txt(li.querySelector('.cfb__bv')).replace(/−/g, '-'))]; }).filter(function (p) { return p[0] && isFinite(p[1]); }).slice(0, 10) : [];
    var badges = pcBadges([row, d]);
    if (!badges.length) { var med = row.querySelector('.cfb__medals'), TT = { Platinum: 'p', Gold: 'g', Silver: 's', Bronze: 'b' };
      if (med) (med.getAttribute('title') || '').split('\n').forEach(function (l) { var m = l.match(/^(Platinum|Gold|Silver|Bronze) (.+?):/); if (m) badges.push([m[2], TT[m[1]]]); }); }
    // the bands, in order: the subset table's own columns, the row's tiles by what they measure, the FV outlook, the
    // stat lines the text carries (season line), the player's row on the page's other tables
    var shown = {};
    heads.concat(['player', 'team', 'pos']).forEach(function (h) { shown[h.toLowerCase()] = 1; });
    var bands = [];
    if (subRow) {
      var own = pcOwn(subRow, shown), st = subRow.closest('table'), tabN = ((st.closest('[data-tab]') || st.closest('.win')).getAttribute('data-tab') || '').toUpperCase();
      if (own.length) { own.forEach(function (it) { shown[it.h.toLowerCase()] = 1; }); bands.push({ title: tabN, items: own, wgt: 1 }); }
    }
    if (rcI) { bands.push({ title: 'STARS · PICKS', items: rcI, wgt: 0.9, rc: true }); rcI.forEach(function (it) { shown[it.h.toLowerCase()] = 1; }); }
    bands = bands.concat(pcBands(tiles));
    var fvo = pcFvo(d && !auto ? d : null); if (fvo) bands.push({ title: 'FV OUTLOOK', items: fvo.items, wgt: 1.3, fvo: true });
    roles.forEach(function (r, i) { var s = pcStatText(r, ''); if (s.group) bands.push({ title: capHead(s.group.title), items: s.group.items, wgt: 0.78, compact: true, src: ['r', i, s.rest] }); });
    lines.forEach(function (l, i) { var s = pcStatText(l[1], l[0]); if (s.group) bands.push({ title: capHead(s.group.title), items: s.group.items, wgt: 0.78, compact: true, src: ['l', i, s.rest] }); });
    bands.forEach(function (b) { b.items.forEach(function (it) { shown[String(it.h).toLowerCase()] = 1; }); });
    pcXGroups(table, name, team, posT, shown).sort(function (a, b) { return b.pri - a.pri; }).forEach(function (gp) { bands.push({ title: capHead(gp.title), items: gp.items.map(pcProb), wgt: 0.78, compact: true }); });
    // a band's cell that an earlier band already shows (same label and value, or the same value under a longer label:
    // "ARKPM (proj)" beside "Proj") goes; games, minutes and age from another table join the fact strip
    var had = {}, words = function (h) { return String(h).toLowerCase().replace(/[()]/g, ' ').split(/\s+/).filter(Boolean); };
    if (feat) had[feat.h.toLowerCase() + '|' + feat.t] = 1;
    bands.forEach(function (b, bi) {
      if (b.fvo || b.rc) return;
      b.items = b.items.filter(function (it) {
        if (pcDash(it.t)) return false;
        var ks = words(it.h).map(function (q) { return q + '|' + it.t; }); ks.push(String(it.h).toLowerCase() + '|' + it.t);
        if (ks.some(function (q) { return had[q]; })) return false;
        if (b.compact && !b.src && (pcFact(it.h, it.t) || /^pct$/i.test(it.h))) { if (pcFact(it.h, it.t) && !info.some(function (f) { return f[0] === capHead(it.h); })) info.push([capHead(it.h), it.t]); return false; }
        ks.forEach(function (q) { had[q] = 1; }); return true;
      });
      // shares of one whole (NBA position: PF 46%, SF 37% ...): each cell's bar is its share
      var ps = b.items.map(function (it) { return /^\d+(\.\d+)?%$/.test(it.t) ? parseFloat(it.t) : NaN; }), tot = ps.reduce(function (a, v) { return a + v; }, 0);
      if (b.items.length >= 2 && (tot >= 95 && tot <= 105 || /position/i.test(b.title) && ps.every(isFinite) && tot <= 105)) b.items.forEach(function (it, k) { it.prob = ps[k]; it.pct = null; it.good = null; });
    });
    bands = bands.filter(function (b) { return b.items.length >= (b.compact && !b.src ? 2 : 1); });
    bands.forEach(function (b) { b.cols = b.fvo ? 1 : b.rc ? b.items.length : pcCols(b.items.length, b.compact); b.rows = b.fvo ? 1 : Math.ceil(b.items.length / b.cols); });
    // strengths and concerns: an item that only repeats numbers the card shows keeps its label alone ("production")
    function seen() {
      var s = {}, add = function (t) { pcNumsIn(t).forEach(function (n) { s[n] = 1; }); };
      add(sub.join(' ')); add(fvT); info.forEach(function (f) { add(f[1]); }); if (feat) add(feat.t);
      bands.forEach(function (b) { b.items.forEach(function (it) { add(it.t); add(it.sub || ''); }); });
      return s;
    }
    function fresh(t, s) { var ns = pcNumsIn(t); return !ns.length || ns.some(function (n) { return !s[n]; }); }
    function used() {   // role lines and long cells, less the text the bands took and the bits that repeat the card
      var rs = roles.slice(), ls = lines.slice(), s = seen();
      bands.concat(gone).forEach(function (b) { var c = b.src; if (!c) return; if (c[0] === 'r') rs[c[1]] = c[2]; else ls[c[1]] = c[2] ? [ls[c[1]][0], c[2]] : null; });
      rs = rs.map(function (r) { return String(r || '').replace(/\.$/, '').split(/\s+·\s+/).filter(function (q) { return q && fresh(q, s); }).join(' · '); }).filter(Boolean);
      return { rs: rs, ls: ls.filter(Boolean) };
    }
    var gap = 20, UMIN = 168, yb = top + 360 + 34, gone = [];
    function tidy(list, s) { return list.map(function (it) { var m = it.match(/^([^:]{2,30}):\s+\S/); return m && !fresh(it, s) ? m[1] : it; }); }
    function repRows(list) { g.font = '40px ' + FONT; var n = 0; list.forEach(function (it) { n += wrap(g, it, (w - 60) / 2 - 56).length * 54 + 12; }); return n; }
    var partsH = inputBarsH(parts.length), bdgH = badges.length ? 196 : 0, repH = 0, u, U = 0;
    function budget() {
      var s = seen(); u = used();
      var p2 = tidy(plus, s), m2 = tidy(minus, s);
      repH = plus.length || minus.length ? 96 + Math.min(430, Math.max(repRows(p2), repRows(m2), 54)) + 20 : 0;
      var room = bottom - yb - partsH - repH - bdgH - compH - (u.ls.length ? Math.min(u.ls.length, 3) * 64 + 20 : 0);
      var fixed = 0, wsum = 0; bands.forEach(function (b) { if (b.rc) { fixed += 50 + RC_H + 30; return; } fixed += 50 + (b.rows - 1) * gap + 30; wsum += b.rows * b.wgt; });
      U = wsum ? (room - fixed) / wsum : 0; return { p: p2, m: m2 };
    }
    var rep = budget();
    // too tight: the last band loses a row, then goes
    while (bands.length && U < UMIN) {
      var lb = bands[bands.length - 1];
      if (lb.rows > 1) { lb.rows--; lb.items = lb.items.slice(0, lb.rows * lb.cols); } else { if (bands.length === 1) break; gone.push(bands.pop()); }
      rep = budget();
    }
    var nrow = bands.reduce(function (a, b) { return a + (b.rc ? 0 : b.rows); }, 0);
    U = Math.floor(Math.min(U, nrow <= 2 ? 380 : nrow <= 4 ? 320 : 280));
    if (info.length) {   // AGE 27.9  G 7  MP 250: label lilac, value white
      g.font = '44px ' + FONT; var ix0 = x + px;
      info.forEach(function (f) {
        var lw = g.measureText(f[0] + ' ').width, vw = g.measureText(f[1]).width; if (ix0 + lw + vw > x + px + tcol) return;
        g.fillStyle = C.lilac; g.fillText(f[0], ix0, y); g.fillStyle = C.white; g.fillText(f[1], ix0 + lw, y); ix0 += lw + vw + 56;
      });
      y += 68;
    }
    g.font = '40px ' + FONT; g.fillStyle = C.lilac;
    var rl = []; u.rs.forEach(function (r) { wrap(g, r, tcol).forEach(function (l) { rl.push(l); }); });
    rl.slice(0, Math.max(0, Math.floor((top + 350 - y) / 54))).forEach(function (l) { g.fillText(l, x + px, y); y += 54; });
    y = yb;
    var legend = false;
    bands.forEach(function (b, bi) {
      var h = Math.round(b.fvo ? Math.min(U * b.wgt, 300) : U * b.wgt), lg = !legend && b.items.some(function (it) { return it.pct != null && it.prob == null; });
      if (lg) legend = true;
      // a band with no title (the tiles no group took) carries on under the band above: no bare rule, the grid's own gap
      if (b.title || lg || !bi) { cardRule(g, x, y, w, b.title, lg ? 'PCTL OF ' + rows.length + ' IN VIEW' : ''); y += 50; } else y -= 30 - gap;
      if (b.fvo) { fvoBand(g, b, x, y, w, h); y += h; } else if (b.rc) { rcBand(g, b.items, x, y, w, RC_H, gap); y += RC_H; } else y += cellGrid(g, b.items, x, y, w, b.cols, h, gap);
      y += 30;
    });
    if (u.ls.length) {
      u.ls.slice(0, 3).forEach(function (l) {
        g.font = '40px ' + FONT; g.fillStyle = C.lilac; var lw = g.measureText(l[0].toUpperCase() + '  ').width; g.fillText(l[0].toUpperCase(), x, y + 10);
        g.fillStyle = C.white; g.fillText(fit(g, l[1], w - lw), x + lw, y + 10); y += 64;
      });
      y += 20;
    }
    if (comps) { compStrip(g, comps, x, y, w); y += compH - mvH; }
    if (mvH) { movesStrip(g, mvs, x, y, w); y += mvH; }
    // badges: the slot for the board's predictive badges (only badges that pass a held-out test are on a board)
    if (badges.length) { y += 6; cardRule(g, x, y, w, 'BADGES'); y += 50; y += badgeRows(g, badges, x, y, w); }
    if (repH) {
      y += 16; var half = (w - 60) / 2, lim = bottom - partsH - 10;
      var repEnd = y;
      [['+ strengths', rep.p, C.teal, x], ['− concerns', rep.m, C.down, x + half + 60]].forEach(function (L) {
        var ly = y; g.font = '52px ' + FONT; g.fillStyle = L[2]; g.fillText(L[0], L[3], ly); ly += 72; g.font = '40px ' + FONT;
        (L[1].length ? L[1] : ['none']).forEach(function (it) {
          var ls = wrap(g, it, half - 56); if (ly + ls.length * 54 > lim) return;
          g.fillStyle = L[2]; g.fillText(L[0][0], L[3] + 4, ly); g.fillStyle = C.lilac; ls.forEach(function (l) { g.fillText(l, L[3] + 56, ly); ly += 54; }); ly += 12;
        });
        repEnd = Math.max(repEnd, ly);
      });
      y = repEnd;
    }
    // FV inputs: each driver's push on the grade, two columns of pixel bars pinned to the bottom
    if (parts.length) inputBars(g, x, bottom - partsH + 40, w, 'FV INPUTS', '', parts, Math.max(1, Math.max.apply(null, parts.map(function (p) { return Math.abs(p[1]); }))), 2, 470);
    if (det.opened && det.close) det.close();
    // a card with room left keeps its 4:5 shape when his career is on file: the career chart goes there
    var gEnd = parts.length ? bottom - partsH - 20 : bottom - 10, car = !(rc && rc.c) && gEnd - y >= 520 && window.__arkCareerOf ? await window.__arkCareerOf(name, team) : null;
    if (car) { y += 10; cardRule(g, x, y, w, 'CAREER'); y += 40; car.paint(g, x, y, w, gEnd - y, { s: 8, fs: 38, vals: true }); g.textBaseline = 'middle'; g.textAlign = 'left'; return F.canvas; }
    // else the empty stretch under the last band (above the FV inputs when it has them) comes out
    return pcTrim(F.canvas, y + 16, parts.length ? bottom - partsH : bottom - 24);
  }
  // rows y0..y1 of a finished card cut out, in steps of the background's 16 px dot grid; a short gap stays
  function pcTrim(cv, y0, y1) {
    y0 = Math.ceil(y0); var cut = Math.floor((y1 - y0) / 16) * 16; if (cut < 480) return cv;
    var c = document.createElement('canvas'); c.width = cv.width; c.height = cv.height - cut;
    var g = c.getContext('2d'); g.imageSmoothingEnabled = false;
    g.drawImage(cv, 0, 0, cv.width, y0, 0, 0, cv.width, y0);
    g.drawImage(cv, 0, y0 + cut, cv.width, cv.height - y0 - cut, 0, y0, cv.width, cv.height - y0 - cut);
    return c;
  }
  // ---- a dropdown for every player table that has none (pro boards, mocks, backup watch, ARKLIST ...): the CFB layout
  // built from the row itself. Strengths and concerns are the columns where he sits in the top or bottom fifth of the
  // rows in view (direction-aware: lower is better for ranks, usage and age columns are not judged), the role line carries
  // his place in the view, the ranges a cell carries (80% range, raw value) and the FV chip's note, then the badges and a
  // percentile breakdown of every number. Template text only.
  var PD_NEUTRAL = /^(str|age|g|gp|mp|min|toi|snaps|plays|share|wt\. gp|ht|wt|ht \/ wt|class|yr|yrs|salary|contract|season|gap|xgap|starter|st .*|w-l|rec|range|tag|stage|last|form|roster|pick|rd|vs cons|nhl gp|peak|out|value|tm|xmv|sh|kp|g-xg)$/i;
  var PD_LOWER = /^(rank|cons|xslot|vrs|ga|gaa|riv|nat|sack%|int%|fum)$/i;   // riv, nat: recruit national ranks; sack%, int%: QB tables only; fum: returners
  function pdOwn(table) {   // a table that builds its own dropdown
    return table.matches('.cfbm:not(.cbbm), .cfbrc, [data-pd-kind], [data-td-kind]') || !!table.closest('[data-cfb], [data-cbb], [data-esea]') ||
      !!table.querySelector('tbody .cfb__who, tbody .cfbst__more');
  }
  function ord(n) { var m = n % 100, d = n % 10; return n + (m >= 11 && m <= 13 ? 'th' : d === 1 ? 'st' : d === 2 ? 'nd' : d === 3 ? 'rd' : 'th'); }
  function esc2(s) { return String(s).replace(/[&<>"]/g, function (c) { return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]; }); }
  function pdHtml(win, table, row, extra, span) {
    var hc = pcHeads(table), heads = hc.map(txt), cells = [].slice.call(row.cells), rows = pcAll(table), N = rows.length, at = pcAt(table, rows, row);
    var ni = pcNameAt(heads), name = pcName(row, ni), gi = function (re) { return heads.findIndex(function (h) { return re.test(h); }); };
    var teamI = gi(TEAM_COL), posI = gi(POS_COL), lgI = gi(/^(league|lg|conf)$/i), fvI = gi(FV_COL), tm = row.querySelector('.nbaxpm__tm, .nflwar__tm');
    var posC = posI >= 0 && cells[posI] && cells[posI].cloneNode(true); if (posC) posC.querySelectorAll('span').forEach(function (e) { e.remove(); });
    var team = teamI >= 0 ? pcCell(cells[teamI]).t : tm ? txt(tm).split('·')[0].trim() : '';
    var head = [posC ? txt(posC) : '', team, lgI >= 0 ? pcCell(cells[lgI]).t : ''].filter(function (s) { return s && s !== '—'; });
    var fvC = fvI >= 0 ? cells[fvI] : null, fvT = fvC ? pcCell(fvC).t : '', chip = fvC && fvC.querySelector('.fv-chip');
    var sortI = sortedCol(table, hc), stats = [], lines = [], ranges = [];
    heads.forEach(function (h, i) {
      if (i === ni || i === fvI || i === teamI || i === posI || i === lgI || PC_SKIP.test(h) || !h || !cells[i] || cells[i].hidden || (hc[i] && hc[i].hidden)) return;
      var c = pcCell(cells[i]); if (c.t === '—' && !c.sub) return;
      if (c.t.length > 18) { lines.push(h.toLowerCase() + ': ' + c.t + (c.sub ? ' (' + c.sub + ')' : '')); return; }
      if (c.sub && /\d\s*[–-]\s*[−-]?\d/.test(c.sub) && !/^(w-l|rec|range)$/i.test(h)) ranges.push(h + ' ' + c.t + ', range ' + c.sub);
      else if (c.sub && /^raw /.test(c.sub)) ranges.push(h + ' ' + c.t + ' (' + c.sub + ')');
      var n = PC_NOPCT.test(h) && !PD_LOWER.test(h) ? null : pcNum(cells[i], c.t), p = null;
      if (n != null) {
        var vals = rows.map(function (r) { var cc = r.cells[i]; return cc ? pcNum(cc, pcCell(cc).t) : null; }).filter(function (v) { return v != null; });
        if (vals.length >= 5) p = pcPct(vals, n);
      }
      var judge = p == null || PD_NEUTRAL.test(h) ? null : PD_LOWER.test(h) ? 100 - p : p;
      stats.push({ h: h, t: c.t, sub: c.sub, p: p, good: judge, tip: hc[i] ? hc[i].getAttribute('title') || '' : '' });
    });
    var say = function (s) { return s.h + ' ' + s.t + ': ' + ord(s.p) + ' percentile of the ' + N + ' in view' + (PD_LOWER.test(s.h) ? ' (lower is better)' : ''); };
    var plus = stats.filter(function (s) { return s.good != null && s.good >= 80; }).sort(function (a, b) { return b.good - a.good; }).slice(0, 4).map(say);
    var minus = stats.filter(function (s) { return s.good != null && s.good <= 20; }).sort(function (a, b) { return a.good - b.good; }).slice(0, 4).map(say);
    var sh = sortI >= 0 ? heads[sortI] : '';
    var role = ['#' + (at + 1) + ' of ' + N + ' in view' + (sh && !/^rk$/i.test(sh) ? ' by ' + sh : '')];
    if (fvT && fvT !== '—') role.push('FV ' + fvT + (chip && chip.title ? ' (' + chip.title + ')' : ''));
    var role2 = ranges.concat(lines);
    // badges: the row's medals, their names and percentiles from the medal strip's tooltip
    var med = row.querySelector('.cfb__medals'), T = { Platinum: 'p', Gold: 'g', Silver: 's', Bronze: 'b' }, bdg = [];
    if (med) (med.getAttribute('title') || '').split('\n').forEach(function (l) { var m = l.match(/^(Platinum|Gold|Silver|Bronze) (.+?): (.*)$/); if (m) bdg.push([m[2], T[m[1]], l]); });
    var th0 = row.querySelector('.pxframe img'), big = pcBig(th0 && (th0.currentSrc || th0.src));
    var li = function (xs, cls) { return xs.map(function (x) { return '<li class="' + cls + '">' + esc2(x) + '</li>'; }).join(''); };
    var bars = stats.filter(function (s) { return s.p != null; }).map(function (s) {
      return '<li title="' + esc2(s.tip) + '"><span class="cfb__bk" style="width:16ch">' + esc2(s.h) + ' <span class="cfb__dim">' + esc2(s.t) + '</span></span><span class="cfb__meter"><i style="left:0;width:' + s.p + '%"' + (s.good != null && s.good <= 20 ? ' class="is-neg"' : '') + '></i></span><span class="cfb__bv">p' + s.p + '</span></li>';
    }).join('');
    var sc = table.closest('.wintable__scroll') || table.parentElement;
    if (extra) role2.unshift(extra);
    return '<tr class="cfb__detail pd__auto"><td colspan="' + (span || cells.length) + '"><div class="cfb__dwrap" style="width:' + Math.max(260, sc.clientWidth - 30) + 'px">' +
      (big ? '<span class="pxframe pxframe--card"><img src="' + esc2(big) + '" alt="" loading="lazy" referrerpolicy="no-referrer" onerror="this.parentNode.remove()"></span>' : '') +
      '<p class="cfb__dhead"><b>' + esc2(name) + '</b>' + (head.length ? ' · ' + esc2(head.join(' · ')) : '') + (fvT && fvT !== '—' ? ' · FV ' + esc2(fvT) : '') +
      ' <button type="button" class="cfb__btn cfb__cardbtn" data-gfx data-gfx-mode="pcard" title="player card graphic (4:5)">GFX card</button></p>' +
      '<p class="cfb__role">' + esc2(role.join(' · ')) + '.</p>' +
      (role2.length ? '<p class="cfb__role">' + esc2(role2.join(' · ')) + '.</p>' : '') +
      (bdg.length ? '<p class="cfb__badges">' + bdg.map(function (b) { return '<span class="cfb__bdg cfb__bdg--' + b[1] + '" data-n="' + esc2(b[0]) + '" title="' + esc2(b[2]) + '">' + esc2(b[2].split(':')[0]) + '</span>'; }).join('') + '</p>' : '') +
      '<div class="cfb__report"><div><h4>+ strengths</h4><ul>' + (li(plus, 'is-plus') || '<li class="cfb__dim">none</li>') + '</ul></div>' +
      '<div><h4>− concerns</h4><ul>' + (li(minus, 'is-minus') || '<li class="cfb__dim">none</li>') + '</ul></div></div>' +
      (bars ? '<details class="cfb__nums"><summary>percentiles in view</summary><ul class="cfb__parts pd__pct" style="grid-template-columns:repeat(auto-fill,minmax(280px,1fr))">' + bars + '</ul><p class="cfb__dim">pNN: share of the ' + N +
        ' players in view (filters and season as set) below him on each column. Strengths and concerns: the top and bottom fifth; usage, age and contract columns are not judged.</p></details>' : '') +
      '</div></td></tr>';
  }
  // a subset table (mock, backup watch, ARKLIST, rookies ...) borrows the player's row on the sport's main board, where
  // his full line and the board's percentiles are; its own columns go in a line at the top
  var PD_SUBSET = /mock|backup|arklist|rookie|first-year|freshm|projection|past|contract/i;
  function pdNorm(s) { return String(s || '').normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase().replace(/[^a-z0-9]+/g, ' ').trim(); }
  function pcMain(row) {
    var table = row.closest('table'), win = table.closest('.win'), tab = (table.closest('[data-tab]') || win || {}).getAttribute && (table.closest('[data-tab]') || win).getAttribute('data-tab') || '';
    if (!PD_SUBSET.test(tab)) return null;
    var nm = pdNorm(pcName(row, pcNameAt(pcHeads(table).map(txt)))); if (!nm) return null;
    var best = null, bs = -1;
    document.querySelectorAll('.win table').forEach(function (t) {
      if (t === table || !t.tHead || !t.tBodies[0] || t.closest('.win') === win) return;
      var tt = (t.closest('[data-tab]') || {}).getAttribute ? t.closest('[data-tab]').getAttribute('data-tab') : '';
      if (PD_SUBSET.test(tt || '')) return;
      var hs = pcHeads(t).map(txt), k = pcNameAt(hs); if (k < 0) return;
      var r = pcRows(t).find(function (x) { return pdNorm(pcName(x, k)) === nm; }); if (!r) return;
      var sc = (hs.some(function (h) { return FV_COL.test(h); }) ? 1000 : 0) + hs.length;
      if (sc > bs) { bs = sc; best = r; }
    });
    return best;
  }
  function pdExtra(row) {   // the subset table's own columns, one line
    var table = row.closest('table'), hs = pcHeads(table).map(txt), ni = pcNameAt(hs), tab = (table.closest('[data-tab]') || {}).getAttribute ? table.closest('[data-tab]').getAttribute('data-tab') : '';
    var bits = hs.map(function (h, i) { if (i === ni || !h || FV_COL.test(h) || /^rk$/i.test(h)) return ''; var c = pcCell(row.cells[i]); return c.t && c.t !== '—' ? h + ' ' + c.t : ''; }).filter(Boolean);
    return (tab ? tab + ': ' : '') + bits.join(' · ');
  }
  function pdClose(table) { table.querySelectorAll('tr.pd__auto').forEach(function (d) { d.remove(); }); }
  function pdOpen(row) {
    var table = row.closest('table'), win = row.closest('.win'); pdClose(table);
    var m = pcMain(row);
    row.insertAdjacentHTML('afterend', m ? pdHtml(m.closest('.win'), m.closest('table'), m, pdExtra(row), row.cells.length) : pdHtml(win, table, row)); return row.nextElementSibling;
  }
  document.addEventListener('click', function (e) {
    if (/(1nt|laursen_111)$/.test(SITE)) return;
    var t = e.target; if (!t.closest) return;
    var table = t.closest('table'); if (!table || !table.tHead || !table.tBodies[0]) return;
    if (t.closest('thead')) { pdClose(table); return; }
    if (t.closest('a, button, input, select, label, summary, details, tr.cfb__detail')) return;
    var row = t.closest('tbody tr'); if (!row || row.cells.length < 3 || !table.closest('.win') || pdOwn(table)) return;
    if (pcNameAt(pcHeads(table).map(txt)) < 0) return;
    var was = row.nextElementSibling && row.nextElementSibling.classList.contains('pd__auto');
    pdClose(table); if (!was) pdOpen(row);
  });
  document.addEventListener('input', function (e) { var w = e.target.closest && e.target.closest('.win'); if (w) w.querySelectorAll('table').forEach(pdClose); });

  // the card picker beside a player table's GFX button (the players in view, in the table's order), and a "GFX card"
  // button in every dropdown that has none (the CFB board draws its own card)
  function pcName(r, ni) { var c = r.cells[ni]; if (!c) return ''; c = (c.querySelector('button.cfb__who, b') || c).cloneNode(true); c.querySelectorAll('svg, .gfx-off, .cfb__dim').forEach(function (e) { e.remove(); }); return txt(c); }
  function addCardPickers() {
    if (/(1nt|laursen_111)$/.test(SITE)) return;
    document.querySelectorAll('[data-gfx]').forEach(function (btn) {
      if (btn.getAttribute('data-gfx-mode') || btn.dataset.gfxCard) return;
      var win = btn.closest('.win'), table = win && win.querySelector('table'); if (!table || !table.tHead || win.hasAttribute('data-cfb')) return;
      var ni = pcNameAt(pcHeads(table).map(txt)); if (ni < 0) return;
      btn.dataset.gfxCard = '1';
      var lab = document.createElement('label'); lab.className = 'cfb__field gfx-card'; lab.title = 'one player\'s card graphic (4:5)';
      lab.innerHTML = '<span>card</span><select><option value="">player</option></select>';
      var anchor = btn.parentNode.querySelector('.gfx-round') || btn.parentNode.querySelector('.gfx-rows') || btn;
      anchor.insertAdjacentElement('afterend', lab);
      var sel = lab.querySelector('select');
      function fill() {
        var t = win.querySelector('table'), hs = pcHeads(t).map(txt), k = pcNameAt(hs); if (k < 0) return;
        sel.innerHTML = '<option value="">player</option>' + pcRows(t).slice(0, 300).map(function (r, i) {
          return '<option value="' + i + '">' + (i + 1) + '. ' + pcName(r, k).replace(/[<&"]/g, '') + '</option>'; }).join('');
      }
      sel.addEventListener('focus', fill); sel.addEventListener('mousedown', fill); sel.addEventListener('touchstart', fill, { passive: true });
      // the picker sits in the table's filter bar: its events stay here, or the bar redraws the rows and the picked row is gone before the card is built
      sel.addEventListener('input', function (e) { e.stopPropagation(); });
      sel.addEventListener('change', async function (e) {
        e.stopPropagation();
        if (sel.value === '') return;
        var t = win.querySelector('table'), r = pcRows(t)[+sel.value], k = pcNameAt(pcHeads(t).map(txt)); sel.value = ''; if (!r) return;
        sel.disabled = true;
        try { var cv = await buildPCard(win, r); if (cv) preview(cv, 'arkboard-' + pcName(r, k).normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase().replace(/[^a-z0-9]+/g, '-').replace(/^-|-$/g, '')); } finally { sel.disabled = false; }
      });
    });
  }
  function addCardButtons() {
    if (/(1nt|laursen_111)$/.test(SITE)) return;
    document.querySelectorAll('tr.cfb__detail, tr.cfbm__detail, tr.cfbrc__detail').forEach(function (d) {
      if (d.querySelector('[data-gfx]') || d.closest('[data-cfb]')) return;
      var row = d.previousElementSibling, table = d.closest('table'); if (!row || !table || pcNameAt(pcHeads(table).map(txt)) < 0) return;
      var host = d.querySelector('.cfb__dhead') || d.querySelector('.cfb__dwrap, [class$="__dwrap"]') || d.cells[0]; if (!host) return;
      var b = document.createElement('button'); b.type = 'button'; b.className = 'cfb__btn cfb__cardbtn'; b.textContent = 'GFX card'; b.title = 'player card graphic (4:5)';
      b.setAttribute('data-gfx', ''); b.setAttribute('data-gfx-mode', 'pcard');
      host.appendChild(document.createTextNode(' ')); host.appendChild(b);
    });
  }
  // a table drawn after the first pass (projections, rookies, first-year) gets its card picker on the next click or once the page has loaded
  document.addEventListener('click', function () { setTimeout(addCardButtons, 0); setTimeout(addCardPickers, 0); setTimeout(addCardPickers, 900); });
  window.addEventListener('load', function () { setTimeout(addCardPickers, 600); });
  window.addEventListener('hashchange', function () { setTimeout(addCardPickers, 900); });
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', function () { setTimeout(addCardPickers, 0); }); else setTimeout(addCardPickers, 0);
  document.addEventListener('ark:lazy', function () { setTimeout(addCardPickers, 0); });
  // a board that builds its table after load (lineups, on/off) calls this once its rows are in, for the rows and card pickers
  window.__arkGfxScan = function () { addPickers(); addCardPickers(); };
  // ---- team card: from a team breakdown on an ARK Ranking (teamjs.html stores window.__arkTeamGfx[data-gfx-i]) ----
  // logo, rank and rating, season odds, next games, key players, strengths and concerns, the rating's inputs
  async function buildTeamCard(win, btn) {
    var d = (window.__arkTeamGfx || [])[+btn.getAttribute('data-gfx-i')]; if (!d) return null;
    var LG = { cfb: 'CFB', cbb: 'CBB', nfl: 'NFL', nba: 'NBA', nhl: 'NHL', soccer: 'soccer', soccerintl: 'soccer' };
    var F = await frame(2160, 2700, (LG[d.sport] || '') + ' :: ' + d.name, win.getAttribute('data-gfx-date'), SITE + (d.sport === 'soccerintl' ? '#world-ranking' : '#ark-ranking'));
    var g = F.g, x = F.x + 40, y = F.y + 70, w = F.w - 80, dash = '—', gap = 20;
    well(g, F.x, F.y, F.w, F.h);
    // the logo in a raised frame at the left (full colour, smoothed), then name and line; the rank plaque at the right,
    // in the colour of the rank's percentile tier
    var logo = await loadImg(d.logo), LS = 360, lx = x, ly = y - 60;
    g.fillStyle = C.face; g.fillRect(lx, ly, LS, LS); bevel(g, lx, ly, LS, LS, true, 6);
    g.fillStyle = C.dark; g.fillRect(lx + 12, ly + 12, LS - 24, LS - 24);
    // a national team's flag is the site's pixel flag: scaled by a whole number with hard edges (a crest stays smooth)
    if (logo && /\/img\/flags\//.test(d.logo || '')) { var fk = Math.max(1, Math.floor(Math.min(288 / logo.width, 288 / logo.height))), fw = logo.width * fk, fh = logo.height * fk, fsm = g.imageSmoothingEnabled; g.imageSmoothingEnabled = false; g.drawImage(logo, Math.round(lx + (LS - fw) / 2), Math.round(ly + (LS - fh) / 2), fw, fh); g.imageSmoothingEnabled = fsm; }
    else if (logo) { var lr = Math.min(272 / logo.width, 272 / logo.height), lw = logo.width * lr, lh = logo.height * lr; drawLogo(g, logo, lx + (LS - lw) / 2, ly + (LS - lh) / 2, lw, lh); }
    else { g.font = '96px ' + FONT; g.fillStyle = C.lilac; g.textAlign = 'center'; g.fillText(String(d.short).slice(0, 4).toUpperCase(), lx + LS / 2, ly + LS / 2); g.textAlign = 'left'; }
    var tx = x + LS + 40, pw = 350, ph = 290, tw = w - LS - 40 - pw - 36;
    var rkGood = d.N > 1 ? Math.round(100 * (d.N - d.rk) / (d.N - 1)) : null, rkCol = tierCol(rkGood) || C.teal;
    g.fillStyle = rkCol; g.fillRect(x + w - pw, ly, pw, ph); bevel(g, x + w - pw, ly, pw, ph, true, 6);
    g.fillStyle = C.dark; g.font = '36px ' + FONT; g.textAlign = 'center'; g.fillText('ARK RANK', x + w - pw / 2, ly + 44);
    g.font = '124px ' + FONT; g.fillText('#' + d.rk, x + w - pw / 2, ly + 136);
    g.font = '32px ' + FONT; g.fillText('of ' + d.N, x + w - pw / 2, ly + 238); g.textAlign = 'left';
    movePill(g, x + w - pw / 2, ly + ph + 12, d.prev ? d.prev - d.rk : null, pw);
    var ns = 96; g.font = ns + 'px ' + FONT; while (ns > 72 && g.measureText(d.name).width > tw) { ns -= 4; g.font = ns + 'px ' + FONT; }
    g.fillStyle = C.white;
    var nl = wrap(g, d.name, tw); if (nl.length > 2) nl = [nl[0], fit(g, nl.slice(1).join(' '), tw)];
    nl.forEach(function (l, i) { g.fillText(fit(g, l, tw), tx, y + i * 110); });
    y += nl.length * 110;
    // the line under the name, less the record (its own tile below)
    var tov = await teamOvr(String(d.key || '').toUpperCase()) || await teamOvr((String(d.logo || '').split('/').pop() || '').replace(/\.\w+$/, '').toUpperCase());
    var head = (tov ? ['team OVR ' + tov.ovr + ' (#' + tov.rk + ')'] : []).concat(d.head).map(function (h) { return d.rec && h.indexOf(d.rec) === 0 ? h.slice(d.rec.length).replace(/^[ ,]+/, '').replace(/^\((.*)\)$/, '$1') : h; }).filter(Boolean);
    g.font = '48px ' + FONT; g.fillStyle = C.teal;
    wrap(g, head.join(' · '), tw).slice(0, 3).forEach(function (l) { g.fillText(l, tx, y); y += 64; });
    y = ly + LS + 44;
    // what the rating is made of: each input's push, pixel bars from the middle, pinned to the bottom
    var parts = d.parts.slice().sort(function (a, b) { return Math.abs(b[1]) - Math.abs(a[1]); }).slice(0, 8);
    var barsH = inputBarsH(parts.length), bottom = F.y + F.h - 30 - barsH;
    // the bands under the lists are reserved before the lists fill: team badges, the unit line (WAR by unit) as cells
    var bdgs = (d.badges || []).filter(function (b) { return b && TIERS[b[1]]; }).slice(0, 4), bdgH = bdgs.length ? 176 : 0;
    var gm = String(d.group || '').match(/^([^:]+):\s*(.+)$/), units = gm ? gm[2].split(/\s+·\s+/).map(function (q) { var m = q.match(/^(.+?)\s+([+−-]?[\d.]+)$/); return m ? { h: m[1], t: m[2], color: /^[−-]/.test(m[2]) ? C.down : null } : null; }).filter(Boolean) : [];
    var unitH = units.length >= 2 ? 50 + 150 + 30 : 0, lbot = bottom - bdgH - unitH;
    var keyN = {}; d.pl.forEach(function (p) { keyN[p[0]] = 1; });
    var yg = (d.yg || []).filter(function (p) { return !keyN[p[0]]; });   // young talent already among the key players is not listed twice
    // spare room under the lists goes to taller tiles
    var oddsN = Math.min(d.odds.length, 8), oRows = oddsN ? (oddsN <= 4 ? 1 : 2) : 0, plH = function (l) { return 76 + l.reduce(function (a, p) { return a + (p[3] ? 94 : 68); }, 0); };
    var listsH = Math.max(d.pl.length ? plH(d.pl) : 0, (d.next.length ? 76 + Math.min(d.next.length, yg.length ? 3 : 5) * 66 : 0) + (yg.length ? 30 + plH(yg) : 0));
    var spare = lbot - (y + 50 + 210 + 30 + (oRows ? 50 + oRows * 196 + 10 : 0) + listsH + 80), grow = Math.max(0, Math.min(70, Math.floor(spare / (1 + oRows))));
    function rule(label, right) { cardRule(g, x, y, w, label, right); y += 50; }
    // ARK RANKING: the rating, the 80% rank range on a strip of the league, the record with the last games as squares
    rule('ARK RANKING');
    var th = 210 + grow, c3 = (w - 2 * gap) / 3, neg = /^[−-]/.test(d.rating);
    statCell(g, { h: 'rating', t: d.rating, sub: d.unit + ' vs average', reserve: 8, color: tierCol(rkGood) || (neg ? C.down : C.teal) }, x, y, Math.round(c3), th);
    var rx = Math.round(x + c3 + gap), rcw = Math.round(c3);
    statCell(g, { h: '80% range', t: d.rkLo ? '#' + d.rkLo + (d.rkHi !== d.rkLo ? '-' + d.rkHi : '') : dash, reserve: d.rkLo ? 44 : 0 }, rx, y, rcw, th);
    if (d.rkLo && d.N > 1) {   // the league as a strip of blocks, best at the left: the range lit, the rank white
      var nb = Math.min(d.N, 32), sx = rx + 24, sw = rcw - 48, bw2 = (sw - (nb - 1) * 4) / nb, at = function (r) { return Math.min(nb - 1, Math.floor((r - 1) / d.N * nb)); };
      for (var k = 0; k < nb; k++) { g.fillStyle = k === at(d.rk) ? C.white : k >= at(d.rkLo) && k <= at(d.rkHi || d.rkLo) ? rkCol : C.dark; g.fillRect(Math.round(sx + k * (bw2 + 4)), y + th - 46, Math.max(2, Math.floor(bw2)), 22); }
    }
    var qx = Math.round(x + 2 * (c3 + gap)), res = d.last ? d.last.split(' ') : [];
    statCell(g, { h: 'record', t: d.rec || dash, reserve: res.length ? 44 : 0 }, qx, y, Math.round(c3), th);
    res.forEach(function (r, i) {   // last games, oldest first: win teal, loss pink, draw or tie lilac
      var s = 34, bx = qx + 24 + i * (s + 8), by = y + th - 24 - s;
      g.fillStyle = r === 'W' ? C.teal : r === 'L' ? C.down : C.lilac; g.fillRect(bx, by, s, s);
      g.fillStyle = C.dark; g.font = '26px ' + FONT; g.textAlign = 'center'; g.fillText(r, bx + s / 2, by + s / 2 + 2); g.textAlign = 'left';
    });
    y += th + 30;
    // SEASON ODDS: each probability on a pixel bar
    if (d.odds.length) {
      rule('SEASON ODDS');
      var od = d.odds.slice(0, 8).map(function (o) { return pcProb({ h: o[0] + '%', t: o[1] }); });
      od.forEach(function (o, i) { o.h = d.odds[i][0]; if (o.prob == null && /^[<>]\d+%$/.test(o.t)) o.prob = /^</.test(o.t) ? 0.5 : 99.5; });
      y += cellGrid(g, od, x, y, w, od.length <= 4 ? od.length : Math.ceil(od.length / 2), 176 + grow, gap) + 30;
    }
    // next games beside key players
    var half = (w - 60) / 2, cy0 = y;
    function colHead(cx, cw, label, sub) {
      g.font = '40px ' + FONT; g.fillStyle = C.lilac; g.fillText(label, cx, y);
      var lw = g.measureText(label).width + 24, rw = 0;
      if (sub) { g.font = '28px ' + FONT; rw = g.measureText(sub).width + 24; g.fillText(sub, cx + cw - rw + 24, y); }
      g.fillStyle = C.dark; g.fillRect(cx + lw, y - 1, cw - lw - rw, 3);
    }
    var gy = y, py2 = y;
    if (d.next.length || d.last) {
      var pct = function (p) { return p == null ? dash : p < 0.005 ? '<1%' : p >= 0.995 ? '>99%' : Math.round(p * 100) + '%'; };
      colHead(x, half, 'NEXT GAMES', d.left ? d.left + ' LEFT · ' + d.xw.toFixed(1) + (d.draws ? ' xPTS' : ' xW') : '');
      gy += 76;
      var logos = await Promise.all(d.next.map(function (n) { return loadImg(n.logo); }));
      d.next.forEach(function (n, i) {
        if (gy + 40 > lbot - 60 || (yg.length && i >= 3)) return;
        g.font = '36px ' + FONT; g.fillStyle = C.lilac; g.fillText(n.day, x, gy);
        var ox = x + 180; g.fillText(n.at, ox, gy); ox += 64;
        if (logos[i]) { drawLogo(g, logos[i], ox, gy - 26, 52, 52); ox += 68; }
        var pv = pct(n.p); g.font = '44px ' + FONT; var pvw = g.measureText(pv).width;
        g.fillStyle = n.p == null ? C.lilac : tierCol(Math.round(n.p * 100)); g.fillText(pv, x + half - pvw, gy);
        var rk = n.rk ? ' #' + n.rk : ''; g.font = '40px ' + FONT; g.fillStyle = C.white;
        var room = x + half - pvw - 24 - ox, nm = fit(g, n.n, room - (rk ? 90 : 0)); g.fillText(nm, ox, gy);
        if (rk) { var nw = g.measureText(nm).width; g.font = '30px ' + FONT; g.fillStyle = C.lilac; g.fillText(rk, ox + nw + 8, gy + 2); }
        gy += 66;
      });
    }
    // a player list (key players, young talent): name, position, metric at the right, the note under it
    function plist(px, py, pwid, label, sub, list, metric) {
      y = py; colHead(px, pwid, label, sub);
      py += 76;
      list.forEach(function (p) {
        if (py + 40 > lbot - 60) return;
        var val = typeof p[2] === 'string' || metric === 'FV' ? String(p[2]) : (p[2] > 0 ? '+' : p[2] < 0 ? '−' : '') + Math.abs(+p[2]).toFixed(2);
        g.font = '44px ' + FONT; var vw = g.measureText(val).width; g.fillStyle = p[2] < 0 ? C.down : C.teal; g.fillText(val, px + pwid - vw, py);
        g.font = '30px ' + FONT; var pos = String(p[1] || ''), posw = pos ? g.measureText(pos).width + 16 : 0;
        g.font = '40px ' + FONT; g.fillStyle = C.white; var pn = fit(g, p[0], pwid - vw - 32 - posw); g.fillText(pn, px, py);
        var pnw = g.measureText(pn).width;
        if (pos) { g.font = '30px ' + FONT; g.fillStyle = C.lilac; g.fillText(pos, px + pnw + 16, py + 2); }
        if (p[3]) { g.font = '30px ' + FONT; g.fillStyle = C.lilac; g.fillText(fit(g, p[3], pwid), px, py + 40); py += 94; } else py += 68;
      });
      return py;
    }
    // OVR beside each key player (static/data/ovr), when the page has an OVR board
    for (var pi = 0; pi < d.pl.length; pi++) { var po = await pcOvr(d.pl[pi][0], String(d.key || '')); if (po) { d.pl[pi] = d.pl[pi].slice(); d.pl[pi][1] = (d.pl[pi][1] ? d.pl[pi][1] + ' · ' : '') + 'OVR ' + po.ovr; } }
    var two = d.next.length || d.last, up = function (s) { return String(s || '').toUpperCase(); };
    if (d.pl.length) py2 = plist(two ? x + half + 60 : x, py2, two ? half : w, 'KEY PLAYERS', up(d.pm), d.pl, d.pm);
    // elite young talent: under the next games (or beside key players when there is no schedule)
    if (yg.length) {
      if (two) gy = plist(x, gy + 30, half, 'YOUNG TALENT', up(d.yd), yg, d.ym);
      else py2 = plist(x, py2 + 24, w, 'YOUNG TALENT', up(d.yd), yg, d.ym);
    }
    y = Math.max(gy, py2, cy0) + 20;
    // team badges ([[name, tier, pct, line]]): medal, tier and percentile, name; four in a row in the reserved band
    if (bdgs.length) {
      rule('BADGES'); y -= 6;
      var bw = w / 4, bu = 6;
      bdgs.forEach(function (b, i) {
        var bx = x + i * bw;
        medal(g, bx, y, b[1], bu);
        g.font = '28px ' + FONT; g.fillStyle = TIERS[b[1]][2];
        g.fillText(fit(g, TIERS[b[1]][0] + (b[2] != null ? ' · P' + b[2] : ''), bw - 12 * bu - 28), bx + 12 * bu + 16, y + 26);
        g.font = '34px ' + FONT; g.fillStyle = C.white; g.fillText(fit(g, String(b[0]).toUpperCase(), bw - 12 * bu - 28), bx + 12 * bu + 16, y + 64);
      });
      y += 12 * bu + 44;
    }
    if (unitH) { rule(up(gm[1])); cellGrid(g, units.slice(0, 10), x, y, w, Math.min(units.length, 10), 150, 16); y += 180; }
    // strengths and concerns only where the card has no input bars (they are the largest inputs, in words)
    if (!parts.length && (d.plus.length || d.minus.length) && y + 130 < bottom) {
      y += 8;
      [[ '+ strengths', d.plus, C.teal, x ], [ '− concerns', d.minus, C.down, x + half + 60 ]].forEach(function (L) {
        var yy = y; g.font = '52px ' + FONT; g.fillStyle = L[2]; g.fillText(L[0], L[3], yy); yy += 72;
        g.font = '38px ' + FONT;
        if (!L[1].length) { g.fillStyle = C.lilac; g.fillText('none', L[3] + 52, yy); }
        L[1].forEach(function (it) {
          var lines = wrap(g, it, half - 52); if (yy + lines.length * 50 > bottom) return;
          g.fillStyle = L[2]; g.fillText(L[0][0], L[3] + 4, yy);
          g.fillStyle = C.lilac; lines.forEach(function (l) { g.fillText(l, L[3] + 52, yy); yy += 50; }); yy += 12;
        });
      });
    }
    if (parts.length) {
      var sum = d.parts.reduce(function (s_, p) { return s_ + p[1]; }, 0);
      inputBars(g, x, bottom + 40, w, 'RATING INPUTS', up(d.unit) + ' · SUM ' + (sum > 0 ? '+' : sum < 0 ? '−' : '') + Math.abs(sum).toFixed(d.d), parts, d.scale, d.d, 300);
    }
    return F.canvas;
  }

  // ---- games: the matchups on screen (cards carry data-gfx-game) ----
  async function buildGames(win, btn) {
    var cards = [].slice.call(win.querySelectorAll('[data-gfx-game]')).filter(function (c) { return !c.hidden; }).slice(0, 8);
    if (!cards.length) return null;
    var games = cards.map(function (c) { return unent(JSON.parse(c.getAttribute('data-gfx-game'))); });
    var title = txt(win.querySelector('.win__title-text')).replace(/_$/, '').trim();
    var F = await frame(2160, 2700, title + (win.getAttribute('data-gfx-order') === 'soon' ? ' :: up next' : ' :: top games'), win.getAttribute('data-gfx-date'), tabLink(win));
    var g = F.g, n = games.length, cols = n > 4 ? 2 : 1, rowsN = Math.ceil(n / cols), gap = 24;
    var tw = (F.w - (cols - 1) * gap) / cols, th = (F.h - (rowsN - 1) * gap) / rowsN;
    for (var i = 0; i < n; i++) {
      var d = games[i], tx = F.x + (i % cols) * (tw + gap), ty = F.y + Math.floor(i / cols) * (th + gap), pad = 28;
      well(g, tx, ty, tw, th);
      // type scales to the card: the content is ~9 lines of sz, so the card fills instead of leaving a gap
      var sz = Math.max(40, Math.min(cols === 2 ? 64 : 80, Math.floor((th - 2 * pad) / 9))), y = ty + pad + sz;
      for (var k = 0; k < 2; k++) {
        var t = k ? d.h : d.a, img = await loadImg(t.l), lx = tx + pad;
        if (img) { drawLogo(g, img, lx, y - sz * 0.6, sz * 1.2, sz * 1.2); lx += sz * 1.2 + 16; }
        g.font = sz + 'px ' + FONT; g.fillStyle = C.white;
        var nm = (k ? '@ ' : '') + (t.r ? '#' + t.r + ' ' : '') + t.n;
        g.fillText(fit(g, nm, tw - 2 * pad - sz * 1.4 - 140), lx, y);
        g.font = (sz * 0.7) + 'px ' + FONT; g.fillStyle = C.lilac; var rc = t.rec || '';
        g.fillText(rc, tx + tw - pad - g.measureText(rc).width, y);
        y += sz * 1.5;
      }
      // win probability bar: away share left, home right
      var bx = tx + pad, bw = tw - 2 * pad, bh = sz * 0.9, pa = 1 - d.p;
      g.fillStyle = C.lilac; g.fillRect(bx, y - bh / 2, bw * pa, bh);
      g.fillStyle = C.teal; g.fillRect(bx + bw * pa, y - bh / 2, bw * d.p, bh);
      g.font = (sz * 0.65) + 'px ' + FONT; g.fillStyle = C.dark;
      var pp = pct100([pa, d.p]); g.fillText(pp[0] + '%', bx + 10, y); var ph = pp[1] + '%'; g.fillText(ph, bx + bw - 10 - g.measureText(ph).width, y);
      y += sz * 1.3;
      if (d.k) { g.font = Math.round(sz * 0.7) + 'px ' + FONT; g.fillStyle = C.lilac; g.fillText(fit(g, d.k, bw), bx, y); y += sz * 1.0; }
      g.font = Math.round(sz * 0.78) + 'px ' + FONT; g.fillStyle = C.teal;
      g.fillText(fit(g, 'model ' + d.m + (d.line ? ' · market ' + d.line : ''), bw), bx, y);
      y += sz * 1.1;
      // each side's best prospect
      g.font = Math.round(sz * 0.75) + 'px ' + FONT;
      var logos = [await loadImg(d.a.l), await loadImg(d.h.l)];
      [d.ta, d.th].forEach(function (p, s) {
        if (!p || !p.name || y > ty + th - pad) return;
        var px = bx, ls = sz * 0.75;
        if (logos[s]) { drawLogo(g, logos[s], px, y - ls / 2, ls, ls); px += ls + 12; }
        var cw = chip(g, px, y, String(p.fv), Math.round(sz * 0.75), p.fv);
        g.font = Math.round(sz * 0.75) + 'px ' + FONT; g.fillStyle = C.white;
        g.fillText(fit(g, p.name + ' · ' + p.pos, bw - cw - (px - bx) - 20), px + cw + 16, y);
        y += sz * 1.15;
      });
    }
    return F.canvas;
  }

  // ---- one game (cfbgames.html / nflgames.html data-gfx-one): both sides, kickoff, win probability, the model against the market ----
  async function buildGame(win, btn) {
    var card = btn.closest('[data-gfx-one]'); if (!card) return null;
    var d = unent(JSON.parse(card.getAttribute('data-gfx-one')));
    // a window that covers several days (soccer: "sun nov 29, mon nov 30, ...") stamps the card with the game's own day
    var gst = win.getAttribute('data-gfx-date') || d.date; if (d.date && String(gst).split(',').length > 1) gst = d.date;
    var F = await frame(2160, 2700, d.lg + ' :: ' + d.a.n + ' at ' + d.h.n, gst, tabLink(win));
    var g = F.g, x = F.x, y = F.y, w = F.w, gap = 24, pad = 40, mid = x + w / 2;
    // the tiles sort into three: the projected score (its own strip), what each side has (goalies, quarterbacks, Elo, moneyline: a row
    // with a value a side) and the game's own numbers (spread, total ...: two to a row). Soccer lists the home side first
    var soc = d.pD != null, score = null, pairs = [], tiles = [];
    (d.tiles || []).forEach(function (t) {
      var v = String(t.v), m = v.split(/, | vs /), two = m.length === 2 ? m : null;
      if (t.l === 'PROJECTED SCORE' && two) {
        score = two.map(function (q) { return q.replace(/^.*\s(?=[\d.]+$)/, ''); }); if (soc) score.reverse();
        var ml = /^most likely (\S+) \((.*)\)$/.exec(t.s || ''); if (ml) tiles.push({ l: 'MOST LIKELY SCORE', v: ml[1], s: ml[2] });
      } else if (/^HOME \/ DRAW/.test(t.l)) {   // the three chances are on the bar: the tile keeps the prices
        var od = /^(.*?)\s([+−-]\d.*)$/.exec(t.s || ''); if (od) tiles.unshift({ l: od[1].toUpperCase() + ' · ' + t.l, v: od[2], s: '' });
      } else if (two && !/ to /.test(v)) {
        var vals = two.map(function (q) { var e = /^\D.*\s([+−-]?[\d.,]+)$/.exec(q); return e ? e[1] : q; });
        pairs.push({ l: t.l, v: vals, s: / at |shrunk/.test(t.s || '') ? '' : t.s || '' });
      } else tiles.push({ l: t.l, v: v, s: String(t.s || '').replace(/, win \d+%$/, '') });
    });
    var th = 760, half = (w - gap) / 2, logos = [await loadImg(d.a.l), await loadImg(d.h.l)];
    var ctr = function (t, cx, cy) { g.fillText(t, cx - g.measureText(t).width / 2, cy); };
    // the two sides: logo, name, ARK rank and record; "at" between
    [d.a, d.h].forEach(function (t, k) {
      var tx = x + k * (half + gap), cx = tx + half / 2, ls = 440, ns = 104;
      well(g, tx, y, half, th);
      if (logos[k]) drawLogo(g, logos[k], cx - ls / 2, y + 44, ls, ls);
      g.font = ns + 'px ' + FONT; while (ns > 64 && g.measureText(t.n).width > half - 2 * pad) { ns -= 4; g.font = ns + 'px ' + FONT; }
      g.fillStyle = C.white; ctr(fit(g, t.n, half - 2 * pad), cx, y + 566);
      g.font = '56px ' + FONT;
      var rk = t.r ? 'ARK #' + t.r : 'unranked', rc = t.rec ? '  ' + t.rec : '', rw = g.measureText(rk).width, all = rw + g.measureText(rc).width;
      g.fillStyle = C.teal; g.fillText(rk, cx - all / 2, y + 672); g.fillStyle = C.lilac; g.fillText(rc, cx - all / 2 + rw, y + 672);
    });
    g.font = '56px ' + FONT; var aw = g.measureText('at').width + 32;
    g.fillStyle = C.title; g.fillRect(mid - aw / 2, y + 264 - 44, aw, 88); g.fillStyle = C.white; ctr('at', mid, y + 264);
    y += th + gap;
    // the projected score under each side, the kickoff between
    var sh = score ? 320 : 120, pd = d.pD || 0, pa = d.pA != null ? d.pA : 1 - d.p, fav = d.p >= pa ? 'h' : 'a', sc = score && score.map(Number);
    well(g, x, y, w, sh);
    if (score) {
      score.forEach(function (v, k) {
        g.font = '208px ' + FONT; g.fillStyle = sc[k] > sc[1 - k] || (sc[k] === sc[1 - k] && fav === (k ? 'h' : 'a')) ? C.teal : C.lilac;
        ctr(v, x + half / 2 + k * (half + gap) + (k ? 90 : -90), y + sh / 2 + 6);
      });
      g.font = '44px ' + FONT; g.fillStyle = C.lilac; ctr('PROJECTED SCORE', mid, y + 74);
    }
    g.fillStyle = C.white; var kp = String(d.k || '').split(' · '), ky = score ? y + 158 : y + sh / 2;
    g.font = '60px ' + FONT;
    if (score) kp.slice(0, 3).forEach(function (q, i) { g.font = (i ? 48 : 60) + 'px ' + FONT; g.fillStyle = i ? C.lilac : C.white; ctr(fit(g, q, 560), mid, ky + i * 62); }); else ctr(fit(g, d.k || '', w - 2 * pad), mid, ky);
    y += sh + 40;
    // win probability: the two chances big over the bar (the favorite's teal), the bar in 50 pixel blocks of 2 points each. Soccer's
    // draw sits between the two in iris
    var bh = 84, P3 = pct100(pd ? [pa, pd, d.p] : [pa, d.p]), pt = pd ? P3 : [P3[0], 0, P3[1]];
    g.font = '44px ' + FONT; g.fillStyle = C.lilac; ctr(pd ? 'WIN / DRAW / WIN' : 'WIN PROBABILITY', mid, y + 34);
    g.font = '148px ' + FONT;
    g.fillStyle = fav === 'a' ? C.teal : C.lilac; g.fillText(pt[0] + '%', x, y + 74);
    g.fillStyle = fav === 'h' ? C.teal : C.lilac; g.fillText(pt[2] + '%', x + w - g.measureText(pt[2] + '%').width, y + 74);
    if (pd) { g.font = '72px ' + FONT; g.fillStyle = C.white; ctr('draw ' + pt[1] + '%', mid, y + 112); }
    y += 164;
    var NB = 50, bg = 6, bw1 = (w - (NB - 1) * bg) / NB, na = Math.round(pt[0] / 2), nd = Math.round(pt[1] / 2);
    for (var bi = 0; bi < NB; bi++) { g.fillStyle = bi < na ? (fav === 'a' ? C.teal : C.lilac) : bi < na + nd ? C.title : (fav === 'h' ? C.teal : C.lilac); g.fillRect(Math.round(x + bi * (bw1 + bg)), y, Math.ceil(bw1), bh); }
    g.fillStyle = 'rgba(0,0,0,0.35)'; g.fillRect(x, y + bh - 6, w, 6);
    y += bh + 40;
    var tagH = d.pick ? 120 : 0, bottom = F.y + F.h - (tagH ? tagH + gap : 0);
    // what is left of the card: the game's own numbers two to a row (an odd last one takes the row), then a row a pair
    var tr = Math.ceil(tiles.length / 2), rn = tr + pairs.length || 1, tH = (bottom - y - (rn - 1) * gap) / rn, tk = Math.min(1.5, tH / 285);
    var ls2 = Math.round(40 * tk), ss = Math.round(42 * tk), vs0 = Math.round(84 * tk);
    tiles.forEach(function (t, i) {
      var tx = x + (i % 2) * (half + gap), ty = y + Math.floor(i / 2) * (tH + gap), wide = tiles.length % 2 && i === tiles.length - 1, tw2 = wide ? w : half, r0 = i - i % 2;
      well(g, tx, ty, tw2, tH);
      var note = (tiles[r0] && tiles[r0].s) || (tiles[r0 + 1] && tiles[r0 + 1].s), blk = ls2 * 1.75 + vs0 + (note ? ss * 1.6 : 0), by0 = ty + (tH - blk) / 2, vs = vs0;
      g.font = ls2 + 'px ' + FONT; g.fillStyle = C.lilac; ctr(fit(g, t.l, tw2 - 2 * pad), tx + tw2 / 2, by0 + ls2 / 2);
      g.font = vs + 'px ' + FONT; while (g.measureText(t.v).width > tw2 - 2 * pad && vs > 40) { vs -= 4; g.font = vs + 'px ' + FONT; }   // long values step down before they clip
      g.fillStyle = C.white; ctr(fit(g, t.v, tw2 - 2 * pad), tx + tw2 / 2, by0 + 1.75 * ls2 + vs0 / 2);
      if (t.s) { g.font = ss + 'px ' + FONT; g.fillStyle = C.teal; ctr(fit(g, t.s, tw2 - 2 * pad), tx + tw2 / 2, by0 + 1.75 * ls2 + vs0 + ss); }
    });
    y += tr * (tH + gap);
    pairs.forEach(function (t, i) {
      var ty = y + i * (tH + gap), cy = ty + tH / 2, nums = t.v.map(function (v) { return /^[\d.,]+$/.test(v) ? parseFloat(v.replace(/,/g, '')) : null; }), num = nums[0] != null && nums[1] != null;
      well(g, x, ty, w, tH);
      g.font = ls2 + 'px ' + FONT; var lw = g.measureText(t.l).width, ly = cy + (t.s ? -ls2 * 0.7 : 0);
      if (t.s) lw = Math.max(lw, (g.font = ss * 0.9 + 'px ' + FONT, g.measureText(t.s).width));
      g.fillStyle = C.dark; g.fillRect(mid - lw / 2 - 32, ty + 6, lw + 64, tH - 12);
      g.font = ls2 + 'px ' + FONT; g.fillStyle = C.lilac; ctr(t.l, mid, ly);
      if (t.s) { g.font = ss * 0.9 + 'px ' + FONT; g.fillStyle = C.teal; ctr(t.s, mid, cy + ss * 0.8); }
      var room = (w - lw - 64) / 2 - 2 * pad, vs = vs0;
      g.font = vs + 'px ' + FONT; while (vs > 40 && Math.max(g.measureText(t.v[0]).width, g.measureText(t.v[1]).width) > room) { vs -= 4; g.font = vs + 'px ' + FONT; }
      t.v.forEach(function (v, k) { v = fit(g, v, room); g.fillStyle = num && nums[k] > nums[1 - k] ? C.teal : C.white; ctr(v, k ? x + w - pad - room / 2 : x + pad + room / 2, cy); });
    });
    if (d.pick) {
      var py = bottom + gap;
      g.fillStyle = C.teal; g.fillRect(x, py, w, tagH);
      g.fillStyle = 'rgba(0,0,0,0.35)'; g.fillRect(x, py + tagH - 6, w, 6);
      g.font = '56px ' + FONT; g.fillStyle = C.dark;
      ctr(fit(g, d.pick, w - 2 * pad), mid, py + tagH / 2 - 2);
    }
    return F.canvas;
  }

  // ---- a method sheet (cfbmock.html, data/cfb_mock_method.json): numbered sections of formula lines ----
  async function buildMethod(win, btn) {
    var d = JSON.parse(btn.getAttribute('data-gfx-method') || '{}'), secs = d.sections || [];
    if (!secs.length) return null;
    var F = await frame(2160, 2700, d.title || 'method', win.getAttribute('data-gfx-date'));
    var g = F.g, pad = 36, gap = 20;
    var nLines = secs.reduce(function (a, s) { return a + s.l.length; }, 0);
    // one size for every line: the largest that fits the height and the longest line
    var longest = secs.reduce(function (a, s) { return s.l.concat([s.h]).reduce(function (b, t) { return t.length > b.length ? t : b; }, a); }, '');
    var sz = 48;
    for (; sz > 28; sz -= 2) {
      g.font = sz + 'px ' + FONT;
      var h = secs.length * (2 * pad + sz * 1.5) + nLines * sz * 1.45 + (secs.length - 1) * gap;
      if (h <= F.h && g.measureText(longest).width <= F.w - 2 * pad - sz) break;
    }
    // more lines than the card holds at the smallest size: the card grows, nothing runs over its box
    g.font = sz + 'px ' + FONT; h = secs.length * (2 * pad + sz * 1.5) + nLines * sz * 1.45 + (secs.length - 1) * gap;
    if (h > F.h) { F = await frame(2160, Math.ceil(2700 + h - F.h), d.title || 'method', win.getAttribute('data-gfx-date')); g = F.g; g.font = sz + 'px ' + FONT; }
    var lh = sz * 1.45, y = F.y, spare = (F.h - (secs.length * (2 * pad + sz * 1.5) + nLines * lh + (secs.length - 1) * gap)) / secs.length;
    secs.forEach(function (s) {
      var bh = 2 * pad + sz * 1.5 + s.l.length * lh + spare;
      well(g, F.x, y, F.w, bh);
      g.font = Math.round(sz * 0.85) + 'px ' + FONT; g.fillStyle = C.lilac;
      g.fillText(s.h, F.x + pad, y + pad + sz * 0.5);
      g.font = sz + 'px ' + FONT;
      s.l.forEach(function (t, i) {
        g.fillStyle = /=/.test(t) ? C.teal : C.white;       // formulas teal, conditions and lists white
        g.fillText(fit(g, t, F.w - 2 * pad - sz), F.x + pad + sz, y + pad + sz * 1.5 + lh * (i + 0.5) + spare / 2);
      });
      y += bh + gap;
    });
    return F.canvas;
  }

  // ---- ARK Top 25 (cfbrank.html): two columns of ranks, each team's score as a bar against #1 ----
  // ---- class rankings (CFB, CBB): rows carry data-cr {s, n, a6, a5, a4, avg, te, dp, top: [[name, pos, fv, ark]]}.
  // One row per school: rank, logo, name and its numbers on the first line, its three best commits on the second.
  async function buildClassRank(win, btn) {
    var all = [].slice.call(win.querySelectorAll('tbody tr[data-cr]')).filter(function (r) { return !r.hidden; });
    var rows = all.slice(0, 15); if (!rows.length) return null;
    var base = txt(win.querySelector('.win__title-text')).replace(/_$/, '').split('::')[0].trim(), yr = rows[0].getAttribute('data-yr');
    var conf = win.querySelector('[data-tf-bar] select'), cv = conf && conf.value ? ' :: ' + conf.options[conf.selectedIndex].text : '';
    var F = await frame(2160, 2700, (yr ? yr + ' ' : '') + base + cv, win.getAttribute('data-gfx-date'), tabLink(win));
    var g = F.g, D = rows.map(function (r) { return JSON.parse(r.getAttribute('data-cr')); });
    var logos = await Promise.all(rows.map(function (r) { var im = r.querySelector('img.cfb__logo'); return loadImg(im && im.getAttribute('src')); }));
    var clsT = win.querySelector('table[data-cls-src]'), avgH = (clsT && /cbb/.test(clsT.getAttribute('data-cls-src'))) || /(^|\s)Avg FV(\s|$)/.test(Array.prototype.map.call(win.querySelectorAll('thead th'), txt).join('  ')) ? 'AVG FV' : 'AVG xFV', scH = (txt(win.querySelector('thead th:nth-child(4)')) || 'CLASS').toUpperCase();   // CBB recruits are graded on FV, CFB on xFV
    // columns right to left: [header, width, value, colour, star header]
    var cols = [
      [scH, 185, function (d) { return d.s.toFixed(1); }, C.teal, 0, 1],
      ['DEPTH', 130, function (d) { return d.dp ? '#' + d.dp : '–'; }, C.white],
      ['TOP END', 145, function (d) { return d.te ? '#' + d.te : '–'; }, C.white],
      [avgH, 145, function (d) { return d.avg != null ? d.avg.toFixed(1) : '–'; }, C.white],
      ['0-2.5', 120, function (d) { return String(d.al || 0); }, C.white, 1],
      ['3-4', 100, function (d) { return String(d.am || 0); }, C.white, 1],
      ['4.5-5', 115, function (d) { return String(d.ah || 0); }, C.white, 1],
      ['5', 100, function (d) { return String(d.a6); }, PT[1], 2],
      ['SIGNED', 140, function (d) { return String(d.sg || 0); }, C.white, 0, 0, 1],   // commits who have signed, with the board's filled box
      ['COMMITS', 150, function (d) { return String(d.n); }, C.white]
    ];
    var hh = 60, gap = 10, n = rows.length, rh = Math.min(190, Math.floor((F.h - hh - (n - 1) * gap) / n)), pad = 14;
    var right = F.x + F.w - pad - 6;
    // header strip: each header centred over its column
    g.font = '30px ' + FONT; g.fillStyle = C.lilac;
    var hx = right + 6;
    cols.forEach(function (c) {
      var hy = F.y + hh / 2 - 4, mid = hx - c[1] / 2;
      if (c[4]) {   // 5 [star] +  in pixels, no glyph
        var tw = g.measureText(c[0]).width, sw = 21 + 6, pw = c[4] === 2 ? g.measureText('+').width + 2 : 0, x0 = Math.round(mid - (tw + sw + pw) / 2);
        g.fillStyle = c[4] === 2 ? PT[1] : C.lilac; g.fillText(c[0], x0, hy); pxStar(g, x0 + tw + 4, hy - 12, 21, 1, PLAT);
        if (pw) g.fillText('+', x0 + tw + sw, hy);
        g.fillStyle = C.lilac;
      } else g.fillText(c[0], Math.round(mid - g.measureText(c[0]).width / 2), hy);
      hx -= c[1];
    });
    var numsLeft = hx;
    rows.forEach(function (r, i) {
      var d = D[i], y = F.y + hh + i * (rh + gap);
      well(g, F.x, y, F.w, rh);
      var l1 = y + Math.round(rh * 0.33), l2 = y + Math.round(rh * 0.76), sz = Math.min(56, Math.round(rh * 0.36));
      g.font = Math.round(sz * 1.25) + 'px ' + FONT; g.fillStyle = C.teal;
      var rk = txt(r.cells[0]), rkw = Math.round(sz * 1.9); g.fillText(rk, F.x + pad + (rkw - g.measureText(rk).width) / 2, y + rh / 2);
      var x = F.x + pad + rkw + 10, ls = rh - 2 * pad;
      if (logos[i]) drawLogo(g, logos[i], x, y + pad, ls, ls);
      x += ls + 22;
      // numbers, right-aligned under their headers
      // each number in its own cell: counts, grades and ranks tinted apart, the class score framed in teal
      var nx = right + 6, ct = y + 8, ch = Math.round(rh * 0.5);
      cols.forEach(function (c, k) {
        var t = c[2](d), cx0 = nx - c[1] + 4, cw0 = c[1] - 8;
        g.fillStyle = c[5] ? C.dark : c[4] ? 'rgba(36,26,58,0.75)' : 'rgba(200,199,255,0.10)'; g.fillRect(cx0, ct, cw0, ch);
        if (c[5]) { g.fillStyle = C.teal; g.fillRect(cx0, ct + ch - 4, cw0, 4); }
        g.font = Math.round(sz * (c[5] ? 1.05 : 0.9)) + 'px ' + FONT;
        g.fillStyle = ((c[4] || c[6]) && t === '0') ? 'rgba(200,199,255,0.4)' : c[3];
        var mk = c[6] && t !== '0' ? 9 * Math.max(2, Math.round(sz * 0.5 / 9)) : 0, mg = mk ? Math.round(mk * 0.35) : 0, tx0 = Math.round(nx - c[1] / 2 - (g.measureText(t).width + mg + mk) / 2);
        g.fillText(t, tx0, ct + ch / 2 + 2);
        if (mk) stMark(g, 'sg', tx0 + g.measureText(t).width + mg, ct + ch / 2, mk);
        nx -= c[1];
      });
      g.font = sz + 'px ' + FONT; g.fillStyle = C.white;
      g.fillText(fit(g, txt(r.querySelector('.cfb__team')) || txt(r.cells[1]), numsLeft - 24 - x), x, l1);
      // the three best commits: ARK stars, name, position, FV
      var top = (d.top || []).slice(0, 3).map(function (t) { return Array.isArray(t) ? t : [t.name, t.pos, t.fv != null ? t.fv : t.xfv, t.ark]; }), tw3 = (right - x) / 3, fs = Math.max(26, Math.min(36, Math.round(rh * 0.23))), ss = Math.max(14, Math.floor(fs * 0.62 / 7) * 7), sg = 3;
      top.forEach(function (t, k) {
        var tx = Math.round(x + k * tw3), a = t[3] || 0, five = Math.min(a, 5), col = a > 5 ? PT[1] : PLAT;
        var sx = tx + 5 * (ss + sg) + 2, sy0 = Math.round(l2 - ss / 2);
        if (a > 5) {   // 5-star+: the platinum sheen, moving in the preview (still frame = phase 0)
          var uu = Math.max(2, Math.floor(ss / 7)), bx = tx - uu, by = sy0 - 2 * uu, bw = 5 * (ss + sg) + Math.round(ss * 0.8) + uu, bh = ss + 4 * uu;
          plusStars(g, tx, sy0, ss, 0, sg);
          (g.canvas._anim = g.canvas._anim || []).push(function (ph) { g.fillStyle = C.well; g.fillRect(bx, by, bw, bh); plusStars(g, tx, sy0, ss, ph, sg); });
        } else for (var q = 0; q < 5; q++) pxStar(g, tx + q * (ss + sg), sy0, ss, five - q >= 1 ? 1 : five - q > 0 ? 0.5 : 0, col);
        g.font = fs + 'px ' + FONT;
        sx += g.measureText('+').width + 6;
        var fv = String(Math.round(t[2])), fw = g.measureText(fv).width, pos = t[1] || '', pw = pos ? g.measureText(pos).width + 12 : 0;
        var room = tx + tw3 - 28 - sx - fw - pw - 12, nm = fit(g, t[0], room);
        g.fillStyle = C.white; g.fillText(nm, sx, l2); sx += g.measureText(nm).width + 12;
        if (pos) { g.fillStyle = C.lilac; g.fillText(pos, sx, l2); sx += pw; }
        g.fillStyle = C.teal; g.fillText(fv, sx, l2);
      });
    });
    return F.canvas;
  }

  // ---- one school's recruiting class (16:9): the class numbers and position groups on the left, every commit on the
  // right with his photo (initials when there is none), ARK stars, FV, Y1 FV, industry stars, the star gap and xNIL.
  // Data: static/data/classes/<sport>.json (scripts/class_cards.py), opened from the class rankings dropdown. ----
  function initials(n) { var w = String(n).replace(/[.']/g, '').split(/\s+/).filter(function (x) { return x && !/^(jr|sr|ii|iii|iv|v)$/i.test(x); }); return ((w[0] || '?')[0] + (w.length > 1 ? w[w.length - 1][0] : '')).toUpperCase(); }
  function faceBox(g, img, x, y, w, h, name) {
    g.fillStyle = C.dark; g.fillRect(x, y, w, h);
    if (img) {
      var s = Math.max(w / img.width, h / img.height), sw = w / s, sh = h / s, sm = g.imageSmoothingEnabled;
      g.imageSmoothingEnabled = true; g.imageSmoothingQuality = 'high';
      g.drawImage(img, (img.width - sw) / 2, 0, sw, sh, x, y, w, h); g.imageSmoothingEnabled = sm;
    } else {
      g.save(); g.font = Math.round(Math.min(w * 0.46, h * 0.5)) + 'px ' + FONT; g.textAlign = 'center'; g.fillStyle = C.lilac; g.fillText(initials(name), x + w / 2, y + h / 2 + 2); g.restore();
    }
    var t = Math.max(2, Math.round(Math.min(w, h) / 28));
    g.fillStyle = C.light; g.fillRect(x, y, w, t); g.fillRect(x, y, t, h); g.fillStyle = '#16102a'; g.fillRect(x, y + h - t, w, t); g.fillRect(x + w - t, y, t, h);
  }
  function on3Photo(path, px) { return path ? loadPhoto('https://on3static.com/cdn-cgi/image/height=' + px + ',width=' + px + ',quality=85,fit=cover,gravity=top,format=auto/' + path) : Promise.resolve(null); }
  // ARK stars in a cell of its own colour (cell = [x, y, w, h, fill]): a 5-star+ repaints its cell each step of the preview
  function arkStars(g, a, x, cy, ss, sg, cell) {
    var sy = Math.round(cy - ss / 2);
    if (a > 5) {
      plusStars(g, x, sy, ss, 0, sg);
      (g.canvas._anim = g.canvas._anim || []).push(function (ph) { cell.fills.forEach(function (f) { g.fillStyle = f; g.fillRect(cell.x, cell.y, cell.w, cell.h); }); plusStars(g, x, sy, ss, ph, sg); });
    } else for (var q = 0; q < 5; q++) pxStar(g, x + q * (ss + sg), sy, ss, a - q >= 1 ? 1 : a - q > 0 ? 0.5 : 0, PLAT);
  }
  var TINT = { ark: 'rgba(127,255,212,0.09)', ind: 'rgba(200,199,255,0.12)', nil: 'rgba(36,26,58,0.75)' };
  async function buildClassCard(win, btn) {
    var det = btn.closest('tr[class*="__detail"]'), tr = det && det.previousElementSibling, table = btn.closest('table[data-cls-src]'); if (!tr || !table) return null;
    var src = table.getAttribute('data-cls-src'), yr = tr.getAttribute('data-yr'), team = txt(tr.querySelector('.cfb__team span') || tr.cells[1]);
    var data = await (window.__arkClassData ? window.__arkClassData(src) : fetch(src).then(function (r) { return r.json(); }));
    var Y = (data.y || {})[yr], d = Y && Y.t[team]; if (!d) return null;
    var F = await frame(2400, 1350, yr + ' ' + team + ' class', win.getAttribute('data-gfx-date'), tabLink(win));
    var g = F.g, R = d.r.slice(0, 32), n = R.length;
    // the pipeline: leads, visits and offers (every card shows what it has of the three)
    var LD = (d.ld || []).slice(), VS = (d.v || []).slice(), OF = (d.of || []).slice(), pipe = LD.length || VS.length || OF.length;
    var pipeLeft = pipe && n > 8, pipeRight = pipe && n && n <= 8, pipeWide = !n, tiles = n && n <= 4 && !pipe;
    F.canvas._name = (yr + '-' + team).normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase().replace(/[^a-z0-9]+/g, '-').replace(/^-|-$/g, '');
    var lim = tr.querySelector('img.cfb__logo'), logo = await loadImg(lim && lim.getAttribute('src'));
    var photos = await Promise.all(R.map(function (r) { return on3Photo(r.i, tiles ? 640 : n <= 8 ? 320 : 160); }));
    var flogo = await Promise.all(R.map(function (r) { return r.fl && r.fl[1] ? loadImg(r.fl[1]) : null; }));   // the school he flipped from
    // FLIP tag, old school's logo, then its name when there is room; returns the width drawn
    function flipTag(i, x, yc, sz, room, named) {
      var fl = R[i].fl; if (!fl) return 0;
      g.font = sz + 'px ' + FONT; var tw0 = g.measureText('FLIP').width, tp = Math.round(sz * 0.3), th0 = Math.round(sz * 1.25), w0 = tw0 + 2 * tp;
      g.fillStyle = C.down; g.fillRect(x, Math.round(yc - th0 / 2), w0, th0); g.fillStyle = C.dark; g.fillText('FLIP', x + tp, yc + 1);
      var lx2 = x + w0 + Math.round(sz * 0.35), lz = Math.round(sz * 1.5);
      if (flogo[i]) { drawLogo(g, flogo[i], lx2, Math.round(yc - lz / 2), lz, lz); lx2 += lz + Math.round(sz * 0.3); }
      if (named || !flogo[i]) { var nm = fit(g, fl[0], Math.max(0, x + room - lx2)); g.fillStyle = C.down; g.fillText(nm, lx2, yc + 1); lx2 += g.measureText(nm).width; }
      return lx2 - x;
    }
    var scH = (txt(win.querySelector('thead th:nth-child(4)')) || 'CLASS').toUpperCase();
    var LW = 600, pad = 20, X = F.x, Y0 = F.y, HH = F.h, bot = Y0 + HH - pad, PW = 640, PX = F.x + F.w - PW;

    // ---- left: school, rank / score / xNIL, ARK star buckets, the class numbers, position groups, leads, visits ----
    well(g, X, Y0, LW, HH);
    var cw = LW - 2 * pad, lx = X + pad, ls = 120, nx = lx + ls + 20, nw = LW - pad - (nx - X);
    if (logo) drawLogo(g, logo, lx, Y0 + pad, ls, ls);
    g.font = '52px ' + FONT; g.fillStyle = C.white;
    var nl = wrap(g, team, nw).slice(0, 2), ny = Y0 + pad + (nl.length > 1 ? 28 : 44);
    nl.forEach(function (t, i) { g.fillText(fit(g, t, nw), nx, ny + i * 52); });
    g.font = '28px ' + FONT; g.fillStyle = C.lilac; g.fillText(fit(g, [d.conf, yr].filter(Boolean).join(' · '), nw), nx, ny + nl.length * 52 - 2);
    var y = Y0 + pad + ls + 16, pw = (cw - 20) / 3, ph = 112;
    // a class with no commits anywhere ranks no one: a dash, not #1 of every school
    var anyC = Object.keys(Y.t).some(function (k) { return Y.t[k].n; });
    [['RANK', anyC ? '#' + d.rk : '–', 'of ' + Y.of, 1], [scH, d.s.toFixed(1), '', 1], ['xNIL', d.x ? money(d.x) : '–', '', 0]].forEach(function (p, i) {
      var px = lx + i * (pw + 10);
      g.fillStyle = p[3] ? C.dark : TINT.nil; g.fillRect(px, y, pw, ph); if (p[3]) { g.fillStyle = C.teal; g.fillRect(px, y + ph - 6, pw, 6); }
      g.font = '24px ' + FONT; g.fillStyle = C.lilac; g.fillText(p[0], px + 14, y + 22);
      if (p[2]) g.fillText(p[2], px + pw - 14 - g.measureText(p[2]).width, y + 22);
      var vs = 66; g.font = vs + 'px ' + FONT; while (vs > 30 && g.measureText(p[1]).width > pw - 28) { vs -= 2; g.font = vs + 'px ' + FONT; }
      g.fillStyle = p[3] ? C.teal : C.white; g.fillText(p[1], px + 14, y + 22 + (ph - 28) / 2 + 4);
    });
    y += ph + 12;
    // ARK star buckets, then the class's counts and ranks: [value, label, label colour, star mode (1 star, 2 star +), value colour]
    var tw = (cw - 3 * 8) / 4, th = 84;
    function tileRow(T, ty) {
      T.forEach(function (t, i) {
        var tx = lx + i * (tw + 8), mid = tx + tw / 2;
        g.fillStyle = t[3] ? TINT.ark : 'rgba(200,199,255,0.10)'; g.fillRect(tx, ty, tw, th);
        g.font = '42px ' + FONT; g.fillStyle = t[3] && t[0] === '0' ? 'rgba(200,199,255,0.4)' : (t[4] || C.white); g.fillText(t[0], Math.round(mid - g.measureText(t[0]).width / 2), ty + 32);
        g.font = '22px ' + FONT; g.fillStyle = t[2];
        if (t[3]) {   // label + a pixel star (+ for 5-star+)
          var w0 = g.measureText(t[1]).width, sw = 19 + 3, pwd = t[3] === 2 ? g.measureText('+').width + 2 : 0, x0 = Math.round(mid - (w0 + sw + pwd) / 2);
          g.fillText(t[1], x0, ty + 66); pxStar(g, x0 + w0 + 3, ty + 66 - 10, 19, 1, t[3] === 2 ? PT[1] : PLAT); if (pwd) g.fillText('+', x0 + w0 + sw + 1, ty + 66);
        } else g.fillText(t[1], Math.round(mid - g.measureText(t[1]).width / 2), ty + 66);
      });
    }
    tileRow([[String(d.a6 || 0), '5', PT[1], 2, PT[1]], [String(d.ah || 0), '4.5-5', C.lilac, 1], [String(d.am || 0), '3-4', C.lilac, 1], [String(d.al || 0), '0-2.5', C.lilac, 1]], y);
    y += th + 8;
    tileRow([[String(d.n), 'COMMITS', C.lilac], [d.avg != null ? d.avg.toFixed(1) : '–', /cbb/.test(src) || data.basis === 'fv' ? 'AVG FV' : 'AVG xFV', C.lilac], [d.te ? '#' + d.te : '–', 'TOP END', C.lilac], [d.dp ? '#' + d.dp : '–', 'DEPTH', C.lilac]], y);
    y += th + 16;
    // position groups: commits, FV points as a bar against the class's biggest group, mean FV (two columns when leads or visits need the room)
    var G = d.g || [], top = Math.max.apply(null, G.map(function (q) { return q[2]; }).concat([1])), gcols = pipeLeft && G.length > 4 ? 2 : 1;
    var grow = Math.ceil(G.length / gcols), gw = (cw - (gcols - 1) * 20) / gcols;
    var gh = gcols > 1 ? 30 : Math.max(24, Math.min(46, Math.floor((pipeLeft ? 260 : bot - y - 34) / Math.max(1, grow)))), gf = Math.min(30, gh - 6);
    for (var c0 = 0; c0 < (G.length ? gcols : 0); c0++) {
      var gx = lx + c0 * (gw + 20), c1 = gx + Math.round(gw * 0.2), bx0 = gx + Math.round(gw * 0.36), bw0 = Math.round(gw * 0.42);
      g.font = '22px ' + FONT; g.fillStyle = C.lilac; g.fillText('POS', gx, y + 12); g.fillText('N', c1 + 26 - g.measureText('N').width, y + 12);
      g.fillText('FV PTS', bx0, y + 12); g.fillText('AVG', gx + gw - g.measureText('AVG').width, y + 12);
    }
    y += 28;
    G.forEach(function (q, i) {
      var c0 = Math.floor(i / grow), r0 = i % grow, gx = lx + c0 * (gw + 20), c1 = gx + Math.round(gw * 0.2), bx0 = gx + Math.round(gw * 0.36), bw0 = Math.round(gw * 0.42), gy = y + r0 * gh + gh / 2;
      if (r0 % 2 === 0) { g.fillStyle = 'rgba(36,26,58,0.45)'; g.fillRect(gx - 6, y + r0 * gh, gw + 12, gh); }
      g.font = gf + 'px ' + FONT; g.fillStyle = C.teal; g.fillText(q[0], gx, gy);
      g.fillStyle = C.white; var ct = String(q[1]); g.fillText(ct, c1 + 26 - g.measureText(ct).width, gy);
      var bh = Math.max(8, Math.round(gh * 0.36)), bl = Math.max(6, Math.round(bw0 * Math.max(0, q[2]) / top / 6) * 6);
      g.fillStyle = C.dark; g.fillRect(bx0, Math.round(gy - bh / 2), bw0, bh); g.fillStyle = C.teal; g.fillRect(bx0, Math.round(gy - bh / 2), Math.min(bw0, bl), bh);
      g.fillStyle = C.lilac; var av = q[3].toFixed(1); g.fillText(av, gx + gw - g.measureText(av).width, gy);
    });
    y += grow * gh + 18;
    // the pipeline: in the left panel under a big class, in a column of its own beside a small one, across the card when
    // there is no commit yet (a column a list)
    var MON = ['JAN', 'FEB', 'MAR', 'APR', 'MAY', 'JUN', 'JUL', 'AUG', 'SEP', 'OCT', 'NOV', 'DEC'], today = data.asof || '';
    var SEC = [['LEADS', LD, 'EXP · RPM · ARK LEAN'], ['VISITS', VS, 'OV official · UV unofficial'], ['OFFERS', OF, (d.on || OF.length) + (d.oc ? ' · ' + d.oc + ' committed elsewhere' : '')]].filter(function (q) { return q[1].length; });
    if (pipeLeft) await drawPipe(lx, y, cw, bot - y, SEC);
    else if (pipeRight) { well(g, PX, Y0, PW, HH); await drawPipe(PX + pad, Y0 + pad, PW - 2 * pad, HH - 2 * pad, SEC); }
    else if (pipeWide) {
      var WX = X + LW + 24, WW = F.w - LW - 24;
      if (!SEC.length) {
        well(g, WX, Y0, WW, HH); g.font = '64px ' + FONT; g.fillStyle = 'rgba(200,199,255,0.45)';
        var nt = 'NO COMMITS YET'; g.fillText(nt, Math.round(WX + (WW - g.measureText(nt).width) / 2), Y0 + HH / 2);
      }
      // a lone long list takes two columns
      if (SEC.length === 1 && SEC[0][1].length > 6) { var h2 = Math.ceil(SEC[0][1].length / 2); SEC = [[SEC[0][0], SEC[0][1].slice(0, h2), SEC[0][2]], [SEC[0][0], SEC[0][1].slice(h2), '']]; }
      var nc = SEC.length, sg = 24, sw0 = Math.floor((WW - (nc - 1) * sg) / Math.max(1, nc));
      for (var si = 0; si < nc; si++) { var sx0 = WX + si * (sw0 + sg); well(g, sx0, Y0, sw0, HH); await drawPipe(sx0 + pad, Y0 + pad, sw0 - 2 * pad, HH - 2 * pad, [SEC[si]]); }
    }
    // the sections share the rows they fit, the shorter lists first
    async function drawPipe(px, py, pw, ph, secs) {
      var one = pw < 600 && pipeLeft, lh = one ? 46 : secs.length === 1 ? 84 : 62, hh0 = 32, fitRows = Math.max(0, Math.floor((ph - secs.length * (hh0 + 10)) / lh));
      var want = secs.map(function (q) { return q[1].length; }), got = want.map(function () { return 0; }), left = fitRows;
      while (left > 0 && got.some(function (v, i) { return v < want[i]; })) { for (var q = 0; q < want.length && left > 0; q++) if (got[q] < want[q]) { got[q]++; left--; } }
      var rows = []; secs.forEach(function (q, i) { q[1].slice(0, got[i]).forEach(function (r) { rows.push([q[0], r]); }); });
      var imgs = await Promise.all(rows.map(function (x) { return on3Photo(x[1].i, lh > 70 ? 192 : 128); }));
      var lgs = await Promise.all(rows.map(function (x) { var r = x[1]; return r.c && r.c !== team && r.cl ? loadImg(r.cl) : null; }));
      // where he ended up, right-aligned at xr: this school's logo and the signed box (solid teal) or committed box (lilac outline), the other school's logo and an X, or a beige PENDING chip
      var MK = { n: ['##...##', '###.###', '.#####.', '..###..', '.#####.', '###.###', '##...##'] };
      function mark(m, x, cy, sz, col) { var u = Math.max(2, Math.round(sz / 7)), y0 = Math.round(cy - 3.5 * u); g.fillStyle = col; MK[m].forEach(function (ln, i) { for (var j = 0; j < 7; j++) if (ln[j] === '#') g.fillRect(x + j * u, y0 + i * u, u, u); }); return 7 * u; }
      function outcome(r, k, xr, cy, lz) {
        var u = Math.max(2, Math.round(lz * 0.55 / 7)), mw = 7 * u, gp = Math.round(lz * 0.2);
        if (!r.c) {
          g.save(); g.font = Math.round(lz * 0.6) + 'px ' + FONT; var t = 'PENDING', tw = g.measureText(t).width, cp = Math.round(lz * 0.22), cw0 = tw + 2 * cp, chh = Math.round(lz * 0.82);
          g.fillStyle = '#e6d5b0'; g.fillRect(xr - cw0, Math.round(cy - chh / 2), cw0, chh); g.fillStyle = C.dark; g.fillText(t, xr - cw0 + cp, cy + 1); g.restore();
          return cw0;
        }
        var here = r.c === team, lg = here ? logo : lgs[k], x = xr - (here ? 9 * u : mw);
        if (here) stMark(g, r.sg ? 'sg' : 'vb', x, cy, 9 * u); else mark('n', x, cy, mw, C.down); x -= gp;   // here: the signed box (filled) or the committed box (hollow)
        if (lg) { x -= lz; drawLogo(g, lg, x, Math.round(cy - lz / 2), lz, lz); }
        else { g.save(); g.font = Math.round(lz * 0.6) + 'px ' + FONT; var nm = fit(g, r.c, lz * 4); x -= g.measureText(nm).width; g.fillStyle = C.lilac; g.fillText(nm, x, cy + 1); g.restore(); }
        return xr - x;
      }
      function head(t, ry, right) {
        g.fillStyle = C.dark; g.fillRect(px, ry, pw, hh0 - 4);
        g.font = '22px ' + FONT; g.fillStyle = C.lilac; g.fillText(t, px + 10, ry + (hh0 - 4) / 2 + 1);
        if (right) { var rt = fit(g, right, pw - 30 - g.measureText(t).width); g.fillText(rt, px + pw - 10 - g.measureText(rt).width, ry + (hh0 - 4) / 2 + 1); }
      }
      // two lines a recruit: name and FV; position, ARK stars and the lead, the visit or where he is committed
      function row(kind, r, ry, k, i) {
        if (i % 2) { g.fillStyle = 'rgba(36,26,58,0.35)'; g.fillRect(px, ry, pw, lh); }
        if (one) {   // one line a recruit (under a big class): face, name, position, then the lead, the visit or his school, FV
          var fs1 = lh - 8, my = ry + lh / 2 + 1, x1 = px + fs1 + 12;
          faceBox(g, imgs[k], px + 4, ry + 4, fs1, fs1, r.n);
          g.font = '28px ' + FONT; var f1 = String(r.f), w1 = g.measureText(f1).width; g.fillStyle = C.teal; g.fillText(f1, px + pw - 8 - w1, my);
          var rt = px + pw - 8 - w1 - 14; rt -= outcome(r, k, rt, my, 28) + 12; g.font = '22px ' + FONT;
          if (kind === 'LEADS') { var t1 = r.r != null ? 'RPM ' + r.r + '%' : r.l != null ? 'ARK ' + r.l + '%' : r.e ? 'EXP ' + r.e[0] + '/' + r.e[1] : ''; g.fillStyle = C.lilac; rt -= g.measureText(t1).width; g.fillText(t1, rt, my); }
          else {
            if (kind === 'VISITS') { var t2 = MON[+r.d.slice(5, 7) - 1] + ' ' + (+r.d.slice(8, 10)) + ' ' + (r.k === 'o' ? 'OV' : 'UV'); g.fillStyle = r.d >= today ? C.teal : C.lilac; rt -= g.measureText(t2).width; g.fillText(t2, rt, my); }
          }
          g.font = '22px ' + FONT; var pp = r.p || '', pwd1 = pp ? g.measureText(pp).width + 10 : 0;
          g.font = '26px ' + FONT; var nm1 = fit(g, r.n, rt - 14 - pwd1 - x1), nw1 = g.measureText(nm1).width; g.fillStyle = C.white; g.fillText(nm1, x1, my);
          g.font = '22px ' + FONT; g.fillStyle = C.teal; g.fillText(pp, x1 + nw1 + 10, my);
          return;
        }
        var big = lh > 70, ps = lh - 10, tx = px + ps + 14, l1 = ry + Math.round(lh * 0.33), l2 = ry + lh - Math.round(lh * 0.29);
        faceBox(g, imgs[k], px + 4, ry + 5, ps, ps, r.n);
        g.font = (big ? 36 : 30) + 'px ' + FONT; var fv = String(r.f), fw = g.measureText(fv).width;
        g.fillStyle = C.teal; g.fillText(fv, px + pw - 8 - fw, ry + lh / 2 + 1);
        var ow = outcome(r, k, px + pw - 8 - fw - 18, ry + lh / 2 + 1, big ? 40 : 32) + 18;
        g.font = (big ? 30 : 26) + 'px ' + FONT; g.fillStyle = C.white; g.fillText(fit(g, r.n, px + pw - 8 - fw - 20 - ow - tx), tx, l1);
        g.font = (big ? 24 : 22) + 'px ' + FONT; g.fillStyle = C.teal; g.fillText(r.p || '', tx, l2);
        var sx = tx + (r.p ? g.measureText(r.p).width + 12 : 0), ss = big ? 17 : 14, sw = 5 * (ss + 2) + 12;
        arkStars(g, r.a || 0, sx, l2, ss, 2, { x: sx - 4, y: l2 - Math.round(ss * 0.8), w: sw + 2, h: Math.round(ss * 1.6), fills: i % 2 ? [C.well, 'rgba(36,26,58,0.35)'] : [C.well] });
        var rx = sx + sw + 8, rmax = px + pw - 8 - fw - 20 - ow;
        g.font = (big ? 24 : 22) + 'px ' + FONT;
        if (kind === 'LEADS') {
          var tags = [r.e ? 'EXP ' + r.e[0] + '/' + r.e[1] : null, r.r != null ? 'RPM ' + r.r + '%' : null, r.l != null ? 'ARK ' + r.l + '%' : null].filter(Boolean).join(' · ');
          g.fillStyle = C.lilac; g.fillText(fit(g, tags, rmax - rx), rx, l2);
          return;
        }
        if (kind === 'VISITS') {
          var up = r.d >= today, dd = MON[+r.d.slice(5, 7) - 1] + ' ' + (+r.d.slice(8, 10));
          g.fillStyle = up ? C.teal : C.lilac; g.fillText(dd, rx, l2); rx += g.measureText(dd).width + 12;
          g.fillStyle = r.k === 'o' ? C.white : C.lilac; g.fillText(r.k === 'o' ? 'OV' : 'UV', rx, l2);
        }
      }
      var yy = py, k = 0;
      secs.forEach(function (q, i) {
        if (!got[i]) return;
        head(q[0], yy, q[2]); yy += hh0;
        for (var j = 0; j < got[i]; j++, k++) row(q[0], q[1][j], yy + j * lh, k, j);
        yy += got[i] * lh + 10;
      });
    }
    if (!n) return F.canvas;

    // ---- right: the commits ----
    var RX = X + LW + 24, RW = F.w - LW - 24 - (pipeRight ? PW + 24 : 0);
    function sub(r, wide) { return [r.h, !R.some(function (q) { return !q.w; }) ? String(r.w) : null, r.hs, (wide || !r.hs) ? r.o : null].filter(Boolean); }
    if (tiles) {
      var gp = 20, cw = Math.min(700, Math.floor((RW - (n - 1) * gp) / n)), x0 = RX + Math.round((RW - (n * cw + (n - 1) * gp)) / 2);
      R.forEach(function (r, i) {
        var cx = x0 + i * (cw + gp), ip = 22, iw = cw - 2 * ip, fh = Math.min(Math.round(iw * 0.92), HH - 612), cy = Y0 + ip;
        well(g, cx, Y0, cw, HH);
        faceBox(g, photos[i], cx + ip, cy, iw, fh, r.n); cy += fh + 22;
        var nf = cw >= 500 ? 54 : 44, mk = r.sg == null ? 0 : nf >= 54 ? 45 : 36; g.font = nf + 'px ' + FONT; g.fillStyle = C.white;
        var nm0 = fit(g, r.n, iw - (mk ? mk + 14 : 0)); g.fillText(nm0, cx + ip, cy + nf / 2);
        if (mk) stMark(g, r.sg ? 'sg' : 'vb', cx + ip + g.measureText(nm0).width + 14, cy + nf / 2, mk); cy += nf + 16;
        var ss = cw >= 500 ? 42 : 35, sg = 6;
        arkStars(g, r.a, cx + ip, cy + ss / 2 + 4, ss, sg, { x: cx + ip - 8, y: cy - 6, w: iw + 8, h: ss + 20, fills: [C.well] }); cy += ss + 26;
        var lf = cw >= 500 ? 34 : 30; g.font = lf + 'px ' + FONT;
        g.fillStyle = C.teal; g.fillText(r.p, cx + ip, cy + lf / 2); var pw2 = g.measureText(r.p).width + 18;
        g.fillStyle = C.lilac; g.fillText(fit(g, [r.h, r.w ? r.w + ' lb' : null].filter(Boolean).join(' · '), iw - pw2), cx + ip + pw2, cy + lf / 2); cy += lf + 12;
        [r.hs, r.o].filter(Boolean).forEach(function (t) { g.fillText(fit(g, t, iw), cx + ip, cy + lf / 2); cy += lf + 12; });
        if (r.fl) { flipTag(i, cx + ip, cy + lf / 2, lf, iw, 1); cy += lf + 12; }
        // FV and Y1 FV, then industry stars and xNIL, pinned to the bottom
        var h1 = 132, h2 = 104, by = Y0 + HH - ip - h1 - h2 - 10;
        function cell(x, yy, w, h, lab, val, col, tint, lead, big) {
          g.fillStyle = lead ? C.dark : tint; g.fillRect(x, yy, w, h); if (lead) { g.fillStyle = C.teal; g.fillRect(x, yy + h - 6, w, 6); }
          g.font = '26px ' + FONT; g.fillStyle = C.lilac; g.fillText(lab, x + 14, yy + 24);
          g.font = big + 'px ' + FONT; while (big > 24 && g.measureText(val).width > w - 24) { big -= 2; g.font = big + 'px ' + FONT; }
          g.fillStyle = col; g.fillText(val, x + 14, yy + 24 + (h - 24) / 2 + 2);
        }
        var w2 = (iw - 10) / 2, vs = cw >= 500 ? 64 : 52;
        cell(cx + ip, by, w2, h1, 'FV', String(r.f), C.teal, TINT.ark, 1, 88); cell(cx + ip + w2 + 10, by, w2, h1, 'Y1 FV', String(r.y), C.white, TINT.ark, 0, 88);
        cell(cx + ip, by + h1 + 10, w2, h2, 'IND', r.s == null ? '–' : r.s + (r.sp ? '+' : ''), C.white, TINT.ind, 0, vs);
        cell(cx + ip + w2 + 10, by + h1 + 10, w2, h2, 'xNIL', r.x ? money(r.x) : '–', C.white, TINT.nil, 0, vs);
      });
      return F.canvas;
    }
    var cols = n <= 8 ? 1 : 2, per = Math.ceil(n / cols), cg = 20, cw2 = Math.floor((RW - (cols - 1) * cg) / cols), hh = 46, rg = 6;
    var rh = Math.min(190, Math.floor((HH - hh - (per - 1) * rg) / per)), s = Math.min(rh / 56, cw2 / 814, 1.3);   // a few tall rows: text stops growing, the photo keeps the row's height
    var P = function (v) { return Math.round(v * s); }, sc = Math.min(s, 1.6), Q = function (v) { return Math.round(v * sc); };   // one wide column: the number cells stop growing, the name takes the room
    var ss2 = Math.max(14, Math.floor(21 * sc / 7) * 7), sg2 = Math.max(2, Q(3)), stW = 5 * (ss2 + sg2) + Q(26);
    // columns right to left: [header, width, group]
    var CW = [['xNIL', Q(90), 'nil'], ['IND', Q(54), 'ind'], ['Y1 FV', Q(72), 'ark'], ['FV', Q(58), 'ark'], ['ARK', stW, 'ark']];
    var hf = Math.min(30, Math.max(20, P(20)));
    for (var c = 0; c < cols; c++) {
      var cx0 = RX + c * (cw2 + cg), right = cx0 + cw2 - P(6), hx = right;
      g.font = hf + 'px ' + FONT;
      CW.forEach(function (k) { g.fillStyle = k[2] === 'ark' ? C.teal : C.lilac; g.fillText(k[0], Math.round(hx - k[1] / 2 - g.measureText(k[0]).width / 2), Y0 + hh / 2 - 2); hx -= k[1]; });
      g.fillStyle = C.lilac; g.fillText('COMMIT', cx0 + P(8), Y0 + hh / 2 - 2);
      if (c === cols - 1 && R.some(function (r) { return r.sg != null; })) {   // the key to the marks (Noah, Dec 5), in the last column's header between COMMIT and the numbers
        var kx = cx0 + P(8) + g.measureText('COMMIT').width + P(24), room = hx - kx - P(12), kf = hf;
        g.save();
        var ksz = function (f) { return Math.max(18, Math.round(f * .8 / 9) * 9); };
        for (; kf >= 14; kf--) { g.font = kf + 'px ' + FONT; var z = ksz(kf); if (2 * z + 2 * Math.round(z * .35) + Math.round(z * .9) + g.measureText('signedcommitted').width <= room) break; }
        if (kf >= 14) stKey(g, kx, Y0 + hh / 2 - 2, ksz(kf));
        g.restore();
      }
    }
    R.forEach(function (r, i) {
      var c = Math.floor(i / per), x = RX + c * (cw2 + cg), y2 = Y0 + hh + (i % per) * (rh + rg), mid = y2 + rh / 2;
      well(g, x, y2, cw2, rh);
      var fs = Math.min(rh - 2 * Math.max(4, P(4)), 150), fx = x + P(8);
      faceBox(g, photos[i], fx, Math.round(mid - fs / 2), fs, fs, r.n);
      // the number cells, right-aligned under their headers
      var right = x + cw2 - P(6), cx = right, ct = y2 + Math.max(4, P(5)), ch = rh - 2 * Math.max(4, P(5));
      var vals = [[r.x ? money(r.x) : '–', C.white], [r.s == null ? '–' : r.s + (r.sp ? '+' : ''), r.s == null ? 'rgba(200,199,255,0.4)' : C.white], [String(r.y), C.white], [String(r.f), C.teal]];
      CW.forEach(function (k, j) {
        var bx = cx - k[1] + 2, bw = k[1] - 4, lead = k[0] === 'FV';
        if (j === 4) {
          var fills = [C.well, TINT.ark]; fills.forEach(function (f) { g.fillStyle = f; g.fillRect(bx, ct, bw, ch); });
          arkStars(g, r.a, bx + Q(8), mid, ss2, sg2, { x: bx, y: ct, w: bw, h: ch, fills: fills });
        } else {
          g.fillStyle = lead ? C.dark : TINT[k[2]]; g.fillRect(bx, ct, bw, ch);
          if (lead) { g.fillStyle = C.teal; g.fillRect(bx, ct + ch - Math.max(3, P(3)), bw, Math.max(3, P(3))); }
          g.font = Math.round((lead ? 32 : j === 0 ? 25 : 28) * Math.min(s, 1.7)) + 'px ' + FONT; g.fillStyle = vals[j][1];
          g.fillText(vals[j][0], Math.round(cx - k[1] / 2 - g.measureText(vals[j][0]).width / 2), mid + 1);
        }
        cx -= k[1];
      });
      // name over position, size and where he is from
      var tx = fx + fs + P(12), room = cx - P(8) - tx, l1 = y2 + Math.round(rh * 0.32), l2 = y2 + Math.round(rh * 0.74);
      // name, then the signed box (filled) or the committed box (hollow)
      var mk = r.sg == null ? 0 : 9 * Math.max(2, Math.round(P(24) / 9)), nm1 = fit(g, r.n, room - (mk ? mk + P(10) : 0));
      g.font = P(28) + 'px ' + FONT; g.fillStyle = C.white; g.fillText(nm1, tx, l1);
      if (mk) stMark(g, r.sg ? 'sg' : 'vb', tx + g.measureText(nm1).width + P(10), l1, mk);
      // line 2: position, the school he flipped from (FLIP, its logo and name), then size and where he is from as room allows
      g.font = P(21) + 'px ' + FONT; g.fillStyle = C.teal; g.fillText(r.p, tx, l2);
      var pw3 = g.measureText(r.p).width + P(10), parts = sub(r, cols === 1);
      if (r.fl) pw3 += flipTag(i, tx + pw3, l2, P(19), room - pw3, 1) + P(12);
      g.font = P(21) + 'px ' + FONT;
      while (parts.length > 1 && g.measureText(parts.join(' · ')).width > room - pw3) parts.pop();
      g.fillStyle = C.lilac; g.fillText(fit(g, parts.join(' · '), room - pw3), tx + pw3, l2);
    });
    return F.canvas;
  }

  async function buildRank(win, btn) {
    var d = JSON.parse(win.getAttribute('data-gfx-rank') || '{}'), teams = (d.teams || []).slice(0, 25);
    if (!teams.length) return null;
    var F = await frame(2160, 2700, d.title || 'ARK Top 25 :: week ' + d.week, win.getAttribute('data-gfx-date'), tabLink(win));   // d.title/foot/name: other sports (CBB)
    var g = F.g, gap = 24, per = Math.ceil(teams.length / 2), foot = 96;
    var cw = (F.w - gap) / 2, rh = (F.h - foot - (per - 1) * 12) / per, pad = 18;
    var top = Math.max.apply(null, teams.map(function (t) { return t.s; }).concat([1]));
    var logos = await Promise.all(teams.map(function (t) { return loadImg(t.l); }));
    var hasAp = teams.some(function (t) { return t.ap; }), hasC = teams.some(function (t) { return t.c; });
    function pollTxt(t) { if (!t.ap && !t.c) return ''; return [hasAp ? 'AP ' + (t.ap || '–') : '', hasC ? 'Coaches ' + (t.c || '–') : ''].filter(Boolean).join(' · '); }   // only polls that are out
    teams.forEach(function (t, i) {
      var cx = F.x + Math.floor(i / per) * (cw + gap), cy = F.y + (i % per) * (rh + 12);
      well(g, cx, cy, cw, rh);
      var sz = Math.min(56, Math.floor(rh * 0.34)), y1 = cy + pad + sz * 0.55, y2 = cy + rh - pad - sz * 0.32;
      // rank, big and teal
      g.font = Math.round(sz * 1.35) + 'px ' + FONT; g.fillStyle = C.teal;
      var rk = String(t.rk); g.fillText(rk, cx + pad + (sz * 1.6 - g.measureText(rk).width) / 2, cy + rh / 2);
      var x = cx + pad + sz * 1.6 + 14, ls = rh - 2 * pad;
      var lp = Math.round(ls * 0.08);   // a wide mark (Michigan, Iowa State) keeps clear of the rank and the name
      if (logos[i]) { drawLogo(g, logos[i], x + lp, cy + pad + lp, ls - 2 * lp, ls - 2 * lp); }
      x += ls + 28;
      var right = cx + cw - pad;
      // record and movement, right-aligned on the name line
      g.font = Math.round(sz * 0.7) + 'px ' + FONT;
      var mv = t.prev ? (t.prev > t.rk ? '▲' + (t.prev - t.rk) : t.prev < t.rk ? '▼' + (t.rk - t.prev) : '–') : '';
      var rec = t.rec || '', rw = g.measureText(rec).width;
      g.fillStyle = C.lilac; g.fillText(rec, right - rw, y1);
      var mw = 0;
      if (mv) { mw = g.measureText(mv).width + 18; g.fillStyle = t.prev > t.rk ? C.teal : t.prev < t.rk ? C.down : C.lilac; g.fillText(mv, right - rw - mw, y1); }
      g.font = sz + 'px ' + FONT; g.fillStyle = C.white;
      g.fillText(fit(g, t.n, right - rw - mw - 20 - x), x, y1);
      // score bar against #1, the score, and where the polls have them
      g.font = Math.round(sz * 0.62) + 'px ' + FONT;
      var polls = pollTxt(t), pw = g.measureText(polls).width, pwMax = Math.max.apply(null, teams.map(function (u) { return g.measureText(pollTxt(u)).width; }));
      g.fillStyle = C.lilac; g.fillText(polls, right - pw, y2);
      var sc = (t.s > 0 ? '+' : '') + t.s.toFixed(1); g.font = Math.round(sz * 0.8) + 'px ' + FONT;
      var sw = g.measureText('+00.0').width, bw = right - pwMax - 28 - sw - 14 - x, bh = Math.round(sz * 0.36);
      g.fillStyle = C.dark; g.fillRect(x, y2 - bh / 2, bw, bh);
      g.fillStyle = C.teal; g.fillRect(x, y2 - bh / 2, Math.max(4, Math.round(bw * Math.max(0, t.s) / top)), bh);
      g.fillStyle = C.teal; g.fillText(sc, x + bw + 14, y2);
    });
    // the empty slot under the shorter column, down through the footer: the next ten, our "others receiving votes"
    var more = (d.more || []).slice(0, 10), slot = teams.length, boxed = more.length && slot < 2 * per;
    if (boxed) {
      var ox = F.x + Math.floor(slot / per) * (cw + gap), oy = F.y + (slot % per) * (rh + 12), op = 18, bh = F.y + F.h - oy;
      well(g, ox, oy, cw, bh);
      var hs = 30, ncol = 2, nrow = Math.ceil(more.length / ncol);
      g.font = hs + 'px ' + FONT; g.fillStyle = C.lilac;
      g.fillText('ALSO RECEIVING VOTES', ox + op, oy + op + hs / 2);
      var lh = (bh - 2 * op - hs - 8) / nrow, colw = (cw - 2 * op) / ncol, es = Math.min(40, Math.floor(lh * 0.8));
      more.forEach(function (t, j) {
        var ex = ox + op + Math.floor(j / nrow) * colw, ey = oy + op + hs + 8 + (j % nrow) * lh + lh / 2;
        g.font = es + 'px ' + FONT; g.fillStyle = C.teal;
        var rk = String(t.rk); g.fillText(rk, ex, ey); var x = ex + g.measureText('00').width + 10;
        var sc = (t.s > 0 ? '+' : '') + t.s.toFixed(1), scw = g.measureText(sc).width;
        g.fillStyle = C.white; g.fillText(fit(g, t.n, colw - (x - ex) - scw - 22), x, ey);
        g.fillStyle = C.lilac; g.fillText(sc, ex + colw - 20 - scw, ey);
      });
    }
    g.font = (boxed ? 30 : 36) + 'px ' + FONT; g.fillStyle = C.lilac;   // beside the box, under the long column
    var ft = d.foot || ['score = margin vs avg FBS team, neutral field', 'score = expected margin vs average FBS team, neutral field · bar vs #1'];
    g.fillText(fit(g, boxed ? ft[0] : ft[1], boxed ? cw : F.w), F.x, F.y + F.h - foot / 2 + 8);
    return F.canvas;
  }

  // ---- 1NT: a pixel flag from the page's sprite sheet, as an image ----
  var flagCache = {};
  function flagImg(code) {
    if (code in flagCache) return flagCache[code];
    var sym = document.getElementById('px-flag-' + code);
    if (!sym) return (flagCache[code] = Promise.resolve(null));
    var svg = '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 16 11" shape-rendering="crispEdges">' + sym.innerHTML + '</svg>';
    return (flagCache[code] = loadImg('data:image/svg+xml;charset=utf-8,' + encodeURIComponent(svg)));
  }

  // a team flag (Noah, Nov 30: 3 of 5 one country, else 3 of 5 one region, else EU), drawn at a whole-number scale with a dark rim
  function teamFlag(g, img, x, cy, k) {
    if (!img) return 0;
    var fw = 16 * k, fh = 11 * k, fy = Math.round(cy - fh / 2), sm = g.imageSmoothingEnabled;
    g.fillStyle = 'rgba(0,0,0,0.55)'; g.fillRect(Math.round(x) - 2, fy - 2, fw + 4, fh + 4);
    g.imageSmoothingEnabled = false; g.drawImage(img, Math.round(x), fy, fw, fh); g.imageSmoothingEnabled = sm;
    return fw;
  }
  // ---- 1NT box score: both teams' tables for one map ----
  // ---- 1NT rank chart card (16:9): the world_rank.exe chart drawn again at the card's size, its two lines and its key ----
  function paintSvg(g, svg, ox, oy, s, css) {   // the chart's svg is rects and text only: paint them as card pixels
    function col(v) { return String(v || '').replace(/var\((--[\w-]+)\)/g, function (_, n) { return css.getPropertyValue(n).trim() || '#ffffff'; }); }
    (function walk(n, fill) {
      [].forEach.call(n.children, function (e) {
        var t = e.tagName.toLowerCase();
        if (e.getAttribute('visibility') === 'hidden' || t === 'title') return;
        if (t === 'g') { walk(e, e.getAttribute('fill') || fill); return; }
        var op = e.getAttribute('opacity'); g.globalAlpha = op == null ? 1 : +op;
        if (t === 'rect') {
          var f = e.getAttribute('fill') || fill; if (!f || f === 'transparent') { g.globalAlpha = 1; return; }
          g.fillStyle = col(f); g.fillRect(ox + (+e.getAttribute('x')) * s, oy + (+e.getAttribute('y')) * s, (+e.getAttribute('width')) * s, (+e.getAttribute('height')) * s);
        } else if (t === 'text') {
          var size = (+e.getAttribute('font-size') || 11) * s, m = /fill:\s*([^;]+)/.exec(e.getAttribute('style') || ''), a = e.getAttribute('text-anchor');
          g.font = size + 'px ' + FONT; g.fillStyle = m ? col(m[1]) : C.white;
          var w = g.measureText(e.textContent).width, x = ox + (+e.getAttribute('x')) * s;
          g.fillText(e.textContent, a === 'middle' ? x - w / 2 : a === 'end' ? x - w : x, oy + (+e.getAttribute('y')) * s - size * 0.36);
        }
        g.globalAlpha = 1;
      });
    })(svg, null);
  }
  async function buildEseaChart(win, btn) {
    var box = win.querySelector('.wrk[data-wrk]'), K = window.__wrk; if (!box || !K) return null;
    var D = JSON.parse(box.getAttribute('data-wrk')), css = getComputedStyle(box);
    var F = await frame(2400, 1350, btn.getAttribute('data-gfx-title') || '1NT :: ARKRANK', btn.getAttribute('data-gfx-date'), SITE + '#esea');
    var g = F.g, headH = 132, keyH = 96, S = 3;
    function v(n) { return css.getPropertyValue(n).trim(); }
    // the two lines: swatch, name, rank today, places gained since the first week
    var P = D.p, a = P[0], z = P[P.length - 1], x = F.x + 8, cy = F.y + headH / 2 - 8;
    [['w', 'WORLD', D.of, '--wrk-w'], ['n', 'NORTH AMERICA', D.naOf, '--wrk-n']].forEach(function (L) {
      if (z[L[0]] == null || !L[2]) return;
      g.fillStyle = v(L[3]); g.fillRect(x, cy - 6, 56, 12); x += 76;
      g.font = '44px ' + FONT; g.fillStyle = C.lilac; g.fillText(L[1], x, cy + 6); x += g.measureText(L[1]).width + 24;
      g.font = '92px ' + FONT; g.fillStyle = C.white; g.fillText('#' + z[L[0]], x, cy); x += g.measureText('#' + z[L[0]]).width + 20;
      g.font = '44px ' + FONT; g.fillStyle = C.lilac; g.fillText('of ' + L[2], x, cy + 6); x += g.measureText('of ' + L[2]).width + 28;
      var d = a[L[0]] - z[L[0]], ds = (d > 0 ? '+' : '') + d;
      g.fillStyle = d >= 0 ? C.teal : C.down; g.fillText(ds, x, cy + 6); x += g.measureText(ds).width + 88;
    });
    // the chart, in a dark well
    var cx = F.x, cyy = F.y + headH, cw = F.w, ch = F.h - headH - keyH;
    g.fillStyle = v('--win-dark') || C.dark; g.fillRect(cx, cyy, cw, ch); bevel(g, cx, cyy, cw, ch, false);
    var W = Math.floor((cw - 36) / S), H = Math.floor((ch - 24) / S), svg = K.draw(box, document.createElement('div'), W, H);
    paintSvg(g, svg, cx + 18, cyy + 12, S, css);
    // the key: every icon and mark on the chart, spread across the card
    var items = [].map.call(box.querySelectorAll('.wrk__k li'), function (li) { return { ic: li.getAttribute('data-ic'), sq: li.getAttribute('data-sq'), t: li.textContent.trim().toUpperCase() }; });
    g.font = '34px ' + FONT;
    var u = 5, iw = 7 * u, tot = items.reduce(function (s2, it) { return s2 + iw + 14 + g.measureText(it.t).width; }, 0), gapK = Math.min(72, (F.w - tot) / (items.length - 1)), kx = F.x + (F.w - tot - gapK * (items.length - 1)) / 2, ky = F.y + F.h - keyH / 2 + 12;
    items.forEach(function (it) {
      if (it.ic) { g.fillStyle = it.ic === 'star' ? PLAT : v(K.COL[it.ic]); K.IC[it.ic].forEach(function (row, j) { for (var i = 0; i < 7; i++) if (row[i] === '1') g.fillRect(kx + i * u, ky - iw / 2 + j * u, u, u); }); }
      else if (it.sq) { g.fillStyle = it.sq === 'w' ? v('--wrk-n') : v('--wrk-down'); g.fillRect(kx + 10, ky - 8, 16, 16); }
      g.fillStyle = C.white; g.fillText(it.t, kx + iw + 14, ky + 2);
      kx += iw + 14 + g.measureText(it.t).width + gapK;
    });
    return F.canvas;
  }
  // Charts (players > charts): the career chart or the scatter as it stands in the window, painted by the page's own
  // painter (assets/js/charts.js, win.__chart) at card size; 4:5, or 16:9 from the "GFX 16:9" button
  async function buildChart(win, btn) {
    var K = win.__chart && win.__chart(); if (!K) return null;
    var wide = btn.hasAttribute('data-gfx-wide'), F = await frame(wide ? 2400 : 2160, wide ? 1350 : 2700, txt(win.querySelector('.win__title-text')).replace(/_$/, ''), K.stamp, tabLink(win), K.tab);
    var g = F.g; well(g, F.x, F.y, F.w, F.h);
    K.paint(g, F.x + 24, F.y + 20, F.w - 48, F.h - 40, { s: wide ? 6 : 8, fs: wide ? 32 : 40, head: true });
    g.textBaseline = 'middle'; g.textAlign = 'left';
    F.canvas._name = K.name; return F.canvas;
  }
  async function buildEseaBox(win, btn) {
    var box = btn.closest('.esea-m__box'); if (!box) return null;
    var tables = [].slice.call(box.querySelectorAll('table')); if (!tables.length) return null;
    var F = await frame(2400, 1350, btn.getAttribute('data-gfx-title') || 'box score', btn.getAttribute('data-gfx-date'));
    var g = F.g; well(g, F.x, F.y, F.w, F.h);
    // optional stat tiles across the top (data-gfx-tiles: [{l: label, v: value, t: tone}, ...]; tone up/down colours the value)
    var tiles = null, top = 0; try { tiles = JSON.parse(btn.getAttribute('data-gfx-tiles') || 'null'); } catch (e) { tiles = null; }
    if (tiles && tiles.length) {
      var tw = (F.w - 24 - 12 * (tiles.length - 1)) / tiles.length, th = 200;
      tiles.forEach(function (t, i) {
        var tx = F.x + 12 + i * (tw + 12), ty = F.y + 12;
        g.fillStyle = C.face; g.fillRect(tx, ty, tw, th); bevel(g, tx, ty, tw, th, true, 2);
        g.font = '96px ' + FONT; g.fillStyle = t.t === 'up' ? C.teal : t.t === 'down' ? C.down : C.white; g.fillText(fit(g, String(t.v), tw - 40), tx + 24, ty + 84);
        g.font = '32px ' + FONT; g.fillStyle = C.lilac; g.fillText(String(t.l).toUpperCase(), tx + 24, ty + 160);
      });
      top = th + 24;
    }
    var heads = [].slice.call(tables[0].tHead.rows[0].cells).map(txt);
    var nRows = tables.reduce(function (a, t) { return a + t.tBodies[0].rows.length + 1; }, 0);
    var rowH = Math.min(112, (F.h - top - 24 - 24 * (tables.length - 1)) / nRows), size = Math.max(24, Math.min(44, Math.round(rowH * 0.42)));   // few rows: taller rows and bigger text, up to 44 px
    g.font = size + 'px ' + FONT;
    // column widths from the widest cell; the name column also holds a flag
    var colW = heads.map(function (h, i) {
      var m = g.measureText(i ? h.toUpperCase() : 'PLAYER').width;
      tables.forEach(function (t) { m = Math.max(m, g.measureText(i ? txt(t.tHead.rows[0].cells[i]) : '').width); [].forEach.call(t.tBodies[0].rows, function (r) { m = Math.max(m, g.measureText(txt(r.cells[i])).width + (i ? 0 : 40)); }); });
      return m + size * 0.7;
    });
    var tot = colW.reduce(function (a, b) { return a + b; }, 0), gw = F.w - 24;
    if (tot < gw) colW = colW.map(function (w) { return w + (gw - tot) / colW.length; });
    else if (tot > gw) { size = Math.floor(size * gw / tot); g.font = size + 'px ' + FONT; colW = colW.map(function (w) { return w * gw / tot; }); }
    var y = F.y + 12 + top;
    for (var ti = 0; ti < tables.length; ti++) {
      var t = tables[ti], x0 = F.x + 12, hx = x0, opp = t.classList.contains('esea-box--opp');
      g.fillStyle = C.face; g.fillRect(x0, y, gw, rowH - 4); bevel(g, x0, y, gw, rowH - 4, true, 2);
      heads.forEach(function (h, i) { g.fillStyle = i ? C.lilac : (opp ? C.down : C.teal); g.fillText(i ? capHead(h) : txt(t.tHead.rows[0].cells[0]).toUpperCase(), hx + size * 0.4, y + (rowH - 4) / 2); hx += colW[i]; });
      y += rowH;
      var rows = [].slice.call(t.tBodies[0].rows);
      for (var r = 0; r < rows.length; r++) {
        if (r % 2) { g.fillStyle = 'rgba(36,26,58,0.35)'; g.fillRect(x0, y, gw, rowH); }
        var x = x0, cells = rows[r].cells;
        for (var i = 0; i < heads.length; i++) {
          var c = cells[i], tx = x + size * 0.4, cy = y + rowH / 2, cl = c.cloneNode(true);
          cl.querySelectorAll('svg, .esea-flag--cc').forEach(function (e) { e.remove(); });
          var s0 = txt(cl), isSub = !!c.querySelector('svg.esea-sub');
          if (i === 0) {
            var fl = c.querySelector('svg.esea-flag'), code = fl ? (fl.getAttribute('data-flag') || (fl.getAttribute('aria-label') || '').toLowerCase()) : '';
            var img = code ? await flagImg(code) : null;
            if (img) { g.drawImage(img, tx, cy - size * 0.34, size, size * 0.69); tx += size + 10; }
            else { var cc = c.querySelector('.esea-flag--cc'); if (cc) { g.fillStyle = C.lilac; g.fillRect(tx, cy - size * 0.34, size, size * 0.69); g.font = Math.round(size * 0.5) + 'px ' + FONT; g.fillStyle = C.dark; g.fillText(txt(cc), tx + 3, cy); g.font = size + 'px ' + FONT; tx += size + 10; } }
            var mvp = /★/.test(s0); s0 = s0.replace(/★\s*MVP/, '').trim();
            var lg = c.querySelector('.lzd__tag');   // ESEA League row: a filled badge, set apart from PUG rows
            if (lg) {
              s0 = s0.replace(/^(\S+\s*[AP]M)\s*ESEA/, '$1').trim();
              var bw = g.measureText('ESEA').width + size * 0.6;
              g.fillStyle = C.title; g.fillRect(tx, cy - size * 0.55, bw, size * 1.1); bevel(g, tx, cy - size * 0.55, bw, size * 1.1, true, 2);
              g.fillStyle = C.teal; g.fillText('ESEA', tx + size * 0.3, cy); tx += bw + size * 0.4;
            }
            g.fillStyle = rows[r].classList.contains('is-me') ? C.white : C.lilac; g.fillText(s0, tx, cy);
            var mw = g.measureText(s0).width;
            if (isSub) { g.fillStyle = '#ffd166'; g.fillText(' SUB', tx + mw, cy); mw += g.measureText(' SUB').width; }
            if (mvp) { g.fillStyle = C.teal; g.fillText(' MVP', tx + mw, cy); }
          } else {
            var col = c.querySelector('.cfb__up, .cfb__down') || (c.classList.contains('cfb__up') || c.classList.contains('cfb__down') ? c : null);
            g.fillStyle = col ? (col.classList.contains('cfb__up') ? C.teal : C.down) : i === 1 ? C.white : C.teal;
            g.fillText(s0, tx, cy);
          }
          x += colW[i];
        }
        y += rowH;
      }
      y += 24;
    }
    return F.canvas;
  }

  // a pixel symbol from the page's sprite sheet as an image (the FACEIT badge beside an elo)
  var symCache = {};
  function symImg(id) {
    if (id in symCache) return symCache[id];
    var sym = document.getElementById(id);
    if (!sym) return (symCache[id] = Promise.resolve(null));
    return (symCache[id] = loadImg('data:image/svg+xml;charset=utf-8,' + encodeURIComponent('<svg xmlns="http://www.w3.org/2000/svg" viewBox="' + (sym.getAttribute('viewBox') || '0 0 16 16') + '" shape-rendering="crispEdges">' + sym.innerHTML + '</svg>')));
  }
  // ---- 1NT box score (a map or a whole series; Noah, Nov 30): both teams with logo, flag, ranks and mean FACEIT elo, the score,
  // both fives' lines with the series MVP and map MVPs badged, the round differential by half (FACEIT gives each map's first half,
  // second half and overtime, never the rounds; a map with no half scores is one segment), team totals and the MVP panel.
  // Data: data-gfx-match (layouts/partials/esea/boxgfx.html).
  async function buildEseaMatch(win, btn) {
    var D; try { D = JSON.parse(btn.getAttribute('data-gfx-match')); } catch (e) { D = null; }
    if (!D || !D.rows || !D.maps || !D.maps.length) return buildEseaBox(win, btn);
    var F = await frame(2400, 1350, btn.getAttribute('data-gfx-title') || '1NT :: BOX SCORE', btn.getAttribute('data-gfx-date'));
    var g = F.g, X = F.x, Y = F.y, Wd = F.w, Ht = F.h, series = D.u === 'series';
    well(g, X, Y, Wd, Ht);
    var onMap = D.maps.filter(function (m) { return m.on; })[0] || null, cm = series || !onMap ? D.maps : [onMap];   // the maps this card covers
    var rf = cm.reduce(function (a, m) { return a + m.rf; }, 0), ra = cm.reduce(function (a, m) { return a + m.ra; }, 0);
    var sc = series && D.sc ? D.sc : [rf, ra], won = sc[0] > sc[1];
    var teams = [D.us, D.them], tcol = [C.teal, C.down];
    var logos = await Promise.all(teams.map(function (t) { return t.logo ? loadImg(t.logo) : null; }));
    var tfl = await Promise.all(teams.map(function (t) { return t.flag ? flagImg(t.flag) : null; }));
    var fc = await symImg('px-faceit10');
    var codes = {}; D.rows.forEach(function (rs) { rs.forEach(function (r) { if (r.c) codes[r.c] = 1; }); });
    var fimg = {}; await Promise.all(Object.keys(codes).map(async function (c) { fimg[c] = await flagImg(c); }));
    function px(img, x, y, w, h) { var sm = g.imageSmoothingEnabled; g.imageSmoothingEnabled = false; g.drawImage(img, Math.round(x), Math.round(y), w, h); g.imageSmoothingEnabled = sm; }
    function num(v) { return String(Math.round(v)).replace(/\B(?=(\d{3})+(?!\d))/g, ','); }
    function eloOf(rs) { var e = rs.filter(function (r) { return r.elo; }).sort(function (a, b) { return (b.r || 0) - (a.r || 0); }).slice(0, 5); return e.length >= 3 ? e.reduce(function (a, r) { return a + r.elo; }, 0) / e.length : null; }
    var anyElo = D.rows.some(function (rs) { return rs.some(function (r) { return r.elo; }); });

    // ---- header: logo, flag, name, ranks and mean elo a side; the score in the middle ----
    var HH = 190, pad = 12, hx = X + pad, hy = Y + pad, hw = Wd - 2 * pad;
    g.fillStyle = C.face; g.fillRect(hx, hy, hw, HH); bevel(g, hx, hy, hw, HH, true, 3);
    var LS = HH - 24, mid = X + Wd / 2, cw = 250;
    for (var k = 0; k < 2; k++) {
      var t = teams[k], lx = k ? hx + hw - 12 - LS : hx + 12, has = teamLogo(g, logos[k], lx, hy + 12, LS);
      var edge = has ? (k ? lx - 28 : lx + LS + 28) : (k ? hx + hw - 24 : hx + 24), room = Math.abs((k ? mid + cw : mid - cw) - edge);
      var fw = tfl[k] ? 16 * 4 + 20 : 0, n1 = hy + 66, n2 = hy + 136;
      g.font = '76px ' + FONT; var nm = fit(g, String(t.n).toUpperCase(), room - fw), nw = g.measureText(nm).width;
      var nx = k ? edge - nw : edge + fw;
      if (tfl[k]) teamFlag(g, tfl[k], k ? nx - fw : edge, n1, 4);
      g.fillStyle = tcol[k]; g.fillText(nm, nx, n1);
      // second line: world rank, standing, mean FACEIT elo of the five
      var bits = []; if (t.w) bits.push(['W#' + t.w, C.white]); if (t.st) bits.push([t.st, C.lilac]);
      var el = eloOf(D.rows[k]); if (el) bits.push([num(el), C.white, 1]);
      g.font = '40px ' + FONT; var gap = 32, tw = bits.reduce(function (a, b) { return a + g.measureText(b[0]).width + (b[2] && fc ? 44 : 0); }, 0) + gap * Math.max(0, bits.length - 1);
      var bx = k ? edge - tw : edge;
      bits.forEach(function (b) { if (b[2] && fc) { px(fc, bx, n2 - 18, 32, 32); bx += 44; } g.fillStyle = b[1]; g.fillText(b[0], bx, n2); bx += g.measureText(b[0]).width + gap; });
    }
    g.textAlign = 'center';
    g.font = '30px ' + FONT; g.fillStyle = C.lilac;
    var evT = fit(g, String(D.ev || '').toUpperCase(), cw * 2 + 150), evW = g.measureText(evT).width;
    var evM = /^ESEA/i.test(evT) ? await loadImg('{{ "img/1nt/esea-mark.svg" | relURL }}') : null, evS = 36;   // the league's own mark on ESEA matches
    if (evM) { g.drawImage(evM, Math.round(mid - (evW + evS + 12) / 2), hy + 7, evS, evS); g.fillText(evT, mid + (evS + 12) / 2, hy + 30); }
    else g.fillText(evT, mid, hy + 30);
    g.font = '112px ' + FONT;
    var s0 = String(sc[0]), s1 = String(sc[1]), dw = g.measureText('–').width, w0 = g.measureText(s0).width, w1 = g.measureText(s1).width;
    g.textAlign = 'left'; var sx = mid - (w0 + dw + w1) / 2 + (w0 - w1) / 2 * 0;
    sx = mid - dw / 2 - w0; g.fillStyle = won ? C.teal : C.white; g.fillText(s0, sx, hy + 100);
    g.fillStyle = C.lilac; g.fillText('–', mid - dw / 2, hy + 100);
    g.fillStyle = won ? C.white : C.down; g.fillText(s1, mid + dw / 2, hy + 100);
    g.textAlign = 'center'; g.font = '30px ' + FONT; g.fillStyle = C.lilac;
    var idx = onMap ? D.maps.indexOf(onMap) + 1 : 0;
    var sub = series ? 'BO' + D.bo + ' · ' + rf + '–' + ra + ' ROUNDS' : (D.maps.length > 1 && D.sc ? 'MAP ' + idx + ' OF ' + D.maps.length + ' · SERIES ' + D.sc[0] + '–' + D.sc[1] : String(cm[0].m).toUpperCase() + ' · ' + (rf + ra) + ' ROUNDS');
    g.fillText(sub, mid, hy + 166); g.textAlign = 'left';

    // ---- the two tables ----
    var BH = 276, ty0 = hy + HH + pad, tH = Y + Ht - pad - BH - pad - ty0, gapT = 10;
    var nR = D.rows[0].length + D.rows[1].length + 2, rowH = Math.min(56, Math.floor((tH - gapT) / nR)), size = Math.max(24, Math.min(36, Math.round(rowH * 0.7)));
    var sg1 = function (v) { return v == null ? '—' : (v > 0 ? '+' : v < 0 ? '−' : '') + Math.abs(v).toFixed(1); };
    var sgi = function (v) { return (v > 0 ? '+' : v < 0 ? '−' : '') + Math.abs(v); };
    var tone = function (v) { return v > 0 ? C.teal : v < 0 ? C.down : C.white; };
    var cols = [
      ['RATING', function (r) { return r.rt == null ? '—' : r.rt.toFixed(2); }, function (r) { return r.rt == null ? C.lilac : r.rt >= 1.15 ? C.teal : r.rt < 0.85 ? C.down : C.white; }, 1],   // a box score describes: ARK Rating leads, ARKRWA beside it (Noah, Nov 30)
      ['ARKRWA', function (r) { return sg1(r.rwa); }],
      ['K', function (r) { return r.k; }], ['D', function (r) { return r.d; }], ['A', function (r) { return r.a; }],
      ['+/−', function (r) { return sgi(r.k - r.d); }, function (r) { return tone(r.k - r.d); }],
      ['ADR', function (r) { return r.adr; }], ['HS%', function (r) { return r.hs; }],
      ['ENTRY ±', function (r) { return sgi(r.ep); }, function (r) { return tone(r.ep); }],
      ['CLUTCH', function (r) { return r.cl; }],
      ['3K·4K·5K', function (r) { return r.mk.join('·'); }],
      ['UTIL', function (r) { return r.ut; }], ['FLASHED', function (r) { return r.fl; }]];
    if (anyElo) cols.push(['FACEIT', function (r) { return r.elo ? num(r.elo) : '—'; }, function () { return C.lilac; }, 0, 1]);
    var bsz = Math.round(size * 0.62);
    function badges(r) { var b = []; if (r.sub) b.push(['SUB', '#ffd166', 0]); if (r.s) b.push(['SERIES MVP', C.teal, 1]); if (r.mvp) b.push([(series || D.maps.length > 1 ? 'MAP MVP' : 'MVP') + (r.mvp > 1 ? ' ×' + r.mvp : ''), C.lilac, 0]); return b; }
    function badgeW(b) { g.font = bsz + 'px ' + FONT; var w = g.measureText(b[0]).width + bsz; g.font = size + 'px ' + FONT; return w; }
    g.font = size + 'px ' + FONT;
    var flW = Math.round(size * 1.2), nameW = 0;
    D.rows.forEach(function (rs) { rs.forEach(function (r) { var w = flW + 12 + g.measureText(r.n).width + badges(r).reduce(function (a, b) { return a + badgeW(b) + 10; }, 6); nameW = Math.max(nameW, w); }); });
    nameW = Math.max(nameW, g.measureText(String(D.them.n).toUpperCase()).width, 360) + size;
    var gw = Wd - 2 * pad, cwd = cols.map(function (c) {
      g.font = bsz + 'px ' + FONT; var m = g.measureText(c[0]).width + (c[4] && fc ? bsz + 8 : 0); g.font = size + 'px ' + FONT;
      D.rows.forEach(function (rs) { rs.forEach(function (r) { m = Math.max(m, g.measureText(String(c[1](r))).width); }); });
      return m + size * 0.9;
    });
    var totW = cwd.reduce(function (a, b) { return a + b; }, 0), spare = gw - nameW - totW;
    if (spare > 0) { var give = Math.min(spare, 160); nameW += give; cwd = cwd.map(function (w) { return w + (spare - give) / cwd.length; }); }
    else { var kf = (gw - nameW) / totW; cwd = cwd.map(function (w) { return w * kf; }); }
    var y = ty0 + Math.max(0, Math.floor((tH - gapT - nR * rowH) / 2));
    for (var ti = 0; ti < 2; ti++) {
      var x0 = X + pad, rs = D.rows[ti];
      g.fillStyle = C.face; g.fillRect(x0, y, gw, rowH - 4); bevel(g, x0, y, gw, rowH - 4, true, 2);
      var hcy = y + (rowH - 4) / 2, cx = x0 + nameW;
      g.font = size + 'px ' + FONT; g.fillStyle = tcol[ti]; g.fillText(fit(g, String(teams[ti].n).toUpperCase(), nameW - size), x0 + size * 0.4, hcy);
      g.font = bsz + 'px ' + FONT; g.fillStyle = C.lilac; g.textAlign = 'right';
      cols.forEach(function (c, i) { var rx = cx + cwd[i] - size * 0.45; g.fillText(c[0], rx, hcy); if (c[4] && fc) px(fc, rx - g.measureText(c[0]).width - bsz - 8, hcy - bsz / 2, bsz, bsz); cx += cwd[i]; });
      g.textAlign = 'left'; y += rowH;
      for (var ri = 0; ri < rs.length; ri++) {
        var r = rs[ri], cy = y + rowH / 2, tx = x0 + size * 0.4;
        if (ri % 2) { g.fillStyle = 'rgba(36,26,58,0.35)'; g.fillRect(x0, y, gw, rowH); }
        if (series ? r.s : r.mvp) { g.fillStyle = 'rgba(127,255,212,0.10)'; g.fillRect(x0, y, gw, rowH); g.fillStyle = C.teal; g.fillRect(x0, y, 6, rowH); }
        var fi = r.c ? fimg[r.c] : null;
        if (fi) px(fi, tx, cy - Math.round(flW * 11 / 16 / 2), flW, Math.round(flW * 11 / 16));
        else if (r.c) { var fh0 = Math.round(flW * 11 / 16); g.fillStyle = C.lilac; g.fillRect(tx, cy - Math.round(fh0 / 2), flW, fh0); g.font = Math.round(fh0 * 0.72) + 'px ' + FONT; g.fillStyle = C.dark; var cc0 = String(r.c).toUpperCase().slice(0, 2); g.fillText(cc0, tx + (flW - g.measureText(cc0).width) / 2, cy + 1); }   // a country with no pixel flag yet: its code in a tag, as on the page
        tx += flW + 12;
        g.font = size + 'px ' + FONT; g.fillStyle = r.me || r.s || r.mvp ? C.white : C.lilac; g.fillText(r.n, tx, cy); tx += g.measureText(r.n).width + 16;
        badges(r).forEach(function (b) {
          var bw = badgeW(b), bh = Math.round(bsz * 1.5);
          if (b[2]) { g.fillStyle = C.title; g.fillRect(tx, cy - bh / 2, bw, bh); bevel(g, tx, cy - bh / 2, bw, bh, true, 2); }
          else { g.fillStyle = C.dark; g.fillRect(tx, cy - bh / 2, bw, bh); }
          g.font = bsz + 'px ' + FONT; g.fillStyle = b[1]; g.fillText(b[0], tx + bsz / 2, cy + 1); tx += bw + 10;
        });
        g.font = size + 'px ' + FONT; g.textAlign = 'right'; cx = x0 + nameW;
        cols.forEach(function (c, i) {
          if (c[3]) { g.fillStyle = C.dark; g.fillRect(cx + 4, y + 3, cwd[i] - 8, rowH - 6); g.fillStyle = C.teal; g.fillRect(cx + 4, y + rowH - 6, cwd[i] - 8, 3); }
          g.fillStyle = c[2] ? c[2](r) : C.white; g.fillText(String(c[1](r)), cx + cwd[i] - size * 0.45, cy); cx += cwd[i];
        });
        g.textAlign = 'left'; y += rowH;
      }
      y += gapT;
    }

    // ---- bottom band: round differential, team totals, MVPs ----
    var by = Y + Ht - pad - BH, gp = 12, chW = Math.round(gw * 0.44), tmW = Math.round(gw * 0.24), mvW = gw - chW - tmW - 2 * gp;
    function panel(x, w, title, right) {
      g.fillStyle = C.face; g.fillRect(x, by, w, BH); bevel(g, x, by, w, BH, true, 3);
      g.font = '28px ' + FONT; g.fillStyle = C.lilac; g.fillText(title, x + 20, by + 30);
      if (right) { g.fillStyle = right[1]; g.fillText(right[0], x + w - 20 - g.measureText(right[0]).width, by + 30); }
    }
    // chart: cumulative round differential at every score FACEIT reports (half, full time, overtime)
    var byHalf = cm.every(function (m) { return m.h; }), diff = rf - ra;
    var cxp = X + pad; panel(cxp, chW, 'ROUND DIFFERENTIAL · ' + (byHalf ? 'BY HALF' : 'BY MAP'), [sgi(diff) + ' ROUNDS', tone(diff)]);
    var px0 = cxp + 20, pw = chW - 40, py0 = by + 54, ph = BH - 54 - 16, labT = 34, labB = 32;
    g.fillStyle = C.dark; g.fillRect(px0, py0, pw, ph); bevel(g, px0, py0, pw, ph, false, 2);
    var nodes = [{ r: 0, d: 0 }], bands = [], R = 0, Dv = 0;
    cm.forEach(function (m) {
      var parts = m.h || [[m.rf, m.ra]], st = R, segs = [];
      parts.forEach(function (p, i) { var a = R; R += p[0] + p[1]; Dv += p[0] - p[1]; nodes.push({ r: R, d: Dv, end: i === parts.length - 1 }); segs.push({ a: a, b: R, s: p, ot: i === 2 }); });
      bands.push({ a: st, b: R, m: m, segs: segs });
    });
    var lo = Math.min.apply(null, nodes.map(function (n) { return n.d; })), hi = Math.max.apply(null, nodes.map(function (n) { return n.d; }));
    lo = Math.min(lo - 1, -2); hi = Math.max(hi + 1, 2);
    var ix0 = px0 + 14, iw = pw - 28, iy0 = py0 + labT + 22, ih = ph - labT - labB - 44;
    var xs = function (r) { return ix0 + iw * r / R; }, ys = function (d) { return iy0 + ih * (hi - d) / (hi - lo); };
    bands.forEach(function (b, i) {
      var bx0 = Math.round(xs(b.a)), bx1 = Math.round(xs(b.b));
      if (i % 2) { g.fillStyle = 'rgba(200,199,255,0.06)'; g.fillRect(bx0, py0 + 4, bx1 - bx0, ph - 8); }
      if (i) { g.fillStyle = C.title; g.fillRect(bx0 - 2, py0 + 4, 4, ph - 8); }
      g.font = '26px ' + FONT; var lab = String(b.m.m).toUpperCase() + ' ', scT = b.m.rf + '–' + b.m.ra, lw = g.measureText(lab + scT).width, lxm = (bx0 + bx1) / 2 - lw / 2;
      if (lw > bx1 - bx0 - 8) { lab = ''; lw = g.measureText(scT).width; lxm = (bx0 + bx1) / 2 - lw / 2; }
      g.fillStyle = C.lilac; g.fillText(lab, lxm, py0 + 22); g.fillStyle = b.m.w ? C.teal : C.down; g.fillText(scT, lxm + g.measureText(lab).width, py0 + 22);
      if (b.m.h) b.segs.forEach(function (s, j) {
        var sx0 = xs(s.a), sx1 = xs(s.b);
        if (j) { g.fillStyle = 'rgba(200,199,255,0.25)'; for (var dy = py0 + labT + 4; dy < py0 + ph - 8; dy += 12) g.fillRect(Math.round(sx0) - 1, dy, 2, 6); }
        g.font = '22px ' + FONT; var st = (s.ot ? 'OT ' : '') + s.s[0] + '–' + s.s[1], sw = g.measureText(st).width;
        if (sw < sx1 - sx0 - 6) { g.fillStyle = C.lilac; g.fillText(st, (sx0 + sx1) / 2 - sw / 2, py0 + ph - 20); }
      });
    });
    var zy = Math.round(ys(0)); g.fillStyle = 'rgba(200,199,255,0.45)'; g.fillRect(ix0, zy - 1, iw, 2);
    var q = 6;
    for (var ni = 1; ni < nodes.length; ni++) {
      var a = nodes[ni - 1], b = nodes[ni], xa = xs(a.r), xb = xs(b.r);
      for (var xx = Math.round(xa / q) * q; xx < xb; xx += q) {
        var f = Math.max(0, Math.min(1, (xx + q / 2 - xa) / (xb - xa))), dv = a.d + (b.d - a.d) * f, yy = Math.round(ys(dv) / q) * q;
        g.fillStyle = dv >= 0 ? 'rgba(127,255,212,0.22)' : 'rgba(255,158,199,0.22)'; g.fillRect(xx, Math.min(yy, zy), q, Math.abs(zy - yy));
        g.fillStyle = dv > 0 ? C.teal : dv < 0 ? C.down : C.white; g.fillRect(xx, yy - q / 2, q, q);
      }
    }
    g.font = '24px ' + FONT;
    nodes.forEach(function (n, i) {
      if (!i) return;
      var nxp = Math.round(xs(n.r)), nyp = Math.round(ys(n.d)), s = n.end ? 16 : 12;
      g.fillStyle = C.dark; g.fillRect(nxp - s / 2 - 3, nyp - s / 2 - 3, s + 6, s + 6);
      g.fillStyle = n.d > 0 ? C.teal : n.d < 0 ? C.down : C.white; g.fillRect(nxp - s / 2, nyp - s / 2, s, s);
      var lt = sgi(n.d) || '0', lw = g.measureText(lt).width, ly = n.d >= 0 ? nyp - 26 : nyp + 28;
      if (ly < iy0 - 18) ly = nyp + 28; if (ly > iy0 + ih + 18) ly = nyp - 26;
      var lx = Math.max(ix0, Math.min(n.end ? nxp - lw - 16 : nxp - lw / 2, ix0 + iw - lw));
      g.fillStyle = C.dark; g.fillRect(lx - 4, ly - 14, lw + 8, 28); g.fillStyle = C.white; g.fillText(lt, lx, ly);
    });

    // team totals: 1NT on the left, the opponent on the right, a split bar between
    var tx0 = cxp + chW + gp; panel(tx0, tmW, 'TEAM TOTALS');
    function tot(k, fn) { return D.rows[k].reduce(function (a, r) { return a + fn(r); }, 0); }
    var rounds = rf + ra, stats = [
      ['KILLS', function (r) { return r.k; }, 0], ['ADR', function (r) { return (r.adr || 0) * (r.r || rounds) / rounds; }, 1],
      ['OPENING DUELS', function (r) { return r.ew || 0; }, 0], ['CLUTCHES', function (r) { return r.cl; }, 0],
      ['3K+ ROUNDS', function (r) { return r.mk[0] + r.mk[1] + r.mk[2]; }, 0], ['UTIL DAMAGE', function (r) { return r.ut; }, 0]];
    var sH = (BH - 54 - 12) / stats.length, vW = 110, barX = tx0 + 20 + vW, barW = tmW - 40 - 2 * vW;
    stats.forEach(function (s, i) {
      var a = tot(0, s[1]), b = tot(1, s[1]), cy = by + 54 + sH * i + sH / 2, sh = a + b > 0 ? a / (a + b) : 0.5;
      var fa = num(a), fb = num(b); a = Math.round(a); b = Math.round(b);
      g.font = '30px ' + FONT; g.fillStyle = a > b ? C.teal : C.white; g.fillText(fa, tx0 + 20, cy);
      g.fillStyle = b > a ? C.down : C.white; g.fillText(fb, tx0 + tmW - 20 - g.measureText(fb).width, cy);
      g.font = '20px ' + FONT; g.fillStyle = C.lilac; var lw = g.measureText(s[0]).width; g.fillText(s[0], barX + barW / 2 - lw / 2, cy - 9);
      var bh = 8, bw0 = Math.round(barW * sh / 2) * 2; g.fillStyle = C.teal; g.fillRect(barX, cy + 8, bw0 - 2, bh); g.fillStyle = C.down; g.fillRect(barX + bw0 + 2, cy + 8, barW - bw0 - 2, bh);
    });

    // MVPs: the card's own MVP on top (series, or the map's), then every map with its MVP
    var mx0 = tx0 + tmW + gp; panel(mx0, mvW, 'MVP');
    function line(r) { var rtg = r ? (r.rt != null ? r.rt : r.rating) : null; return r ? [rtg != null ? ['ARK ' + Number(rtg).toFixed(2), rtg >= 1 ? C.teal : C.down] : null, r.rwa != null ? ['ARKRWA ' + sg1(r.rwa), C.lilac] : null, [r.k + '–' + r.d + (r.a != null ? '–' + r.a : ''), C.white], [Math.round(r.adr) + ' ADR', C.lilac]].filter(Boolean) : []; }
    var topR = null, topLab = '';
    if (series && D.smvp) { topR = D.rows[0].filter(function (r) { return r.n === D.smvp.name; })[0] || D.smvp; topLab = 'SERIES MVP'; }
    else if (!series) { topR = D.rows[0].filter(function (r) { return r.mvp; })[0] || null; topLab = D.maps.length > 1 ? 'MAP MVP' : 'MVP'; }
    var my = by + 54, mxi = mx0 + 20, mwi = mvW - 40;
    if (topR) {
      g.fillStyle = C.dark; g.fillRect(mxi, my, mwi, 104); bevel(g, mxi, my, mwi, 104, false, 2);
      g.font = '24px ' + FONT; var bw = g.measureText(topLab).width + 24; g.fillStyle = C.title; g.fillRect(mxi + 14, my + 14, bw, 36); bevel(g, mxi + 14, my + 14, bw, 36, true, 2);
      g.fillStyle = C.teal; g.fillText(topLab, mxi + 26, my + 33);
      var nx2 = mxi + 14 + bw + 18, tf = topR.c ? fimg[topR.c] : null;
      if (tf) { px(tf, nx2, my + 32 - 17, 48, 33); nx2 += 60; }
      g.font = '44px ' + FONT; g.fillStyle = C.white; g.fillText(fit(g, topR.n || topR.name, mxi + mwi - 14 - nx2), nx2, my + 33);
      g.font = '30px ' + FONT; var lx2 = mxi + 14;
      line(topR).forEach(function (b, i) { if (i) { g.fillStyle = C.lilac; g.fillText('·', lx2, my + 78); lx2 += 22; } g.fillStyle = b[1]; g.fillText(b[0], lx2, my + 78); lx2 += g.measureText(b[0]).width + 12; });
      if (series && D.smvp && D.smvp.mapMvps) { var t2 = D.smvp.mapMvps + ' MAP MVP' + (D.smvp.mapMvps > 1 ? 'S' : ''); g.fillStyle = C.lilac; if (lx2 + 30 + g.measureText(t2).width < mxi + mwi - 10) { g.fillText('·', lx2, my + 78); g.fillText(t2, lx2 + 22, my + 78); } }
      my += 116;
    }
    if (D.maps.length > 1) {
      var mh = Math.min(40, (by + BH - 12 - my) / D.maps.length), ms = Math.min(30, Math.round(mh * 0.74));
      g.font = ms + 'px ' + FONT; var mapW = 0; D.maps.forEach(function (m) { mapW = Math.max(mapW, g.measureText(String(m.m).toUpperCase()).width); });
      D.maps.forEach(function (m, i) {
        var cy = my + mh * i + mh / 2, xx = mxi + 14;
        if (m.on) { g.fillStyle = 'rgba(127,255,212,0.10)'; g.fillRect(mxi, cy - mh / 2, mwi, mh); g.fillStyle = C.teal; g.fillRect(mxi, cy - mh / 2, 6, mh); }
        g.font = ms + 'px ' + FONT; g.fillStyle = C.lilac; g.fillText(String(m.m).toUpperCase(), xx, cy); xx += mapW + 20;
        var st = m.rf + '–' + m.ra; g.fillStyle = m.w ? C.teal : C.down; g.fillText(st, xx, cy); xx += g.measureText('00–00').width + 20;
        if (m.mvp) {
          var rr = m.mt != null ? Number(m.mt).toFixed(2) : m.mr != null ? sg1(m.mr) : '', rw = rr ? g.measureText(rr).width : 0, pr = D.rows[0].filter(function (r) { return r.n === m.mvp; })[0], pf = pr && pr.c ? fimg[pr.c] : null;
          if (pf) { var fh = Math.round(ms * 0.8), fw2 = Math.round(fh * 16 / 11); px(pf, xx, cy - fh / 2, fw2, fh); xx += fw2 + 10; }
          g.fillStyle = C.white; g.fillText(fit(g, m.mvp, mxi + mwi - 14 - rw - 16 - xx), xx, cy);
          if (rr) { g.fillStyle = (m.mt != null ? m.mt >= 1 : m.mr >= 0) ? C.teal : C.down; g.fillText(rr, mxi + mwi - 14 - rw, cy); }
        }
      });
    } else {
      // one map: the leaders across both fives
      var all = D.rows[0].map(function (r) { return [r, 0]; }).concat(D.rows[1].map(function (r) { return [r, 1]; }));
      var lead = [['KILLS', function (r) { return r.k; }, function (v) { return v; }], ['ADR', function (r) { return r.adr; }, function (v) { return v; }], ['ENTRY ±', function (r) { return r.ep; }, sgi]];
      var lh = Math.min(40, (by + BH - 12 - my) / lead.length);
      lead.forEach(function (L, i) {
        var best = all.slice().sort(function (a, b) { return L[1](b[0]) - L[1](a[0]); })[0], cy = my + lh * i + lh / 2, xx = mxi + 14;
        g.font = '24px ' + FONT; g.fillStyle = C.lilac; g.fillText(L[0], xx, cy); xx += 130;
        var pf = best[0].c ? fimg[best[0].c] : null; if (pf) { px(pf, xx, cy - 12, 35, 24); xx += 45; }
        g.font = '30px ' + FONT; var v = String(L[2](L[1](best[0]))), vw = g.measureText(v).width;
        g.fillStyle = tcol[best[1]]; g.fillText(fit(g, best[0].n, mxi + mwi - 14 - vw - 16 - xx), xx, cy);
        g.fillStyle = C.white; g.fillText(v, mxi + mwi - 14 - vw, cy);
      });
    }
    return F.canvas;
  }

  // ---- LAURSEN_111 daily recap (4:5): data-gfx-daily = one day of data/lz_daily.json (scripts/lz_daily.mjs) ----
  // date, record and FACEIT elo; six numbers against the games before the day; chips; ARKRWA by game against that baseline;
  // plus stats when the day has them; every game's line; the day by map; mean ARKRWA a day over the window
  var LZ_MAP = { mirage: '#ffd28a', inferno: '#ffab7a', nuke: '#9ee7ff', ancient: '#9eeadf', anubis: '#f2e59a', dust2: '#e8c89e', train: '#c8c7ff', overpass: '#b0ffe3', vertigo: '#d9c3ff' };
  async function buildDaily(win, btn) {
    var o; try { o = JSON.parse(btn.getAttribute('data-gfx-daily')); } catch (e) { return null; }
    var d = o && o.day; if (!d || !d.games || !d.games.length) return null;
    var F = await frame(2160, 2700, 'LAURSEN_111 :: DAILY RECAP', btn.getAttribute('data-gfx-date'));
    var g = F.g, a = d.avg || {}, b = d.base, vs = d.vs || {}, hl = d.hl || {}, GAP = 20;
    function f(px) { g.font = px + 'px ' + FONT; }
    function tw(t) { return g.measureText(String(t)).width; }
    function left(t, x, y, col) { g.fillStyle = col; g.fillText(String(t), x, y); return tw(t); }
    function right(t, x, y, col) { g.fillStyle = col; g.fillText(String(t), x - tw(t), y); }
    function mid(t, x, y, col) { g.fillStyle = col; g.fillText(String(t), x - tw(t) / 2, y); }
    function sg(v, dp) { return v == null ? '—' : (v > 0 ? '+' : v < 0 ? '−' : '') + Math.abs(v).toFixed(dp).replace(/^0\.(?=\d\d)/, dp === 2 ? '0.' : '0.'); }
    function tone(v) { return v > 0 ? C.teal : v < 0 ? C.down : C.white; }
    function mapChip(m, cx, cy, px) {   // the site's map chip, centred on cx
      f(px); var w = tw(m) + px * 0.7, h = px * 1.25;
      g.fillStyle = LZ_MAP[m] || C.lilac; g.fillRect(cx - w / 2, cy - h / 2, w, h); g.fillStyle = 'rgba(0,0,0,0.25)'; g.fillRect(cx - w / 2, cy + h / 2 - 4, w, 4);
      g.fillStyle = C.dark; g.fillText(m, cx - tw(m) / 2, cy); return w;
    }
    var fcSym = document.getElementById('px-faceit10'), fc = fcSym ? await loadImg('data:image/svg+xml;charset=utf-8,' + encodeURIComponent('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 16 16" shape-rendering="crispEdges">' + fcSym.innerHTML + '</svg>')) : null;
    var lgMark = await loadImg('{{ "img/1nt/esea-mark.svg" | relURL }}'), LG = '#0E9648';   // the ESEA mark, for league matches
    var x = F.x, y = F.y, w = F.w;

    // header: date; league result (each series one result, with the ESEA mark) and the PUG record apart; FACEIT elo and its change
    var hh = 272; well(g, x, y, w, hh);
    f(112); left(String(o.label || d.day).toUpperCase(), x + 36, y + 100, C.white);
    f(48); left(d.n + (d.n === 1 ? ' GAME' : ' GAMES') + ' · ' + d.rounds + ' ROUNDS', x + 36, y + 212, C.lilac);
    var ex = x + w - 36, BG = 76;
    if (d.elo) {
      f(96); var et = d.elo.to.toLocaleString('en-US'), ew = tw(et);
      right(et, ex, y + 100, C.white); if (fc) g.drawImage(fc, ex - ew - 24 - 96, y + 100 - 48, 96, 96);
      f(48); var dt = sg(d.elo.d, 0); right(dt, ex, y + 212, tone(d.elo.d)); right('FACEIT', ex - tw(dt) - 20, y + 212, C.lilac);
      ex -= ew + 24 + 96 + BG;
    }
    if (d.pug) {
      f(112); var pr = d.pug.w + '-' + d.pug.l, pw0 = tw(pr); right(pr, ex, y + 100, d.pug.w > d.pug.l ? C.teal : d.pug.w < d.pug.l ? C.down : C.white);
      f(48); right('PUGS', ex, y + 212, C.lilac); ex -= Math.max(pw0, tw('PUGS')) + BG;
    }
    if (d.lg && d.lg.series && d.lg.series.length) {
      var sr = d.lg.series, one = sr.length === 1, lt = one ? (sr[0].win ? 'W ' : 'L ') + sr[0].score : sr.map(function (q) { return q.win ? 'W' : 'L'; }).join(' ');
      f(112); var lw0 = tw(lt), MK = 104, room = ex - (x + 36 + 600), bwid = MK + 24 + lw0;
      right(lt, ex, y + 100, one ? (sr[0].win ? C.teal : C.down) : C.white);
      if (!one) { var px2 = ex - lw0; sr.forEach(function (q) { var ch = q.win ? 'W' : 'L'; left(ch, px2, y + 100, q.win ? C.teal : C.down); px2 += tw(ch + ' '); }); }
      if (lgMark) g.drawImage(lgMark, ex - lw0 - 24 - MK, y + 100 - MK / 2, MK, MK);
      f(48); var ll = one ? 'LEAGUE' + (sr[0].opp ? ' VS ' + String(sr[0].opp).toUpperCase() : '') : 'LEAGUE · ' + sr.length + ' SERIES'; ll = fit(g, ll, Math.max(bwid, Math.min(room, 620)));
      right(ll, ex, y + 212, C.lilac);
    }
    y += hh + GAP;

    // six numbers, each over its gap to the games before the day
    var T = [['RATING', a.rating, 2, 'rating'], ['ARKRWA', a.rwa, 1, 'rwa', true], ['K/D', a.kd, 2, 'kd'], ['ADR', a.adr, 1, 'adr'], ['HS%', a.hs, 0, 'hs'], ['KPR', a.kpr, 2, 'kpr']];
    var th = 252, tw6 = (w - GAP * 5) / 6;
    T.forEach(function (t, i) {
      var tx = x + i * (tw6 + GAP), v = t[1], dv = vs[t[3]];
      g.fillStyle = C.face; g.fillRect(tx, y, tw6, th); bevel(g, tx, y, tw6, th, true, 3);
      f(32); left(t[0], tx + 24, y + 40, C.lilac);
      f(96); left(v == null ? '—' : t[4] ? sg(v, t[2]) : Number(v).toFixed(t[2]), tx + 24, y + 124, t[4] ? tone(v) : C.white);
      if (dv && b) { f(48); var dl = sg(dv.d, t[2]), lw2 = left(dl, tx + 24, y + 208, tone(dv.d)); f(32); left('L' + b.n, tx + 24 + lw2 + 14, y + 212, C.lilac); }
    });
    y += th + GAP;

    // chips: counts of the day
    var chips = [];
    if (o.role && d.plus && d.plus.role != null) chips.push(['ROLE+', String(d.plus.role), d.plus.role >= 100 ? C.teal : C.down]);
    if (d.mvps) chips.push(['MVP', String(d.mvps), C.teal]);
    if (hl.k5) chips.push(['ACE', String(hl.k5), C.teal]);
    if (hl.k4) chips.push(['4K', String(hl.k4), C.teal]);
    if (hl.k3) chips.push(['3K', String(hl.k3), C.white]);
    if (hl.ow != null) chips.push(['OPEN', hl.ow + '-' + hl.ol, hl.ow > hl.ol ? C.teal : hl.ow < hl.ol ? C.down : C.white]);
    if (hl.cl) chips.push(['CLUTCH', String(hl.cl), C.teal]);
    if (d.pr && d.pr.d) chips.push(['PREMIER', sg(d.pr.d, 0), tone(d.pr.d)]);
    if (hl.best && d.n > 1) chips.push(['BEST', hl.best.map.toUpperCase() + ' ' + (hl.best.rating != null ? Number(hl.best.rating).toFixed(2) : sg(hl.best.rwa, 1)), hl.best.rating != null ? tone(hl.best.rating - 1) : tone(hl.best.rwa)]);
    if (chips.length) {
      var ch = 88; f(48);
      var cws = chips.map(function (c) { return tw(c[0]) + 20 + tw(c[1]) + 56; }), tot = cws.reduce(function (s, v) { return s + v; }, 0), cg = Math.min(40, (w - tot) / Math.max(1, chips.length - 1));
      while (tot + cg * (chips.length - 1) > w && chips.length > 1) { chips.pop(); cws.pop(); tot = cws.reduce(function (s, v) { return s + v; }, 0); cg = Math.min(40, (w - tot) / Math.max(1, chips.length - 1)); }
      var grow = (w - tot - cg * (chips.length - 1)) / chips.length, cx = x;
      chips.forEach(function (c, i) {
        var cw = cws[i] + grow; g.fillStyle = C.well; g.fillRect(cx, y, cw, ch); bevel(g, cx, y, cw, ch, false, 3);
        var inner = tw(c[0]) + 20 + tw(c[1]), sx = cx + (cw - inner) / 2;
        left(c[0], sx, y + ch / 2, C.lilac); left(c[1], sx + tw(c[0]) + 20, y + ch / 2, c[2]); cx += cw + cg;
      });
      y += ch + GAP;
    }

    var SRC = { faceit: 'FACEIT', premier: 'PREMIER', comp: 'COMP', esea: 'ESEA' };
    // heights: the table takes what its rows need, the chart the rest
    var n = d.games.length, rowsN = n + 2 + (b ? 1 : 0) + (d.lg ? 1 : 0) + (d.pug ? 1 : 0), hasPlus = !!d.plus, plusH = hasPlus ? 136 : 0, botH = 408;
    var rest = F.y + F.h - y - botH - GAP - (hasPlus ? plusH + GAP : 0);
    var rowH = Math.min(92, Math.floor((rest - 500 - GAP) / rowsN)), tabH = rowH * rowsN + 8, chH = rest - tabH - GAP;
    if (chH > 620) { rowH = Math.min(104, Math.floor((rest - 620 - GAP) / rowsN)); tabH = rowH * rowsN + 8; chH = rest - tabH - GAP; }

    // ARK Rating by game, in order, around 1.00, against the baseline (a recap is a description: the rating leads, ARKRWA sits in the table)
    well(g, x, y, w, chH);
    var rt = function (q) { return q && q.rating != null ? q.rating - 1 : null; }, r2s = function (v) { return Number(v).toFixed(2); };
    f(48); left('RATING BY GAME', x + 32, y + 52, C.lilac);
    if (b && b.rating != null) { var kt = 'L' + b.n + ' ' + r2s(b.rating); right(kt, x + w - 32, y + 52, '#c8a2ff'); g.fillStyle = '#c8a2ff'; g.fillRect(x + w - 32 - tw(kt) - 76, y + 50, 56, 6); }
    var M = 0.4; d.games.forEach(function (q) { if (rt(q) != null) M = Math.max(M, Math.abs(rt(q))); }); if (rt(b) != null) M = Math.max(M, Math.abs(rt(b)));
    var labH = 176, px0 = x + 32, pw = w - 64, py0 = y + 100 + 56, ph = chH - 100 - 56 - labH - 56, zy = py0 + ph / 2, cw2 = pw / n, bw = Math.min(220, cw2 * 0.5);
    var labs2 = [];
    d.games.forEach(function (q, i) {
      var cx = px0 + cw2 * (i + 0.5);
      var isLg = q.src === 'esea';
      g.fillStyle = isLg ? 'rgba(91,70,194,0.38)' : 'rgba(36,26,58,0.35)'; g.fillRect(px0 + cw2 * i + 6, y + 96, cw2 - 12, chH - 96 - 8);
      if (isLg) { g.fillStyle = LG; g.fillRect(px0 + cw2 * i + 6, y + chH - 14, cw2 - 12, 6); }
      if (rt(q) != null) {
        var rv = rt(q), bh = Math.max(4, Math.abs(rv) / M * (ph / 2)); g.fillStyle = rv >= 0 ? C.teal : C.down; g.fillRect(cx - bw / 2, rv >= 0 ? zy - bh : zy, bw, bh);
        labs2.push([r2s(q.rating), cx, rv >= 0 ? zy - bh - 34 : zy - 34, isLg]);  // a bar under the line carries its number over it, clear of the map tag
      }
      var ly = y + chH - labH;
      mapChip(q.map, cx, ly + 10, n > 6 ? 32 : 48);
      f(n > 6 ? 32 : 48); var sc = (q.win ? 'W ' : 'L ') + q.score; mid(sc, cx, ly + 78, q.win ? C.teal : C.down);
      f(32); var st = (isLg ? 'LEAGUE' : SRC[q.src]) + (q.mvp ? ' · MVP' : ''), sw0 = tw(st), mk0 = isLg && lgMark ? 40 : 0;
      if (mk0) g.drawImage(lgMark, cx - (sw0 + mk0 + 10) / 2, ly + 130 - 20, 40, 40);
      left(st, cx - (sw0 + mk0 + (mk0 ? 10 : 0)) / 2 + mk0 + (mk0 ? 10 : 0), ly + 132, isLg ? C.teal : C.lilac);
    });
    g.fillStyle = C.lilac; g.fillRect(px0, zy - 2, pw, 4);
    if (rt(b) != null) { var by = zy - rt(b) / M * (ph / 2); g.fillStyle = '#c8a2ff'; for (var dx = 0; dx < pw; dx += 32) g.fillRect(px0 + dx, by - 3, 20, 6); }
    // the numbers go on last, each on a plate of its column's colour, so neither line runs through one
    f(48); labs2.forEach(function (L) { var lw = tw(L[0]) + 20; g.fillStyle = L[3] ? '#47357c' : '#33274f'; g.fillRect(L[1] - lw / 2, L[2] - 26, lw, 48); mid(L[0], L[1], L[2], C.white); });
    y += chH + GAP;

    // plus stats on the day's rounds: 100 = league average, a bar from 100
    if (hasPlus) {
      var PLS = [['ENTRY+', d.plus.entry], ['DUEL+', d.plus.duel], ['MULTI+', d.plus.multi], ['CLUTCH+', d.plus.clutch], ['UTIL+', d.plus.util], ['SURV+', d.plus.surv]].filter(function (p) { return p[1] != null; });
      var pw6 = (w - GAP * (PLS.length - 1)) / PLS.length;
      PLS.forEach(function (p, i) {
        var tx = x + i * (pw6 + GAP); g.fillStyle = C.face; g.fillRect(tx, y, pw6, plusH); bevel(g, tx, y, pw6, plusH, true, 3);
        f(32); left(p[0], tx + 20, y + 40, C.lilac); f(48); right(String(p[1]), tx + pw6 - 20, y + 44, p[1] >= 100 ? C.teal : C.down);
        var mx = tx + 20, mw = pw6 - 40, my = y + 84, mh = 28, c = Math.max(60, Math.min(140, p[1])), len = Math.abs(c - 100) / 40 * (mw / 2);
        g.fillStyle = C.dark; g.fillRect(mx, my, mw, mh); g.fillStyle = c >= 100 ? C.teal : C.down; g.fillRect(c >= 100 ? mx + mw / 2 : mx + mw / 2 - len, my, Math.max(4, len), mh);
        g.fillStyle = C.white; g.fillRect(mx + mw / 2 - 2, my - 6, 4, mh + 12);
      });
      y += plusH + GAP;
    }

    // every game's line, the day's line and the baseline
    well(g, x, y, w, tabH);
    var size = rowH >= 80 ? 48 : rowH >= 62 ? 40 : 32; f(size);
    var COLS = [['GAME', 372, 'l'], ['MAP', 184, 'l'], ['W/L', 184, 'l'], ['K', 116], ['D', 116], ['A', 96], ['ADR', 141], ['HS%', 98], ['KPR', 112], ['3K+', 104], ['OPEN', 140], ['CL', 72], ['RTG', 112], ['ARKRWA', 146]];   // widths by the widest value at 48 px
    var tx0 = x + 20, tW = w - 40, sumw = COLS.reduce(function (s, c) { return s + c[1]; }, 0), ty = y + 4;
    function row(cells, cols, bold, bg, opt) {
      opt = opt || {};
      if (bg) { g.fillStyle = bg; g.fillRect(x + 4, ty, w - 8, rowH); }
      if (opt.edge) { g.fillStyle = opt.edge; g.fillRect(x + 4, ty, 8, rowH); }
      var cx = tx0;
      COLS.forEach(function (c, i) { var cw = tW * c[1] / sumw, t = cells[i]; if (t != null && t !== '') { f(size); t = String(t); for (var fs1 = size; fs1 > 26 && tw(t) > cw - 12;) f(fs1 -= 2); t = fit(g, t, cw - 12); var mk = !i && opt.mark && lgMark ? Math.round(size * 1.1) : 0; if (mk) g.drawImage(lgMark, cx + 8, ty + (rowH - mk) / 2, mk, mk); if (c[2] === 'l') left(t, cx + 8 + (mk ? mk + 14 : 0), ty + rowH / 2, cols[i] || C.white); else right(t, cx + cw - 8, ty + rowH / 2, cols[i] || C.white); } cx += cw; });
      ty += rowH;
    }
    row(COLS.map(function (c) { return c[0]; }), COLS.map(function () { return C.lilac; }), false, C.face);
    g.fillStyle = C.teal; g.fillRect(x + 4, ty - 4, w - 8, 4);
    function num(v, dp) { return v != null ? Number(v).toFixed(dp) : '—'; }
    [['lg', d.lg], ['pug', d.pug]].forEach(function (G) {
      var P = G[1], isL = G[0] === 'lg'; if (!P) return;
      var pa = P.avg || {}, sr = P.series || [], res = isL ? sr.map(function (q) { return (q.win ? 'W' : 'L') + (sr.length === 1 ? ' ' + q.score : ''); }).join(' ') : P.w + '-' + P.l;
      var win = isL ? (sr.length === 1 ? (sr[0].win ? 1 : -1) : 0) : P.w - P.l;
      row([(isL ? 'LEAGUE ' : 'PUGS ') + res, '', isL && sr.length === 1 && sr[0].bo > 1 ? '' : '', pa.k, pa.d, pa.a, num(pa.adr, 1), pa.hs != null ? pa.hs : '—', num(pa.kpr, 2), '', '', '', num(pa.rating, 2), sg(pa.rwa, 1)],
        [win > 0 ? C.teal : win < 0 ? C.down : C.white, , , , , , , , , , , , pa.rating != null ? tone(pa.rating - 1) : C.white, ], false, 'rgba(91,70,194,0.45)', { mark: isL, edge: isL ? LG : C.lilac });
      d.games.filter(function (q) { return (q.src === 'esea') === isL; }).forEach(function (q, i) {
        var mk = (q.k3 || 0) + (q.k4 || 0) + (q.k5 || 0);
        row([isL ? (q.opp ? String(q.opp).toUpperCase() : 'ESEA') : q.time.replace(/\s/g, '') + ' ' + SRC[q.src], q.map, (q.win ? 'W ' : 'L ') + q.score, q.k, q.d, q.a, num(q.adr, 1), q.hs != null ? q.hs : '—', num(q.kpr, 2), mk, q.ow != null ? q.ow + '-' + q.ol : '—', q.cl != null ? q.cl : '—', num(q.rating, 2), sg(q.rwa, 1)],
          [C.lilac, C.white, q.win ? C.teal : C.down, , , , , , , , q.ow != null ? (q.ow > q.ol ? C.teal : q.ow < q.ol ? C.down : C.white) : C.white, , q.rating != null ? tone(q.rating - 1) : C.white, ], false, i % 2 ? 'rgba(36,26,58,0.35)' : null, { edge: isL ? LG : null });
      });
    });
    g.fillStyle = C.lilac; g.fillRect(x + 4, ty - 2, w - 8, 4);
    row(['DAY', '', '', a.k, a.d, a.a, a.adr != null ? Number(a.adr).toFixed(1) : '—', a.hs != null ? a.hs : '—', a.kpr != null ? Number(a.kpr).toFixed(2) : '—', (hl.k3 || 0) + (hl.k4 || 0) + (hl.k5 || 0), hl.ow != null ? hl.ow + '-' + hl.ol : '—', hl.cl != null ? hl.cl : '—', a.rating != null ? Number(a.rating).toFixed(2) : '—', sg(a.rwa, 1)],
      [C.white, C.white, C.white, , , , , , , , , , a.rating != null ? tone(a.rating - 1) : C.white, ]);
    if (b) { var LV = '#c8a2ff'; row(['L' + b.n + ' BEFORE', '', '', b.k, b.d, b.a, b.adr != null ? Number(b.adr).toFixed(1) : '—', b.hs != null ? b.hs : '—', b.kpr != null ? Number(b.kpr).toFixed(2) : '—', '', '', '', b.rating != null ? Number(b.rating).toFixed(2) : '—', sg(b.rwa, 1)], COLS.map(function () { return LV; })); }
    y += tabH + GAP;

    // the day by map (left) and mean ARK Rating a day over the window (right)
    var lw = Math.round(w * 0.46), rx = x + lw + GAP, rw = w - lw - GAP;
    well(g, x, y, lw, botH); well(g, rx, y, rw, botH);
    f(48); left('MAPS', x + 32, y + 52, C.lilac); f(32); right((d.maps || []).some(function (m) { return m.rating != null; }) ? 'RATING' : 'ARKRWA', x + lw - 250, y + 54, C.lilac); right('BEFORE', x + lw - 32, y + 54, C.lilac);
    var ms = (d.maps || []).slice(0, 4), mrh = Math.min(84, (botH - 100 - 12) / Math.max(1, ms.length)), my0 = y + 100;
    ms.forEach(function (m, i) {
      var cy = my0 + mrh * (i + 0.5);
      if (i % 2 === 0) { g.fillStyle = 'rgba(36,26,58,0.35)'; g.fillRect(x + 4, my0 + mrh * i, lw - 8, mrh); }
      f(48); var cwm = tw(m.map) + 34; mapChip(m.map, x + 32 + cwm / 2, cy, 48);
      f(48); left(m.w + '-' + m.l, x + 32 + 290, cy, m.w > m.l ? C.teal : m.w < m.l ? C.down : C.white);
      if (m.rating != null) { right(r2s(m.rating), x + lw - 250, cy, tone(m.rating - 1)); right(m.base && m.base.rating != null ? r2s(m.base.rating) : '—', x + lw - 32, cy, '#c8a2ff'); }
      else { right(sg(m.rwa, 1), x + lw - 250, cy, tone(m.rwa)); right(m.base ? sg(m.base.rwa, 1) : '—', x + lw - 32, cy, '#c8a2ff'); }   // a day file from before the map rating
    });
    var st = o.strip || []; f(48); left('RATING BY DAY', rx + 32, y + 52, C.lilac);
    if (st.length) {
      var SM = 0.25; st.forEach(function (s) { if (s.r != null) SM = Math.max(SM, Math.abs(s.r - 1)); });
      var sx0 = rx + 32, sw = rw - 64, sc2 = sw / st.length, sy0 = y + 108, sh = botH - 108 - 76, szy = sy0 + sh / 2, sbw = Math.max(12, Math.floor(sc2 * 0.62));
      st.forEach(function (s, i) {
        var cx = sx0 + sc2 * (i + 0.5), cur = s.d === d.day;
        if (cur) { g.fillStyle = 'rgba(200,199,255,0.16)'; g.fillRect(sx0 + sc2 * i, sy0 - 8, sc2, sh + 76); }
        if (s.r != null) { var sv = s.r - 1, bh = Math.max(4, Math.abs(sv) / SM * (sh / 2)); g.fillStyle = sv >= 0 ? C.teal : C.down; g.globalAlpha = cur ? 1 : 0.6; g.fillRect(cx - sbw / 2, sv >= 0 ? szy - bh : szy, sbw, bh); g.globalAlpha = 1; }
        if (st.length <= 14) { f(32); var p = s.d.split('-'), lb = st.length > 9 ? String(+p[2]) : +p[1] + '/' + +p[2]; mid(lb, cx, y + botH - 40, cur ? C.white : C.lilac); }
      });
      g.fillStyle = C.lilac; g.fillRect(sx0, szy - 2, sw, 4);
    }
    return F.canvas;
  }

  // ---- LAURSEN_111 social data: count, change, pace, goal progress bars, latest milestone per network ----
  async function buildSocial(win, btn) {
    var d; try { d = JSON.parse(btn.getAttribute('data-gfx-social')); } catch (e) { return null; }
    if (!d || !d.length) return null;
    var F = await frame(2400, 1350, btn.getAttribute('data-gfx-title') || 'LAURSEN_111 :: SOCIAL DATA', btn.getAttribute('data-gfx-date'));
    var g = F.g, gap = 24, cw = (F.w - gap * (d.length - 1)) / d.length;
    function bar(x, y, w, h, f, m) {
      var n = 20, cg = 4, bw = (w - cg * (n - 1)) / n, on = Math.floor(Math.max(0, Math.min(1, f)) * n), mk = m == null || m < 0 ? -1 : Math.min(n - 1, Math.floor(m * n));
      for (var i = 0; i < n; i++) {
        var bx = x + i * (bw + cg);
        g.fillStyle = i < on ? (mk >= 0 && on < mk ? C.lilac : C.teal) : C.dark; g.fillRect(bx, y, bw, h);
        if (i === mk) { g.fillStyle = C.white; g.fillRect(bx, y - 6, bw, 4); g.fillRect(bx, y + h + 2, bw, 4); }
      }
    }
    d.forEach(function (n, k) {
      var x = F.x + k * (cw + gap), y = F.y; well(g, x, y, cw, F.h);
      var px = x + 32, pw = cw - 64, yy = y + 70;
      g.font = '44px ' + FONT; g.fillStyle = C.lilac; g.fillText(String(n.n).toUpperCase(), px, yy);
      yy += 150; g.font = '150px ' + FONT; g.fillStyle = C.white; g.fillText(fit(g, n.c, pw), px, yy);
      yy += 110; g.font = '40px ' + FONT; g.fillStyle = C.teal; g.fillText(fit(g, '+' + n.pace + ' / MO' + (n.sub ? '  ·  ' + n.sub : ''), pw), px, yy);
      yy += 50;
      var ng = (n.goals || []).length, gx = ng ? Math.max(0, Math.min(70, Math.floor((y + F.h - (n.last ? 100 : 40) - yy) / ng) - 140)) : 0;   // spare height shared between the goal rows
      (n.goals || []).forEach(function (q) {
        yy += 70 + gx; g.font = '36px ' + FONT; g.fillStyle = C.lilac; g.fillText(fit(g, String(q.l).toUpperCase(), pw * 0.5), px, yy);
        g.fillStyle = C.white; var vt = String(q.v); g.font = '44px ' + FONT; var vw = g.measureText(vt).width; g.fillText(vt, px + pw - vw - (q.p != null ? 130 : 0), yy);
        if (q.p != null) { g.font = '32px ' + FONT; g.fillStyle = C.teal; var pt = q.p; g.fillText(pt, px + pw - g.measureText(pt).width, yy); }
        yy += 30; bar(px, yy, pw, 28, q.f, q.m); yy += 40;
      });
      if (n.last) { g.font = '30px ' + FONT; g.fillStyle = C.lilac; g.fillText(fit(g, n.last, pw), px, y + F.h - 40); }
    });
    return F.canvas;
  }

  // ---- 1NT season overview: record, rank, odds, ratings, map pool, results ----
  async function buildEseaSeason(win, btn) {
    var d; try { d = JSON.parse(btn.getAttribute('data-gfx-season')); } catch (e) { return null; }
    var F = await frame(2400, 1350, '1NT :: ESEA S' + d.season, btn.getAttribute('data-gfx-date'));
    var g = F.g, gap = 24, lw = 760, rx = F.x + lw + gap, rw = F.w - lw - gap;
    well(g, F.x, F.y, lw, F.h); well(g, rx, F.y, rw, F.h);
    var x = F.x + 40, y = F.y + 60;
    await n1Logo(g, x, y - 20, 128);
    g.font = '40px ' + FONT; g.fillStyle = C.lilac; g.fillText('S' + d.season + ' RECORD', x + 160, y + 4);
    g.font = '176px ' + FONT; g.fillStyle = C.white; g.fillText(d.w + '-' + d.l, x + 156, y + 120);
    y += 230;
    g.font = '44px ' + FONT;
    if (d.rank) { g.fillStyle = C.teal; g.fillText(d.rank + (d.pts != null ? ' · ' + d.pts + ' pts' : ''), x, y); y += 60; g.font = '36px ' + FONT; g.fillStyle = C.lilac; g.fillText(fit(g, d.board || '', lw - 80), x, y); y += 70; }
    // tiles
    var tiles = [['MAPS', d.mapsW + '-' + d.mapsL], ['ROUNDS', d.rf + '-' + d.ra], ['PLAYOFFS', d.pPo != null ? d.pPo + '%' : '—'], ['STAY IN MAIN', d.pSafe != null ? d.pSafe + '%' : '—']];
    var tw = (lw - 80 - 24) / 2, th = 150;
    tiles.forEach(function (t, i) {
      var tx = x + (i % 2) * (tw + 24), ty = y + Math.floor(i / 2) * (th + 24);
      g.fillStyle = C.face; g.fillRect(tx, ty, tw, th); bevel(g, tx, ty, tw, th, true, 3);
      g.font = '32px ' + FONT; g.fillStyle = C.lilac; g.fillText(t[0], tx + 20, ty + 42);
      g.font = '72px ' + FONT; g.fillStyle = C.white; g.fillText(t[1], tx + 20, ty + 105);
    });
    y += 2 * (th + 24) + 30;
    // results strip
    g.font = '32px ' + FONT;
    (d.results || []).slice(-6).forEach(function (r) {
      if (y > F.y + F.h - 90) return;
      g.fillStyle = r.r === 'W' ? C.teal : C.down; g.fillText(r.r, x, y);
      g.fillStyle = C.lilac; g.fillText(fit(g, (r.s ? r.s[0] + '-' + r.s[1] + ' ' : '') + 'vs ' + r.o + (r.m ? ' (' + r.m + ')' : ''), lw - 140), x + 50, y); y += 46;
    });
    if (d.next) { g.fillStyle = C.white; g.fillText(fit(g, 'next: vs ' + d.next, lw - 80), x, F.y + F.h - 40); }
    // right: ARK Rating bars
    var bx = rx + 40, by = F.y + 60, bw = rw - 80;
    g.font = '40px ' + FONT; g.fillStyle = C.lilac; g.fillText('ARK RATING · K/D · ADR · MVPs', bx, by); by += 60;
    var pl = (d.players || []).slice(0, 7), maxR = Math.max(1.4, Math.max.apply(null, pl.map(function (p) { return p.r || 0; })) + 0.05);
    var nameW = 300, statW = 420, barW = bw - nameW - statW, rowH = 74;
    pl.forEach(function (p) {
      var cy = by + rowH / 2, len = barW * (p.r || 0) / maxR;
      g.font = '36px ' + FONT; g.fillStyle = C.white; g.fillText(fit(g, p.n, nameW - 20), bx, cy);
      g.fillStyle = C.dark; g.fillRect(bx + nameW, cy - 22, barW, 44);
      g.fillStyle = (p.r || 0) >= 1 ? C.teal : C.down; g.fillRect(bx + nameW, cy - 18, len, 36);
      var one = bx + nameW + barW / maxR; g.fillStyle = C.white; g.fillRect(one - 1, cy - 28, 3, 56);
      g.fillStyle = C.dark; g.font = '32px ' + FONT; if (len > 110) g.fillText((p.r || 0).toFixed(2), bx + nameW + 12, cy);
      g.fillStyle = C.lilac; g.fillText(fit(g, (p.kd != null ? p.kd.toFixed(2) : '—') + ' · ' + (p.adr != null ? p.adr.toFixed(1) : '—') + ' · ' + (p.mvp || 0) + ' MVP', statW - 20), bx + nameW + barW + 20, cy);
      by += rowH;
    });
    // map pool
    by += 30; g.font = '40px ' + FONT; g.fillStyle = C.lilac; g.fillText('MAP POOL', bx, by); by += 56;
    (d.pool || []).slice(0, Math.max(1, Math.floor((F.y + F.h - by - 20) / 60))).forEach(function (m) {
      var n = m.w + m.l, cy = by + 26;
      g.font = '36px ' + FONT; g.fillStyle = C.white; g.fillText(m.m, bx, cy);
      g.fillStyle = C.dark; g.fillRect(bx + nameW, cy - 18, barW, 36);
      g.fillStyle = C.teal; g.fillRect(bx + nameW, cy - 14, n ? barW * m.w / n : 0, 28);
      g.fillStyle = C.lilac; g.font = '32px ' + FONT; g.fillText(m.w + '-' + m.l + ' · ' + (m.rd > 0 ? '+' : '') + m.rd, bx + nameW + barW + 20, cy);
      by += 60;
    });
    return F.canvas;
  }

  // ---- 1NT season summary (n1season.html, data/esea_seasons.json): summary card + round diff card ----
  var N1LOGO = null;
  async function n1Logo(g, x, y, size) {
    var li = await (N1LOGO || (N1LOGO = loadImg('{{ "img/1nt/1nt-logo-800.webp" | relURL }}')));   // the team's own logo (Noah, Nov 30: never the pixel redraw), an 800 px copy drawn smooth
    if (li) drawLogo(g, li, x, y, size, size);
  }
  function sgn(v) { return (v > 0 ? '+' : '') + v; }
  function n1Tiles(g, x, y, w, tiles, cols, th) {
    var gp = 24, tw = (w - gp * (cols - 1)) / cols;
    tiles.forEach(function (t, i) {
      var tx = x + (i % cols) * (tw + gp), ty = y + Math.floor(i / cols) * (th + gp);
      g.fillStyle = C.face; g.fillRect(tx, ty, tw, th); bevel(g, tx, ty, tw, th, true, 3);
      // label over value as one block, centred in the tile; a tall tile gets a bigger value instead of empty space
      var vf = Math.max(36, Math.min(88, th - 72, Math.round(th * 0.42))); g.font = vf + 'px ' + FONT; while (vf > 36 && g.measureText(t[1]).width > tw - 40) { vf -= 4; g.font = vf + 'px ' + FONT; }
      var by0 = ty + Math.max(8, (th - (32 + 14 + vf)) / 2);
      g.font = '32px ' + FONT; g.fillStyle = C.lilac; g.fillText(fit(g, t[0], tw - 40), tx + 20, by0 + 16);
      g.font = vf + 'px ' + FONT; g.fillStyle = t[2] || C.white; g.fillText(fit(g, t[1], tw - 40), tx + 20, by0 + 32 + 14 + vf / 2);
    });
    return Math.ceil(tiles.length / cols) * (th + gp);
  }
  function sumData(btn) { try { return JSON.parse(btn.getAttribute('data-gfx-sum')); } catch (e) { return null; } }
  // one 4:5 card per season: record + tiles, round diff by match (bars, W/L + opponent under each) with the
  // cumulative line, round diff by map + round tiles, every player's line that season
  async function buildEseaSummary(win, btn) {
    var d = sumData(btn); if (!d) return null;
    var F = await frame(2160, 2700, '1NT :: ESEA S' + d.season + ' SUMMARY', btn.getAttribute('data-gfx-date'));
    var g = F.g, gap = 24, ms = d.matches || [], rd = d.rf - d.ra, y0 = F.y;
    // 1. header: logo, division, record; tiles right
    var hh = 360; well(g, F.x, y0, F.w, hh);
    var x = F.x + 40, y = y0 + 40;
    await n1Logo(g, x, y + 40, 200);
    var dv = 'S' + d.season + ' · ' + (d.div || '').toUpperCase(); g.font = '44px ' + FONT; g.fillStyle = C.lilac; g.fillText(fit(g, dv, 760), x + 240, y + 40);
    g.font = '200px ' + FONT; g.fillStyle = C.white; g.fillText(d.w + '-' + d.l, x + 232, y + 190);
    var tx = F.x + 1060, tw = F.x + F.w - 40 - tx;
    n1Tiles(g, tx, y, tw, [['MAPS', d.mapsW + '-' + d.mapsL], ['ROUND DIFF', sgn(rd), rd >= 0 ? C.teal : C.down], ['ROUNDS', d.rf + '-' + d.ra],
      d.current ? ['PLAYED', ms.length + '/' + (d.total || ms.length)] : ['PLAYOFFS', d.playoffs ? 'YES' : 'NO']], 2, 136);
    y0 += hh + gap;
    // 2. round diff by match + cumulative; playoffs on a faint band
    var ch = 700; well(g, F.x, y0, F.w, ch);
    var x0 = F.x + 90, w0 = F.w - 130 - 230, top = y0 + 80, ph = ch - 80 - 130, mid = top + ph / 2, n = Math.max(ms.length, 1), slot = w0 / n;
    var M = 5; ms.forEach(function (m) { if (m.rd != null) M = Math.max(M, Math.abs(m.rd)); M = Math.max(M, Math.abs(m.cum || 0)); });
    var Y = function (v) { return Math.round(mid - v / M * (ph / 2 - 6)); };
    g.font = '36px ' + FONT; g.fillStyle = C.lilac; g.fillText('ROUND DIFF · BY MATCH · CUMULATIVE', F.x + 40, y0 + 40);
    ms.forEach(function (m, i) { if (m.po) { g.fillStyle = 'rgba(200,199,255,0.10)'; g.fillRect(x0 + i * slot, top, slot, ph); } });
    g.fillStyle = C.lilac; g.fillRect(x0, mid - 1, w0, 3);
    g.font = '28px ' + FONT; [M, -M].forEach(function (v) { g.fillText(sgn(v), x0 - 16 - g.measureText(sgn(v)).width, Y(v)); });
    var bwid = Math.max(8, Math.floor(slot * 0.6)), pts = [];
    ms.forEach(function (m, i) {
      var cx = x0 + i * slot + slot / 2, bxp = Math.round(cx - bwid / 2);
      if (m.ff) { g.fillStyle = C.lilac; g.fillRect(bxp, mid - 5, bwid, 10); }
      else { var y1 = Y(m.rd); g.fillStyle = m.rd >= 0 ? C.teal : C.down; g.fillRect(bxp, Math.min(y1, mid), bwid, Math.max(4, Math.abs(y1 - mid))); }
      pts.push([cx, Y(m.cum || 0)]);
      var cs = Math.min(64, Math.floor(slot - 10)), cy = top + ph + 20;   // W/L cell
      g.fillStyle = m.res === 'W' ? C.teal : C.down; g.fillRect(cx - cs / 2, cy, cs, cs); bevel(g, cx - cs / 2, cy, cs, cs, true, 3);
      g.font = Math.round(cs * 0.5) + 'px ' + FONT; g.fillStyle = C.dark; var lab = m.ff ? 'FF' : m.res; g.fillText(lab, cx - g.measureText(lab).width / 2, cy + cs * 0.48);
      g.font = Math.min(24, Math.round(slot * 0.2)) + 'px ' + FONT; g.fillStyle = C.lilac; var o = fit(g, m.opp, slot - 6); g.fillText(o, cx - g.measureText(o).width / 2, cy + cs + 28);
    });
    g.fillStyle = C.white;
    for (var i = 0; i < pts.length; i++) {
      var p = pts[i]; g.fillRect(p[0] - 9, p[1] - 9, 18, 18);
      if (i) { var q = pts[i - 1]; g.fillRect(q[0], q[1] - 3, p[0] - q[0], 6); g.fillRect(p[0] - 3, Math.min(p[1], q[1]), 6, Math.abs(p[1] - q[1])); }
    }
    var last = ms.length ? ms[ms.length - 1].cum || 0 : 0, rx0 = x0 + w0 + 40;
    g.font = '30px ' + FONT; g.fillStyle = C.lilac; g.fillText('TOTAL', rx0, top + 20);
    g.font = '88px ' + FONT; g.fillStyle = last >= 0 ? C.teal : C.down; g.fillText(sgn(last), rx0, top + 96);
    y0 += ch + gap;
    // 3. round diff by map (diverging bars) | round tiles
    var mh = 500, lw = Math.round(F.w * 0.52), rx = F.x + lw + gap, rw = F.w - lw - gap;
    well(g, F.x, y0, lw, mh); well(g, rx, y0, rw, mh);
    g.font = '36px ' + FONT; g.fillStyle = C.lilac; g.fillText('ROUND DIFF · BY MAP', F.x + 40, y0 + 40);
    var mp = (d.maps || []).slice(0, 7), mm = 1; mp.forEach(function (m) { mm = Math.max(mm, Math.abs(m.rf - m.ra)); });
    var mx = F.x + 40, mw = lw - 80, rowH = Math.min(60, Math.floor((mh - 90) / Math.max(mp.length, 1))), nameW = 200, recW = 230, barW = mw - nameW - recW, bmid = mx + nameW + barW / 2, ry = y0 + 76;
    mp.forEach(function (m) {
      var cy = ry + rowH / 2, r = m.rf - m.ra, len = barW / 2 * Math.abs(r) / mm;
      g.font = Math.min(36, rowH - 20) + 'px ' + FONT; g.fillStyle = C.white; g.fillText(m.map, mx, cy);
      g.fillStyle = C.dark; g.fillRect(mx + nameW, cy - 16, barW, 32);
      g.fillStyle = r >= 0 ? C.teal : C.down; g.fillRect(r >= 0 ? bmid : bmid - len, cy - 12, Math.max(len, 3), 24);
      g.fillStyle = C.lilac; g.fillRect(bmid - 1, cy - 22, 3, 44);
      g.fillText(m.w + '-' + m.l, mx + nameW + barW + 24, cy);
      var t = sgn(r); g.fillStyle = r >= 0 ? C.teal : C.down; g.fillText(t, mx + mw - g.measureText(t).width, cy);
      ry += rowH;
    });
    var all = []; ms.forEach(function (m) { (m.maps || []).forEach(function (x) { all.push(x); }); });
    var close = all.filter(function (x) { return Math.abs(x.rf - x.ra) <= 3; }), cw = close.filter(function (x) { return x.rf > x.ra; }).length;
    var byd = mp.slice().sort(function (a, b) { return (b.rf - b.ra) - (a.rf - a.ra); }), best = byd[0], worst = byd[byd.length - 1];
    var per = all.length ? rd / all.length : 0;
    n1Tiles(g, rx + 30, y0 + 30, rw - 60, [['PER MAP', (per > 0 ? '+' : '') + per.toFixed(1), per >= 0 ? C.teal : C.down], ['WITHIN 3 RDS', cw + '-' + (close.length - cw)],
      ['BEST MAP', best ? best.map + ' ' + sgn(best.rf - best.ra) : '—'], ['WORST MAP', worst && worst !== best ? worst.map + ' ' + sgn(worst.rf - worst.ra) : '—']], 2, Math.floor((mh - 60 - 24) / 2));
    y0 += mh + gap;
    // 4. players, this season only
    var ph2 = F.y + F.h - y0; well(g, F.x, y0, F.w, ph2);
    var bx = F.x + 40, bw = F.w - 80, by = y0 + 44;
    var cols2 = [['PLAYER', 0, 'l'], ['MAPS', 0.36, 'r'], ['ARK', 0.47, 'r'], ['ARKRWA', 0.57, 'r'], ['RATING', 0.68, 'r'], ['K/D', 0.77, 'r'], ['ADR', 0.86, 'r'], ['HS%', 0.95, 'r']];
    var colX = function (c) { return bx + bw * (c[2] === 'r' ? c[1] + 0.05 : c[1]); };
    g.font = '30px ' + FONT; g.fillStyle = C.lilac;
    cols2.forEach(function (c) { var cx = colX(c); g.fillText(c[0], c[2] === 'r' ? cx - g.measureText(c[0]).width : cx, by); });
    by += 28; g.fillStyle = C.dark; g.fillRect(bx, by, bw, 3); by += 10;
    var pl = (d.players || []).slice(0, 10), rowP = Math.min(112, Math.floor((y0 + ph2 - 20 - by) / Math.max(pl.length, 1))), fs = Math.min(56, Math.round(rowP * 0.5));
    for (var j = 0; j < pl.length; j++) {
      var P = pl[j], cy2 = by + rowP / 2;
      if (j % 2) { g.fillStyle = 'rgba(36,26,58,0.35)'; g.fillRect(bx - 12, by, bw + 24, rowP); }
      var img = P.country ? await flagImg(String(P.country).toLowerCase()) : null, nx = bx;
      if (img) { g.drawImage(img, nx, cy2 - fs * 0.38, fs * 1.1, fs * 0.76); nx += fs * 1.1 + 16; }
      g.font = fs + 'px ' + FONT; g.fillStyle = C.white; g.fillText(fit(g, P.name, bw * 0.33 - (nx - bx)), nx, cy2);
      var vals = [String(P.maps), P.rating != null ? Number(P.rating).toFixed(2) : '—', P.rwa != null ? (P.rwa > 0 ? '+' : '') + Number(P.rwa).toFixed(1) : '—', P.hltv != null ? Number(P.hltv).toFixed(2) : '—', P.kd != null ? Number(P.kd).toFixed(2) : '—', P.adr != null ? Number(P.adr).toFixed(1) : '—', P.hs != null ? String(P.hs) : '—'];
      vals.forEach(function (v, k) {
        var c = cols2[k + 1], cx = colX(c);
        g.fillStyle = k === 1 && P.rating != null ? (P.rating >= 1 ? C.teal : C.down) : k === 2 && P.rwa != null ? (P.rwa >= 0 ? C.teal : C.down) : C.white;   // a season card is a description: ARK Rating leads
        g.font = (k === 1 ? fs : fs - 6) + 'px ' + FONT; g.fillText(v, cx - g.measureText(v).width, cy2);
      });
      by += rowP;
    }
    return F.canvas;
  }

  // ---- 1NT next match: fanGFX (for fans) and teamGFX (for us) ----
  // FACEIT elo: the 9 x 9 pixel mark (px-faceit in scripts/pixelart.py) in teal, then the number; returns the width drawn
  var FACEIT_PX = ['.......##', '......###', '.....####', '....#####', '#########', '#########', '......###', '......###', '......###'];
  function drawFaceit(g, x, cy, size) {
    var u = Math.max(1, Math.round(size / 9)), y = Math.round(cy - u * 4.5); g.fillStyle = C.teal;
    FACEIT_PX.forEach(function (r, ry) { for (var cx = 0; cx < 9; cx++) if (r[cx] === '#') g.fillRect(Math.round(x) + cx * u, y + ry * u, u, u); });
    return u * 9;
  }
  function drawElo(g, x, cy, v, size, right) {   // right = the block ends at x
    var t = Number(v).toLocaleString('en-US'), is = Math.round(size * 0.8), u = Math.max(1, Math.round(is / 9)) * 9, gap = Math.round(size * 0.3);
    g.font = size + 'px ' + FONT; var tw = g.measureText(t).width, w = u + gap + tw, x0 = right ? x - w : x, al = g.textAlign;
    drawFaceit(g, x0, cy, is); g.textAlign = 'left'; g.fillStyle = C.white; g.fillText(t, x0 + u + gap, cy); g.textAlign = al;
    return w;
  }
  // a team logo in a sunken square (full colour, smoothed: logos aren't pixelated); 1NT's SVG, the opponent's FACEIT avatar
  function teamLogo(g, img, x, y, size) {
    if (!img) return false;
    g.fillStyle = C.dark; g.fillRect(x, y, size, size); bevel(g, x, y, size, size, false, 4);
    var r = Math.min((size - 16) / img.width, (size - 16) / img.height), lw = img.width * r, lh = img.height * r;
    drawLogo(g, img, x + (size - lw) / 2, y + (size - lh) / 2, lw, lh);
    return true;
  }
  function pvData(btn) { try { return JSON.parse(btn.getAttribute('data-gfx-pv')); } catch (e) { return null; } }
  async function teamRow(g, x, cy, w, p, size, right) {   // flag, name, role, FACEIT elo, ARKRWA, ARK on official maps
    if (!p) return;
    var img = p.country ? await flagImg(String(p.country).toLowerCase()) : null, tx = x;
    if (img) { g.drawImage(img, tx, cy - size * 0.36, size * 1.1, size * 0.76); tx += size * 1.1 + 14; }
    g.font = size + 'px ' + FONT; g.fillStyle = C.white; var nm = fit(g, p.name, w * 0.42 - (p.sub ? size * 1.9 : 0)); g.fillText(nm, tx, cy);
    if (p.sub) {   // the sub chip: yellow, like the box-score icon
      var sx = tx + g.measureText(nm).width + 16, fs = Math.round(size * 0.5); g.font = fs + 'px ' + FONT; var sw = g.measureText('SUB').width + 16;
      g.fillStyle = '#ffd166'; g.fillRect(sx, cy - fs * 0.75, sw, fs * 1.5); g.fillStyle = '#b8860b'; g.fillRect(sx, cy + fs * 0.75 - 3, sw, 3);
      g.fillStyle = C.dark; g.fillText('SUB', sx + 8, cy);
    }
    g.font = Math.round(size * 0.76) + 'px ' + FONT; g.fillStyle = C.lilac; g.fillText(fit(g, p.role || '', w * 0.22), x + w * 0.5, cy);
    var cx = x + w * 0.74;
    if (p.elo != null) cx += drawElo(g, cx, cy, p.elo, Math.round(size * 0.76)) + 22;
    g.font = Math.round(size * 0.76) + 'px ' + FONT;
    // ARK Rating headlines, ARKRWA beside it smaller (Noah, Nov 30: ARK Rating is the headline number, ARKRWA the support metric)
    var big = Math.round(size * 0.76), small = Math.round(size * 0.6);
    if (p.form != null) {
      var fv = p.form.toFixed(2); g.fillStyle = p.form >= 1 ? C.teal : C.down; g.fillText(fv, cx, cy); cx += g.measureText(fv).width + 18;
      if (p.rwa != null) { g.font = small + 'px ' + FONT; g.fillStyle = C.lilac; g.fillText((p.rwa > 0 ? '+' : '') + Number(p.rwa).toFixed(1), cx, cy); }
    } else if (p.rwa != null) { var rv = (p.rwa > 0 ? '+' : '') + Number(p.rwa).toFixed(1); g.fillStyle = p.rwa >= 0 ? C.teal : C.down; g.fillText(rv, cx, cy); }
    else if (p.elo != null) { g.fillStyle = C.lilac; g.fillText('—', cx, cy); }
  }
  async function buildFan(win, btn) {
    var d = pvData(btn); if (!d) return null;
    var F = await frame(2160, 2700, '1NT vs ' + d.opp + ' :: match day', btn.getAttribute('data-gfx-date'));
    var g = F.g, x = F.x, y = F.y, w = F.w;
    well(g, x, y, w, F.h);
    // header: logos, names, VS with the time and event under it (names stop short of the centre column)
    var hy = y + 120, cw = 560;
    var LS = 240, logos = await Promise.all([d.us, d.them].map(function (t) { return t.logo ? loadImg(t.logo) : null; }));
    var flags = await Promise.all([d.us, d.them].map(function (t) { return t.flag ? flagImg(t.flag) : null; }));
    for (var k = 0; k < 2; k++) teamLogo(g, logos[k], k ? x + w - 60 - LS : x + 60, hy - 60, LS);
    [[d.us, 'left'], [d.them, 'right']].forEach(function (t, k) {
      var tx = k ? x + w - 60 - (logos[k] ? LS + 36 : 0) : x + 60 + (logos[k] ? LS + 36 : 0), al = k ? 'right' : 'left', FK = 4, FG = flags[k] ? 16 * FK + 20 : 0;
      var nw = w / 2 - cw / 2 - 60 - (logos[k] ? LS + 36 : 0), fs = 120, tn = (t[0].rank ? t[0].rank + ' ' : '') + t[0].name;   // headline rank = ARK Ranking; a long name steps down before it's cut
      g.textAlign = al; g.font = fs + 'px ' + FONT; while (fs > 48 && g.measureText(tn).width > nw) { fs -= 8; g.font = fs + 'px ' + FONT; }
      g.fillStyle = C.white; g.fillText(fit(g, tn, nw), tx, hy + 40);
      // the team flag leads the line under the name, so a long name keeps its room
      var sub = t[0].rank ? 'ARK RANKING' + (t[0].tier ? ' · ' + t[0].tier : '') : '';
      var sf = 40; g.font = sf + 'px ' + FONT; while (sub && sf > 30 && g.measureText(sub).width > nw - FG) { sf -= 2; g.font = sf + 'px ' + FONT; } sub = sub ? fit(g, sub, nw - FG) : ''; var swd = sub ? g.measureText(sub).width : 0;
      teamFlag(g, flags[k], k ? tx - swd - FG : tx, hy + 140, FK);
      if (sub) { g.fillStyle = C.teal; g.fillText(sub, k ? tx : tx + FG, hy + 140); }
    });
    g.textAlign = 'center'; g.font = '96px ' + FONT; g.fillStyle = C.lilac; g.fillText('VS', x + w / 2, hy + 20);
    g.font = '38px ' + FONT; g.fillStyle = C.white; g.fillText(fit(g, d.when, cw), x + w / 2, hy + 110);
    g.fillStyle = C.lilac; g.fillText(fit(g, d.event, cw), x + w / 2, hy + 160);
    // tale of the tape: one labelled row per number, 1NT left of the label, the opponent right of it
    var rows = [['STANDINGS', d.us.std, d.them.std], ['RECORD', d.us.rec, d.them.rec], ['FACEIT', d.us.elo, d.them.elo]]
      .filter(function (r) { return r[1] != null && r[1] !== '' || r[2] != null && r[2] !== ''; });
    var ry = hy + 260, RR = 58, lx = x + w / 2 - 250, rx = x + w / 2 + 250, bx = x + 60, bw = w - 120;
    rows.forEach(function (r, i) {
      var cy = ry + i * RR; if (i % 2 === 0) { g.fillStyle = 'rgba(36,26,58,0.35)'; g.fillRect(bx, cy - RR / 2 + 3, bw, RR - 6); }
      g.textAlign = 'center'; g.font = '34px ' + FONT; g.fillStyle = C.lilac; g.fillText(r[0], x + w / 2, cy);
      [1, 2].forEach(function (s) {
        var v = r[s]; if (v == null || v === '') return;
        if (r[0] === 'FACEIT') { drawElo(g, s === 1 ? lx : rx, cy, v, 48, s === 1); return; }   // the five's mean FACEIT elo beside the pixel mark
        g.font = '48px ' + FONT; g.fillStyle = C.white; g.textAlign = s === 1 ? 'right' : 'left'; g.fillText(String(v), s === 1 ? lx : rx, cy);
      });
    });
    g.textAlign = 'left';
    // prediction band
    var by = ry + rows.length * RR + 20, bh = 90;
    g.fillStyle = C.down; g.fillRect(bx, by, bw, bh); g.fillStyle = C.teal; g.fillRect(bx, by, bw * d.win / 100, bh);
    g.font = '52px ' + FONT; g.fillStyle = C.dark; g.fillText('1NT ' + d.win + '%', bx + 24, by + bh / 2);
    var r = (100 - d.win) + '% ' + d.opp; g.fillText(r, bx + bw - 24 - g.measureText(r).width, by + bh / 2);
    // tiles: a Bo3 is called as a series (spread in maps, series score), a Bo1 in rounds
    var ty = by + bh + 110, tw = (bw - 48) / 3, TH = 190;
    var tiles = d.series ? [['SERIES SPREAD', d.series.line, d.series.lineSub], ['PROJECTED SERIES', d.series.score, d.series.scoreSub], ['FORMAT', d.bo, d.series.mapsSub]]
      : [['SPREAD', d.line, ''], ['PROJECTED', d.score, ''], ['FORMAT', d.bo, '']];
    tiles.forEach(function (t, i) {
      var tx = bx + i * (tw + 24); g.fillStyle = C.face; g.fillRect(tx, ty - 60, tw, TH); bevel(g, tx, ty - 60, tw, TH, true, 3);
      g.font = '34px ' + FONT; g.fillStyle = C.lilac; g.fillText(fit(g, t[0], tw - 48), tx + 24, ty - 18);
      var tf = 68; g.font = tf + 'px ' + FONT; while (tf > 40 && g.measureText(t[1]).width > tw - 48) { tf -= 4; g.font = tf + 'px ' + FONT; }
      g.fillStyle = C.white; g.fillText(fit(g, t[1], tw - 48), tx + 24, ty + 48);
      if (t[2]) { g.font = '32px ' + FONT; g.fillStyle = C.lilac; g.fillText(fit(g, t[2], tw - 48), tx + 24, ty + 104); }
    });
    ty += TH - 60;
    // Bo3: the three maps the veto leads to, each with 1NT's map win chance
    if (d.series && d.series.maps && d.series.maps.length) {
      var my = ty + 120, mw = (bw - 48) / 3, MH = 160;
      d.series.maps.forEach(function (m, i) {
        var mx = bx + i * (mw + 24); g.fillStyle = C.well; g.fillRect(mx, my - MH / 2, mw, MH); bevel(g, mx, my - MH / 2, mw, MH, false, 3);
        g.font = '30px ' + FONT; g.fillStyle = C.lilac; g.fillText(fit(g, 'MAP ' + (i + 1) + ' · ' + m.by, mw - 40), mx + 20, my - 46);
        g.font = '50px ' + FONT; g.fillStyle = C.white; g.fillText(fit(g, m.map, mw - 200), mx + 20, my + 2);
        g.textAlign = 'right'; g.fillStyle = m.p >= 50 ? C.teal : C.down; g.fillText(m.p + '%', mx + mw - 20, my + 2); g.textAlign = 'left';
        if (m.score) { g.font = '32px ' + FONT; g.fillStyle = C.lilac; g.fillText(fit(g, 'proj. ' + m.score, mw - 40), mx + 20, my + 50); }
      });
      ty = my + MH / 2;
    }
    // lineups
    var ly = ty + 100, nL = (d.five || []).length + (d.theirFive || []).length, room = (F.y + F.h - 130) - ly - 2 * 160 - (d.lineupNote ? 30 : 0);
    var RH = Math.max(64, Math.min(128, Math.floor(room / Math.max(1, nL)))), RS = Math.min(60, Math.round(RH * 0.62));
    for (var k = 0; k < 2; k++) {
      var L = k ? d.theirFive : d.five, label = (k ? d.opp : '1NT').toUpperCase() + ' · PROJECTED FIVE';
      g.font = '48px ' + FONT; g.fillStyle = k ? C.down : C.teal; g.fillText(label, bx, ly);
      g.font = '32px ' + FONT; g.fillStyle = C.lilac; g.fillText('ROLE', bx + 12 + (bw - 24) * 0.5, ly); var hd = L.some(function (q) { return q.rwa != null; }) ? 'FACEIT · ARK · CAREER ARKRWA' : 'FACEIT · ARK', hf = 32;   // preview ARKRWA = career league maps
      while (hf > 20 && g.measureText(hd).width > (bw - 24) * 0.26) { hf--; g.font = hf + 'px ' + FONT; }
      g.fillText(hd, bx + 12 + (bw - 24) * 0.74, ly);
      ly += 90;
      for (var i = 0; i < L.length; i++) { if (i % 2) { g.fillStyle = 'rgba(36,26,58,0.35)'; g.fillRect(bx, ly - RH / 2 + 2, bw, RH - 4); } await teamRow(g, bx + 12, ly, bw - 24, L[i], RS); ly += RH; }
      if (!k && d.lineupNote) { g.font = '34px ' + FONT; g.fillStyle = '#ffd166'; g.fillText(fit(g, 'SUB · ' + d.lineupNote, bw - 24), bx + 12, ly - 14); ly += 30; }
      ly += 70;
    }
    // where to watch
    if (d.watch && d.watch.length) {
      var wy = F.y + F.h - 80; g.font = '48px ' + FONT; g.fillStyle = C.teal; g.fillText('WATCH LIVE', bx, wy);
      // each stream with a pixel icon: a camera for a caster (data/cs.json casters), a player for the five's own streams
      var CAM = ['.##..##.....', '#..##..#....', '.##..##.....', '########...#', '########.###', '############', '########.###', '########...#'], PLR = ['..###..', '.#####.', '.#####.', '..###..', '.......', '#######', '#######'];
      var cast = d.casters || [], wx = bx + 320, wr = bx + bw, k = 6, wf = 48;
      var need = function () { return d.watch.reduce(function (a, h, i) { return a + (i ? g.measureText('  ·  ').width : 0) + (cast.indexOf(h) >= 0 ? CAM : PLR)[0].length * k + 16 + g.measureText('twitch.tv/' + h).width; }, 0); };
      while (wf > 32 && need() > wr - wx) { wf -= 2; k = wf >= 44 ? 6 : 5; g.font = wf + 'px ' + FONT; }   // every stream fits: the line steps down before one drops
      g.fillStyle = C.white;
      d.watch.forEach(function (h, i) {
        var ic = cast.indexOf(h) >= 0 ? CAM : PLR, iw = ic[0].length * k, ih = ic.length * k, t = 'twitch.tv/' + h, sep = i ? '  ·  ' : '';
        if (sep) { g.fillStyle = C.lilac; g.fillText(sep, wx, wy); wx += g.measureText(sep).width; }
        if (wx + iw + 16 + 60 > wr) return;
        wx = Math.round(wx); g.fillStyle = C.lilac; var iy = Math.round(wy - ih / 2);
        ic.forEach(function (row, y) { for (var x = 0; x < row.length; x++) if (row[x] === '#') g.fillRect(wx + x * k, iy + y * k, k, k); });
        wx += iw + 16; g.fillStyle = C.white; var ft = fit(g, t, wr - wx); g.fillText(ft, wx, wy); wx += g.measureText(ft).width;
      });
    }
    return F.canvas;
  }
  // ---- CS2 teamGFX (Noah, Nov 30): one card a team on the ARK Ranking's world ladder. The pack is
  // static/data/cs2teams/<shard>.json (scripts/cs2_teamcards.py): trophy case, finishes, accolades, the five, roster
  // moves, map pool, the latest series and what is scheduled. Official matches only; FACEIT elo, never stars.
  // A button carries data-gfx-tk = the team key (the ARK Ranking dropdown, and the teamGFX button on the 1NT page).
  var CST = {};
  function csShard(k) { var s = 0; k = String(k); for (var i = 0; i < k.length; i++) s += k.charCodeAt(i); return (s & 15).toString(16); }
  function csTeam(k) { var sh = csShard(k); return (CST[sh] || (CST[sh] = fetch('/data/cs2teams/' + sh + '.json').then(function (r) { return r.ok ? r.json() : {}; }).catch(function () { return {}; }))).then(function (d) { return d[k] || null; }); }
  var CS_ICON = {
    cup: ['..ooooooooo..', '.oohmmmmmsoo.', 'o.ohmmmmmso.o', 'o.ohmmmmmso.o', 'o.ohmmmmmso.o', '.oohmmmmmsoo.', '...ohmmmso...', '....ohmso....', '.....oso.....', '.....oso.....', '....ohmso....', '...ohmmmso...', '...ooooooo...'],
    medal: ['rrt.......trr', '.rrt.....trr.', '..rrt...trr..', '...rrt.trr...', '....rrtrr....', '....ooooo....', '...ohhmmmo...', '..ohhmmmmso..', '..ohmmmmmso..', '..ommmmmmso..', '..ommmmmsso..', '...omsssso...', '....ooooo....'],
    up: ['......o......', '.....omo.....', '....ohmso....', '...ohmmmso...', '..ohmmmmmso..', '.ohmmmmmmmso.', 'ooooohmsooooo', '....ohmso....', '....ohmso....', '....ohmso....', '....ohmso....', '....ohmso....', '....ooooo....'],
    globe: ['....ooooo....', '..oohmsmmoo..', '.ohmmsmmsmso.', '.ohmmsmmsmso.', 'ohsssssssssso', 'ohmmsmmsmmmso', 'ohmmsmmsmmmso', 'ohsssssssssso', '.ommsmmsmmso.', '.ommsmmsmmso.', '..oomsmmsoo..', '....ooooo....', '.............'] };
  var CS_METAL = { gold: ['#fff1a8', '#ffd34d', '#c99a1c'], plat: ['#ffffff', '#b9f2ff', '#5fb8d6'], lilac: ['#ffffff', '#c8c7ff', '#8a84d6'], teal: ['#d6fff3', '#7fffd4', '#3fc6a0'] };
  function csIcon(g, ic, metal, x, y, u) {
    var m = CS_METAL[metal] || CS_METAL.teal, col = { o: C.dark, h: m[0], m: m[1], s: m[2], r: C.title, t: C.teal };
    (CS_ICON[ic] || CS_ICON.medal).forEach(function (row, j) { for (var i = 0; i < row.length; i++) { var c = col[row[i]]; if (c) { g.fillStyle = c; g.fillRect(x + i * u, y + j * u, u, u); } } });
  }
  var symCache = {};
  function symImg(id, vb) {   // a sprite from the page's pixel sheet, as an image
    if (id in symCache) return symCache[id];
    var sym = document.getElementById(id);
    if (!sym) return (symCache[id] = Promise.resolve(null));
    return (symCache[id] = loadImg('data:image/svg+xml;charset=utf-8,' + encodeURIComponent('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 ' + vb + ' ' + vb + '" width="' + vb * 4 + '" height="' + vb * 4 + '" shape-rendering="crispEdges">' + sym.innerHTML + '</svg>')));
  }
  var CS_MON = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];
  function csDay(d, yr) { var m = /^(\d{4})-(\d\d)-(\d\d)/.exec(d || ''); return !m ? String(d || '') : yr ? CS_MON[+m[2] - 1] + ' ' + m[1] : CS_MON[+m[2] - 1] + ' ' + (+m[3]); }
  function csWhen(ts) { try { return new Date(ts * 1000).toLocaleString('en-US', { timeZone: 'America/New_York', month: 'short', day: 'numeric', hour: 'numeric', minute: '2-digit' }).replace(',', ' ·') + ' ET'; } catch (e) { return ''; } }
  function csUsd(n) { return n >= 1e6 ? '$' + (n / 1e6).toFixed(n >= 1e7 ? 1 : 2) + 'M' : n >= 1e3 ? '$' + Math.round(n / 1e3) + 'K' : '$' + Math.round(n); }
  function csRight(g, t, xr, cy) { var ta = g.textAlign; g.textAlign = 'right'; g.fillText(t, xr, cy); g.textAlign = ta; }
  async function buildCsTeam(win, btn) {
    var key = btn.getAttribute('data-gfx-tk'), d = await csTeam(key); if (!d) return null;
    var esea = d.kind === 'esea', nt = /1nt$/.test(SITE);
    var F = await frame(2160, 2700, 'CS2 :: ' + d.n + ' :: team', btn.getAttribute('data-gfx-date') || win.getAttribute('data-gfx-date'), nt ? SITE : 'arkndjl.net/cs2#ark-ranking');
    var g = F.g, x = F.x + 36, y = F.y + 40, w = F.w - 72, bottom = F.y + F.h - 36, gap = 24;
    well(g, F.x, F.y, F.w, F.h);
    // everything a row draws is loaded first: logos, flags, the FACEIT badge
    var logoSrc = d.logo === true ? '/img/cs2/' + d.k + '.png' : d.logo || null, logo = await loadImg(logoSrc), flag = d.fl ? await flagImg(d.fl) : null, fic = await symImg('px-faceit10', 16);
    var rows = (d.res || []).concat(d.up || []), ol = {}, nf = {};
    await Promise.all(rows.map(function (r) { var s = r.ol ? '/img/cs2/' + r.ok + '.png' : r.olu || null; if (!s || s in ol) return null; ol[s] = null; return loadImg(s).then(function (i) { ol[s] = i; }); })
      .concat((d.ros || []).map(function (p) { if (!p.nat || p.nat in nf) return null; nf[p.nat] = null; return flagImg(p.nat).then(function (i) { nf[p.nat] = i; }); })));
    var oImg = function (r) { return ol[r.ol ? '/img/cs2/' + r.ok + '.png' : r.olu || ''] || null; };

    // ---- head: logo, flag and name, the line under it, the rank plaque
    var LS = 300, pw = 380, ph = 300, tx = x + LS + 36, tw = w - LS - 36 - pw - 36;
    g.fillStyle = C.face; g.fillRect(x, y, LS, LS); bevel(g, x, y, LS, LS, true, 6);
    g.fillStyle = C.dark; g.fillRect(x + 12, y + 12, LS - 24, LS - 24);
    if (logo) drawLogo(g, logo, x + 36, y + 36, LS - 72, LS - 72);
    else { g.font = '88px ' + FONT; g.fillStyle = C.lilac; g.textAlign = 'center'; g.fillText(initials(d.n), x + LS / 2, y + LS / 2); g.textAlign = 'left'; }
    var FK = 5, FG = flag ? 16 * FK + 24 : 0, nfz = 120; g.font = nfz + 'px ' + FONT;
    while (nfz > 56 && g.measureText(d.n).width > tw - FG) { nfz -= 4; g.font = nfz + 'px ' + FONT; }
    teamFlag(g, flag, tx, y + 70, FK);
    g.fillStyle = C.white; g.fillText(fit(g, d.n, tw - FG), tx + FG, y + 74);
    var line = ['TIER ' + (d.tier || 4), esea ? 'ESEA ' + (d.rg || '') + ' ' + (d.div || '') : (d.rg || ''), ''].filter(Boolean).join(' · ').toUpperCase();
    g.font = '44px ' + FONT; g.fillStyle = C.teal; g.fillText(fit(g, line, tw), tx, y + 168);
    var l3 = '', l3x = tx;
    if (d.felo && fic) { g.imageSmoothingEnabled = false; g.drawImage(fic, tx, y + 216, 48, 48); l3x = tx + 60; var hl = (d.ros || []).filter(function (p) { return p.elo; }); l3 = 'FACEIT ' + (hl.length >= 3 ? Math.round(hl.reduce(function (s, p) { return s + p.elo; }, 0) / hl.length) : d.felo) + ' ELO'; }
    else if (!esea && d.ark != null) l3 = 'ARK ' + (d.ark * 100).toFixed(1) + ' · ELO ' + d.elo + (d.d30 ? ' · 30D ' + (d.d30 > 0 ? '+' : '−') + Math.abs(d.d30) : '');
    else if (d.s != null) l3 = 'RATING ' + (d.s > 0 ? '+' : '−') + Math.abs(Math.round(d.s)) + ' ON THE PRO ELO SCALE';
    g.font = '36px ' + FONT; g.fillStyle = C.lilac; g.fillText(fit(g, l3, tw - (l3x - tx)), l3x, y + 242);
    var world = d.w != null, rkN = world ? d.w : d.rk, rkOf = world ? d.wof : d.of, good = rkOf > 1 ? Math.round(100 * (rkOf - rkN) / (rkOf - 1)) : null;
    var px0 = x + w - pw;
    g.fillStyle = tierCol(good) || C.teal; g.fillRect(px0, y, pw, ph); bevel(g, px0, y, pw, ph, true, 6);
    g.fillStyle = C.dark; g.textAlign = 'center'; g.font = '36px ' + FONT; g.fillText(world ? 'WORLD RANK' : 'ARK RANK', px0 + pw / 2, y + 46);
    var rf = 132; g.font = rf + 'px ' + FONT; while (rf > 80 && g.measureText('#' + rkN).width > pw - 40) { rf -= 6; g.font = rf + 'px ' + FONT; }
    g.fillText('#' + rkN, px0 + pw / 2, y + 150);
    g.font = '34px ' + FONT; g.fillText('of ' + rkOf, px0 + pw / 2, y + 252); g.textAlign = 'left';
    y += LS + gap;

    // ---- tiles
    var T = [];
    if (world && d.rk) T.push([esea && !d.ark ? 'ARK EQUIV.' : 'ARK RANK', '#' + d.rk, 'of ' + d.of]);
    if (d.rr) T.push([String(d.rr[2]).toUpperCase(), '#' + d.rr[0], 'of ' + d.rr[1]]);
    if (!esea) { T.push(['ELO', String(d.elo), 'ARK ' + (d.ark * 100).toFixed(1)]); if (d.rwa != null) T.push(['TEAM ARKRWA', (d.rwa >= 0 ? '+' : '−') + Math.abs(d.rwa).toFixed(1), 'round win % added']); }
    else { T.push(['DIVISION', String(d.div || '—'), 'ESEA ' + (d.rg || '')]); var lv = (d.ros || []).filter(function (p) { return p.elo; }); if (lv.length >= 3) T.push(['FACEIT ELO', String(Math.round(lv.reduce(function (s, p) { return s + p.elo; }, 0) / lv.length)), 'mean of ' + lv.length]); }
    if (d.rec && d.rec[0] != null && d.rec[0] + d.rec[1] > 0) T.push(['90 DAYS', d.rec[0] + '-' + d.rec[1], esea ? 'league matches' : 'series']);
    var cur = (d.fin || [])[0];
    if (esea && cur && cur.live) T.push([String(cur.d), cur.pl, 'this season']);
    if (d.usd && d.usd.y1) T.push(['PRIZES 12M', csUsd(d.usd.y1), d.usd.rk ? '#' + d.usd.rk + ' of ' + (d.usd.of || d.of) : '']);
    else if (d.usd && d.usd.all) T.push(['PRIZES', csUsd(d.usd.all), 'since 2020']);
    T = T.slice(0, 6);
    var TH = 168, tcw = (w - (T.length - 1) * 16) / T.length;
    T.forEach(function (t, i) {
      var cx = x + i * (tcw + 16); g.fillStyle = C.face; g.fillRect(cx, y, tcw, TH); bevel(g, cx, y, tcw, TH, true, 3);
      g.textAlign = 'center'; g.font = '28px ' + FONT; g.fillStyle = C.lilac; g.fillText(fit(g, t[0], tcw - 24), cx + tcw / 2, y + 32);
      var vf = 68; g.font = vf + 'px ' + FONT; while (vf > 40 && g.measureText(t[1]).width > tcw - 28) { vf -= 4; g.font = vf + 'px ' + FONT; }
      g.fillStyle = i ? C.white : C.teal; g.fillText(t[1], cx + tcw / 2, y + 92);
      g.font = '26px ' + FONT; g.fillStyle = C.lilac; g.fillText(fit(g, t[2] || '', tcw - 24), cx + tcw / 2, y + 142); g.textAlign = 'left';
    });
    if (T.length) y += TH + gap;

    // ---- trend and form
    var SH = 200, fw = 10 * 52 + 48, sw = w - fw - gap, sp = d.sp;
    g.fillStyle = C.well; g.fillRect(x, y, sw, SH); bevel(g, x, y, sw, SH, false, 3);
    g.fillStyle = C.well; g.fillRect(x + sw + gap, y, fw, SH); bevel(g, x + sw + gap, y, fw, SH, false, 3);
    g.font = '28px ' + FONT; g.fillStyle = C.lilac; g.fillText(sp ? sp.l.toUpperCase() : 'TREND', x + 20, y + 30);
    if (sp && sp.p.length > 1) {
      var vs = sp.p.map(function (q) { return q[1]; }), lo = Math.min.apply(null, vs), hi = Math.max.apply(null, vs), cx0 = x + 150, cw = sw - 300, cy0 = y + 64, ch = SH - 96;
      if (sp.bar) {
        var bw = Math.min(120, (cw + 280) / sp.p.length - 16), bx0 = x + 20;
        sp.p.forEach(function (q, i) {
          var bx = bx0 + i * (bw + 16), base = y + SH - 44, full = base - (y + 78), bh = Math.max(6, Math.round(q[1] * full));
          g.fillStyle = C.dark; g.fillRect(bx, base - full, bw, full);
          g.fillStyle = q[1] >= 0.5 ? C.teal : C.down; g.fillRect(bx, base - bh, bw, bh);
          g.textAlign = 'center'; g.font = '24px ' + FONT; g.fillStyle = C.lilac; g.fillText(q[0], bx + bw / 2, y + SH - 22);
          g.fillStyle = C.white; g.fillText(Math.round(q[1] * 100) + '%', bx + bw / 2, y + 62); g.textAlign = 'left';
        });
      } else {
        var px = function (i) { return cx0 + Math.round(i * cw / (sp.p.length - 1)); }, py = function (v) { var f = hi === lo ? 0.5 : (v - lo) / (hi - lo); return cy0 + Math.round((sp.inv ? f : 1 - f) * ch); };
        g.fillStyle = 'rgba(200,199,255,0.18)'; g.fillRect(cx0, cy0, cw, 2); g.fillRect(cx0, cy0 + ch, cw, 2);
        g.fillStyle = C.teal;
        for (var i = 1; i < sp.p.length; i++) {   // a stepped pixel line
          var xa = px(i - 1), xb = px(i), ya = py(vs[i - 1]), yb = py(vs[i]);
          g.fillRect(xa, ya - 3, xb - xa, 6); g.fillRect(xb - 3, Math.min(ya, yb) - 3, 6, Math.abs(yb - ya) + 6);
        }
        g.fillStyle = C.white; g.fillRect(px(sp.p.length - 1) - 8, py(vs[vs.length - 1]) - 8, 16, 16);
        g.font = '30px ' + FONT; g.fillStyle = C.lilac;
        csRight(g, '#' + vs[0], cx0 - 20, py(vs[0])); g.fillStyle = C.white; g.fillText('#' + vs[vs.length - 1], cx0 + cw + 20, py(vs[vs.length - 1]));
        g.font = '24px ' + FONT; g.fillStyle = C.lilac; g.fillText(csDay(sp.p[0][0], true), cx0, y + SH - 18); csRight(g, csDay(sp.p[sp.p.length - 1][0], true), cx0 + cw, y + SH - 18);
        csRight(g, 'best #' + (sp.inv ? lo : hi), x + sw - 20, y + 30);
      }
    } else { g.font = '30px ' + FONT; g.fillStyle = C.lilac; g.fillText('no rank history yet', x + 20, y + SH / 2 + 10); }
    var fx = x + sw + gap + 24, form = String(d.form || '').slice(-10);
    g.font = '28px ' + FONT; g.fillStyle = C.lilac; g.fillText('LAST ' + (form.length || 10), fx, y + 30);
    var st = 0, fl0 = form.length ? form[form.length - 1] : ''; for (var q = form.length - 1; q >= 0 && form[q] === fl0; q--) st++;
    if (st) csRight(g, fl0 + st + ' streak', x + w - 24, y + 30);
    for (var k = 0; k < form.length; k++) {
      var c = form[k] === 'W'; g.fillStyle = c ? C.teal : C.down; g.fillRect(fx + k * 52, y + 76, 44, 80);
      g.fillStyle = C.dark; g.font = '36px ' + FONT; g.textAlign = 'center'; g.fillText(form[k], fx + k * 52 + 22, y + 118); g.textAlign = 'left';
    }
    if (!form.length) { g.font = '30px ' + FONT; g.fillStyle = C.lilac; g.fillText('no series yet', fx, y + SH / 2 + 10); }
    y += SH + gap;

    // ---- two columns of boxes. A list box is 56 (bar) + rows + 8; rows share one height that fills the column.
    var cwL = Math.round((w - gap) * 0.5), cwR = w - gap - cwL, xL = x, xR = x + cwL + gap, colH = bottom - y;
    var tro = (d.tro || []).slice(0, 8), TROW = 236, troH = 56 + (tro.length ? Math.ceil(tro.length / 4) * TROW : 72) + 8;
    var tc = d.tc || {}, tcR = esea ? '' : ['s', 'a', 'b', 'c'].filter(function (k_) { return tc[k_]; }).map(function (k_) { return tc[k_] + ' ' + k_.toUpperCase(); }).join(' · ');
    var maps = (d.maps || []).slice(0, 7);
    function plan(boxes, fixed) {   // boxes: [[rows, max]]: trim to max, then one row height for the column
      var ns = boxes.map(function (b) { return Math.min(b[0].length, b[1]); }), n = boxes.length, tot = function () { return ns.reduce(function (a, v) { return a + Math.max(v, 1); }, 0); };
      var room = colH - fixed - n * 64 - (n + (fixed ? 1 : 0) - 1) * gap, rh = room / tot();
      while (rh < 50 && tot() > n) { var m = ns.indexOf(Math.max.apply(null, ns)); ns[m]--; rh = room / tot(); }
      return { ns: ns, rh: Math.max(44, Math.min(88, Math.floor(rh))) };
    }
    var fins = d.fin || [], acc = d.acc || [], ros = d.ros || [], mv = d.mv || [], res = d.res || [], up = d.up || [];
    var PL = plan([[fins, 8], [acc, 8]], troH), mapsH = maps.length ? 56 + maps.length * 46 + 16 : 0;
    var PR = plan([[ros, 5], [mv, 4], [res, 8], [up, 3]], mapsH);
    var txt34 = function (rh) { return (rh >= 76 ? 38 : rh >= 56 ? 34 : 30) + 'px ' + FONT; };
    var boxH = function (n, rh) { return 56 + Math.max(n, 1) * rh + 8; };

    // left: trophy case
    var yL = y;
    g.fillStyle = C.well; g.fillRect(xL, yL, cwL, troH); bevel(g, xL, yL, cwL, troH, false, 3);
    g.fillStyle = C.title; g.fillRect(xL, yL, cwL, 48); g.font = '32px ' + FONT; g.fillStyle = C.white; g.fillText('TROPHY CASE', xL + 12, yL + 25);
    if (tcR) { g.font = '26px ' + FONT; g.fillStyle = C.teal; csRight(g, tcR + ' TITLES', xL + cwL - 12, yL + 25); }
    if (!tro.length) { g.font = '30px ' + FONT; g.fillStyle = C.lilac; g.fillText('none yet', xL + 12, yL + 56 + 36); }
    var tcw2 = (cwL - 24) / 4, U = 8;
    tro.forEach(function (t, i) {
      var cx = xL + 12 + (i % 4) * tcw2, cy = yL + 56 + Math.floor(i / 4) * TROW + 10, mc = (CS_METAL[t.t] || CS_METAL.teal)[1];
      csIcon(g, t.ic, t.t, Math.round(cx + (tcw2 - 13 * U) / 2), cy, U);
      g.textAlign = 'center'; g.font = '26px ' + FONT; g.fillStyle = mc; g.fillText(fit(g, String(t.v || '').toUpperCase(), tcw2 - 12), cx + tcw2 / 2, cy + 13 * U + 22);
      g.font = '24px ' + FONT; g.fillStyle = C.white; var ls = wrap(g, String(t.sub || ''), tcw2 - 14).slice(0, 2);
      ls.forEach(function (l, j) { g.fillText(j === 1 && wrap(g, String(t.sub || ''), tcw2 - 14).length > 2 ? fit(g, l + ' …', tcw2 - 14) : l, cx + tcw2 / 2, cy + 13 * U + 52 + j * 28); });
      g.fillStyle = C.lilac; g.fillText(csDay(t.d, true), cx + tcw2 / 2, cy + 13 * U + 52 + 2 * 28 + 2); g.textAlign = 'left';
    });
    yL += troH + gap;
    // left: finishes
    var rh = PL.rh, fr = fins.slice(0, PL.ns[0]), fH = boxH(fr.length, rh);
    tbCol(g, xL, yL, cwL, fH, esea ? 'LEAGUE FINISHES' : 'FINISHES', esea ? 'regular season · playoffs' : 'place · prize', C.well, fr, rh, function (r, rx, ry, rw) {
      var cy = ry + rh / 2; g.font = txt34(rh); g.fillStyle = C.lilac; g.fillText(/^\d{4}-/.test(r.d) ? csDay(r.d) : r.d, rx, cy);
      var ex = rx + 124, first = r.pl === '1st';
      if (r.tier) { g.fillStyle = r.tier === 'S' ? CS_METAL.gold[1] : r.tier === 'A' ? CS_METAL.plat[1] : C.lilac; g.fillRect(ex, cy - 18, 36, 36); g.fillStyle = C.dark; g.font = '26px ' + FONT; g.textAlign = 'center'; g.fillText(r.tier, ex + 18, cy + 1); g.textAlign = 'left'; ex += 48; }
      g.font = txt34(rh); var right = r.usd ? csUsd(r.usd) : r.q || '', rwid = esea ? Math.min(g.measureText(right).width, rw * 0.55) : 130, pwid = esea ? 110 : 150;
      g.fillStyle = C.lilac; if (right) csRight(g, fit(g, right, rw * 0.55), rx + rw, cy);
      g.fillStyle = first ? CS_METAL.gold[1] : C.white; csRight(g, r.pl, rx + rw - rwid - (right || !esea ? 20 : 0), cy);
      g.fillStyle = C.white; g.fillText(fit(g, r.ev, rx + rw - rwid - 20 - pwid - ex), ex, cy);
    });
    yL += fH + gap;
    // left: accolades (the last box takes what is left of the column)
    var ar = acc.slice(0, PL.ns[1]), aH = Math.max(boxH(ar.length, rh), bottom - yL);
    tbCol(g, xL, yL, cwL, aH, 'ACCOLADES', '', C.well, ar, rh, function (r, rx, ry, rw) {
      var cy = ry + rh / 2, vw = 210, af = rh >= 56 ? 40 : 34; g.font = af + 'px ' + FONT; while (af > 24 && g.measureText(r.v).width > vw - 12) { af -= 2; g.font = af + 'px ' + FONT; } g.fillStyle = C.teal; g.fillText(fit(g, r.v, vw - 12), rx, cy);
      g.font = (rh >= 56 ? 30 : 28) + 'px ' + FONT; g.fillStyle = C.white; g.fillText(fit(g, r.l, rw - vw), rx + vw, cy);
    });

    // right: the five
    var yR = y; rh = PR.rh;
    var rr = ros.slice(0, PR.ns[0]), rH = boxH(rr.length, rh);
    tbCol(g, xR, yR, cwR, rH, 'ROSTER', esea ? 'FACEIT' : 'ARKRWA', C.well, rr, rh, function (p, rx, ry, rw) {
      var cy = ry + rh / 2, nx = rx; if (p.nat && nf[p.nat]) { teamFlag(g, nf[p.nat], rx, cy, 3); nx += 64; }
      g.font = txt34(rh); g.fillStyle = C.white; g.fillText(fit(g, p.n, rw - 300), nx, cy);
      if (p.rwa != null) { g.fillStyle = p.rwa >= 0 ? C.teal : C.down; csRight(g, (p.rwa >= 0 ? '+' : '−') + Math.abs(p.rwa).toFixed(2), rx + rw, cy); }
      else if (p.elo || p.lvl) { var ft = p.elo ? p.elo + ' elo' : 'level ' + p.lvl; g.fillStyle = C.lilac; csRight(g, ft, rx + rw, cy); if (fic) { g.imageSmoothingEnabled = false; g.drawImage(fic, Math.round(rx + rw - g.measureText(ft).width - 48), Math.round(cy - 18), 36, 36); } }
    });
    yR += rH + gap;
    var mr = mv.slice(0, PR.ns[1]), mH = boxH(mr.length, rh), MK = { 'in': ['IN', C.teal], out: ['OUT', C.down], drop: ['DROP', C.down], rebrand: ['NAME', C.lilac], exit: ['EXIT', C.down] };
    tbCol(g, xR, yR, cwR, mH, 'ROSTER MOVES', '', C.well, mr, rh, function (m, rx, ry, rw) {
      var cy = ry + rh / 2, mk = MK[m.k] || ['', C.lilac]; g.font = txt34(rh); g.fillStyle = C.lilac; g.fillText(csDay(m.d), rx, cy);
      g.fillStyle = mk[1]; g.fillRect(rx + 124, cy - 18, 84, 36); g.fillStyle = C.dark; g.font = '26px ' + FONT; g.textAlign = 'center'; g.fillText(mk[0], rx + 166, cy + 1); g.textAlign = 'left';
      g.font = txt34(rh); var ot = m.o ? (m.k === 'in' ? 'from ' : 'to ') + m.o : '', ow = ot ? Math.min(g.measureText(ot).width, rw * 0.4) : 0;
      g.fillStyle = C.lilac; if (ot) csRight(g, fit(g, ot, rw * 0.4), rx + rw, cy);
      g.fillStyle = C.white; g.fillText(fit(g, m.n, rw - 224 - ow - 20), rx + 224, cy);
    });
    yR += mH + gap;
    // right: map pool
    if (maps.length) {
      g.fillStyle = C.well; g.fillRect(xR, yR, cwR, mapsH); bevel(g, xR, yR, cwR, mapsH, false, 3);
      g.fillStyle = C.title; g.fillRect(xR, yR, cwR, 48); g.font = '32px ' + FONT; g.fillStyle = C.white; g.fillText('MAP POOL', xR + 12, yR + 25);
      g.font = '26px ' + FONT; g.fillStyle = C.teal; csRight(g, fit(g, d.mapsL || '', cwR - 220), xR + cwR - 12, yR + 25);
      var los = Math.min.apply(null, maps.map(function (m) { return m.r; })), his = Math.max.apply(null, maps.map(function (m) { return m.r; })), base = esea ? 0 : Math.max(0, los - 0.08), top = esea ? 1 : his;
      maps.forEach(function (m, i) {
        var cy = yR + 56 + i * 46 + 27, bx = xR + 170, bw = cwR - 170 - 250; g.font = '30px ' + FONT; g.fillStyle = C.white; g.fillText(m.m, xR + 12, cy);
        g.fillStyle = C.dark; g.fillRect(bx, cy - 13, bw, 26);
        g.fillStyle = m.r >= 0.5 ? C.teal : C.down; g.fillRect(bx, cy - 13, Math.max(6, Math.round(bw * (m.r - base) / Math.max(0.01, top - base))), 26);
        g.fillStyle = C.white; g.fillText(m.wl ? m.wl : (m.r * 100).toFixed(1) + '%', bx + bw + 16, cy);
        g.fillStyle = C.lilac; g.font = '26px ' + FONT; csRight(g, m.wl ? Math.round(m.r * 100) + '%' : m.n + ' maps', xR + cwR - 12, cy);
      });
      yR += mapsH + gap;
    }
    // right: the latest series, then what is scheduled (the last box takes what is left)
    var opp = function (r, rx, cy, maxw) {
      var im = oImg(r), nx = rx; if (im) { drawLogo(g, im, rx, cy - 20, 40, 40); nx += 52; }
      var rk = r.ow ? '#' + r.ow : ''; g.font = '26px ' + FONT; var rkw = rk ? g.measureText(rk).width + 14 : 0;
      g.font = txt34(rh); g.fillStyle = C.white; var nm = fit(g, r.o, maxw - (nx - rx) - rkw); g.fillText(nm, nx, cy);
      if (rk) { var nw = g.measureText(nm).width; g.font = '26px ' + FONT; g.fillStyle = C.lilac; g.fillText(rk, nx + nw + 14, cy + 2); }
    };
    var sr = res.slice(0, PR.ns[2]), sH = boxH(sr.length, rh);
    tbCol(g, xR, yR, cwR, sH, 'RESULTS', esea ? 'league matches' : 'series', C.well, sr, rh, function (r, rx, ry, rw) {
      var cy = ry + rh / 2; g.font = txt34(rh); g.fillStyle = C.lilac; g.fillText(csDay(r.d), rx, cy);
      g.fillStyle = r.w ? C.teal : C.down; g.fillRect(rx + 124, cy - 18, 36, 36); g.fillStyle = C.dark; g.font = '26px ' + FONT; g.textAlign = 'center'; g.fillText(r.w ? 'W' : 'L', rx + 142, cy + 1); g.textAlign = 'left';
      g.font = txt34(rh); g.fillStyle = C.white; if (r.s && r.s[0] != null) g.fillText(r.s[0] + '-' + r.s[1], rx + 174, cy);
      var ew = rw * 0.34; opp(r, rx + 300, cy, rw - 300 - ew - 16);
      g.font = '26px ' + FONT; g.fillStyle = C.lilac; if (r.ev) csRight(g, fit(g, r.ev, ew), rx + rw, cy + 1);
    });
    yR += sH + gap;
    var ur = up.slice(0, PR.ns[3]), uH = Math.max(boxH(ur.length, rh), bottom - yR);
    tbCol(g, xR, yR, cwR, uH, 'UPCOMING', ur.some(function (u) { return u.p != null; }) ? 'win chance' : '', C.well, ur, rh, function (u, rx, ry, rw) {
      var cy = ry + rh / 2; g.font = '28px ' + FONT; g.fillStyle = C.lilac; var wt_ = csWhen(u.ts); g.fillText(wt_, rx, cy);
      var ox = rx + Math.max(300, g.measureText(wt_).width + 20), pwid = u.p != null ? 110 : 0; opp(u, ox, cy, rw - (ox - rx) - pwid - 12);
      if (u.p != null) { g.font = txt34(rh); g.fillStyle = u.p >= 0.5 ? C.teal : C.down; csRight(g, Math.round(u.p * 100) + '%', rx + rw, cy); }
    });
    F.canvas._name = String(d.n).normalize('NFD').replace(/[̀-ͯ]/g, '').toLowerCase().replace(/[^a-z0-9]+/g, '-').replace(/^-|-$/g, '');
    return F.canvas;
  }

  // ---- research card (layouts/shortcodes/rq.html): question, one-line answer, key number and/or bars, 16:9 for X ----
  // ---- projected bracket (layouts/shortcodes/bracket.html): every section's rounds as columns, games spread over
  // the section's height, the projected winner bright, % = P(reach that round); one section or all, stacked ----
  async function buildBracket(win, btn) {
    var D; try { D = JSON.parse(btn.getAttribute('data-gfx-bk') || '{}'); } catch (e) { return null; }
    var sel = win.querySelector('.bk-gsel'), pick = sel && sel.value !== 'all' ? +sel.value : null;
    var secs = (D.sections || []).filter(function (s, i) { return pick === null || i === pick; });
    if (!secs.length) return null;
    var T = D.teams || {}, BOX = 132, GAP = 20, COLW = 380, CG = 44, LAB = 56, SECH = 72;
    var cols = function (s) { return s.rounds.length + (s.champ ? 1 : 0); };
    var ng = function (s) { return Math.max.apply(null, s.rounds.map(function (r) { return r.games.length; })); };
    var maxC = Math.max.apply(null, secs.map(cols));
    var W0 = Math.max(1350, 2 * PAD + 48 + maxC * COLW + (maxC - 1) * CG);
    var bodyH = secs.reduce(function (a, s) { return a + SECH + LAB + ng(s) * (BOX + GAP) + 24; }, 0);
    var title = (D.title || txt(win.querySelector('.win__title-text')).replace(/_$/, '')) + (pick !== null ? ' :: ' + secs[0].name : '');
    var stamp = D.asof ? new Date(D.asof + 'T12:00:00').toLocaleDateString('en-US', { month: 'short', day: 'numeric' }).toLowerCase() : '';
    var F = await frame(W0, Math.max(1080, bodyH + 2 * PAD + 56 + TBAR + 48 + 24), title.toUpperCase(), stamp);
    var g = F.g, x0 = F.x, y = F.y;
    var ids = {}; secs.forEach(function (s) { s.rounds.forEach(function (r) { r.games.forEach(function (gm) { [gm.a, gm.b].forEach(function (t) { if (t) ids[t.t] = 1; }); }); }); if (s.champ) ids[s.champ.t] = 1; });
    var imgs = {}; await Promise.all(Object.keys(ids).map(function (id) { return loadImg((T[id] || {}).logo).then(function (im) { imgs[id] = im; }); }));
    var pct = function (p) { return p >= 0.995 ? '>99%' : p > 0 && p < 0.005 ? '<1%' : Math.round(p * 100) + '%'; };
    // a game already played (done; UEFA ties: dec): its score (sc points or goals, g series wins, agg a tie's aggregate) in
    // place of the percent, a pixel check by the winner, the loser dimmed, a teal edge on the box
    var CK = ['.......X', '......XX', 'X....XX.', 'XX..XX..', '.XXXX...', '..XX....'];
    function check(x, cy, u) { g.fillStyle = C.teal; CK.forEach(function (r, j) { for (var i = 0; i < r.length; i++) if (r[i] === 'X') g.fillRect(x + i * u, cy - 3 * u + j * u, u, u); }); }
    var done = function (gm) { return !!(gm.b && (gm.done || gm.dec)); };
    var score = function (gm, k) { var t = k ? gm.b : gm.a; var v = t.sc != null ? t.sc : t.g != null ? t.g : gm.agg ? gm.agg[k] : null; return v == null ? '' : String(v) + (gm.pen ? ' (' + gm.pen[k] + ')' : ''); };
    function row(t, x, cy, w, win_, big, fin, sc) {
      var tm = T[t.t] || { n: t.t }, sz = big ? 48 : 40, out = fin && !win_;
      g.globalAlpha = out ? 0.5 : 1;
      g.font = '32px ' + FONT; g.fillStyle = C.lilac;
      var sx = x + 14; if (t.seed != null && t.seed !== '') g.fillText(String(t.seed), sx, cy);
      var lx = x + 74; if (imgs[t.t]) drawLogo(g, imgs[t.t], lx, cy - 22, 44, 44);
      g.font = sz + 'px ' + FONT; g.fillStyle = win_ ? C.teal : C.lilac;
      var ps = fin ? sc : t.pt || pct(t.p); var pw = (g.font = '36px ' + FONT, g.measureText(ps).width), ck = fin && win_ ? 48 : 0;
      g.font = sz + 'px ' + FONT; g.fillText(fit(g, tm.a || tm.n, w - 74 - 56 - pw - 36 - ck), lx + 56, cy);
      g.font = '36px ' + FONT; g.fillStyle = fin && win_ ? C.teal : win_ ? C.white : C.lilac; g.fillText(ps, x + w - pw - 14, cy);
      if (ck) check(x + w - pw - 14 - ck, cy, 4);
      g.globalAlpha = 1;
    }
    // the games of a round stand where the next round's game they feed stands, so the lines between never cross; a section whose
    // rounds do not feed one another (a group stage, a round not set yet) keeps its own order and has no lines
    secs.forEach(function (s) {
      s.link = [];
      for (var ri = s.rounds.length - 2; ri >= 0; ri--) {
        var nx = s.rounds[ri + 1].games, slot = s.rounds[ri].games.map(function (gm) {
          var to = -1; if (gm.w) nx.forEach(function (q, j) { if (q.a && q.a.t === gm.w) to = 2 * j; else if (q.b && q.b.t === gm.w) to = 2 * j + 1; }); return [to, gm]; });
        if (slot.some(function (q) { return q[0] < 0; }) || slot.length > 2 * nx.length || slot.length < 2 * nx.length && slot.length !== nx.length) break;
        slot.sort(function (a, b) { return a[0] - b[0]; });
        s.rounds[ri] = Object.assign({}, s.rounds[ri], { games: slot.map(function (q) { return q[1]; }) }); s.link[ri] = slot.map(function (q) { return q[0]; });
      }
    });
    secs.forEach(function (s) {
      g.font = '48px ' + FONT; g.fillStyle = C.white; g.fillText(String(s.name).toUpperCase(), x0, y + 32); y += SECH;
      var n = ng(s), hgt = n * (BOX + GAP), c = 0;
      var midY = function (k, i) { return y + LAB + (i + 0.5) * hgt / s.rounds[k].games.length; };
      s.link.forEach(function (L, ri) { if (L) L.forEach(function (to, i) {   // lilac elbow from a game to the row its winner takes
        var ax = x0 + ri * (COLW + CG) + COLW, y1 = Math.round(midY(ri, i)), y2 = Math.round(midY(ri + 1, to >> 1) + (to % 2 ? 0.23 : -0.23) * BOX), xm = ax + CG / 2 - 2;
        g.fillStyle = 'rgba(200,199,255,0.6)'; g.fillRect(ax, y1 - 2, CG / 2, 4); g.fillRect(xm, Math.min(y1, y2) - 2, 4, Math.abs(y1 - y2) + 4); g.fillRect(xm, y2 - 2, CG / 2 + 2, 4);
      }); });
      s.rounds.forEach(function (r) {
        var cx = x0 + c * (COLW + CG);
        g.font = '32px ' + FONT; g.fillStyle = C.teal; g.fillText(fit(g, String(r.name).toUpperCase(), COLW), cx, y + 20);
        r.games.forEach(function (gm, i) {
          var cy = y + LAB + (i + 0.5) * hgt / r.games.length - BOX / 2;
          well(g, cx, cy, COLW, BOX);
          var fin = done(gm);
          if (!fin && gm.a && gm.b && Math.abs(gm.a.p + gm.b.p - 1) < 0.02 && Math.min(gm.a.p, gm.b.p) >= 0.005) { var hp = pct100([gm.a.p, gm.b.p]); gm.a.pt = hp[0] + '%'; gm.b.pt = hp[1] + '%'; }
          if (fin) { g.fillStyle = C.teal; g.fillRect(cx, cy, 6, BOX); }
          if (gm.a) row(gm.a, cx, cy + BOX * 0.27, COLW, gm.w === gm.a.t, false, fin, fin ? score(gm, 0) : '');
          if (gm.b) row(gm.b, cx, cy + BOX * 0.73, COLW, gm.w === gm.b.t, false, fin, fin ? score(gm, 1) : '');
          else { g.font = '32px ' + FONT; g.fillStyle = C.lilac; g.fillText('bye', cx + 74, cy + BOX * 0.73); }
        });
        c++;
      });
      if (s.champ) {
        var cx = x0 + c * (COLW + CG), cy = y + LAB + hgt / 2 - BOX / 2;
        g.font = '32px ' + FONT; g.fillStyle = C.teal; g.fillText('CHAMPION', cx, y + 20);
        g.fillStyle = C.title; g.fillRect(cx, cy, COLW, BOX); bevel(g, cx, cy, COLW, BOX, true);
        row({ t: s.champ.t, seed: '', p: s.champ.p }, cx, cy + BOX / 2, COLW, true, true);
      }
      y += LAB + hgt + 24;
    });
    return F.canvas;
  }

  // ESEA playoff bracket (layouts/shortcodes/esea.html bracket part, data/esea.json bracket.gfx): 1NT's corner of the
  // upper bracket with pixel connectors, its one lower slot per round, the grand final; reward chips where a finish is locked in
  async function buildEseaBracket(win, btn) {
    var D; try { D = JSON.parse(btn.getAttribute('data-gfx-br') || '{}'); } catch (e) { return null; }
    if (!D.ub || !D.ub.length) return null;
    var US = 'a6e9c61b-de50-47d4-9fc8-3f03a13c4d4a';
    var F = await frame(2560, 1440, String(D.title || '1NT :: playoffs').toUpperCase(), btn.getAttribute('data-gfx-date'));
    var g = F.g, x0 = F.x, y0 = F.y, w = F.w, h = F.h;
    var LINE = '#8a5cc2', HOT = C.teal;
    var pct = function (p) { return p >= 0.995 ? '>99%' : p > 0 && p < 0.005 ? '<1%' : Math.round(p * 100) + '%'; };
    var et = function (t) { if (!t) return ''; var d = new Date(t); return d.toLocaleDateString('en-US', { timeZone: 'America/New_York', month: 'numeric', day: 'numeric' }) + ' ' + d.toLocaleTimeString('en-US', { timeZone: 'America/New_York', hour: 'numeric', minute: '2-digit' }).replace(':00', '').replace(' ', ''); };
    var short = function (n) { var q = /^(winner|loser) of (\S+)$/i.exec(n); return q ? q[2] + ' ' + q[1].toUpperCase() : n; };   // "LB34 WINNER" when the long form won't fit
    var isUs = function (m) { return m.a.id === US || m.b.id === US || m.reach != null; };
    var FI = {}, fl = D.flags || {};   // team flags, loaded before the boxes draw
    await Promise.all(Object.keys(fl).map(function (id) { return flagImg(fl[id]).then(function (im) { if (im) FI[id] = im; }); }));
    var BW, BH = 118, RWH = 34;
    // one match box: label line (slot, date, 1NT reach), two team rows (seed, name, score or win %), reward chip under it
    function box(m, x, y, bw) {
      var us = isUs(m);
      well(g, x, y, bw, BH);
      if (us) { g.fillStyle = HOT; g.fillRect(x, y, bw, 3); g.fillRect(x, y + BH - 3, bw, 3); g.fillRect(x, y, 3, BH); g.fillRect(x + bw - 3, y, 3, BH); }
      g.textAlign = 'left'; g.font = '24px ' + FONT; g.fillStyle = C.lilac;
      var lab = m.n + (m.bye ? ' · BYE' : m.at ? ' · ' + et(m.at) : '');
      var rs = m.reach != null && m.reach < 0.995 ? '1NT ' + pct(m.reach) : '';
      if (rs && g.measureText(lab + '  ' + rs).width > bw - 24) rs = pct(m.reach);   // cramped: the teal % alone, then the date without its time
      if (m.at && !m.bye && g.measureText(lab + '  ' + rs).width > bw - 24) lab = m.n + ' · ' + et(m.at).split(' ')[0];
      var rw = rs ? (g.measureText(rs).width) : 0;
      g.fillText(fit(g, lab, bw - 24 - (rw ? rw + 12 : 0)), x + 12, y + 20);
      if (rs) { g.fillStyle = HOT; g.textAlign = 'right'; g.fillText(rs, x + bw - 12, y + 20); g.textAlign = 'left'; }
      [m.a, m.b].forEach(function (t, k) {
        var cy = y + 56 + k * 40, won = m.w === k + 1 || (m.bye && t.n !== 'BYE'), lost = (m.w && !won) || (m.bye && t.n === 'BYE');
        if (k) { g.fillStyle = C.dark; g.fillRect(x + 8, cy - 21, bw - 16, 2); }
        g.font = '24px ' + FONT; g.fillStyle = C.lilac; g.textAlign = 'right';
        if (t.seed != null) g.fillText(String(t.seed), x + 46, cy);
        var v = m.bye ? '' : m.s ? String(m.s[k]) : m.p != null ? pct(k ? 1 - m.p : m.p) : '';
        g.font = '30px ' + FONT; var vw = v ? g.measureText(v).width : 0;
        g.fillStyle = won ? HOT : C.white; if (v) g.fillText(v, x + bw - 12, cy);
        g.textAlign = 'left';
        g.fillStyle = t.id === US ? HOT : t.tbd ? C.lilac : lost ? C.lilac : C.white;
        g.font = (t.tbd ? '24px ' : '30px ') + FONT;
        var tf = t.id && FI[t.id], fo = tf ? teamFlag(g, tf, x + 58, cy, 2) + 10 : 0;
        g.fillStyle = t.id === US ? HOT : t.tbd ? C.lilac : lost ? C.lilac : C.white;
        var room = bw - 60 - 12 - fo - (vw ? vw + 14 : 0), nm = t.n === 'BYE' ? 'bye' : t.tbd ? String(t.n).toUpperCase() : t.n;
        if (t.tbd && g.measureText(nm).width > room) nm = short(t.n).toUpperCase();
        g.fillText(fit(g, nm, room), x + 58 + fo, cy);
      });
      if (m.rw) {
        g.font = '24px ' + FONT; var t = 'WIN: ' + String(m.rw.s).toUpperCase(), tw = g.measureText(t).width + 24;
        g.fillStyle = C.title; g.fillRect(x, y + BH + 6, tw, RWH - 6); bevel(g, x, y + BH + 6, tw, RWH - 6, true, 2);
        g.fillStyle = C.white; g.fillText(t, x + 12, y + BH + 6 + (RWH - 6) / 2);
      }
    }
    function hline(xa, xb, y, hot) { g.fillStyle = hot ? HOT : LINE; g.fillRect(Math.min(xa, xb), y - 2, Math.abs(xb - xa), 4); }
    function vline(x, ya, yb, hot) { g.fillStyle = hot ? HOT : LINE; g.fillRect(x - 2, Math.min(ya, yb), 4, Math.abs(yb - ya) + 2); }
    // ---- upper: one column per round + the final
    var cols = D.ub.length + (D.gf ? 1 : 0), CG = 44;
    BW = Math.floor((w - (cols - 1) * CG) / cols);
    var UY = y0 + 110, UH = Math.round(h * 0.58) - 110;
    g.textAlign = 'left'; g.font = '40px ' + FONT; g.fillStyle = C.white; g.fillText('UPPER', x0, y0 + 18);
    var centers = [];
    D.ub.forEach(function (rd, c) {
      var cx = x0 + c * (BW + CG), n = rd.m.length;
      g.font = '26px ' + FONT; g.fillStyle = C.teal; g.textAlign = 'left';
      g.fillText('ROUND ' + rd.r, cx, UY - 14);
      centers[c] = rd.m.map(function (m, i) { var cy = UY + (i + 0.5) * UH / n; box(m, cx, cy - BH / 2, BW); return cy; });
    });
    // connectors: pairs fold into the next round's slot; single slots run straight
    D.ub.forEach(function (rd, c) {
      if (c === D.ub.length - 1) return;
      var xa = x0 + c * (BW + CG) + BW, xm = xa + CG / 2, xb = xa + CG, nx = D.ub[c + 1].m.length;
      rd.m.forEach(function (m, i) {
        var j = rd.m.length === 2 * nx ? Math.floor(i / 2) : rd.m.length === nx ? i : 0, ty = centers[c + 1][j], hot = isUs(m) && isUs(D.ub[c + 1].m[j]);
        hline(xa, xm, centers[c][i], hot); vline(xm, centers[c][i], ty, hot); hline(xm, xb, ty, hot);
      });
    });
    var gfX = null, gfY = null;
    if (D.gf) {
      var c = D.ub.length, cx = x0 + c * (BW + CG), last = centers[c - 1][0];
      g.font = '26px ' + FONT; g.fillStyle = C.teal; g.fillText('GRAND FINAL', cx, UY - 14);
      box(D.gf, cx, last - BH / 2, BW); gfX = cx + BW / 2; gfY = last + BH / 2;
      hline(cx - CG, cx, last, D.gf.reach != null);
    }
    // ---- lower: 1NT's slot in each lower round, left to right
    var LY = y0 + Math.round(h * 0.58) + 90;
    g.font = '40px ' + FONT; g.fillStyle = C.white; g.textAlign = 'left'; g.fillText('LOWER', x0, LY - 34);
    var lb = D.lb || [], LG = 28, LW = lb.length ? Math.floor((w - (lb.length - 1) * LG) / lb.length) : 0, lcy = LY + 40 + BH / 2;
    lb.forEach(function (m, i) {
      var lx = x0 + i * (LW + LG);
      g.font = '24px ' + FONT; g.fillStyle = C.teal; g.fillText('ROUND ' + m.r, lx, LY + 14);
      box(m, lx, LY + 40, LW);
      if (i) hline(lx - LG, lx, lcy, isUs(m) && isUs(lb[i - 1]));
    });
    if (gfX != null && lb.length) {   // the lower final feeds the grand final
      var lxe = x0 + (lb.length - 1) * (LW + LG) + LW / 2, hot = D.gf.reach != null;
      var ym = LY - 60; vline(gfX, gfY + (D.gf.rw ? RWH : 0) + 4, ym, hot); hline(lxe, gfX, ym, hot); vline(lxe, ym, LY + 40, hot);
    }
    // footer line: title odds and what each chip means
    var fy = y0 + h - 18;
    g.font = '30px ' + FONT; g.textAlign = 'left';
    var fx = x0;
    if (D.title_p !== '' && D.title_p != null) { g.fillStyle = C.lilac; g.fillText('1NT TITLE', fx, fy); fx += g.measureText('1NT TITLE ').width; g.fillStyle = HOT; var tp = D.title_p < 0.001 ? '<0.1%' : (D.title_p * 100).toFixed(1) + '%'; g.fillText(tp, fx, fy); fx += g.measureText(tp).width + 40; }
    (D.rewards || []).forEach(function (t) { g.fillStyle = C.lilac; var s1 = String(t.s).toUpperCase() + ' = TOP ' + t.top; g.fillText(s1, fx, fy); fx += g.measureText(s1).width + 40; });
    g.textAlign = 'left';
    return F.canvas;
  }

  // ---- 1NT playoff stakes (Noah, Nov 30; s<season>_stakes in layouts/shortcodes/esea.html, data/esea.json bracket.odds.po +
  // bracket.gfx): 4:5. Where 1NT stands, its path through the upper and the lower bracket (a box a round, the drop a loss
  // takes, the grand final), each target's odds and the series wins it takes either way, what this series moves, the finish
  // split, the Season Finals prizes. Every number is read from the button's JSON; nothing here is typed.
  var STK_IC = {   // 11 x 11 bitmaps: move up, Season Finals cup, title crown
    up: ['.....#.....', '....###....', '...#####...', '..#######..', '.#########.', '....###....', '....###....', '....###....', '....###....', '....###....', '...........'],
    cup: ['.#########.', '###.###.###', '#.#######.#', '#.#######.#', '.#.#####.#.', '...#####...', '....###....', '.....#.....', '.....#.....', '...#####...', '..#######..'],
    crown: ['...........', '#....#....#', '#....#....#', '##..###..##', '##..###..##', '###########', '###########', '###########', '...........', '###########', '###########']
  };
  async function buildEseaStakes(win, btn) {
    var D; try { D = JSON.parse(btn.getAttribute('data-gfx-stk') || '{}'); } catch (e) { return null; }
    var po = D.po; if (!po) return null;
    var US = D.us, B = D.br || {}, cur = po.cur, fl = D.flags || {}, LINE = '#8a5cc2', HOT = C.teal, gap = 24;
    var F = await frame(2160, 2700, String(D.title || '1NT :: stakes').toUpperCase(), btn.getAttribute('data-gfx-date'));
    var g = F.g, X = F.x, W0 = F.w, y = F.y;
    var pc = function (p) { return p == null ? '—' : p > 0 && p < 0.0005 ? '<0.1%' : p >= 0.9995 ? '100%' : (p * 100).toFixed(1) + '%'; };
    var day = function (t) { return t ? new Date(t).toLocaleDateString('en-US', { timeZone: 'America/New_York', month: 'numeric', day: 'numeric' }) : ''; };
    var when = function (t) { if (!t) return ''; var d = new Date(t); return d.toLocaleDateString('en-US', { timeZone: 'America/New_York', weekday: 'short', month: 'short', day: 'numeric' }).toUpperCase() + ' · ' + d.toLocaleTimeString('en-US', { timeZone: 'America/New_York', hour: 'numeric', minute: '2-digit' }).replace(':00', '') + ' ET'; };
    var FI = {};
    await Promise.all(Object.keys(fl).map(function (id) { return flagImg(fl[id]).then(function (im) { if (im) FI[id] = im; }); }));
    var oppLogo = await loadImg(D.oppLogo);
    function head(x, yy, w, t, right) {
      g.fillStyle = C.title; g.fillRect(x, yy, w, 56); g.textAlign = 'left'; g.font = '32px ' + FONT; g.fillStyle = C.white; g.fillText(t, x + 16, yy + 29);
      if (right) { g.fillStyle = C.lilac; g.textAlign = 'right'; g.fillText(fit(g, right, w - 48 - g.measureText(t).width), x + w - 16, yy + 29); g.textAlign = 'left'; }
    }
    function icon(k, x, yy, u, col) { g.fillStyle = col; (STK_IC[k] || []).forEach(function (row, j) { for (var i = 0; i < row.length; i++) if (row.charAt(i) === '#') g.fillRect(x + i * u, yy + j * u, u, u); }); }
    var mine = function (rd) { return (rd.m || []).filter(function (m) { return m.a.id === US || m.b.id === US || m.reach != null; })[0] || null; };
    var ub = (B.ub || []).map(function (rd) { var m = mine(rd); return m ? Object.assign({ r: rd.r }, m) : null; }).filter(Boolean);
    var lbAll = B.lb || [], lb = lbAll.filter(function (m) { return m.a.id === US || m.b.id === US || m.reach != null; }); if (!lb.length) lb = lbAll;
    var them = function (m) { return m.a.id === US ? m.b : m.b.id === US ? m.a : null; };
    var curM = cur ? ub.concat(lb).filter(function (m) { return m.n === cur.n; })[0] : null, opp = curM ? them(curM) : null;
    var seed = null; ub.concat(lb).forEach(function (m) { [m.a, m.b].forEach(function (t) { if (t.id === US && t.seed != null) seed = t.seed; }); });

    // 1. where 1NT stands: logo, bracket and round, the series, its chance; the finish already locked in
    var hh = 300; well(g, X, y, W0, hh);
    await n1Logo(g, X + 40, y + 50, 200);
    var tx = X + 280, RW = 520, room = W0 - 280 - RW - 64, k = D.k || {};
    g.textAlign = 'left'; g.font = '40px ' + FONT; g.fillStyle = C.lilac;
    var l1 = 'S' + D.season + ' ' + String(k.group || '').toUpperCase() + ' PLAYOFFS' + (seed != null ? ' · SEED ' + seed : '') + (k.w != null ? ' · ' + k.w + '-' + k.l : '');
    var f1 = FI[US] ? teamFlag(g, FI[US], tx, y + 58, 3) + 16 : 0; g.fillStyle = C.lilac; g.fillText(fit(g, l1, room - f1), tx + f1, y + 58);
    var big = cur ? (cur.g === 1 ? 'UPPER ROUND ' + cur.r : cur.g === 2 ? 'LOWER ROUND ' + cur.r : 'GRAND FINAL') : 'OUT' + (po.place ? ' · ' + po.place : '');
    var bs = 112; g.font = bs + 'px ' + FONT; while (bs > 64 && g.measureText(big).width > room) { bs -= 16; g.font = bs + 'px ' + FONT; }
    g.fillStyle = C.white; g.fillText(big, tx - 4, y + 150);
    if (cur) {
      g.font = '40px ' + FONT; g.fillStyle = HOT; var s0 = cur.n + ' vs '; g.fillText(s0, tx, y + 244); var ox = tx + g.measureText(s0).width;
      if (oppLogo) { drawLogo(g, oppLogo, ox, y + 244 - 28, 56, 56); ox += 68; }
      if (opp && FI[opp.id]) ox += teamFlag(g, FI[opp.id], ox, y + 244, 3) + 14;
      var wn = when(cur.at); g.font = '32px ' + FONT; var ww_ = wn ? g.measureText(wn).width + 28 : 0;
      g.font = '40px ' + FONT; g.fillStyle = C.white; var on = fit(g, String(cur.opp || 'TBD'), tx + room - ox - ww_); g.fillText(on, ox, y + 244);
      if (wn) { var nw_ = g.measureText(on).width; g.font = '32px ' + FONT; g.fillStyle = C.lilac; g.fillText(wn, ox + nw_ + 28, y + 246); }
    }
    n1Tiles(g, X + W0 - RW - 24, y + 14, RW, cur ? [['SERIES WIN CHANCE', pc(po.pWin), HOT], ['FINISH LOCKED IN', po.sure || po.place || '—']] : [['FINISH', po.place || po.sure || '—', HOT]], 1, cur ? 124 : 272);
    y += hh + gap;

    // 2. the path: upper rail, lower rail, the drop a loss takes, both finals into the grand final
    var bh = 640; well(g, X, y, W0, bh); head(X, y, W0, 'BRACKET PATH', (B.ub || []).length + ' UPPER ROUNDS · ' + (po.rounds && po.rounds.lower ? po.rounds.lower : lbAll.length + 1) + ' LOWER ROUNDS · BO3');
    var ix = X + 24, GFW = 250, GG = 48, railW = W0 - 48 - GFW - GG, BH = 156;
    var ug = 20, ubw = ub.length ? Math.floor((railW - ug * (ub.length - 1)) / ub.length) : 0, lg = 16, lbw = lb.length ? Math.floor((railW - lg * (lb.length - 1)) / lb.length) : 0;
    var uy = y + 56 + 64, ly = uy + BH + 150;
    function state(m) {
      var mineSide = m.a.id === US ? 1 : m.b.id === US ? 2 : 0;
      if (m.w && mineSide) return m.w === mineSide ? 'won' : 'lost';
      if (cur && m.n === cur.n) return 'now';
      return m.reach != null ? 'ahead' : 'off';
    }
    function node(m, x, yy, bw, lab) {
      var st = state(m), o = them(m), sideUs = m.a.id === US ? 0 : 1;
      well(g, x, yy, bw, BH);
      if (st === 'now') { g.fillStyle = HOT; g.fillRect(x, yy, bw, 4); g.fillRect(x, yy + BH - 4, bw, 4); g.fillRect(x, yy, 4, BH); g.fillRect(x + bw - 4, yy, 4, BH); }
      g.textAlign = 'left'; g.font = '24px ' + FONT; g.fillStyle = st === 'off' ? LINE : C.lilac; g.fillText(lab + ' · ' + m.n, x + 14, yy + 26);
      if (m.at && st !== 'won' && st !== 'lost') { g.textAlign = 'right'; var dd = day(m.at); if (g.measureText(lab + ' · ' + m.n + '  ' + dd).width < bw - 28) g.fillText(dd, x + bw - 14, yy + 26); g.textAlign = 'left'; }
      var v, sub, col = C.white;
      if (st === 'won' || st === 'lost') { v = (st === 'won' ? 'W ' : 'L ') + (m.s ? m.s[sideUs] + '-' + m.s[1 - sideUs] : ''); col = st === 'won' ? HOT : C.down; sub = o ? o.n : ''; }
      else if (st === 'now') { v = pc(po.pWin); col = HOT; sub = o ? o.n : String(cur.opp || ''); }
      else if (st === 'ahead') { v = pc(m.reach); sub = 'REACH'; }
      else { v = '—'; col = LINE; sub = ''; }
      g.font = '48px ' + FONT; g.fillStyle = col; g.fillText(fit(g, v, bw - 28), x + 14, yy + 74);
      g.font = '28px ' + FONT; var fx = x + 14;
      if (o && FI[o.id] && sub === o.n) fx += teamFlag(g, FI[o.id], fx, yy + 118, 2) + 10;
      g.fillStyle = sub === 'REACH' ? C.lilac : C.white; g.fillText(fit(g, sub, x + bw - 14 - fx), fx, yy + 118);
      if (st === 'ahead') { g.fillStyle = C.dark; g.fillRect(x + 14, yy + BH - 18, bw - 28, 6); g.fillStyle = HOT; g.fillRect(x + 14, yy + BH - 18, Math.max(2, Math.round((bw - 28) * Math.min(1, m.reach))), 6); }
    }
    function tag(t, xr, yy) {   // a reward tab on a box's edge, right-aligned
      g.font = '24px ' + FONT; var t_ = String(t).toUpperCase(), tw = g.measureText(t_).width + 24;
      g.fillStyle = C.title; g.fillRect(xr - tw, yy, tw, 32); bevel(g, xr - tw, yy, tw, 32, true, 2); g.fillStyle = C.white; g.textAlign = 'left'; g.fillText(t_, xr - tw + 12, yy + 17);
    }
    function hl(xa, xb, yy, col) { g.fillStyle = col; g.fillRect(Math.round(Math.min(xa, xb)), Math.round(yy) - 2, Math.round(Math.abs(xb - xa)), 4); }
    function vl(x, ya, yb, col) { g.fillStyle = col; g.fillRect(Math.round(x) - 2, Math.round(Math.min(ya, yb)) - 2, 4, Math.round(Math.abs(yb - ya)) + 4); }
    var ux = function (i) { return ix + i * (ubw + ug); }, lx = function (i) { return ix + i * (lbw + lg); };
    var live = function (m) { var s = state(m); return s === 'won' || s === 'now'; };
    // connectors first, boxes over them
    ub.forEach(function (m, i) { if (i) hl(ux(i) - ug, ux(i), uy + BH / 2, live(m) && live(ub[i - 1]) ? HOT : LINE); });
    lb.forEach(function (m, i) { if (i) hl(lx(i) - lg, lx(i), ly + BH / 2, live(m) && live(lb[i - 1]) ? HOT : LINE); });
    var nd = 0;
    ub.forEach(function (m, i) {
      var st = state(m); if (st !== 'now' && st !== 'ahead' && st !== 'lost') return;
      var j = -1; lb.forEach(function (q, qi) { if (q.r === 2 * (m.r - 1) || (m.r === 1 && q.r === 1)) j = qi; }); if (j < 0) return;
      var xa = ux(i) + ubw / 2, xb = lx(j) + lbw / 2, ym = uy + BH + 34 + (nd++ % 5) * 20, col = st === 'ahead' ? LINE : C.down;
      vl(xa, uy + BH, ym, col); hl(xa, xb, ym, col); vl(xb, ym, ly, col);
      g.fillStyle = col; g.fillRect(Math.round(xb) - 10, ly - 12, 20, 4); g.fillRect(Math.round(xb) - 6, ly - 8, 12, 4);   // arrow head into the lower box
    });
    var gx = ix + railW + GG, gy = Math.round((uy + ly + BH) / 2 - BH / 2), gcx = gx + 40;
    if (ub.length) { hl(ux(ub.length - 1) + ubw, gcx, uy + BH / 2, LINE); vl(gcx, uy + BH / 2, gy, LINE); }
    if (lb.length) { hl(lx(lb.length - 1) + lbw, gcx, ly + BH / 2, LINE); vl(gcx, ly + BH / 2, gy + BH, LINE); }
    g.font = '28px ' + FONT; g.fillStyle = HOT; g.textAlign = 'left'; g.fillText('UPPER', ix, uy - 22); g.fillText('LOWER', ix, ly + BH + 26);
    ub.forEach(function (m, i) { node(m, ux(i), uy, ubw, 'R' + m.r); if (m.rw) tag(m.rw.s, ux(i) + ubw, uy - 38); });
    lb.forEach(function (m, i) { node(m, lx(i), ly, lbw, 'R' + m.r); if (m.rw) tag(m.rw.s, lx(i) + lbw, ly + BH + 8); });
    if (B.gf) {
      well(g, gx, gy, GFW, BH); var inGf = cur && cur.g === 3;
      if (inGf) { g.fillStyle = HOT; g.fillRect(gx, gy, GFW, 4); g.fillRect(gx, gy + BH - 4, GFW, 4); g.fillRect(gx, gy, 4, BH); g.fillRect(gx + GFW - 4, gy, 4, BH); }
      g.font = '24px ' + FONT; g.fillStyle = C.lilac; g.textAlign = 'left'; g.fillText('GRAND FINAL', gx + 14, gy + 26);
      if (B.gf.at) { g.textAlign = 'right'; g.fillText(day(B.gf.at), gx + GFW - 14, gy + 26); g.textAlign = 'left'; }
      g.font = '48px ' + FONT; g.fillStyle = C.white; g.fillText(pc(po.top2), gx + 14, gy + 74);
      g.font = '28px ' + FONT; g.fillStyle = C.lilac; g.fillText('REACH', gx + 14, gy + 118);
      g.fillStyle = C.dark; g.fillRect(gx + 14, gy + BH - 18, GFW - 28, 6); g.fillStyle = HOT; g.fillRect(gx + 14, gy + BH - 18, Math.max(2, Math.round((GFW - 28) * Math.min(1, po.top2 || 0))), 6);
      tag('TITLE ' + pc(po.title), gx + GFW, gy + BH + 8);
    }
    y += bh + gap;

    // 3. the targets: odds from here, and the series wins each takes through the upper and through the lower bracket
    var goals = po.goals || [], th = 420, n3 = goals.length || 1, tw3 = (W0 - gap * (n3 - 1)) / n3, ICN = { 4: 'up', 2: 'cup', 1: 'crown' };
    goals.forEach(function (q, i) {
      var x = X + i * (tw3 + gap); well(g, x, y, tw3, th); head(x, y, tw3, String(q.k).toUpperCase(), q.top === 1 ? 'WIN THE PLAYOFFS' : 'TOP ' + q.top);
      icon(ICN[q.top] || 'up', x + tw3 - 24 - 88, y + 56 + 30, 8, C.title);
      g.font = '128px ' + FONT; g.fillStyle = HOT; g.textAlign = 'left'; g.fillText(pc(q.p), x + 20, y + 56 + 84);
      [['UPPER', q.up, HOT], ['LOWER', q.low, C.lilac]].forEach(function (r, j) {
        var ry = y + 56 + 190 + j * 82; g.fillStyle = C.dark; g.fillRect(x + 12, ry - 41, tw3 - 24, 2);
        g.font = '32px ' + FONT; g.fillStyle = C.lilac; g.textAlign = 'left'; g.fillText(r[0], x + 20, ry);
        var px0 = x + 20 + 124, n = r[1], ps = 30, pg = 8, maxN = Math.floor((tw3 - 20 - 124 - 150) / (ps + pg));
        if (n != null) for (var p = 0; p < Math.min(n, maxN); p++) { g.fillStyle = r[2]; g.fillRect(px0 + p * (ps + pg), ry - ps / 2, ps, ps); g.fillStyle = C.dark; g.fillRect(px0 + p * (ps + pg), ry + ps / 2 - 4, ps, 4); }
        g.font = '40px ' + FONT; g.fillStyle = C.white; g.textAlign = 'right'; g.fillText(n == null ? '—' : n + (n === 1 ? ' WIN' : ' WINS'), x + tw3 - 20, ry); g.textAlign = 'left';
      });
    });
    y += th + gap;

    // 4. what this series moves: its chance, then each target's odds after a loss, now, and after a win on one scale
    var sh = 0;
    if (cur && po.ifWin && po.ifLose) {
      sh = 404; well(g, X, y, W0, sh); head(X, y, W0, cur.n + ' :: WIN OR LOSE', 'vs ' + String(cur.opp || ''));
      var bx = X + 24, bw4 = W0 - 48, by = y + 56 + 24, bhh = 72, pw = Math.max(0, Math.min(1, po.pWin || 0)), wpx = Math.round(bw4 * pw);
      g.fillStyle = C.down; g.fillRect(bx, by, bw4, bhh); g.fillStyle = HOT; g.fillRect(bx, by, wpx, bhh); bevel(g, bx, by, bw4, bhh, false, 3);
      g.font = '40px ' + FONT; g.fillStyle = C.dark; var wl = '1NT ' + pc(pw), ll = pc(1 - pw) + ' ' + String(cur.opp || '');
      g.textAlign = 'left'; if (g.measureText(wl).width + 32 <= wpx) g.fillText(wl, bx + 16, by + bhh / 2 + 1); else { ll = '1NT ' + pc(pw) + ' · ' + ll; }
      g.textAlign = 'right'; g.fillText(fit(g, ll, bw4 - wpx - 32), bx + bw4 - 16, by + bhh / 2 + 1); g.textAlign = 'left';
      var rows = [['ADVANCED', 'top4'], ['SEASON FINALS', 'top2']], mx = 0;
      rows.forEach(function (r) { mx = Math.max(mx, po.ifWin[r[1]] || 0, po.ifLose[r[1]] || 0, po[r[1]] || 0); }); mx = mx || 1;
      var LW = 400, CW = 240, trx = bx + LW, trw = bw4 - LW - 3 * CW - 40, cy0 = by + bhh + 62, cols = [['LOSE', 'ifLose', C.down], ['NOW', null, C.white], ['WIN', 'ifWin', HOT]];
      g.font = '28px ' + FONT; cols.forEach(function (c, ci) { g.fillStyle = c[2]; g.textAlign = 'right'; g.fillText(c[0], bx + bw4 - (2 - ci) * CW - 8, cy0 - 14); }); g.textAlign = 'left';
      g.fillStyle = C.lilac; g.fillText('0%', trx, cy0 - 14); g.textAlign = 'right'; g.fillText(pc(mx), trx + trw, cy0 - 14); g.textAlign = 'left';
      rows.forEach(function (r, ri) {
        var cy = cy0 + 56 + ri * 92, vals = [po.ifLose[r[1]], po[r[1]], po.ifWin[r[1]]];
        g.font = '40px ' + FONT; g.fillStyle = C.white; g.fillText(r[0], bx + 4, cy);
        g.fillStyle = C.dark; g.fillRect(trx, cy - 4, trw, 8);
        var xs = vals.map(function (v) { return trx + Math.round(trw * Math.min(1, (v || 0) / mx)); });
        g.fillStyle = C.down; g.fillRect(xs[0], cy - 4, Math.max(0, xs[1] - xs[0]), 8); g.fillStyle = HOT; g.fillRect(xs[1], cy - 4, Math.max(0, xs[2] - xs[1]), 8);
        [0, 2, 1].forEach(function (vi) { var s = vi === 1 ? 14 : 18; g.fillStyle = C.dark; g.fillRect(xs[vi] - s - 3, cy - s - 3, 2 * s + 6, 2 * s + 6); g.fillStyle = cols[vi][2]; g.fillRect(xs[vi] - s, cy - s, 2 * s, 2 * s); });
        g.font = '48px ' + FONT; vals.forEach(function (v, vi) { g.fillStyle = cols[vi][2]; g.textAlign = 'right'; g.fillText(pc(v), bx + bw4 - (2 - vi) * CW - 8, cy + 1); }); g.textAlign = 'left';
      });
      y += sh + gap;
    }

    // 5. the finish split and the Season Finals prizes
    var rh = F.y + F.h - y, pwid = 700, fw = W0 - pwid - gap, fin = po.finish || [];
    well(g, X, y, fw, rh); head(X, y, fw, 'FINISH', po.out ? String(po.place || '') : 'LOCKED IN ' + String(po.sure || '—'));
    var kx = X + 24, ky = y + 56 + 34, key = [[HOT, 'SEASON FINALS'], [C.white, 'ADVANCED'], [C.lilac, 'MAIN']];
    g.font = '24px ' + FONT; key.forEach(function (q) { g.fillStyle = q[0]; g.fillRect(kx, ky - 10, 20, 20); g.fillStyle = C.lilac; g.fillText(q[1], kx + 30, ky + 1); kx += 30 + g.measureText(q[1]).width + 36; });
    var top = ky + 34 + 44, bot = y + rh - 64, mxp = 0; fin.forEach(function (q) { mxp = Math.max(mxp, q.p); }); mxp = mxp || 1;
    var cw5 = fin.length ? (fw - 48) / fin.length : 0, F2 = (D.f && D.f.finals) || 2, F4 = (D.f && D.f.promote) || 4;
    g.fillStyle = C.dark; g.fillRect(X + 24, bot, fw - 48, 4);
    fin.forEach(function (q, i) {
      var cx = X + 24 + i * cw5, bwid = Math.round(cw5 - 20), hgt = Math.max(4, Math.round((bot - top) * q.p / mxp)), col = q.hi <= F2 ? HOT : q.hi <= F4 ? C.white : C.lilac;
      g.fillStyle = col; g.fillRect(Math.round(cx + 10), bot - hgt, bwid, hgt);
      g.textAlign = 'center'; g.font = '32px ' + FONT; g.fillStyle = C.white; g.fillText(pc(q.p), cx + cw5 / 2, bot - hgt - 24);
      g.font = '24px ' + FONT; g.fillStyle = C.lilac; g.fillText(String(q.place).replace(/(st|nd|rd|th)(?=-)/, ''), cx + cw5 / 2, bot + 34);
    });
    g.textAlign = 'left';
    var px5 = X + fw + gap, prizes = (D.f && D.f.prizes) || [];
    well(g, px5, y, pwid, rh); head(px5, y, pwid, 'SEASON FINALS PRIZES', 'REACH ' + pc(po.top2));
    var pool = 0, mxz = 0; prizes.forEach(function (q) { mxz = Math.max(mxz, q[1]); });
    var ph = prizes.length ? Math.min(84, (rh - 56 - 24) / prizes.length) : 0, py0 = y + 56 + (rh - 56 - ph * prizes.length) / 2;
    prizes.forEach(function (q, i) {
      var ry = py0 + i * ph;
      g.fillStyle = C.title; g.fillRect(px5 + 16, ry + 6, Math.max(6, Math.round((pwid - 32) * q[1] / (mxz || 1))), ph - 12);
      g.font = '40px ' + FONT; g.fillStyle = C.lilac; g.textAlign = 'left'; g.fillText(String(q[0]).replace('–', '-'), px5 + 32, ry + ph / 2 + 1);
      g.fillStyle = C.white; g.textAlign = 'right'; g.fillText('$' + Number(q[1]).toLocaleString('en-US'), px5 + pwid - 32, ry + ph / 2 + 1);
    });
    g.textAlign = 'left';
    return F.canvas;
  }

  // CS2 Major Pick'Em (layouts/shortcodes/cs2pickem.html): coin chances, then 3-0 / 0-3 picks left and 3-1 / 3-2 right,
  // or the playoff bracket picks (QF, SF, champion) once the Swiss stages are done
  async function buildPickem(win, btn) {
    var D; try { D = JSON.parse(btn.getAttribute('data-gfx-pk') || '{}'); } catch (e) { return null; }
    var P = D.picks || {}, B = D.bracket || {}, sw = (P['30'] || []).length > 0, br = !sw && (B.picks || []).length > 0;
    if (!sw && !br) return null;
    var W0 = 2400, H0 = 1350;
    var stamp = D.asof ? new Date(D.asof).toLocaleDateString('en-US', { month: 'short', day: 'numeric', timeZone: 'America/New_York' }).toLowerCase() : '';
    var F = await frame(W0, H0, (String(D.event || '') + ' :: ' + (sw ? D.stage : 'playoffs') + " pick'em").toUpperCase(), stamp, tabLink(win));
    var g = F.g, x0 = F.x, y = F.y + 8, w = F.w;
    var rows = sw ? [].concat(P['30'], P.adv || [], P['03'] || []) : B.picks;
    var imgs = await Promise.all(rows.map(function (r) { return loadImg(r.logo); }));
    var im = function (r) { return imgs[rows.indexOf(r)]; };
    var pct = function (p) { return p >= 0.995 ? '>99%' : p > 0 && p < 0.005 ? '<1%' : Math.round(p * 100) + '%'; };
    // coin strip: SILVER / GOLD / DIAMOND chance, then the stage line
    var CH = 116, coins = [['SILVER', '#b9b8d8'], ['GOLD', '#eec35e'], ['DIAMOND', '#9eeadf']], cw = sw ? (w - 3 * 24) / 4 : (w - 2 * 24) / 3;
    coins.forEach(function (c, i) {
      var cx = x0 + i * (cw + 24); well(g, cx, y, cw, CH);
      var s = 44, sx = cx + 24, sy = y + CH / 2 - s / 2;   // a pixel coin
      g.fillStyle = c[1]; g.fillRect(sx + 8, sy, s - 16, s); g.fillRect(sx, sy + 8, s, s - 16);
      g.fillStyle = C.dark; g.fillRect(sx + 16, sy + 12, s - 32, s - 24);
      g.font = '44px ' + FONT; g.fillStyle = c[1]; g.fillText(c[0], sx + s + 20, y + CH / 2);
      var v = pct(((D.coin || {})[c[0].charAt(0) + c[0].slice(1).toLowerCase()]) || 0);
      g.font = '64px ' + FONT; g.fillStyle = C.white; g.fillText(v, cx + cw - 24 - g.measureText(v).width, y + CH / 2);
    });
    if (sw) {
      var cx = x0 + 3 * (cw + 24); well(g, cx, y, cw, CH);
      g.font = '44px ' + FONT; g.fillStyle = C.teal; g.fillText('5+ / 10', cx + 24, y + CH / 2);
      var v = pct(D.pPass || 0); g.font = '64px ' + FONT; g.fillStyle = C.white; g.fillText(v, cx + cw - 24 - g.measureText(v).width, y + CH / 2);
    }
    y += CH + 36;
    var bot = F.y + F.h, GAP = 36;
    // one slot: heading, then a well of rows (logo, name, chance)
    function slot(label, col, list, x, top, sw_, hgt, cols) {
      g.font = '44px ' + FONT; g.fillStyle = col; g.fillText(label, x, top + 22);
      var wy = top + 56, wh = hgt - 56; well(g, x, wy, sw_, wh);
      cols = cols || 1; var per = Math.ceil(list.length / cols), rh = wh / per, cwid = sw_ / cols;
      list.forEach(function (r, i) {
        var c = Math.floor(i / per), rx = x + c * cwid, cy = wy + (i % per + 0.5) * rh, ls = Math.min(72, rh * 0.62);
        if (c) { g.fillStyle = C.dark; g.fillRect(rx, wy + 10, 3, wh - 20); }
        if (im(r)) drawLogo(g, im(r), rx + 24, cy - ls / 2, ls, ls);
        var ps = r.p != null ? pct(r.p) : ''; g.font = '56px ' + FONT; var pw = ps ? g.measureText(ps).width : 0;
        g.font = '52px ' + FONT; g.fillStyle = C.lilac; g.fillText(fit(g, r.n, cwid - 24 - ls - 24 - pw - 48), rx + 24 + ls + 24, cy);
        if (ps) { g.font = '56px ' + FONT; g.fillStyle = col; g.fillText(ps, rx + cwid - 24 - pw, cy); }
      });
    }
    if (sw) {
      var lw = (w - GAP) * 0.4, rw = w - GAP - lw, hh = (bot - y - GAP) / 2;
      slot('3-0', C.teal, P['30'], x0, y, lw, hh);
      slot('0-3', C.down, P['03'] || [], x0, y + hh + GAP, lw, hh);
      slot('3-1 / 3-2', C.white, P.adv || [], x0 + lw + GAP, y, rw, bot - y);
    } else {
      var k = B.picks, colw = (w - 2 * GAP) / 3, hb = bot - y - 80;
      slot('QF', C.lilac, k.slice(0, 4), x0, y, colw, hb);
      slot('SF', C.teal, k.slice(4, 6), x0 + colw + GAP, y, colw, hb);
      slot('CHAMPION', C.white, k.slice(6, 7), x0 + 2 * (colw + GAP), y, colw, hb);
      var line = (B.pk || []).map(function (p, i) { return (i + 1) + '+ ' + pct(p); }).join('   ');
      g.font = '44px ' + FONT; g.fillStyle = C.lilac; g.fillText(line, x0, bot - 24);
    }
    return F.canvas;
  }

  // research card with a decision tree (research/studies/nfl/down14.py, scripts/library_build.py rq_tree): each choice,
  // its two results with their chance, the state they leave and the win chance from there, the choice's total; under it
  // the gain against the 2-pt rate (zero line = even, the league's rate marked)
  function rqTree(g, d, sx, sy, sw, sh) {
    var t = d.tree, pad = 36, x0 = sx + pad, w = sw - 2 * pad, y = sy + pad;
    var pc = function (v, k) { return (v * 100).toFixed(k == null ? 0 : k) + '%'; };
    g.textAlign = 'left'; g.font = '30px ' + FONT; g.fillStyle = C.lilac;
    g.fillText('DOWN 8 AT THE PAT', x0, y + 14);
    g.textAlign = 'right'; g.fillText('WIN % GIVEN TWO TDS', x0 + w, y + 14); g.textAlign = 'left';
    y += 48;
    var RW = 270, RH = 92, LH = 62, GAPB = 26, lx = x0 + RW + 64, TOTW = 150;
    [[0, 'GO FOR 2', t.go, true], [2, 'KICK', t.kick, false]].forEach(function (b) {
      var rows = [t.rows[b[0]], t.rows[b[0] + 1]], bh = 2 * LH, ry = y + bh / 2 - RH / 2;
      // root box and its total
      g.fillStyle = b[3] ? C.title : C.dark; g.fillRect(x0, ry, RW, RH); bevel(g, x0, ry, RW, RH, true, 3);
      g.textAlign = 'center'; g.font = '44px ' + FONT; g.fillStyle = C.white; g.fillText(b[1], x0 + RW / 2, ry + RH / 2);
      // connectors: out of the box, a trunk, one arm per result
      var mx = x0 + RW + 28, c1 = y + LH / 2, c2 = y + LH + LH / 2;
      g.fillStyle = C.lilac; g.fillRect(x0 + RW, ry + RH / 2 - 2, 28, 4); g.fillRect(mx - 2, c1 - 2, 4, c2 - c1 + 4);
      g.textAlign = 'left';
      rows.forEach(function (r, i) {
        var cy = i ? c2 : c1, good = r[1] === 'good';
        g.fillStyle = C.lilac; g.fillRect(mx, cy - 2, lx - mx - 8, 4);
        g.font = '40px ' + FONT; g.fillStyle = good ? C.teal : C.down;
        var lab = pc(r[2]) + ' ' + r[1].toUpperCase(); g.fillText(lab, lx, cy);
        g.font = '32px ' + FONT; g.fillStyle = C.lilac;
        g.fillText(fit(g, String(r[3]).replace(/^down \d+: /, ''), x0 + w - TOTW - 24 - 120 - (lx + 280)), lx + 280, cy);
        g.textAlign = 'right'; g.font = '40px ' + FONT; g.fillStyle = C.white;
        g.fillText(pc(r[4]), x0 + w - TOTW - 24, cy); g.textAlign = 'left';
      });
      // the choice's total, boxed at the right
      var tx = x0 + w - TOTW;
      g.fillStyle = C.dark; g.fillRect(tx, y + 6, TOTW, bh - 12);
      g.textAlign = 'center'; g.font = '64px ' + FONT; g.fillStyle = b[3] ? C.teal : C.lilac;
      g.fillText(pc(b[2]), tx + TOTW / 2, y + bh / 2); g.textAlign = 'left';
      y += bh + GAPB;
    });
    // the gain line
    var line = (d.line || []).filter(function (p) { return isFinite(+p[0]) && isFinite(+p[1]); });
    if (line.length < 2) return;
    y += 8;
    g.fillStyle = C.dark; g.fillRect(x0, y, w, 4);
    y += 28;
    g.font = '30px ' + FONT; g.fillStyle = C.lilac; g.textAlign = 'left';
    g.fillText('GAIN FROM GOING FOR 2 FIRST, BY 2-PT RATE', x0, y + 8);
    g.textAlign = 'right'; g.fillStyle = C.teal; g.fillText('EVEN AT ' + pc(t.be, 1), x0 + w, y + 8); g.textAlign = 'left';
    var top = y + 40, bot = sy + sh - pad - 44, cl = x0 + 96, cw = w - 96 - 8;
    var xs = line.map(function (p) { return +p[0]; }), ys = line.map(function (p) { return +p[1]; });
    var xa = Math.min.apply(null, xs), xb = Math.max.apply(null, xs);
    var ya = Math.min(0, Math.min.apply(null, ys)), yb = Math.max.apply(null, ys);
    var st = 0.05; ya = Math.floor(ya / st) * st; yb = Math.ceil(yb / st) * st;
    var X = function (v) { return Math.round(cl + cw * (v - xa) / ((xb - xa) || 1)); };
    var Y = function (v) { return Math.round(bot - (bot - top) * (v - ya) / ((yb - ya) || 1)); };
    g.font = '28px ' + FONT;
    for (var v = ya; v <= yb + 1e-9; v += st) {   // grid, y labels in points of win chance
      var yy = Y(v); g.fillStyle = v === 0 || Math.abs(v) < 1e-9 ? C.lilac : C.dark; g.fillRect(cl, yy - (Math.abs(v) < 1e-9 ? 2 : 1), cw, Math.abs(v) < 1e-9 ? 4 : 2);
      g.fillStyle = C.lilac; g.textAlign = 'right'; g.fillText((v > 1e-9 ? '+' : '') + Math.round(v * 100), cl - 14, yy); g.textAlign = 'left';
    }
    [30, 40, 50, 60].forEach(function (v) { if (v >= xa && v <= xb) { g.textAlign = 'center'; g.fillStyle = C.lilac; g.fillText(v + '%', X(v), bot + 30); g.textAlign = 'left'; } });
    // breakeven and the league rate
    var bx = X(t.be * 100);
    g.fillStyle = C.teal; for (var yy2 = top; yy2 < bot; yy2 += 12) g.fillRect(bx - 1, yy2, 3, 6);
    if (d.mark != null) {
      var mxx = X(+d.mark); g.fillStyle = C.white; for (var yy3 = top; yy3 < bot; yy3 += 12) g.fillRect(mxx - 1, yy3, 3, 6);
      g.font = '28px ' + FONT; g.fillStyle = C.white; g.textAlign = mxx > cl + cw * 0.75 ? 'right' : 'left';
      g.fillText(String(d.mlab || '').toUpperCase(), mxx + (g.textAlign === 'right' ? -10 : 10), top + 8); g.textAlign = 'left';
    }
    // stair-step line, 6 px thick
    g.fillStyle = C.teal;
    for (var i = 0; i < line.length - 1; i++) {
      var xA = X(xs[i]), xB = X(xs[i + 1]), yA = Y(ys[i]), yB = Y(ys[i + 1]), xm = Math.round((xA + xB) / 2);
      g.fillRect(xA, yA - 3, xm - xA + 3, 6); g.fillRect(xm, Math.min(yA, yB) - 3, 6, Math.abs(yB - yA) + 6); g.fillRect(xm, yB - 3, xB - xm + 3, 6);
    }
    if (d.mark != null) {   // the league's point
      var px = +d.mark, k = 0; while (k < xs.length - 1 && xs[k + 1] < px) k++;
      var f = (px - xs[k]) / ((xs[k + 1] - xs[k]) || 1), py = ys[k] + f * (ys[k + 1] - ys[k]);
      g.fillStyle = C.white; g.fillRect(X(px) - 9, Y(py) - 9, 18, 18); g.fillStyle = C.title; g.fillRect(X(px) - 5, Y(py) - 5, 10, 10);
    }
  }

  async function buildRQ(win, btn) {
    var d; try { d = JSON.parse(btn.getAttribute('data-gfx-rq') || '{}'); } catch (e) { return null; }
    if (!d.q || !d.a) return null;
    var bars = (d.bars || []).map(function (b) { return Array.isArray(b) ? b : b && [b.l, b.v]; }).filter(function (b) { return b && b.length >= 2 && isFinite(+b[1]); }).slice(0, 8);
    var F = await frame(2400, 1350, 'ARKBOARD RESEARCH' + (d.sport ? ' :: ' + String(d.sport).toUpperCase() : ''), d.date || '',
      'arkndjl.net/process' + (d.id ? '#rq-' + d.id : ''));
    var g = F.g, x = F.x, y = F.y, w = F.w, h = F.h, pad = 36;
    // the question: the largest of 80/64/48 px that fits three lines
    var qs = 80, ql;
    for (; qs >= 48; qs -= 16) { g.font = qs + 'px ' + FONT; ql = wrap(g, d.q, w - 2 * pad - qs); if (ql.length <= 3) break; }
    if (qs < 48) { qs = 48; g.font = qs + 'px ' + FONT; ql = wrap(g, d.q, w - 2 * pad - qs).slice(0, 3); }
    var qh = 2 * pad + ql.length * qs * 1.3;
    well(g, x, y, w, qh);
    g.fillStyle = C.lilac; g.font = qs + 'px ' + FONT; g.fillText('Q', x + pad, y + pad + qs * 0.65);
    g.fillStyle = C.white;
    ql.forEach(function (t, i) { g.fillText(t, x + pad + qs * 1.1, y + pad + qs * 0.65 + i * qs * 1.3); });
    var top = y + qh + 24, bh = y + h - top;
    // right panel: the key number, the bars, or both
    var side = d.n || bars.length || d.tree, sw = side ? Math.round(w * (d.tree ? 0.6 : bars.length ? 0.46 : 0.36)) : 0, lw = w - sw - (side ? 24 : 0);
    // answer: the largest of 96/80/64/48 px that fits the left panel (note line kept free at the bottom)
    var noteH = d.note ? 64 : 0, as = 96, al;
    for (; as >= 48; as -= 16) { g.font = as + 'px ' + FONT; al = wrap(g, d.a, lw - 2 * pad); if (al.length * as * 1.3 <= bh - 2 * pad - noteH) break; }
    if (as < 48) { as = 48; g.font = as + 'px ' + FONT; al = wrap(g, d.a, lw - 2 * pad); }
    g.fillStyle = C.lilac; g.font = '48px ' + FONT; g.fillText('A', x + pad, top + 40);
    g.font = as + 'px ' + FONT; g.fillStyle = C.teal;
    var ay = top + 40 + 48 + as * 0.65;
    al.forEach(function (t, i) { g.fillText(fit(g, t, lw - 2 * pad), x + pad, ay + i * as * 1.3); });
    if (d.note) { g.font = '40px ' + FONT; g.fillStyle = C.lilac; g.fillText(fit(g, d.note, lw - 2 * pad), x + pad, top + bh - 28); }
    if (!side) return F.canvas;
    var sx = x + lw + 24, sy = top;
    well(g, sx, sy, sw, bh);
    if (d.tree) { rqTree(g, d, sx, sy, sw, bh); return F.canvas; }
    var cy = sy + pad;
    if (d.n) {
      var ns = bars.length ? 128 : 192; g.font = ns + 'px ' + FONT;
      while (ns > 64 && g.measureText(String(d.n)).width > sw - 2 * pad) { ns -= 16; g.font = ns + 'px ' + FONT; }
      var nl = d.nl ? (g.font = '40px ' + FONT, wrap(g, d.nl, sw - 2 * pad).slice(0, bars.length ? 1 : 3)) : [];
      var block = ns + nl.length * 52;
      if (!bars.length) cy = sy + (bh - block) / 2;
      g.textAlign = 'center'; g.font = ns + 'px ' + FONT; g.fillStyle = C.teal;
      g.fillText(String(d.n), sx + sw / 2, cy + ns * 0.5);
      g.font = '40px ' + FONT; g.fillStyle = C.lilac;
      nl.forEach(function (t, i) { g.fillText(t, sx + sw / 2, cy + ns + 26 + i * 52); });
      g.textAlign = 'left';
      cy += block + 32;
    }
    if (bars.length) {
      var avail = sy + bh - pad - cy, rh = Math.min(96, avail / bars.length), fs = rh >= 80 ? 48 : 40;
      g.font = fs + 'px ' + FONT;
      var unit = d.unit ? (d.unit === '%' ? '' : ' ') + d.unit : '', neg = bars.some(function (b) { return +b[1] < 0; });
      var lw0 = function () { return Math.max.apply(null, bars.map(function (b) { return g.measureText(String(b[0])).width; })) + 24; };
      while (fs > 32 && lw0() > sw * 0.48) { fs -= 8; g.font = fs + 'px ' + FONT; }
      var lab = Math.min(sw * 0.48, lw0());
      cy += Math.max(0, (avail - rh * bars.length) / 2);   // the chart sits in the middle of the space left
      var vals = bars.map(function (b) { var v = +b[1], s = (Math.abs(v) >= 100 ? Math.round(v) : Math.abs(v) >= 10 ? v.toFixed(1) : v.toFixed(2).replace(/0$/, '')); return (neg && v > 0 ? '+' : '') + s + unit; });
      var vw = Math.max.apply(null, vals.map(function (t) { return g.measureText(t).width; })) + 24;
      var bx = sx + pad + lab, bw = sw - 2 * pad - lab - vw;
      var mx = Math.max.apply(null, bars.map(function (b) { return Math.abs(+b[1]); })) || 1;
      var lo = neg ? Math.min.apply(null, bars.map(function (b) { return Math.min(0, +b[1]); })) : 0, hi = Math.max.apply(null, bars.map(function (b) { return Math.max(0, +b[1]); }));
      var span = (hi - lo) || mx, zx = bx + bw * (-lo / span);
      bars.forEach(function (b, i) {
        var v = +b[1], ry = cy + i * rh, mid = ry + rh / 2, bhh = Math.max(16, Math.round(rh * 0.5 / 8) * 8);
        g.fillStyle = C.white; g.fillText(fit(g, String(b[0]), lab - 24), sx + pad, mid);
        var len = Math.max(8, Math.round(bw * Math.abs(v) / span / 8) * 8), x0 = v < 0 ? zx - len : zx;
        g.fillStyle = v < 0 ? C.down : C.teal; g.fillRect(Math.round(x0), Math.round(mid - bhh / 2), len, bhh);
        g.fillStyle = C.dark; g.fillRect(Math.round(x0), Math.round(mid + bhh / 2) - 4, len, 4);
        g.fillStyle = v < 0 ? C.down : C.teal; g.textAlign = 'right'; g.fillText(vals[i], sx + sw - pad, mid); g.textAlign = 'left';
      });
      if (neg) { g.fillStyle = C.lilac; g.fillRect(Math.round(zx) - 2, cy, 4, rh * bars.length); }
    }
    return F.canvas;
  }
  // a glossary term (Process): the term, its formula, and one picture of its scale
  // (data/glossary_gfx.json: ab, name, f lines, scale {lo,hi,ticks,mark}, parts [[label,w]], bars [[label,v]] + unit + bl, n + nl)
  // explainer card (portrait 3:4, data/glossary_gfx.json entries with x: 1, built by scripts/glossary_gfx.py):
  // head (term + what it stands for + sports), WHAT / USE lines, formula, held-out test vs similar metrics,
  // a picture (distribution, calibration, bars or scale), top 10, footnote
  // the picture of a glossary explainer (dist, cal, bars, line, scale), in the box vx, vy, vw, vh; shared by the 4:5 and 16:9 cards
  function termViz(g, V, vx, vy, vw, vh, num) {
      if (V.kind === 'dist') {
        var B = V.bins, n = B.length, step = n > 1 ? B[1][0] - B[0][0] : 1, lo = B[0][0], hi = B[n - 1][0] + step, mxc = Math.max.apply(null, B.map(function (b) { return b[1]; })) || 1;
        var bw2 = Math.floor(vw / n), base = vy + vh - 130, hh = vh - 150;
        var X = function (v) { return vx + (v - lo) / (hi - lo) * bw2 * n; };
        B.forEach(function (b, i) {
          var bh2 = Math.max(b[1] ? 8 : 0, Math.round(hh * b[1] / mxc / 8) * 8), x0 = vx + i * bw2;
          g.fillStyle = b[0] + step / 2 >= (V.mark != null ? V.mark : -1e9) ? C.teal : '#9a8cc4';
          g.fillRect(x0 + 2, base - bh2, bw2 - 6, bh2);
        });
        g.fillStyle = C.lilac; g.fillRect(vx, base, bw2 * n, 4);
        g.font = '32px ' + FONT; g.fillStyle = C.white;
        var ax = function (v) { return String(+v.toFixed(3)).replace('-', '−'); };
        g.textAlign = 'left'; g.fillText(ax(lo), vx, base + 116); g.textAlign = 'right'; g.fillText(ax(hi), vx + bw2 * n, base + 116); g.textAlign = 'left';
        var mEnd = -1e9;
        (V.marks || []).forEach(function (m) {   // a mark: a pixel post under the axis, its label below (a second row when they touch)
          var mx2 = Math.round(X(m[0])); g.font = '28px ' + FONT; var mw = g.measureText(m[1]).width, row = mx2 - mw / 2 < mEnd + 12 ? 1 : 0;
          g.fillStyle = C.white; g.fillRect(mx2 - 2, base + 4, 4, 16 + row * 36);
          g.textAlign = 'center'; g.fillText(m[1], mx2, base + 44 + row * 36); g.textAlign = 'left';
          if (!row) mEnd = mx2 + mw / 2;
        });
      } else if (V.kind === 'cal') {
        var lo2 = V.lo, hi2 = V.hi, sz = Math.min(vw, vh - 40), ox = vx + (vw - sz) / 2 + 20, oy = vy + 10, s2 = sz - 40;
        var P = function (v) { return (v - lo2) / (hi2 - lo2) * s2; };
        g.fillStyle = C.dark; g.fillRect(ox, oy, s2, s2);
        for (var k = 0; k <= s2; k += 8) { g.fillStyle = 'rgba(200,199,255,0.45)'; g.fillRect(ox + k, oy + s2 - k - 4, 4, 4); }   // the exact line, in pixels
        V.rows.forEach(function (r) {
          var px2 = ox + P(r[0]), py2 = oy + s2 - P(r[1]), rr = Math.max(8, Math.min(24, Math.round(Math.sqrt(r[2]) / 2 / 4) * 4));
          g.fillStyle = C.teal; g.fillRect(Math.round(px2 - rr / 2), Math.round(py2 - rr / 2), rr, rr);
        });
        g.font = '28px ' + FONT; g.fillStyle = C.lilac;
        var lab = function (v) { return V.pct ? Math.round(v * 100) + '%' : String(v); };
        g.fillText(lab(lo2), ox, oy + s2 + 28); g.textAlign = 'right'; g.fillText(lab(hi2), ox + s2, oy + s2 + 28);
        g.fillText('given →', ox + s2, oy + s2 + 60); g.textAlign = 'left'; g.fillText('became ↑', ox - 20, oy - 6 < vy - 10 ? oy + 24 : oy - 6);
      } else if (V.kind === 'bars') {
        var VR = V.rows, rh2 = Math.min(84, vh / VR.length), fz = rh2 >= 72 ? 40 : 32; g.font = fz + 'px ' + FONT;
        vy += Math.max(0, Math.round((vh - rh2 * VR.length) / 2 / 8) * 8);   // a short list sits in the middle of its well
        var lw3 = Math.max.apply(null, VR.map(function (r) { return g.measureText(r[0]).width; })) + 20;
        var vv = VR.map(function (r) { return num(r[1], null, false, V.unit); }), vw3 = Math.max.apply(null, vv.map(function (t) { return g.measureText(t).width; })) + 16;
        var bx3 = vx + lw3, bw3 = vw - lw3 - (V.txt ? 0 : vw3), neg3 = VR.some(function (r) { return +r[1] < 0; });
        var lo3 = neg3 ? Math.min.apply(null, VR.map(function (r) { return Math.min(0, +r[1] || 0); })) : 0, hi3 = Math.max.apply(null, VR.map(function (r) { return Math.max(0, +r[1] || 0); }));
        var sp3 = (hi3 - lo3) || 1, z3 = bx3 + Math.round(bw3 * (-lo3) / sp3 / 8) * 8;
        if (neg3) { vv = VR.map(function (r, i) { return (+r[1] > 0 ? '+' : '') + vv[i]; }); }
        VR.forEach(function (r, i) {
          var mid = vy + i * rh2 + rh2 / 2, v3 = +r[1]; g.font = fz + 'px ' + FONT; g.fillStyle = r[2] === 0 ? C.lilac : C.white; g.fillText(fit(g, r[0], lw3 - 12), vx, mid);
          if (V.txt) { g.fillStyle = C.teal; g.fillText(fit(g, String(r[1]), bw3), bx3, mid); return; }
          var len = Math.max(8, Math.round(bw3 * Math.abs(v3) / sp3 / 8) * 8), x3 = v3 < 0 ? z3 - len : z3, col3 = v3 < 0 ? C.down : r[2] === 0 ? '#9a8cc4' : C.teal;
          g.fillStyle = col3; g.fillRect(x3, Math.round(mid - rh2 * 0.22), len, Math.round(rh2 * 0.44));
          g.fillStyle = C.dark; g.fillRect(x3, Math.round(mid + rh2 * 0.22) - 4, len, 4);
          g.fillStyle = col3; if (v3 < 0 && neg3) { g.fillText(vv[i], Math.max(x3 + len + 12, z3 + 12), mid); } else g.fillText(vv[i], x3 + len + 12, mid);
        });
        if (neg3) { g.fillStyle = C.lilac; g.fillRect(z3 - 2, vy, 4, rh2 * VR.length); }
      } else if (V.kind === 'line') {   // curves: V.series [{n, pts: [[x, y], ...]}], first in teal; V.x / V.y axis words, V.marks [[x, word]], V.ref y of a dotted line
        var S5 = V.series || [], all5 = [].concat.apply([], S5.map(function (s) { return s.pts; }));
        if (all5.length) {
          var xs5 = all5.map(function (p) { return +p[0]; }), ys5 = all5.map(function (p) { return +p[1]; }).concat(V.ref != null ? [+V.ref] : []);
          var xl5 = V.xlo != null ? V.xlo : Math.min.apply(null, xs5), xh5 = V.xhi != null ? V.xhi : Math.max.apply(null, xs5), yl5 = V.ylo != null ? V.ylo : Math.min(0, Math.min.apply(null, ys5)), yh5 = V.yhi != null ? V.yhi : Math.max.apply(null, ys5);
          if (yh5 === yl5) yh5 = yl5 + 1; if (xh5 === xl5) xh5 = xl5 + 1;
          var LG5 = S5.length > 1 ? 48 : 0, YL5 = V.y ? 44 : 0, ax5 = 120, px5 = vx + ax5, pw5 = vw - ax5 - 8, py5 = vy + 16 + LG5 + YL5, ph5 = vh - 16 - LG5 - YL5 - 110;
          var X5 = function (v) { return px5 + (v - xl5) / (xh5 - xl5) * pw5; }, Y5 = function (v) { return py5 + ph5 - (v - yl5) / (yh5 - yl5) * ph5; };
          var tk = function (v) { var a = Math.abs(v), s = a >= 100 ? Math.round(v).toLocaleString('en-US') : a >= 10 ? (Math.round(v * 10) / 10).toString() : (Math.round(v * 100) / 100).toString(); s = s.replace(/^(-?)0\./, '$1.').replace('-', '−'); return V.pct ? Math.round(v * 100) + '%' : s + (V.unit === '%' ? '%' : ''); };
          g.fillStyle = C.lilac; g.fillRect(px5, py5 + ph5, pw5, 4); g.fillRect(px5 - 4, py5, 4, ph5 + 4);
          g.font = '28px ' + FONT; g.textAlign = 'right';
          [yl5, (yl5 + yh5) / 2, yh5].forEach(function (v) { g.fillStyle = C.white; g.fillText(tk(v), px5 - 16, Y5(v)); });
          g.textAlign = 'left'; g.fillText(tk(xl5), px5, py5 + ph5 + 36); g.textAlign = 'right'; g.fillText(tk(xh5), px5 + pw5, py5 + ph5 + 36);
          g.fillStyle = C.lilac; if (V.x) g.fillText(fit(g, V.x, pw5 * 0.7), px5 + pw5, py5 + ph5 + 76); g.textAlign = 'left'; if (V.y) g.fillText(fit(g, '↑ ' + V.y, pw5), px5 - 4, py5 - 28);
          if (V.ref != null && V.ref >= yl5 && V.ref <= yh5) { var ry5 = Math.round(Y5(+V.ref)); for (var q5 = 0; q5 < pw5; q5 += 16) { g.fillStyle = 'rgba(200,199,255,0.5)'; g.fillRect(px5 + q5, ry5 - 2, 8, 4); } }
          (V.marks || []).forEach(function (m) { var mx5 = Math.round(X5(+m[0])); for (var q6 = 0; q6 < ph5; q6 += 16) { g.fillStyle = 'rgba(255,255,255,0.55)'; g.fillRect(mx5 - 2, py5 + q6, 4, 8); } g.font = '28px ' + FONT; g.fillStyle = C.white; g.textAlign = 'center'; g.fillText(m[1], Math.min(Math.max(mx5, px5 + 60), px5 + pw5 - 60), py5 + ph5 + 36); g.textAlign = 'left'; });
          var PC5 = [C.teal, C.lilac, C.down, '#9a8cc4'];
          S5.forEach(function (s, si) {
            var col = PC5[si % PC5.length], pts = s.pts.slice().sort(function (a, b) { return a[0] - b[0]; });
            g.fillStyle = col;
            for (var i5 = 0; i5 < pts.length; i5++) {   // pixel steps between points: 8 px blocks along the segment
              var a0 = [X5(+pts[i5][0]), Y5(+pts[i5][1])];
              if (V.dots || pts.length === 1) g.fillRect(Math.round(a0[0] / 4) * 4 - 8, Math.round(a0[1] / 4) * 4 - 8, 16, 16);
              if (i5 === pts.length - 1 || V.dots === 2) continue;
              var b0 = [X5(+pts[i5 + 1][0]), Y5(+pts[i5 + 1][1])], st = Math.max(1, Math.ceil(Math.max(Math.abs(b0[0] - a0[0]), Math.abs(b0[1] - a0[1])) / 4));
              for (var k5 = 0; k5 <= st; k5++) { var t5 = k5 / st; g.fillRect(Math.round((a0[0] + (b0[0] - a0[0]) * t5) / 4) * 4 - 4, Math.round((a0[1] + (b0[1] - a0[1]) * t5) / 4) * 4 - 4, 8, 8); }
            }
            if (LG5) { var lx5 = px5 + si * Math.round(pw5 / S5.length); g.fillRect(lx5, vy + 4, 32, 16); g.font = '28px ' + FONT; g.fillText(fit(g, s.n, Math.round(pw5 / S5.length) - 48), lx5 + 44, vy + 14); }
          });
        }
      } else if (V.kind === 'scale') {
        var lo4 = V.lo, hi4 = V.hi, ry = vy + vh / 2 - 30, X4 = function (v) { return vx + Math.round((v - lo4) / (hi4 - lo4) * vw / 8) * 8; };
        for (var q = 0; q < 10; q++) { var t4 = q / 9; g.fillStyle = t4 < .5 ? 'rgba(200,199,255,' + (.25 + t4 * 1.3).toFixed(2) + ')' : 'rgba(127,255,212,' + (.35 + (t4 - .5) * 1.3).toFixed(2) + ')'; g.fillRect(vx + Math.round(vw * q / 10), ry, Math.round(vw / 10) - 4, 60); }
        (V.ticks || []).forEach(function (tk, i) {
          var tx4 = X4(tk[0]), L = i === V.ticks.length - 1, F0 = i === 0; g.fillStyle = C.white; g.fillRect(tx4 - (L ? 8 : F0 ? 0 : 4), ry - 14, 8, 88);
          g.textAlign = F0 ? 'left' : L ? 'right' : 'center'; g.font = '40px ' + FONT; g.fillText(num(tk[0]), tx4, ry + 116);
          g.font = '32px ' + FONT; g.fillStyle = +tk[0] === +V.mark ? C.teal : C.lilac; g.fillText(tk[1], tx4, ry - 44); g.textAlign = 'left';
        });
      }
  }
  async function buildExplain(d) {
    var F = await frame(1920, 2400, 'PROCESS :: GLOSSARY', '', 'arkndjl.net/process' + (d.id ? '#' + d.id : ''));
    var g = F.g, x = F.x, y = F.y, w = F.w, h = F.h, pad = 32, gap = 20, cy = y;
    var num = function (v, dec, sign, unit) {
      if (typeof v === 'string') return v;
      v = +v; var s = dec == null ? (Math.abs(v) >= 10 ? (Math.round(v * 10) / 10).toString() : (Math.round(v * 1000) / 1000).toString()) : v.toFixed(dec);
      s = s.replace(/^(-?)0\./, '$1.').replace('-', '−');
      if (sign && v > 0) s = '+' + s;
      return unit === '%' ? s + '%' : s;
    };
    var cap = function (t, X, Y, col) { g.font = '32px ' + FONT; g.fillStyle = col || C.lilac; g.fillText(String(t).toUpperCase(), X, Y); };
    // head
    var ab = d.ab || String(d.t).replace(/\s*\(.*$/, ''), sp = (d.sp || []).slice(0, 6), HH = 300;
    well(g, x, cy, w, HH);
    g.font = '40px ' + FONT; var tagW = 0; sp.forEach(function (s) { tagW = Math.max(tagW, g.measureText(String(s).toUpperCase()).width + 36); });
    var tagsW = sp.length ? (sp.length > 3 ? 2 * tagW + 12 : tagW) : 0, room = w - 2 * pad - (tagsW ? tagsW + 32 : 0), as = 176;
    for (; as > 80; as -= 16) { g.font = as + 'px ' + FONT; if (g.measureText(ab).width <= room) break; }
    g.fillStyle = C.teal; g.font = as + 'px ' + FONT; g.fillText(ab, x + pad, cy + 40 + as * 0.5);
    g.font = '48px ' + FONT; g.fillStyle = C.lilac; g.fillText(fit(g, String(d.stands || '').toUpperCase(), room), x + pad, cy + HH - 40);
    sp.forEach(function (s, i) {
      var two = sp.length > 3, c = two ? i % 2 : 0, r = two ? Math.floor(i / 2) : i;
      var tx = x + w - pad - tagsW + c * (tagW + 12), ty = cy + pad + r * 72;
      g.fillStyle = C.title; g.fillRect(tx, ty, tagW, 58); bevel(g, tx, ty, tagW, 58, true, 4);
      g.font = '40px ' + FONT; g.fillStyle = C.white; g.textAlign = 'center'; g.fillText(String(s).toUpperCase(), tx + tagW / 2, ty + 30); g.textAlign = 'left';
    });
    cy += HH + gap;
    // WHAT / USE
    var LW = 150, tw = w - 2 * pad - LW, lines = [];
    g.font = '40px ' + FONT;
    [['what', d.what], ['use', d.use]].forEach(function (r) { if (r[1]) lines.push([r[0], wrap(g, r[1], tw).slice(0, 2)]); });
    var lh = 54, bh = 2 * pad - 12 + lines.reduce(function (a, r) { return a + r[1].length * lh + 14; }, -14);
    well(g, x, cy, w, bh);
    var ly = cy + pad + 20;
    lines.forEach(function (r) {
      cap(r[0], x + pad, ly);
      g.font = '40px ' + FONT; g.fillStyle = C.white;
      r[1].forEach(function (t, i) { g.fillText(t, x + pad + LW, ly + i * lh); });
      ly += r[1].length * lh + 14;
    });
    cy += bh + gap;
    // formula (+ split bar of the blend's weights)
    var fl = d.f || [], parts = d.parts || [], fs = 52;
    g.font = fs + 'px ' + FONT;
    while (fs > 36 && fl.some(function (t) { return g.measureText(t).width > w - 2 * pad; })) { fs -= 4; g.font = fs + 'px ' + FONT; }
    var fh = 2 * pad + 40 + fl.length * fs * 1.3 + (parts.length ? 130 : 0);
    well(g, x, cy, w, fh);
    cap('formula', x + pad, cy + pad + 10);
    g.font = fs + 'px ' + FONT; g.fillStyle = C.white;
    fl.forEach(function (t, i) { g.fillText(t, x + pad, cy + pad + 40 + fs * 0.75 + i * fs * 1.3); });
    if (parts.length) {
      var px = x + pad, pw = w - 2 * pad, tot = parts.reduce(function (a, p) { return a + Math.abs(+p[1]); }, 0) || 1, py = cy + fh - pad - 104, PC = [C.teal, C.lilac, '#9a8cc4', C.white];
      parts.forEach(function (p, i) {
        var ww = i === parts.length - 1 ? x + pad + pw - px : Math.round(pw * Math.abs(+p[1]) / tot / 8) * 8, inner = ww - (i < parts.length - 1 ? 8 : 0);
        g.fillStyle = PC[i % PC.length]; g.fillRect(px, py, inner, 56);
        g.fillStyle = C.dark; g.fillRect(px, py + 52, inner, 4);
        g.font = '36px ' + FONT; g.fillStyle = C.dark; g.fillText(num(p[1], 2).replace(/0$/, ''), px + 12, py + 30);
        g.font = '32px ' + FONT; g.fillStyle = PC[i % PC.length]; g.fillText(fit(g, p[0], inner - 8), px, py + 88);
        px += ww;
      });
    }
    cy += fh + gap;
    // test (left) + picture (right)
    var rowsH = (d.top && d.top.rows && d.top.rows.length) ? 560 : Math.max(560, y + h - cy - (d.foot ? 52 : 0)), lw2 = Math.round((w - gap) * 0.54), rw = w - gap - lw2, rx = x + lw2 + gap;
    var T = d.test;
    if (!T) { lw2 = 0; rw = w; rx = x; } else   // no held-out test (a definition, a rule): the picture takes the whole row
    well(g, x, cy, lw2, rowsH);
    if (T && T.tiles) {
      cap('test', x + pad, cy + pad + 10, C.teal);
      g.font = '32px ' + FONT; g.fillStyle = C.lilac;
      var tl0 = wrap(g, T.t, lw2 - 2 * pad).slice(0, 2); tl0.forEach(function (t, i) { g.fillText(t, x + pad, cy + pad + 56 + i * 40); });
      var tt = T.tiles, ty0 = cy + pad + 56 + tl0.length * 40 + 16, th = (cy + rowsH - pad - (T.n ? 56 : 0) - ty0) / tt.length;
      tt.forEach(function (r, i) {
        var my = ty0 + i * th + th / 2;
        g.font = '32px ' + FONT; g.fillStyle = C.lilac; g.fillText(String(r[0]).toUpperCase(), x + pad, my - 22);
        if (r[2]) g.fillText(r[2], x + pad, my + 22);
        g.font = '88px ' + FONT; g.fillStyle = C.teal; g.textAlign = 'right'; g.fillText(String(r[1]).replace('-', '−'), x + lw2 - pad, my); g.textAlign = 'left';
      });
      if (T.n) { g.font = '28px ' + FONT; g.fillStyle = C.lilac; g.fillText(fit(g, T.n, lw2 - 2 * pad), x + pad, cy + rowsH - pad - 8); }
    } else if (T) {
      cap('test · ' + (T.lo ? 'lower is better' : 'higher is better'), x + pad, cy + pad + 10, C.teal);
      g.font = '32px ' + FONT; g.fillStyle = C.lilac;
      var tl = wrap(g, T.t, lw2 - 2 * pad).slice(0, 2); tl.forEach(function (t, i) { g.fillText(t, x + pad, cy + pad + 56 + i * 40); });
      var R = T.rows || [], top0 = cy + pad + 56 + tl.length * 40 + 16, foot = T.n ? 56 : 0, avail = cy + rowsH - pad - foot - top0, rh = Math.min(100, avail / Math.max(1, R.length));
      var fsz = rh >= 88 ? 48 : rh >= 64 ? 40 : 32; g.font = fsz + 'px ' + FONT;
      var labW = Math.min((lw2 - 2 * pad) * 0.5, Math.max.apply(null, R.map(function (r) { return g.measureText(r[0]).width; }).concat([0])) + 20);
      var vals = R.map(function (r) { return num(r[1], Math.abs(+r[1]) < 1 ? 3 : null, false, T.unit); }), valW = Math.max.apply(null, vals.map(function (t) { return g.measureText(t).width; }).concat([0])) + 20;
      var bx = x + pad + labW, bw = lw2 - 2 * pad - labW - valW, mx = Math.max.apply(null, R.map(function (r) { return Math.abs(+r[1]); }).concat([1e-9]));
      var mn = T.lo ? Math.min.apply(null, R.map(function (r) { return +r[1]; })) * 0.9 : 0;   // lower is better: bars from 90% of the best, so gaps show
      R.forEach(function (r, i) {
        var mid = top0 + i * rh + rh / 2, v = +r[1], len = Math.max(8, Math.round(bw * (Math.abs(v) - mn) / (mx - mn || 1) / 8) * 8), col = r[2] ? C.teal : '#9a8cc4';
        g.font = fsz + 'px ' + FONT; g.fillStyle = r[2] ? C.white : C.lilac; g.fillText(fit(g, r[0], labW - 12), x + pad, mid);
        g.fillStyle = col; g.fillRect(bx, Math.round(mid - rh * 0.22), len, Math.round(rh * 0.44));
        g.fillStyle = C.dark; g.fillRect(bx, Math.round(mid + rh * 0.22) - 4, len, 4);
        g.fillStyle = r[2] ? C.teal : C.lilac; g.fillText(vals[i], bx + len + 14, mid);
      });
      if (T.n) { g.font = '28px ' + FONT; g.fillStyle = C.lilac; g.fillText(fit(g, T.n, lw2 - 2 * pad), x + pad, cy + rowsH - pad - 8); }
    }
    well(g, rx, cy, rw, rowsH);
    var V = d.viz;
    if (V) {
      cap(V.t || '', rx + pad, cy + pad + 10);
      var vx = rx + pad, vw = rw - 2 * pad, vy = cy + pad + 50, vh = rowsH - 2 * pad - 50;
      termViz(g, V, vx, vy, vw, vh, num);
    }
    cy += rowsH + gap;
    // top 10
    var TP = d.top;
    var left = y + h - cy - (d.foot ? 52 : 0);
    if (TP && TP.cols && TP.rows && TP.rows.length && left > 200) {   // one row a league: its best player, then OVR at set ranks in a boxed group
      well(g, x, cy, w, left);
      cap(TP.t, x + pad, cy + pad + 10, C.teal);
      var KR = TP.rows, KC = TP.cols, kh0 = cy + pad + 96, krh = Math.min(104, (left - (kh0 - cy) - pad) / KR.length), kfz = krh >= 88 ? 48 : 40, KLS = Math.round(krh * 0.7);
      var KLG = await Promise.all(KR.map(function (r) { return r[5] ? loadImg(r[5]) : null; }));
      var kcw = 132, kgx = x + w - pad - KC.length * kcw, kVal = kgx - 40, kLg = x + pad; g.font = kfz + 'px ' + FONT; var kLogo = kLg + Math.max.apply(null, KR.map(function (r) { return g.measureText(String(r[1]).toUpperCase()).width; })) + 32, kNm = kLogo + KLS + 24;
      g.fillStyle = 'rgba(200,199,255,0.08)'; g.fillRect(kgx - 8, kh0 - 56, KC.length * kcw + 8, krh * KR.length + 56);
      g.fillStyle = C.lilac; g.fillRect(kgx - 8, kh0 - 56, 4, krh * KR.length + 56);
      g.font = '32px ' + FONT; g.textAlign = 'right';
      g.fillStyle = C.teal; g.fillText('OVR', kVal, kh0 - 22);
      KC.forEach(function (c, j) { g.fillStyle = C.lilac; g.fillText(String(c).toUpperCase(), kgx + (j + 1) * kcw - 20, kh0 - 22); });
      g.textAlign = 'left';
      KR.forEach(function (r, i) {
        var mid = kh0 + i * krh + krh / 2;
        if (i % 2 === 0) { g.fillStyle = 'rgba(200,199,255,0.06)'; g.fillRect(x + 8, Math.round(mid - krh / 2), kgx - 16 - x - 8, Math.round(krh)); }
        g.font = kfz + 'px ' + FONT; g.fillStyle = C.lilac; g.fillText(String(r[1]).toUpperCase(), kLg, mid);
        if (KLG[i]) drawLogo(g, KLG[i], kLogo, Math.round(mid - KLS / 2), KLS, KLS);
        g.fillStyle = C.white; g.fillText(fit(g, r[0], kVal - 96 - kNm), kNm, mid);
        g.textAlign = 'right'; g.font = (kfz + 16) + 'px ' + FONT; g.fillStyle = C.teal; g.fillText(num(r[3], 0), kVal, mid);
        g.font = kfz + 'px ' + FONT;
        (r[6] || []).forEach(function (v, j) { g.fillStyle = j === KC.length - 1 ? C.lilac : C.white; g.fillText(num(v, 0), kgx + (j + 1) * kcw - 20, mid); });
        g.textAlign = 'left';
      });
      cy += left;
    } else if (TP && TP.rows && TP.rows.length && left > 200) {
      well(g, x, cy, w, left);
      cap(TP.t, x + pad, cy + pad + 10, C.teal);
      var TR = TP.rows, t0 = cy + pad + 48, trh = Math.min(TR.length <= 6 ? 96 : 64, (left - (t0 - cy) - pad) / TR.length), tfz = trh >= 60 ? 40 : 32;
      var TLG = await Promise.all(TR.map(function (r) { return r[5] ? loadImg(r[5]) : null; }));   // a team logo in place of its code (r[5])
      var tv = TR.map(function (r) { return num(r[3], TP.dec, TP.sign, TP.unit); }), tmax = Math.max.apply(null, TR.map(function (r) { return Math.abs(+r[3]) || 0; })) || 1;
      g.font = tfz + 'px ' + FONT;
      var valCol = Math.max.apply(null, tv.map(function (t) { return g.measureText(t).width; })) + 24;
      g.font = '32px ' + FONT; var subCol = Math.max.apply(null, TR.map(function (r) { return r[4] ? g.measureText(r[4]).width + 32 : 0; })); g.font = tfz + 'px ' + FONT;
      var cRk = x + pad, cNm = cRk + 72, cSe = x + Math.round(w * 0.42), cTm = x + Math.round(w * 0.55), cBar = x + Math.round(w * 0.68), cVal = x + w - pad;
      TR.forEach(function (r, i) {
        var mid = t0 + i * trh + trh / 2;
        if (i % 2 === 0) { g.fillStyle = 'rgba(200,199,255,0.06)'; g.fillRect(x + 8, Math.round(mid - trh / 2), w - 16, Math.round(trh)); }
        g.font = tfz + 'px ' + FONT;
        g.fillStyle = C.lilac; g.fillText(String(i + 1), cRk, mid);
        g.fillStyle = C.white; g.fillText(fit(g, r[0], cSe - cNm - 16), cNm, mid);
        g.fillStyle = C.lilac; g.fillText(fit(g, r[1], cTm - cSe - 12), cSe, mid);
        if (TLG[i]) drawLogo(g, TLG[i], cTm, Math.round(mid - trh * 0.4), Math.round(trh * 0.8), Math.round(trh * 0.8));
        else g.fillText(fit(g, String(r[2]) + (r[4] ? '' : ''), cBar - cTm - 12), cTm, mid);
        var bmax = cVal - valCol - subCol - cBar, len = Math.max(8, Math.round(bmax * Math.abs(+r[3]) / tmax / 8) * 8);
        if (r[4]) { g.font = '32px ' + FONT; g.fillStyle = C.lilac; g.fillText(r[4], cVal - valCol - subCol + 16, mid); g.font = tfz + 'px ' + FONT; }
        g.fillStyle = i === 0 ? C.teal : '#5fd9b4'; g.fillRect(cBar, Math.round(mid - trh * 0.2), len, Math.round(trh * 0.4));
        g.textAlign = 'right'; g.fillStyle = C.teal; g.fillText(tv[i], cVal, mid); g.textAlign = 'left';
      });
      cy += left;
    }
    if (d.foot) { g.font = '28px ' + FONT; g.fillStyle = C.lilac; g.fillText(fit(g, d.foot, w), x, y + h - 18); }
    return F.canvas;
  }
  // the 16:9 button carries no copy of the card: it reads the GFX card button beside it
  function termAttr(btn) { var a = btn.getAttribute('data-gfx-term'); if (a) return a; var b = btn.parentNode && btn.parentNode.querySelector('[data-gfx-term]'); return b ? b.getAttribute('data-gfx-term') : null; }
  async function buildTerm(win, btn) {
    var d; try { d = JSON.parse(termAttr(btn) || '{}'); } catch (e) { return null; }
    if (!d.t) return null;
    if (d.x) return btn.hasAttribute('data-gfx-wide') ? buildWide(d) : buildExplain(d);
    var F = await frame(2400, 1350, 'PROCESS :: GLOSSARY', '', 'arkndjl.net/process' + (d.id ? '#' + d.id : ''));
    var g = F.g, x = F.x, y = F.y, w = F.w, h = F.h, pad = 40;
    var ab = d.ab || String(d.t).replace(/\s*\(.*$/, ''), name = d.name || ((/\(([^)]*)\)/.exec(d.t) || [])[1]) || '';
    var num = function (v, unit) {
      v = +v; var s = Math.abs(v) >= 10 ? (Math.round(v * 10) / 10).toString() : (Math.round(v * 100) / 100).toString();
      s = s.replace(/^(-?)0\./, '$1.');
      return unit === '%' ? s + '%' : unit === '$M' ? '$' + s + 'M' : s;
    };
    // head: the term large in teal, its name under it in lilac, sports as pixel tags on the right
    var sp = (d.sp || []).slice(0, 6), tagW = 0;
    g.font = '40px ' + FONT;
    sp.forEach(function (s) { tagW = Math.max(tagW, g.measureText(String(s).toUpperCase()).width + 40); });
    var cols = sp.length > 3 ? 2 : 1, tagsW = sp.length ? cols * tagW + (cols - 1) * 16 : 0;
    var HH = 400; well(g, x, y, w, HH);
    var room = w - 2 * pad - (tagsW ? tagsW + 48 : 0), as = 240;
    for (; as > 96; as -= 16) { g.font = as + 'px ' + FONT; if (g.measureText(ab).width <= room) break; }
    g.fillStyle = C.teal; g.font = as + 'px ' + FONT; g.fillText(fit(g, ab, room), x + pad, y + pad + as * 0.55);
    if (name) { g.font = '64px ' + FONT; g.fillStyle = C.lilac; g.fillText(fit(g, String(name).toUpperCase(), room), x + pad, y + HH - pad - 16); }
    sp.forEach(function (s, i) {
      var c = cols === 2 ? i % 2 : 0, r = cols === 2 ? Math.floor(i / 2) : i;
      var tx = x + w - pad - tagsW + c * (tagW + 16), ty = y + pad + r * 80;
      g.fillStyle = C.title; g.fillRect(tx, ty, tagW, 64); bevel(g, tx, ty, tagW, 64, true, 4);
      g.font = '40px ' + FONT; g.fillStyle = C.white; g.textAlign = 'center'; g.fillText(String(s).toUpperCase(), tx + tagW / 2, ty + 33); g.textAlign = 'left';
    });
    var top = y + HH + 24, bh = y + h - top;
    var vis = !!(d.scale || (d.parts && d.parts.length) || (d.bars && d.bars.length) || d.n != null);
    var lines = (d.f && d.f.length) ? d.f : [d.s || ''];
    var lw = vis ? Math.round(w * 0.5) : w;
    // left: the formula (white), or the one-line definition when there is none
    well(g, x, top, lw, bh);
    var fs = 96, fl;
    var layout = function () { g.font = fs + 'px ' + FONT; fl = []; lines.forEach(function (t) { fl = fl.concat(wrap(g, t, lw - 2 * pad)); }); };
    for (; fs >= 40; fs -= 8) { layout(); if (fl.length * fs * 1.35 <= bh - 2 * pad) break; }
    if (fs < 40) { fs = 40; layout(); }
    g.fillStyle = (d.f && d.f.length) ? C.white : C.teal; g.font = fs + 'px ' + FONT;
    var fy = top + (bh - fl.length * fs * 1.35) / 2 + fs * 0.65;
    fl.forEach(function (t, i) { g.fillText(fit(g, t, lw - 2 * pad), x + pad, fy + i * fs * 1.35); });
    if (!vis) return F.canvas;
    // right: split bar (blends), scale ruler, bars or a key number, stacked
    var sx = x + lw + 24, sw = w - lw - 24, cx0 = sx + pad, cw = sw - 2 * pad;
    well(g, sx, top, sw, bh);
    var blocks = [];
    if (d.parts && d.parts.length) blocks.push(['parts', 230]);
    if (d.scale) blocks.push(['scale', 300]);
    if (d.bars && d.bars.length) blocks.push(['bars', Math.min(bh - 2 * pad, 120 + 96 * d.bars.length)]);
    if (d.n != null && !(d.bars && d.bars.length)) blocks.push(['n', 320]);
    var used = blocks.reduce(function (a, b) { return a + b[1]; }, 0), gap = blocks.length > 1 ? 40 : 0;
    var by = top + Math.max(pad, (bh - used - gap * (blocks.length - 1)) / 2);
    var COLS = [C.teal, C.lilac, C.white, C.down];
    blocks.forEach(function (b) {
      var kind = b[0], bhh = b[1];
      if (kind === 'parts') {
        var tot = d.parts.reduce(function (a, p) { return a + Math.abs(+p[1]); }, 0) || 1, px = cx0;   // by size: a negative weight (soccer GAR's npxG) is a share of the bar too, its sign stays on the number
        d.parts.forEach(function (p, i) {
          var pw = i === d.parts.length - 1 ? cx0 + cw - px : Math.round(cw * Math.abs(+p[1]) / tot / 8) * 8;
          g.fillStyle = COLS[i % COLS.length]; g.fillRect(px, by + 20, pw - (i < d.parts.length - 1 ? 8 : 0), 96);
          g.fillStyle = C.dark; g.fillRect(px, by + 108, pw - (i < d.parts.length - 1 ? 8 : 0), 8);
          g.font = '64px ' + FONT; g.fillStyle = C.dark; g.fillText(num(p[1]), px + 20, by + 66);
          g.font = '40px ' + FONT; g.fillStyle = COLS[i % COLS.length]; g.fillText(fit(g, p[0], pw - 16), px, by + 168);
          px += pw;
        });
      } else if (kind === 'scale') {
        var S = d.scale, lo = +S.lo, hi = +S.hi, span = (hi - lo) || 1, ry = by + 110, rh = 64;
        var X = function (v) { return cx0 + Math.round(cw * (v - lo) / span / 8) * 8; };
        var seg = 12;   // stepped pixel ramp: dark well -> lilac -> teal
        for (var k = 0; k < seg; k++) {
          var t = k / (seg - 1), a = Math.round(cx0 + cw * k / seg), bb = Math.round(cx0 + cw * (k + 1) / seg);
          g.fillStyle = t < 0.5 ? 'rgba(200,199,255,' + (0.25 + t * 1.3).toFixed(2) + ')' : 'rgba(127,255,212,' + (0.35 + (t - 0.5) * 1.3).toFixed(2) + ')';
          g.fillRect(a, ry, bb - a - 4, rh);
        }
        g.fillStyle = C.dark; g.fillRect(cx0, ry + rh - 8, cw, 8);
        var wordEnd = -1e9;   // a word that would touch the one before it goes up a row
        (S.ticks || []).forEach(function (tk, i) {
          var tx = X(+tk[0]), last = i === S.ticks.length - 1, first = i === 0;
          g.fillStyle = C.white; g.fillRect(tx - (last ? 8 : first ? 0 : 4), ry - 16, 8, rh + 32);
          g.textAlign = first ? 'left' : last ? 'right' : 'center';
          g.font = '48px ' + FONT; g.fillStyle = C.white; g.fillText(num(tk[0]), tx, ry + rh + 64);
          if (tk[1] && String(tk[1]) !== num(tk[0])) {
            g.font = '40px ' + FONT; g.fillStyle = +tk[0] === +S.mark ? C.teal : C.lilac;
            var ww = g.measureText(String(tk[1])).width, wl = first ? tx : last ? tx - ww : tx - ww / 2, up = wl < wordEnd + 24;
            if (up) { g.fillRect(tx - 2, ry - 88, 4, 56); }
            g.fillText(String(tk[1]), tx, ry - (up ? 116 : 52)); if (!up) wordEnd = wl + ww;
          }
          g.textAlign = 'left';
        });
        if (S.mark != null) { var mx = X(+S.mark); g.fillStyle = C.teal; g.fillRect(mx - 12, ry - 28, 24, 16); g.fillRect(mx - 12, ry + rh + 12, 24, 16); }
      } else if (kind === 'bars') {
        var B = d.bars, unit = d.unit || '', ry0 = by;
        if (d.bl) { g.font = '40px ' + FONT; g.fillStyle = C.lilac; g.fillText(String(d.bl).toUpperCase(), cx0, by + 24); ry0 += 72; }
        var rowH = Math.min(96, (bhh - (ry0 - by)) / B.length), bf = rowH >= 80 ? 48 : 40;
        g.font = bf + 'px ' + FONT;
        var vals = B.map(function (r) { return num(r[1], unit); });
        var labW = Math.min(cw * 0.36, Math.max.apply(null, B.map(function (r) { return g.measureText(String(r[0])).width; })) + 24);
        var valW = Math.max.apply(null, vals.map(function (t) { return g.measureText(t).width; })) + 24;
        var bx = cx0 + labW, bw = cw - labW - valW;
        var lo2 = Math.min(0, Math.min.apply(null, B.map(function (r) { return +r[1]; }))), hi2 = Math.max(0, Math.max.apply(null, B.map(function (r) { return +r[1]; })));
        var span2 = (hi2 - lo2) || 1, zx = bx + Math.round(bw * (-lo2 / span2));
        B.forEach(function (r, i) {
          var v = +r[1], mid = ry0 + i * rowH + rowH / 2, hb = Math.max(16, Math.round(rowH * 0.5 / 8) * 8);
          var len = v === 0 ? 8 : Math.max(8, Math.round(bw * Math.abs(v) / span2 / 8) * 8), x0 = v < 0 ? zx - len : zx;
          g.fillStyle = C.white; g.fillText(fit(g, String(r[0]), labW - 16), cx0, mid);
          g.fillStyle = v < 0 ? C.down : C.teal; g.fillRect(x0, Math.round(mid - hb / 2), len, hb);
          g.fillStyle = C.dark; g.fillRect(x0, Math.round(mid + hb / 2) - 4, len, 4);
          g.fillStyle = v < 0 ? C.down : C.teal; g.fillText(vals[i], bx + bw + 16, mid);
        });
        if (lo2 < 0) { g.fillStyle = C.lilac; g.fillRect(zx - 2, ry0, 4, rowH * B.length); }
      } else if (kind === 'n') {
        var ns = 192; g.font = ns + 'px ' + FONT;
        while (ns > 64 && g.measureText(String(d.n)).width > cw) { ns -= 16; g.font = ns + 'px ' + FONT; }
        g.textAlign = 'center'; g.fillStyle = C.teal; g.fillText(String(d.n), sx + sw / 2, by + ns * 0.6);
        if (d.nl) { g.font = '48px ' + FONT; g.fillStyle = C.lilac; g.fillText(fit(g, String(d.nl).toUpperCase(), cw), sx + sw / 2, by + ns + 80); }
        g.textAlign = 'left';
      }
      by += bhh + gap;
    });
    return F.canvas;
  }
  // ---- ARKLOG and Process cards, all 16:9 (2400 x 1350) for X ----
  var VCOL = { s: '#7fffd4', m: '#cf9bff', f: '#ff9ec7', w: '#c8c7ff' }, VLAB = { s: 'SHIPPED', m: 'PART SHIPPED', f: 'FAILED', w: 'WEAK EVIDENCE' };
  function pnum(v) { return String(v).replace(/^(-?)0\./, '$1.').replace('-', '−'); }
  function tag(g, x, y, t, bg, fg, sz) {   // a pixel tag; returns its width
    sz = sz || 40; g.font = sz + 'px ' + FONT; var w = Math.round(g.measureText(t).width) + 40, h = sz + 24;
    g.fillStyle = bg; g.fillRect(x, y, w, h); bevel(g, x, y, w, h, true, 4);
    g.fillStyle = fg; g.fillText(t, x + 20, y + h / 2 + 1); return w;
  }
  // one ARKLOG row (assets/js/arklog.js card()): the change, its verdict, the held-out number before and after, the lines of the record
  async function buildLog(win, btn) {
    var d; try { d = JSON.parse(btn.getAttribute('data-gfx-log') || '{}'); } catch (e) { return null; }
    if (!d.t) return null;
    var study = d.k === 'study', key = study ? d.id : d.n;
    var F = await frame(2400, 1350, 'ARKLOG' + (d.sec ? ' :: ' + String(d.sec).toUpperCase() : ''), String(d.d || '').replace(/,? \d+:\d+.*$/, ''), 'arkndjl.net/process#' + (key ? 'log-' + key : 'log'));
    var g = F.g, x = F.x, y = F.y, w = F.w, h = F.h, pad = 40;
    // head: tags, then the title in the largest of 88/72/56 px that fits three lines
    var tags = (d.sp || []).slice(0, 4).map(function (s) { return String(s).toUpperCase(); }), vt = study ? (d.v === 'w' ? 'STUDY · WEAK' : 'STUDY') : VLAB[d.v] || String(d.ar || '').toUpperCase();
    var ts = 88, tl;
    for (; ts >= 56; ts -= 16) { g.font = ts + 'px ' + FONT; tl = wrap(g, d.t, w - 2 * pad); if (tl.length <= 3) break; }
    if (ts < 56) { ts = 56; g.font = ts + 'px ' + FONT; tl = wrap(g, d.t, w - 2 * pad).slice(0, 3); }
    var hh = pad + 64 + 28 + tl.length * ts * 1.25 + pad - 8;
    well(g, x, y, w, hh);
    var tx = x + pad; tags.forEach(function (t) { tx += tag(g, tx, y + pad, t, C.title, C.white) + 12; });
    if (d.ar && !study && d.sec === 'ARKBOARD') { g.font = '40px ' + FONT; g.fillStyle = C.lilac; g.fillText(String(d.ar).toUpperCase(), tx + 8, y + pad + 33); }
    if (vt) { g.font = '40px ' + FONT; var vw = Math.round(g.measureText(vt).width) + 40; tag(g, x + w - pad - vw, y + pad, vt, VCOL[d.v] || C.lilac, C.dark); }
    g.font = ts + 'px ' + FONT; g.fillStyle = C.white;
    tl.forEach(function (t, i) { g.fillText(fit(g, t, w - 2 * pad), x + pad, y + pad + 64 + 28 + ts * 0.6 + i * ts * 1.25); });
    var top = y + hh + 24, bh = y + h - top;
    var num = !!(d.e || d.tt != null), sw = num ? Math.round(w * 0.4) : 0, lw = w - sw - (num ? 24 : 0);
    // left: the answer (a study) or the lines of the record, each with its side of the gate as a pixel bar
    well(g, x, top, lw, bh);
    var lines = study ? [['', d.a || '']] : (d.l || []).slice(0, 4);
    if (!lines.length) lines = [['', d.x || '']];
    var fs = study ? 80 : 48, lay;
    var layout = function () { g.font = fs + 'px ' + FONT; var per = Math.max(1, Math.floor((bh - 2 * pad) / (fs * 1.3) / lines.length)); lay = lines.map(function (l) { var ww = wrap(g, l[1], lw - 2 * pad - 28); if (ww.length > per) { ww = ww.slice(0, per); ww[per - 1] = fit(g, ww[per - 1] + ' …', lw - 2 * pad - 28); } return [l[0], ww]; }); return lay.reduce(function (a, l) { return a + l[1].length * fs * 1.3 + 20; }, -20); };
    var need = layout(); while (fs > 36 && lines.some(function (l, i) { return wrap(g, l[1], lw - 2 * pad - 28).length > lay[i][1].length; })) { fs -= 4; need = layout(); }
    var ly = top + Math.max(pad, (bh - need) / 2);
    lay.forEach(function (l) {
      var lh = l[1].length * fs * 1.3;
      g.fillStyle = VCOL[l[0]] || C.lilac; g.fillRect(x + pad, Math.round(ly + 4), 8, Math.round(lh - 8));
      g.font = fs + 'px ' + FONT; g.fillStyle = study ? C.teal : C.white;
      l[1].forEach(function (t, i) { g.fillText(t, x + pad + 28, ly + fs * 0.65 + i * fs * 1.3); });
      ly += lh + 20;
    });
    if (!num) return F.canvas;
    // right: the held-out number, before over after, and the t
    var sx = x + lw + 24; well(g, sx, top, sw, bh);
    var cy = top + pad, cw = sw - 2 * pad;
    g.font = '40px ' + FONT; g.fillStyle = C.lilac; g.fillText('HELD OUT', sx + pad, cy + 20); cy += 72;
    if (d.e) {
      var a = parseFloat(String(d.e[1]).replace(/[,%+]/g, '')), b = parseFloat(String(d.e[2]).replace(/[,%+]/g, '')), good = d.e[3] === 1, col = good ? C.teal : d.e[3] === 0 ? C.down : C.lilac;
      g.font = '72px ' + FONT; g.fillStyle = C.white; g.fillText(fit(g, String(d.e[0]).toUpperCase(), cw), sx + pad, cy + 36); cy += 110;
      var lo = Math.min(a, b), hi = Math.max(a, b), base = lo > 0 && (hi - lo) < 0.35 * hi ? lo - (hi - lo) * 1.5 : Math.min(0, lo), span = (hi - base) || 1;
      g.font = '72px ' + FONT; var vw2 = Math.max(g.measureText(pnum(d.e[1])).width, g.measureText(pnum(d.e[2])).width) + 28, bw = cw - 150 - vw2;
      [['WAS', a, d.e[1], '#9a8cc4', C.lilac], ['NOW', b, d.e[2], col, col]].forEach(function (r, i) {
        var mid = cy + 60 + i * 150, len = Math.max(16, Math.round(bw * (r[1] - base) / span / 8) * 8);
        g.font = '40px ' + FONT; g.fillStyle = C.lilac; g.fillText(r[0], sx + pad, mid);
        g.fillStyle = r[3]; g.fillRect(sx + pad + 150, mid - 40, len, 80); g.fillStyle = C.dark; g.fillRect(sx + pad + 150, mid + 32, len, 8);
        g.font = '72px ' + FONT; g.fillStyle = r[4]; g.fillText(pnum(r[2]), sx + pad + 150 + len + 24, mid);
      });
      cy += 320;
    }
    if (d.tt != null) {
      var big = d.e ? 112 : 224, tt = 't = ' + pnum(d.tt); g.font = big + 'px ' + FONT;
      while (big > 64 && g.measureText(tt).width > cw) { big -= 16; g.font = big + 'px ' + FONT; }
      var ty = d.e ? Math.min(cy + big * 0.6, top + bh - pad - big * 0.5) : top + bh / 2 + 20;
      g.fillStyle = d.v === 'f' ? C.down : C.teal; g.fillText(tt, sx + pad, ty);
    }
    return F.canvas;
  }
  // stacked pixel rows: rows [[label, {shipped, mixed, failed}]] in one well
  function stackRows(g, x, y, w, h, title, rows, keys) {
    var pad = 36; well(g, x, y, w, h);
    g.font = '40px ' + FONT; g.fillStyle = C.lilac; g.fillText(title.toUpperCase(), x + pad, y + pad + 16);
    var top = y + pad + 64, rh = Math.min(96, (y + h - pad - top) / Math.max(1, rows.length)), fs = rh >= 80 ? 48 : 40;
    g.font = fs + 'px ' + FONT;
    var lab = Math.max.apply(null, rows.map(function (r) { return g.measureText(r[0]).width; }).concat([0])) + 28;
    var tot = rows.map(function (r) { return keys.reduce(function (a, k) { return a + (r[1][k[0]] || 0); }, 0); }), mx = Math.max.apply(null, tot.concat([1]));
    var vw = g.measureText(String(mx)).width + 28, bw = w - 2 * pad - lab - vw;
    rows.forEach(function (r, i) {
      var mid = top + i * rh + rh / 2, bx = x + pad + lab, bhh = Math.max(16, Math.round(rh * 0.5 / 8) * 8);
      g.font = fs + 'px ' + FONT; g.fillStyle = C.white; g.fillText(r[0], x + pad, mid);
      keys.forEach(function (k) {
        var n = r[1][k[0]] || 0; if (!n) return; var len = Math.max(8, Math.round(bw * n / mx / 8) * 8);
        g.fillStyle = k[1]; g.fillRect(bx, Math.round(mid - bhh / 2), len - 4, bhh); g.fillStyle = C.dark; g.fillRect(bx, Math.round(mid + bhh / 2) - 4, len - 4, 4);
        bx += len;
      });
      g.fillStyle = C.lilac; g.fillText(String(tot[i]), bx + 16, mid);
    });
  }
  // ARKLOG scoreboard (layouts/shortcodes/arklogboard.html): the tallies, tests by sport and by area
  async function buildBoard(win, btn) {
    var d; try { d = JSON.parse(btn.getAttribute('data-gfx-board') || '{}'); } catch (e) { return null; }
    if (!d.tests) return null;
    var day = ''; try { day = new Date(d.asof).toLocaleDateString('en-US', { month: 'short', day: 'numeric', year: 'numeric', timeZone: 'America/New_York' }); } catch (e) {}
    var F = await frame(2400, 1350, 'ARKLOG :: SCOREBOARD', day, 'arkndjl.net/process#scoreboard');
    var g = F.g, x = F.x, y = F.y, w = F.w, h = F.h, gap = 24;
    var tiles = [['CHANGES', d.changes, C.white], ['TESTS', d.tests, C.white], ['SHIPPED', d.shipped, VCOL.s], ['PART SHIPPED', d.mixed, VCOL.m], ['FAILED', d.failed, VCOL.f], ['STUDIES', d.studies, C.white]];
    var tw = (w - gap * (tiles.length - 1)) / tiles.length, th = 280;
    tiles.forEach(function (t, i) {
      var tx = Math.round(x + i * (tw + gap)); well(g, tx, y, Math.round(tw), th);
      g.font = '40px ' + FONT; g.fillStyle = C.lilac; g.fillText(t[0], tx + 32, y + 56);
      // the tally as big as the tile holds (1,433 at 144 px ran to the bevel)
      var tn = Number(t[1]).toLocaleString('en-US'), ts = 144; g.font = ts + 'px ' + FONT;
      while (ts > 80 && g.measureText(tn).width > tw - 64) { ts -= 8; g.font = ts + 'px ' + FONT; }
      g.fillStyle = t[2]; g.fillText(tn, tx + 32, y + 176);
    });
    var top = y + th + gap, bh = y + h - top, half = (w - gap) / 2, K = [['shipped', VCOL.s], ['mixed', VCOL.m], ['failed', VCOL.f]];
    stackRows(g, x, top, Math.round(half), bh, 'tests by sport', d.sport || [], K);
    stackRows(g, Math.round(x + half + gap), top, Math.round(half), bh, 'tests by area', d.area || [], K);
    return F.canvas;
  }
  // a sport's Process sheet (layouts/shortcodes/procsports.html): its describe and predict pick with held-out R², test tallies, terms by tab
  async function buildSheet(win, btn) {
    var d; try { d = JSON.parse(btn.getAttribute('data-gfx-sheet') || '{}'); } catch (e) { return null; }
    if (!d.sport) return null;
    var F = await frame(2400, 1350, 'PROCESS :: ' + String(d.sport).toUpperCase(), '', 'arkndjl.net/process#sheet-' + String(d.sport).toLowerCase());
    var g = F.g, x = F.x, y = F.y, w = F.w, h = F.h, pad = 40, gap = 24, L = d.lead, lg = d.log || {};
    var hw = Math.round(w * 0.3), HH = L ? 420 : 300;
    well(g, x, y, hw, HH);
    var as = 224; g.font = as + 'px ' + FONT; while (as > 96 && g.measureText(d.sport).width > hw - 2 * pad) { as -= 16; g.font = as + 'px ' + FONT; }
    g.fillStyle = C.teal; g.fillText(d.sport, x + pad, y + HH / 2 - 30);
    g.font = '40px ' + FONT; g.fillStyle = C.lilac; g.fillText(d.n + ' TERMS · ' + d.studies + (d.studies === 1 ? ' STUDY' : ' STUDIES'), x + pad, y + HH - pad - 16);
    var rx = x + hw + gap, rw = w - hw - gap;
    if (L) {
      var cw = (rw - gap) / 2;
      [['DESCRIBE', L.describe, L.dn], ['PREDICT', L.predict, L.pn]].forEach(function (c, i) {
        var cx = Math.round(rx + i * (cw + gap)); well(g, cx, y, Math.round(cw), HH);
        g.font = '40px ' + FONT; g.fillStyle = C.lilac; g.fillText(c[0], cx + pad, y + pad + 16);
        var ms = 112, ml; for (; ms >= 56; ms -= 8) { g.font = ms + 'px ' + FONT; ml = wrap(g, c[1], cw - 2 * pad); if (ml.length <= 2) break; }
        g.fillStyle = C.white; ml.slice(0, 2).forEach(function (t, k) { g.fillText(fit(g, t, cw - 2 * pad), cx + pad, y + pad + 80 + ms * 0.6 + k * ms * 1.15); });
        if (c[2]) {
          var by = y + HH - pad - 72, v = parseFloat(c[2]), bw = cw - 2 * pad - 260, len = Math.max(8, Math.round(bw * Math.min(1, Math.abs(v)) / 8) * 8);
          g.fillStyle = C.dark; g.fillRect(cx + pad, by, bw, 56); g.fillStyle = C.teal; g.fillRect(cx + pad, by, len, 56);
          g.font = '64px ' + FONT; g.fillStyle = C.teal; g.fillText('R² ' + pnum(c[2]), cx + pad + bw + 24, by + 30);
        }
      });
    } else well(g, rx, y, rw, HH);
    var top = y + HH + gap, bh = y + h - top, tw2 = Math.round(w * 0.3);
    // tests on the left, terms by tab on the right
    well(g, x, top, tw2, bh);
    g.font = '40px ' + FONT; g.fillStyle = C.lilac; g.fillText('TESTS', x + pad, top + pad + 16);
    var rows = [['SHIPPED', lg.s || 0, VCOL.s], ['PART SHIPPED', lg.m || 0, VCOL.m], ['FAILED', lg.f || 0, VCOL.f]], rh = (bh - pad - 80 - pad) / 3;
    rows.forEach(function (r, i) {
      var mid = top + pad + 80 + i * rh + rh / 2; g.font = '112px ' + FONT; g.fillStyle = r[2]; g.fillText(String(r[1]), x + pad, mid);
      var nw = g.measureText('000').width + 24; g.font = '40px ' + FONT; g.fillStyle = C.lilac; g.fillText(r[0], x + pad + nw, mid + 6);
    });
    var gx = x + tw2 + gap, gw = w - tw2 - gap, G = (d.groups || []).slice(0, 8);
    well(g, gx, top, gw, bh);
    var grh = Math.min(92, (bh - 2 * pad) / Math.max(1, G.length)), gfs = grh >= 80 ? 44 : 36, gy = top + (bh - grh * G.length) / 2;
    g.font = gfs + 'px ' + FONT; var labW = Math.max.apply(null, G.map(function (r) { return g.measureText(String(r.tab).toUpperCase()).width; }).concat([0])) + 32;
    G.forEach(function (r, i) {
      var mid = gy + i * grh + grh / 2;
      if (i % 2 === 0) { g.fillStyle = 'rgba(200,199,255,0.06)'; g.fillRect(gx + 8, Math.round(mid - grh / 2), gw - 16, Math.round(grh)); }
      g.font = gfs + 'px ' + FONT; g.fillStyle = C.lilac; g.fillText(String(r.tab).toUpperCase(), gx + pad, mid);
      g.fillStyle = C.teal; g.textAlign = 'right'; g.fillText(String(r.n), gx + gw - pad, mid); g.textAlign = 'left';
      g.fillStyle = C.white; g.fillText(fit(g, (r.top || []).join(' · '), gw - 2 * pad - labW - 90), gx + pad + labW, mid);
    });
    return F.canvas;
  }
  // an explainer term as a 16:9 card (the 3:4 card is buildExplain): term, what, use and formula on the left,
  // the held-out test against similar metrics over the top five on the right
  async function buildWide(d) {
    var F = await frame(2400, 1350, 'PROCESS :: GLOSSARY', '', 'arkndjl.net/process' + (d.id ? '#' + d.id : ''));
    var g = F.g, x = F.x, y = F.y, w = F.w, h = F.h, pad = 36, gap = 24, lw = Math.round(w * 0.5), rx = x + lw + gap, rw = w - lw - gap;
    var cap = function (t, X, Y, col) { g.font = '32px ' + FONT; g.fillStyle = col || C.lilac; g.fillText(String(t).toUpperCase(), X, Y); };
    var num = function (v, dec, sign) { if (typeof v === 'string') return v; v = +v; var s = dec == null ? (Math.abs(v) >= 10 ? (Math.round(v * 10) / 10).toString() : (Math.round(v * 1000) / 1000).toString()) : v.toFixed(dec); s = s.replace(/^(-?)0\./, '$1.').replace('-', '−'); return sign && v > 0 ? '+' + s : s; };
    // left top: the term and what it stands for
    var ab = d.ab || String(d.t).replace(/\s*\(.*$/, ''), HH = 330, as = 192;
    well(g, x, y, lw, HH);
    for (; as > 80; as -= 16) { g.font = as + 'px ' + FONT; if (g.measureText(ab).width <= lw - 2 * pad) break; }
    g.fillStyle = C.teal; g.font = as + 'px ' + FONT; g.fillText(fit(g, ab, lw - 2 * pad), x + pad, y + 44 + as * 0.5);
    g.font = '48px ' + FONT; g.fillStyle = C.lilac; g.fillText(fit(g, String(d.stands || '').toUpperCase(), lw - 2 * pad), x + pad, y + HH - 48);
    // left middle: what / use
    var cy = y + HH + gap, LW = 130, lines = [];
    g.font = '40px ' + FONT;
    [['what', d.what], ['use', d.use]].forEach(function (r) { if (r[1]) lines.push([r[0], wrap(g, r[1], lw - 2 * pad - LW).slice(0, 3)]); });
    var lh = 54, wh = 2 * pad + lines.reduce(function (a, r) { return a + r[1].length * lh + 18; }, -18);
    well(g, x, cy, lw, wh);
    var ly = cy + pad + 24;
    lines.forEach(function (r) { cap(r[0], x + pad, ly); g.font = '40px ' + FONT; g.fillStyle = C.white; r[1].forEach(function (t, i) { g.fillText(t, x + pad + LW, ly + i * lh); }); ly += r[1].length * lh + 18; });
    cy += wh + gap;
    // left bottom: the formula
    var fh = y + h - cy, fl = d.f || [], fs = 64;
    well(g, x, cy, lw, fh); cap('formula', x + pad, cy + pad + 10);
    g.font = fs + 'px ' + FONT; while (fs > 36 && (fl.some(function (t) { return g.measureText(t).width > lw - 2 * pad; }) || fl.length * fs * 1.3 > fh - 2 * pad - 50)) { fs -= 4; g.font = fs + 'px ' + FONT; }
    var fy = cy + pad + 50 + (fh - 2 * pad - 50 - fl.length * fs * 1.3) / 2 + fs * 0.65;
    g.fillStyle = C.white; fl.forEach(function (t, i) { g.fillText(fit(g, t, lw - 2 * pad), x + pad, fy + i * fs * 1.3); });
    // right top: the test
    var T = d.test, TP = d.top, th = T ? ((TP && TP.rows) || d.viz ? Math.round(h * 0.46) : h) : 0;
    if (T) {
      well(g, rx, y, rw, th);
      cap('test' + (T.rows ? ' · ' + (T.lo ? 'lower is better' : 'higher is better') : ''), rx + pad, y + pad + 10, C.teal);
      g.font = '32px ' + FONT; g.fillStyle = C.lilac; g.fillText(fit(g, T.t || '', rw - 2 * pad), rx + pad, y + pad + 56);
      var t0 = y + pad + 96, foot = T.n ? 52 : 0, avail = y + th - pad - foot - t0;
      if (T.tiles) {
        var tt = T.tiles, tw = (rw - 2 * pad - gap * (tt.length - 1)) / tt.length;
        tt.forEach(function (r, i) {
          var tx = rx + pad + i * (tw + gap); g.font = '36px ' + FONT; g.fillStyle = C.lilac; g.fillText(String(r[0]).toUpperCase(), tx, t0 + 24);
          g.font = '144px ' + FONT; g.fillStyle = C.teal; g.fillText(String(r[1]).replace('-', '−'), tx, t0 + avail / 2 + 20);
          if (r[2]) { g.font = '36px ' + FONT; g.fillStyle = C.lilac; g.fillText(r[2], tx, t0 + avail - 16); }
        });
      } else {
        var R = T.rows || [], rh = Math.min(104, avail / Math.max(1, R.length)), fz = rh >= 88 ? 48 : 40; g.font = fz + 'px ' + FONT;
        var labW = Math.min((rw - 2 * pad) * 0.5, Math.max.apply(null, R.map(function (r) { return g.measureText(r[0]).width; }).concat([0])) + 24);
        var vals = R.map(function (r) { return num(r[1], Math.abs(+r[1]) < 1 ? 3 : null) + (T.unit === '%' ? '%' : ''); }), valW = Math.max.apply(null, vals.map(function (t) { return g.measureText(t).width; }).concat([0])) + 24;
        var bx = rx + pad + labW, bw = rw - 2 * pad - labW - valW, mx = Math.max.apply(null, R.map(function (r) { return Math.abs(+r[1]); }).concat([1e-9]));
        var mn = T.lo ? Math.min.apply(null, R.map(function (r) { return +r[1]; })) * 0.9 : 0;
        R.forEach(function (r, i) {
          var mid = t0 + i * rh + rh / 2, len = Math.max(8, Math.round(bw * (Math.abs(+r[1]) - mn) / (mx - mn || 1) / 8) * 8);
          g.font = fz + 'px ' + FONT; g.fillStyle = r[2] ? C.white : C.lilac; g.fillText(fit(g, r[0], labW - 12), rx + pad, mid);
          g.fillStyle = r[2] ? C.teal : '#9a8cc4'; g.fillRect(bx, Math.round(mid - rh * 0.22), len, Math.round(rh * 0.44));
          g.fillStyle = C.dark; g.fillRect(bx, Math.round(mid + rh * 0.22) - 4, len, 4);
          g.fillStyle = r[2] ? C.teal : C.lilac; g.fillText(vals[i], bx + len + 14, mid);
        });
      }
      if (T.n) { g.font = '28px ' + FONT; g.fillStyle = C.lilac; g.fillText(fit(g, T.n, rw - 2 * pad), rx + pad, y + th - pad - 4); }
    }
    // right bottom: the picture when the card has one (the list stays on the 4:5 card); with no test the picture leads and the list follows
    var VZ = d.viz;
    if (VZ) {
      var vTop = T ? y + th + gap : y, vH = T ? y + h - vTop : (TP && TP.rows && TP.rows.length ? Math.round(h * 0.54) : h);
      if (T && TP && TP.rows) TP = null;
      well(g, rx, vTop, rw, vH); var vfs = 32, vtt = String(VZ.t || '').toUpperCase(); g.font = vfs + 'px ' + FONT; while (vfs > 24 && g.measureText(vtt).width > rw - 2 * pad) { vfs -= 4; g.font = vfs + 'px ' + FONT; } g.fillStyle = C.lilac; g.fillText(fit(g, vtt, rw - 2 * pad), rx + pad, vTop + pad + 10);
      termViz(g, VZ, rx + pad, vTop + pad + 50, rw - 2 * pad, vH - 2 * pad - 50, function (v, dec, sign, unit) { var t = num(v, dec, sign); return unit === '%' && typeof v !== 'string' ? t + '%' : t; });
      if (!T) { T = 1; th = vH; }   // the list, when there is one, sits under the picture
    }
    if (TP && TP.cols && TP.rows && TP.rows.length) {   // one row a league: its best player, then OVR at set ranks in a boxed group
      var qy = y + (T ? th + gap : 0), qh = y + h - qy, QR = TP.rows, QC = TP.cols;
      well(g, rx, qy, rw, qh); cap(fit(g, TP.t || '', rw - 2 * pad), rx + pad, qy + pad + 10, C.teal);
      var q0 = qy + pad + 100, qrh = Math.min(100, (qh - (q0 - qy) - pad) / QR.length), qf = qrh >= 84 ? 44 : 36, QLS = Math.round(qrh * 0.7);
      var QLG = await Promise.all(QR.map(function (r) { return r[5] ? loadImg(r[5]) : null; }));
      var qcw = 104, qgx = rx + rw - pad - QC.length * qcw, qVal = qgx - 32, qLogo = rx + pad, qNm = qLogo + QLS + 20;
      g.fillStyle = 'rgba(200,199,255,0.08)'; g.fillRect(qgx - 8, q0 - 56, QC.length * qcw + 8, qrh * QR.length + 56);
      g.fillStyle = C.lilac; g.fillRect(qgx - 8, q0 - 56, 4, qrh * QR.length + 56);
      g.font = '28px ' + FONT; g.textAlign = 'right';
      g.fillStyle = C.teal; g.fillText('OVR', qVal, q0 - 22);
      QC.forEach(function (c, j) { g.fillStyle = C.lilac; g.fillText(String(c).toUpperCase(), qgx + (j + 1) * qcw - 16, q0 - 22); });
      g.textAlign = 'left';
      QR.forEach(function (r, i) {
        var mid = q0 + i * qrh + qrh / 2;
        if (i % 2 === 0) { g.fillStyle = 'rgba(200,199,255,0.06)'; g.fillRect(rx + 8, Math.round(mid - qrh / 2), qgx - 16 - rx - 8, Math.round(qrh)); }
        if (QLG[i]) drawLogo(g, QLG[i], qLogo, Math.round(mid - QLS / 2), QLS, QLS);
        g.font = qf + 'px ' + FONT; g.fillStyle = C.white; g.fillText(fit(g, r[0], qVal - 88 - qNm), qNm, Math.round(mid - qrh * 0.16));
        g.font = '28px ' + FONT; g.fillStyle = C.lilac; g.fillText(String(r[1]).toUpperCase() + (r[2] ? ' · ' + r[2] : ''), qNm, Math.round(mid + qrh * 0.26));
        g.textAlign = 'right'; g.font = (qf + 12) + 'px ' + FONT; g.fillStyle = C.teal; g.fillText(num(r[3], 0), qVal, mid);
        g.font = qf + 'px ' + FONT;
        (r[6] || []).forEach(function (v, j) { g.fillStyle = j === QC.length - 1 ? C.lilac : C.white; g.fillText(num(v, 0), qgx + (j + 1) * qcw - 16, mid); });
        g.textAlign = 'left';
      });
    } else if (TP && TP.rows && TP.rows.length) {
      var py = y + (T ? th + gap : 0), ph = y + h - py, TR = TP.rows.slice(0, T ? 5 : 10);
      well(g, rx, py, rw, ph); cap(fit(g, TP.t || '', rw - 2 * pad), rx + pad, py + pad + 10, C.teal);
      var p0 = py + pad + 48, prh = Math.min(84, (ph - (p0 - py) - pad) / TR.length), pf = prh >= 72 ? 44 : 36;
      var WLG = await Promise.all(TR.map(function (r) { return r[5] ? loadImg(r[5]) : null; })), LGS = Math.round(prh * 0.7);
      g.font = pf + 'px ' + FONT;
      var tv = TR.map(function (r) { return num(r[3], TP.dec, TP.sign) + (TP.unit === '%' ? '%' : ''); }), vcol = Math.max.apply(null, tv.map(function (t) { return g.measureText(t).width; })) + 24;
      TR.forEach(function (r, i) {
        var mid = p0 + i * prh + prh / 2;
        if (i % 2 === 0) { g.fillStyle = 'rgba(200,199,255,0.06)'; g.fillRect(rx + 8, Math.round(mid - prh / 2), rw - 16, Math.round(prh)); }
        g.font = pf + 'px ' + FONT; g.fillStyle = C.lilac; g.fillText(String(i + 1), rx + pad, mid);
        var sub = (WLG[i] ? [r[1]] : [r[1], r[2]]).filter(Boolean).join(' · '), lgw = WLG[i] ? LGS + 16 : 0, sw2 = g.measureText(sub).width + 24 + lgw, room = rw - 2 * pad - 72 - vcol - sw2;
        g.fillStyle = C.white; g.fillText(fit(g, r[0], room), rx + pad + 72, mid);
        if (WLG[i]) drawLogo(g, WLG[i], rx + rw - pad - vcol - LGS, Math.round(mid - LGS / 2), LGS, LGS);
        g.fillStyle = C.lilac; g.textAlign = 'right'; g.fillText(sub, rx + rw - pad - vcol - lgw, mid);
        g.fillStyle = C.teal; g.fillText(tv[i], rx + rw - pad, mid); g.textAlign = 'left';
      });
    }
    return F.canvas;
  }
  // a #rq-<id> (research) or #g-<term> (glossary) link: open the tabs around it, then scroll to it
  function rqFromHash() {
    var h = location.hash.slice(1); try { h = decodeURIComponent(h); } catch (e) {} if (!/^(rq|g|sheet)-/.test(h)) return;
    if (/^g-/.test(h) && !document.getElementById(h)) {   // renamed metrics (Noah, Dec 18): an old glossary link lands on the new name
      var RN = { xpm: 'arkpm', pxpm: 'parkpm', rxpm: 'rarkpm', xxpm: 'xarkpm', axpm: 'aarkpm', vorx: 'vora', xvorx: 'xvora', xv: 'arkv', sv: 'arksv', svar: 'arksvar', psv: 'parksv',
        hpm: 'arkhpm', pa: 'arkpa', rpa: 'rarkpa', ppa: 'parkpa', rwa: 'arkrwa', srwa: 'sarkrwa', wab: 'ark-wab' };
      var h2 = h === 'g-ovr-overall' ? 'g-ark-ovr-overall' : h.split('-').map(function (w, i) { return i && RN[w] || w; }).join('-');
      var gi = {}; try { gi = JSON.parse(document.getElementById('libgidx').textContent); } catch (e) {}
      if (h2 !== h && (document.getElementById(h2) || gi[h2])) h = h2;
    }
    var el = document.getElementById(h);
    if (!el) {   // a glossary term, study or sport sheet in a closed lazy tab: open that tab (below), scroll once it has loaded
      var ix = document.getElementById('libgidx'), tab; try { tab = /^sheet-/.test(h) ? ({ nhl: 'hockey' }[h.slice(6)] || h.slice(6)) : /^rq-/.test(h) ? 'all studies' : JSON.parse(ix.textContent)[h]; } catch (e) { tab = null; }
      el = tab && [].filter.call(document.querySelectorAll('[data-tab]'), function (x) { return x.getAttribute('data-tab') === tab; })[0];
      if (!el) return;
      document.addEventListener('ark:lazy', function once() { var t = document.getElementById(h); if (t) { document.removeEventListener('ark:lazy', once); setTimeout(function () { t.scrollIntoView({ block: 'start' }); }, 30); } });
    }
    if (!el) return;
    var slug = function (s) { return String(s).toLowerCase().replace(/[^a-z0-9]+/g, '-').replace(/^-|-$/g, ''); };
    var p = [], n = el;
    while (n && n !== document.body) { if (n.hasAttribute && n.hasAttribute('data-tab')) p.unshift(n.getAttribute('data-tab')); n = n.parentElement; }
    p.forEach(function (t) { var b = [].filter.call(document.querySelectorAll('[data-wintab]'), function (x) { return slug(x.getAttribute('data-wintab')) === slug(t); })[0]; if (b && b.getAttribute('aria-selected') !== 'true') b.click(); });
    if (location.hash !== '#' + h) history.replaceState(null, '', '#' + h);
    setTimeout(function () { el.scrollIntoView({ block: 'start' }); }, 30);
  }
  setTimeout(rqFromHash, 60); window.addEventListener('hashchange', rqFromHash);

  // a set of cards (a table past one card: canvas._pages) gets a pager; save, copy and share act on the card shown, "save all"
  // saves each as <name>-1of2.png ..., and share hands over the whole set where the device takes several files
  function preview(canvas, name) {
    var pages = canvas._pages && canvas._pages.length > 1 ? canvas._pages : [canvas], many = pages.length > 1, cur = 0;
    var urls = pages.map(function (c) { return c.toDataURL('image/png'); });
    var fname = function (i) { return name + (many ? '-' + (i + 1) + 'of' + pages.length : ''); };
    var box = document.createElement('div'); box.className = 'gfx'; box.setAttribute('role', 'dialog'); box.setAttribute('aria-label', 'graphic preview');
    box.innerHTML = '<div class="win gfx__win"><div class="win__title"><span class="win__title-text">gfx.exe<span class="win__cursor">_</span></span>' +
      '<button type="button" class="gfx__x" aria-label="close">×</button></div><div class="gfx__body"><img alt="graphic preview"></div>' +
      '<div class="gfx__bar">' + (many ? '<button type="button" class="cfb__btn" data-pg="-1" aria-label="previous card">&lt;</button><span class="gfx__pg" data-pgn></span><button type="button" class="cfb__btn" data-pg="1" aria-label="next card">&gt;</button>' : '') +
      '<a class="cfb__btn" download>save PNG</a>' + (many ? '<button type="button" class="cfb__btn" data-all>save all</button>' : '') + '<button type="button" class="cfb__btn" data-copy hidden>copy</button><button type="button" class="cfb__btn" data-share hidden>share</button>' +
      '<button type="button" class="cfb__btn" data-close>close</button></div>' +
      '</div>';
    var a = box.querySelector('a');
    function show(i) {
      cur = (i + pages.length) % pages.length;
      var im = box.querySelector('img'); if (im) im.src = urls[cur];
      a.href = urls[cur]; a.download = fname(cur) + '.png';
      if (many) box.querySelector('[data-pgn]').textContent = (cur + 1) + ' / ' + pages.length;
    }
    show(0);
    // the window is as wide as the card comes out at the height the screen allows (36 px = the body's margins and bevels)
    box.querySelector('.gfx__win').style.width = 'min(1100px, 100%, max(300px, calc((100vh - 160px) * ' + (canvas.width / canvas.height).toFixed(4) + ' + 36px)))';
    // a card with moving parts (5-star+ stars) shows the canvas itself, stepped a few times a second; the saved,
    // copied and shared picture is the still frame
    var tick = null;
    if (!many && canvas._anim && canvas._anim.length && !(window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches)) {
      box.querySelector('img').replaceWith(canvas); var ph = 0;
      tick = setInterval(function () { ph++; canvas._anim.forEach(function (fn) { fn(ph); }); }, 170);
    }
    function close() { if (tick) clearInterval(tick); box.remove(); document.removeEventListener('keydown', esc); }
    function esc(e) { if (e.key === 'Escape') close(); else if (many && e.key === 'ArrowLeft') show(cur - 1); else if (many && e.key === 'ArrowRight') show(cur + 1); }
    box.addEventListener('click', function (e) {
      if (e.target === box || e.target.closest('[data-close], .gfx__x')) return close();
      var pgb = e.target.closest('[data-pg]'); if (pgb) return show(cur + (+pgb.getAttribute('data-pg')));
      if (e.target.closest('[data-all]')) pages.forEach(function (c, i) { setTimeout(function () { var l = document.createElement('a'); l.href = urls[i]; l.download = fname(i) + '.png'; document.body.appendChild(l); l.click(); l.remove(); }, i * 350); });
    });
    document.addEventListener('keydown', esc);
    // copy: the PNG straight to the clipboard. Safari needs the ClipboardItem made inside the tap, with
    // the image as a promise, so the blob is made up front and handed over that way.
    var blobs = pages.map(function (c) { return new Promise(function (res) { c.toBlob(res, 'image/png'); }); });
    var cp = box.querySelector('[data-copy]');
    if (navigator.clipboard && window.ClipboardItem) {
      cp.hidden = false;
      cp.addEventListener('click', function () {
        navigator.clipboard.write([new ClipboardItem({ 'image/png': blobs[cur] })])
          .then(function () { cp.textContent = 'copied'; setTimeout(function () { cp.textContent = 'copy'; }, 1600); })
          .catch(function () { cp.textContent = 'copy failed: use save'; });
      });
    }
    Promise.all(blobs).then(function (bl) {
      var files = bl.map(function (blob, i) { return new File([blob], fname(i) + '.png', { type: 'image/png' }); }), sh = box.querySelector('[data-share]');
      // the files alone, so the share sheet's "Copy" copies the picture (with text it copies the text)
      var set = navigator.canShare && navigator.canShare({ files: files }), one = navigator.canShare && navigator.canShare({ files: [files[0]] });
      if (set || one) {
        sh.hidden = false;
        sh.addEventListener('click', function () { navigator.share({ files: set ? files : [files[cur]] }).catch(function () {}); });
      }
    });
    document.body.appendChild(box);
    box.querySelector('[data-close]').focus();
  }

  // ---- ARKLIST performances (arklistperf.html): one sport's ARKLIST players on one day, a tile each with photo, team,
  // the game (opponent, result or live clock) and the statline as pixel cells, the first three stats in teal ----
  async function buildPerf(win, btn) {
    var P = win.__arkPerf; if (!P || !P.data) return null;
    var pick = window.__arkPerfPick, SP = window.__arkPerfSport || {}, ps = P.data.players || [];
    var sport = P.sport, day = P.day;
    // no sport chosen: the sport of the newest game on the day (or overall); no day: that sport's newest game day
    if (!sport) { var best = null; ps.forEach(function (p) { var g = pick(p, day); if (g && (!best || g.d > best.g.d)) best = { p: p, g: g }; }); if (!best) return null; sport = best.p.s; }
    if (!day) { ps.forEach(function (p) { if (p.s === sport && p.g && p.g[0] && (!day || p.g[0].day > day)) day = p.g[0].day; }); if (!day) return null; }
    var rows = ps.filter(function (p) { return p.s === sport; }).map(function (p) { return { p: p, g: pick(p, day) }; }).filter(function (o) { return o.g; });
    if (!rows.length) return null;
    // the biggest night first: first stat (PTS, G+A, yards) high to low
    function lead(o) { var st = o.g.st || []; if (!st.length) return -1; var v = parseFloat(String(st[0][1]).split(/[\/-]/)[0]); return isNaN(v) ? 0 : v; }
    rows.sort(function (a, b) { return lead(b) - lead(a); });
    var dTxt = new Date(day + 'T12:00:00').toLocaleDateString('en-US', { weekday: 'short', month: 'short', day: 'numeric', year: 'numeric' });
    var F = await frame(2160, 2700, 'ARKLIST :: ' + (SP[sport] || sport) + ' :: ' + dTxt, '', 'arkndjl.net/arklist#performances');
    var g = F.g, n = rows.length, cols = n > 7 ? 2 : 1, rn = Math.ceil(n / cols), gap = 20;
    var tw = (F.w - (cols - 1) * gap) / cols, th = Math.min(cols === 1 ? 800 : 420, (F.h - (rn - 1) * gap) / rn);   // one to three players: the tiles grow to fill the card
    var y0 = F.y + Math.max(0, (F.h - (rn * th + (rn - 1) * gap)) / 2);
    for (var i = 0; i < n; i++) {
      var o = rows[i], p = o.p, gm = o.g, tx = F.x + (i % cols) * (tw + gap), ty = y0 + Math.floor(i / cols) * (th + gap), pad = Math.round(th * 0.07);
      well(g, tx, ty, tw, th);
      var phH = th - 2 * pad, phW = Math.round(phH * 0.82), photo = await loadPhoto(p.ph);
      photoFrame(g, photo, tx + pad, ty + pad, phW, phH);
      var x = tx + pad + phW + pad, w = tx + tw - pad - x, sz = Math.max(26, Math.round(th * (cols === 1 ? 0.105 : 0.12))), y = ty + pad + sz * 0.6;
      // name, then team logo + team and the game: @ / vs, opponent logo, result or the live clock
      g.font = sz + 'px ' + FONT; g.fillStyle = C.white; g.fillText(fit(g, p.n, w), x, y);
      y += sz * 1.25;
      var s2 = Math.round(sz * 0.7), lx = x, tl = await loadImg(p.lo), ol = await loadImg(gm.ol);
      g.font = s2 + 'px ' + FONT;
      if (tl) { drawLogo(g, tl, lx, y - s2 * 0.6, s2 * 1.2, s2 * 1.2); lx += s2 * 1.2 + 10; }
      g.fillStyle = C.lilac; var t1 = (p.pos ? p.pos + ' · ' : '') + p.t + ' ' + gm.ha + ' '; t1 = fit(g, t1, w * 0.6); g.fillText(t1, lx, y); lx += g.measureText(t1).width;
      if (ol) { drawLogo(g, ol, lx, y - s2 * 0.6, s2 * 1.2, s2 * 1.2); lx += s2 * 1.2 + 10; }
      g.fillStyle = C.white; var t2 = (gm.o || '') + '  '; g.fillText(t2, lx, y); lx += g.measureText(t2).width;
      var rs = gm.live ? 'LIVE ' + gm.live : ((gm.r || '') + ' ' + (gm.sc || '')).trim();
      g.fillStyle = gm.live || gm.r === 'W' ? C.teal : gm.r === 'L' ? C.down : C.lilac; g.fillText(fit(g, rs, Math.max(40, x + w - lx)), lx, y);
      y += s2 * 1.1;
      // statline cells: as many to a row as fit, the rows sharing what height is left
      var st = gm.st || [], top = y, avail = ty + th - pad - top;
      if (!st.length) { g.font = sz + 'px ' + FONT; g.fillStyle = C.lilac; g.fillText('DNP', x, top + avail / 2); continue; }
      var minW = Math.max(110, sz * 2.6), per = Math.max(1, Math.min(st.length, Math.floor((w + 10) / minW))), lines = Math.ceil(st.length / per);
      per = Math.ceil(st.length / lines);
      var cw = (w - (per - 1) * 10) / per, ch = Math.min(sz * 3.6, (avail - (lines - 1) * 10) / lines);
      for (var k = 0; k < st.length; k++) {
        var cx = x + (k % per) * (cw + 10), cy = top + Math.floor(k / per) * (ch + 10);
        g.fillStyle = C.dark; g.fillRect(cx, cy, cw, ch); bevel(g, cx, cy, cw, ch, false, 3);
        var vs = Math.round(Math.min(ch * 0.5, cw * 0.32)), ls = Math.round(Math.max(16, vs * 0.45));
        g.font = vs + 'px ' + FONT; g.fillStyle = k < 3 ? C.teal : C.white;
        var v = fit(g, String(st[k][1]), cw - 12); g.fillText(v, cx + (cw - g.measureText(v).width) / 2, cy + ch * 0.42);
        g.font = ls + 'px ' + FONT; g.fillStyle = C.lilac;
        var lb = fit(g, st[k][0], cw - 12); g.fillText(lb, cx + (cw - g.measureText(lb).width) / 2, cy + ch * 0.8);
      }
    }
    return F.canvas;
  }

  // ---- depth chart card: one team's chart (layouts/shortcodes/depthchart.html), each player's headline stats
  // (scripts/depth_stats.py) coloured by percentile tier among every team's charted players. Injured starters stay
  // on top with their tag; the player standing in carries FILL-IN. Slots pack into the column count that gives the
  // biggest type, in chart order.
  var DC_LG = { cfb: 'CFB', cbb: 'CBB', nfl: 'NFL', nba: 'NBA', nhl: 'NHL', soccer: 'SOCCER' };
  var DC_INJ = { dd: 'DTD', 'out (season)': 'OFS', out: 'O', doubtful: 'D', questionable: 'Q', probable: 'P', 'injured reserve': 'IR', suspension: 'SUSP', 'day-to-day': 'DTD' };
  function dcNum(v, f) {
    if (v == null) return '—';
    if (f === 'i') return String(Math.round(v));
    var dp = +String(f).slice(1) || 1, r = +Math.abs(v).toFixed(dp);
    return (r === 0 ? '' : v > 0 ? '+' : '−') + r.toFixed(dp);
  }
  function dcPack(slots, cols) {   // chart order, column by column, the tallest column as short as it can be
    var tot = slots.reduce(function (a, s) { return a + s.n; }, 0), tgt = Math.ceil(tot / cols);
    for (;; tgt++) {
      var out = [[]], h = 0, ok = true;
      for (var i = 0; i < slots.length; i++) {
        if (h && h + slots[i].n > tgt) { if (out.length === cols) { ok = false; break; } out.push([]); h = 0; }
        out[out.length - 1].push(slots[i]); h += slots[i].n;
      }
      if (ok) return { cols: out, h: Math.max.apply(null, out.map(function (c) { return c.reduce(function (a, s) { return a + s.n; }, 0); })) };
    }
  }
  async function buildDepth(win, btn) {
    var D = win.__dcData, T = win.__dcTeam; if (!D || !T) return null;
    var sport = win.getAttribute('data-dc'), us = win.querySelector('[data-dc-unit]'), only = us && !us.closest('label').hidden ? us.value : '';
    var units = T.units.filter(function (u) { return !only || u.u === only; }), ST = D.stats || [], ns = ST.length;
    var stamp = D.week ? 'week ' + D.week : D.label || '';
    var F = await frame(2160, 2700, (DC_LG[sport] || '') + ' :: depth chart' + (only ? ' :: ' + only : ''), stamp, tabLink(win));
    var g = F.g, x = F.x + 32, y = F.y + 32, w = F.w - 64, gap = 24;
    well(g, F.x, F.y, F.w, F.h);
    // logo in a raised frame, the team name and its group beside it
    var LS = 220, logo = T.logo ? await loadImg(T.logo) : null;
    g.fillStyle = C.face; g.fillRect(x, y, LS, LS); bevel(g, x, y, LS, LS, true, 6);
    g.fillStyle = C.dark; g.fillRect(x + 10, y + 10, LS - 20, LS - 20);
    if (logo) { var lr = Math.min(168 / logo.width, 168 / logo.height), lw = logo.width * lr, lh = logo.height * lr; drawLogo(g, logo, x + (LS - lw) / 2, y + (LS - lh) / 2, lw, lh); }
    var tx = x + LS + 40, tw = w - LS - 40, nsz = 96;
    g.font = nsz + 'px ' + FONT; while (nsz > 60 && g.measureText(T.n).width > tw) { nsz -= 4; g.font = nsz + 'px ' + FONT; }
    g.fillStyle = C.white; g.fillText(fit(g, T.n, tw), tx, y + (T.grp ? 80 : LS / 2));
    if (T.grp) { g.font = '48px ' + FONT; g.fillStyle = C.teal; g.fillText(fit(g, T.grp + (T.div ? ' · ' + T.div : ''), tw), tx, y + 164); }
    var top = y + LS + 44, bottom = F.y + F.h - 24, avail = bottom - top;
    // slots: a header line, then a line a player; half a line between slots in a column
    var U = units.map(function (u) { return { u: u.u, slots: u.s.map(function (s) { return { s: s, n: s[1].length + 1.5 }; }) }; });
    var ruleH = function (u) { return u.u && units.length > 1 ? 64 : 0; }, best = null, cands = [];
    for (var cols = 1; cols <= 4; cols++) {
      var packs = U.map(function (u) { return dcPack(u.slots, cols); }), lines = packs.reduce(function (a, p) { return a + p.h; }, 0);
      var fixed = U.reduce(function (a, u) { return a + ruleH(u) + 16; }, 0), lineH = Math.min(168, (avail - fixed) / lines);      // a short squad takes taller lines and fills the card
      var colW = (w - (cols - 1) * gap) / cols, font = Math.floor(Math.min(72, lineH * 0.6, colW / (8.5 + 2.9 * ns)));
      var waste = packs.reduce(function (a, pk, i) { var tot = U[i].slots.reduce(function (b, q) { return b + q.n; }, 0); return a + (pk.cols.length < cols ? 1 : 0) + (cols * pk.h - tot) / (cols * pk.h); }, 0);
      cands.push({ cols: cols, packs: packs, lineH: lineH, colW: colW, font: font, waste: waste });
    }
    // the biggest type, unless a layout within 15% of it leaves fewer holes (NHL lines side by side)
    var top1 = Math.max.apply(null, cands.map(function (c) { return c.font; }));
    cands.filter(function (c) { return c.font >= top1 * 0.85; }).forEach(function (c) { if (!best || c.waste < best.waste - 0.05 || (Math.abs(c.waste - best.waste) <= 0.05 && c.font > best.font)) best = c; });
    var fs = best.font, LH = best.lineH, CW = best.colW, sw = Math.round(fs * 2.9), ss = Math.max(24, Math.round(fs * 0.55));
    var cy = top;
    U.forEach(function (u, ui) {
      if (ruleH(u)) { cardRule(g, x, cy + 20, w, u.u.toUpperCase()); cy += ruleH(u); }
      best.packs[ui].cols.forEach(function (col, ci) {
        var cx = x + ci * (CW + gap), ry = cy;
        col.forEach(function (sl) {
          var s = sl.s, bh = Math.round((sl.n - 0.5) * LH);
          g.fillStyle = C.dark; g.fillRect(cx, ry, CW, bh); bevel(g, cx, ry, CW, bh, false, 3);
          // header: slot in teal, stat labels over their columns
          var hy = ry + LH / 2;
          g.font = fs + 'px ' + FONT; g.fillStyle = C.teal; g.fillText(fit(g, String(s[0]).toUpperCase(), CW - 24 - ns * sw), cx + 18, hy);
          g.font = ss + 'px ' + FONT; g.fillStyle = C.lilac; g.textAlign = 'right';
          ST.forEach(function (st, k) { g.fillText(st[0], cx + CW - 18 - (ns - 1 - k) * sw, hy); });
          g.textAlign = 'left';
          s[1].forEach(function (p, i) {
            var py = ry + (i + 1) * LH, my = py + LH / 2, starter = i === 0 || (sport === 'cbb' && s[0] === 'starters');
            if (starter) { g.fillStyle = 'rgba(200,199,255,0.10)'; g.fillRect(cx + 6, py + 4, CW - 12, LH - 8); }
            // the depth number sits right-aligned in its slot, so a two-digit one (10 to 15 linemen) grows left into the padding, not into the name
            g.font = ss + 'px ' + FONT; g.fillStyle = C.lilac; g.textAlign = 'right'; g.fillText(String(i + 1), cx + 18 + g.measureText('0').width, my); g.textAlign = 'left';
            var nx = cx + 18 + fs * 0.9, room = CW - 18 - ns * sw - (nx - cx) - 12;
            // tags right after the name: injury (pink), fill-in (teal)
            var tags = [], inj = p[3] ? DC_INJ[String(p[3]).toLowerCase()] || String(p[3]).toUpperCase() : '';
            if (inj) tags.push([inj, C.down]);
            if (p[4] === 'fill-in') tags.push(['FILL-IN', C.teal]);
            // the name beside its tags: whole, then C. Beck, then Beck; a tag goes before the name is cut
            var pw = String(p[0]).split(' '), forms = pw.length > 1 ? [p[0], pw[0][0] + '. ' + surname(p[0]), surname(p[0])] : [p[0]], nm = null, nroom = room;
            for (;;) {
              g.font = ss + 'px ' + FONT; var tagW = tags.reduce(function (a, t) { return a + g.measureText(t[0]).width + ss * 0.6 + 10; }, 0);
              g.font = fs + 'px ' + FONT; nroom = Math.max(fs * 3, room - tagW);
              nm = forms.filter(function (f) { return g.measureText(f).width <= nroom; })[0];
              if (nm || !tags.length) break;
              tags.pop();
            }
            g.fillStyle = starter ? C.white : C.light;
            nm = nm || fit(g, forms[forms.length > 1 ? 1 : 0], nroom); g.fillText(nm, nx, my);
            var tgx = nx + g.measureText(nm).width + 12;
            g.font = ss + 'px ' + FONT;
            tags.forEach(function (t) {
              var tw2 = g.measureText(t[0]).width + ss * 0.6;
              if (tgx + tw2 > cx + CW - 18 - ns * sw) return;
              g.fillStyle = t[1]; g.fillRect(tgx, my - ss * 0.62, tw2, ss * 1.24);
              g.fillStyle = C.dark; g.fillText(t[0], tgx + ss * 0.3, my + 1); tgx += tw2 + 10;
            });
            // stats, right-aligned, in tier colours
            g.font = fs + 'px ' + FONT; g.textAlign = 'right';
            ST.forEach(function (st, k) {
              var v = p[6] && p[6][k], val = v ? v[0] : null;
              g.fillStyle = v ? tierCol(v[1]) : C.face;
              g.fillText(dcNum(val, st[1]), cx + CW - 18 - (ns - 1 - k) * sw, my);
            });
            g.textAlign = 'left';
          });
          ry += Math.round(sl.n * LH);
        });
      });
      cy += best.packs[ui].h * LH + 16;
    });
    return F.canvas;
  }


  // ---- daily news roundup (/news/, layouts/shortcodes/news.html): one ET day's heaviest items (the day's `top` ids from
  // scripts/news.py: by weight, capped per category), the lead as a hero tile, the rest as rows; category icons are the
  // 11x11 bitmaps of data/news_icons.json, the weight five pips ----
  function nwIcon(g, rows, x, y, u, col) {
    if (!rows) return; g.fillStyle = col;
    rows.forEach(function (r, j) { for (var i = 0; i < r.length; i++) if (r[i] === '#') g.fillRect(x + i * u, y + j * u, u, u); });
  }
  function nwPips(g, w, right, cy, u) {
    var n = w >= 86 ? 5 : w >= 72 ? 4 : w >= 60 ? 3 : w >= 48 ? 2 : 1, pw = 2 * u, gap = Math.round(u * 0.75), x = right - 5 * pw - 4 * gap;
    for (var i = 0; i < 5; i++) { g.fillStyle = i < n ? (n >= 4 ? C.teal : C.lilac) : C.dark; g.fillRect(x + i * (pw + gap), cy - 2 * u, pw, 4 * u); }
    return 5 * pw + 4 * gap;
  }
  function nwTag(g, t, x, cy, sz) {
    g.font = sz + 'px ' + FONT; var w = g.measureText(t).width + sz, h = Math.round(sz * 1.5);
    g.fillStyle = '#000'; g.fillRect(x + 4, cy - h / 2 + 4, w, h);
    g.fillStyle = C.dark; g.fillRect(x, cy - h / 2, w, h);
    g.fillStyle = C.teal; g.fillText(t, x + sz / 2, cy + 1);
    return w;
  }
  async function buildNews(win, btn) {
    var D; try { D = JSON.parse(document.getElementById('nws-data').textContent); } catch (e) { return null; }
    var day = btn.getAttribute('data-gfx-day'), dy = (D.days || []).filter(function (x) { return x.d === day; })[0]; if (!dy) return null;
    var by = {}; D.items.forEach(function (i) { by[i.id] = i; });
    var top = (dy.top || []).map(function (id) { return by[id]; }).filter(Boolean); if (!top.length) return null;
    var dTxt = new Date(day + 'T12:00:00').toLocaleDateString('en-US', { weekday: 'short', month: 'short', day: 'numeric', year: 'numeric' });
    // 16:9 (a news card, not a table card): the lead as a hero tile on the left over the day's counts, the rest in rows on the right
    var F = await frame(2400, 1350, 'NEWS :: ' + dTxt, '', 'arkndjl.net/news');
    var g = F.g, IC = D.icons || {}, gap = 24;
    var imgs = await Promise.all(top.map(function (it) { return Promise.all([it.logo ? loadImg(it.logo) : null, it.logo2 ? loadImg(it.logo2) : null]); }));
    var L = top[0], rest = top.slice(1), lw = rest.length ? Math.round(F.w * 0.44) : F.w;
    // counts: the day by section, two by two under the lead
    var SEC = [['stclaire', 'ST. CLAIRE'], ['arkboard', 'ARKBOARD'], ['1nt', '1NT'], ['laursen', 'LAURSEN_111']], dayItems = D.items.filter(function (i) { return i.d === day; });
    SEC = SEC.map(function (s) { return s.concat(dayItems.filter(function (i) { return i.sec === s[0]; }).length); }).filter(function (s) { return s[2]; });      // sections with news that day
    var ch = 88, cg = 16, cw = (lw - cg) / 2, stripH = Math.ceil(SEC.length / 2) * (ch + cg) - cg, sy = F.y + F.h - stripH;
    SEC.forEach(function (s, k) {
      var n = s[2], x = Math.round(F.x + (k % 2) * (cw + cg)), y = sy + Math.floor(k / 2) * (ch + cg), wide = k === SEC.length - 1 && !(k % 2);
      well(g, x, y, Math.round(wide ? lw : cw), ch);
      g.font = '56px ' + FONT; g.fillStyle = C.teal; g.fillText(String(n), x + 24, y + ch / 2 + 2);
      var nw = g.measureText(String(n)).width;
      g.font = '32px ' + FONT; g.fillStyle = C.lilac; g.fillText(fit(g, s[1], cw - 72 - nw), x + 24 + nw + 20, y + ch / 2 + 2);
    });
    // the lead: a hero tile
    var hh = F.h - stripH - 20;
    well(g, F.x, F.y, lw, hh);
    g.fillStyle = 'rgba(200,199,255,0.05)'; for (var ly = F.y + 8; ly < F.y + hh - 4; ly += 8) g.fillRect(F.x + 4, ly, lw - 8, 2);
    var iu = 10, ix = F.x + 40, iy = F.y + 40;
    g.fillStyle = C.dark; g.fillRect(ix - 16, iy - 16, 11 * iu + 32, 11 * iu + 32); bevel(g, ix - 16, iy - 16, 11 * iu + 32, 11 * iu + 32, true, 3);
    nwIcon(g, IC[L.cat], ix, iy, iu, C.teal);
    var hx = ix + 11 * iu + 48, pipW = nwPips(g, L.w, F.x + lw - 40, F.y + 70, 10), tagW = nwTag(g, L.tag, hx, F.y + 70, 44);
    g.font = '36px ' + FONT; g.fillStyle = C.lilac; g.fillText(fit(g, String(L.cat).toUpperCase(), F.x + lw - 40 - pipW - 28 - (hx + tagW + 24)), hx + tagW + 24, F.y + 72);
    var lg = imgs[0].filter(Boolean), lgS = 144, tx = F.x + 40, tw = lw - 80;
    var bTop = F.y + 40 + 11 * iu + 40, bBot = F.y + hh - 40 - (lg.length ? lgS + 24 : (L.s ? 64 : 0));
    var lines, sz = 104;
    for (;;) { g.font = sz + 'px ' + FONT; lines = wrap(g, L.t, tw); if ((lines.length <= 3 && lines.length * sz * 1.12 <= bBot - bTop) || sz <= 56) break; sz -= 8; }
    if (lines.length === 2) {   // nearly one line: step down to it (80 px at the least) rather than leave a word alone on the second
      for (var s1 = sz - 8; s1 >= 80; s1 -= 8) { g.font = s1 + 'px ' + FONT; if (g.measureText(L.t).width <= tw) { sz = s1; lines = [L.t]; break; } }
      g.font = sz + 'px ' + FONT;
    }
    if (lines.length > 1 && lines.length <= 3) {   // even the lines out: the narrowest wrap that keeps the count
      for (var bw = tw - 40; bw > tw * 0.5; bw -= 40) { var bl = wrap(g, L.t, bw); if (bl.length !== lines.length) break; lines = bl; }
    }
    lines = lines.slice(0, 3); if (lines.length) lines[lines.length - 1] = fit(g, lines[lines.length - 1], tw);
    var blockH = lines.length * sz * 1.12, ty = bTop + Math.max(0, (bBot - bTop - blockH) / 2) + sz * 0.56;
    g.fillStyle = C.white; lines.forEach(function (ln, k) { g.fillText(ln, tx, ty + k * sz * 1.12); });
    var lgW = lg.length ? lg.length * (lgS + 20) - 20 : 0, rowY = F.y + hh - 40 - (lg.length ? lgS / 2 : 24);
    lg.forEach(function (im, k) { drawLogo(g, im, F.x + lw - 40 - lgW + k * (lgS + 20), rowY - lgS / 2, lgS, lgS); });
    if (L.s) { g.font = '44px ' + FONT; g.fillStyle = C.lilac; g.fillText(fit(g, L.s, tw - (lgW ? lgW + 32 : 0)), tx, rowY); }
    // the rest: one row each
    if (rest.length) {
      var rx = F.x + lw + gap, rw = F.w - lw - gap, rg = 12, n = rest.length;
      var rh = Math.min(330, Math.floor((F.h - rg * (n - 1)) / n)), big = rh >= 150;
      var ts = big ? 52 : rh >= 110 ? 44 : 40, ss = big ? 36 : 30, u = big ? 7 : rh >= 110 ? 6 : 5, two = rh >= 96;
      rest.forEach(function (it, k) {
        var y = F.y + k * (rh + rg), cy = y + rh / 2;
        g.fillStyle = C.face; g.fillRect(rx, y, rw, rh); bevel(g, rx, y, rw, rh, true, 3);
        var bx = rx + 16, bs = 15 * u;
        g.fillStyle = C.well; g.fillRect(bx, cy - bs / 2, bs, bs); bevel(g, bx, cy - bs / 2, bs, bs, false, 3);
        nwIcon(g, IC[it.cat], bx + 2 * u, cy - 5.5 * u, u, it.w >= 60 ? C.teal : C.lilac);
        var x = bx + bs + 24, right = rx + rw - 24;
        right -= nwPips(g, it.w, right, cy, big ? 8 : 6) + 24;
        var ls = imgs[k + 1].filter(Boolean), S = Math.min(rh - 32, 104);
        ls.slice().reverse().forEach(function (im) { right -= S; drawLogo(g, im, right, cy - S / 2, S, S); right -= 16; });
        var sub = two && it.s, l1 = sub ? cy - ss * 0.75 : cy, l2 = cy + ts * 0.6;
        var tgw = nwTag(g, it.tag, x, l1, big ? 32 : 28);
        // a school in brackets goes when its logo is on the row, then the type steps down
        var tmax = right - x - tgw - 20 - 12; g.font = ts + 'px ' + FONT; if (rh < 190 && ls.length && g.measureText(it.t).width > tmax * 1.2) it = Object.assign({}, it, { t: it.t.replace(/ \([^)]*\)/, '') }); for (var hs = ts; hs > 32 && g.measureText(it.t).width > tmax;) { hs -= 2; g.font = hs + 'px ' + FONT; }
        // a tall row holds the whole headline: the first line beside its tag, the rest under it
        if (rh >= 190 && g.measureText(it.t).width > tmax) {
          g.font = ts + 'px ' + FONT; var ws = it.t.split(' '), a1 = ''; while (ws.length && g.measureText(a1 + ws[0]).width <= tmax) a1 += ws.shift() + ' ';
          l1 = cy - (sub ? ts * 0.95 : ts * 0.6); l2 = cy + ts * 1.25;
          g.fillStyle = C.face; g.fillRect(x - 4, cy - rh / 2 + 6, tgw + 8, rh - 12); nwTag(g, it.tag, x, l1, 32);
          g.fillStyle = C.white; g.font = ts + 'px ' + FONT; g.fillText(a1.trim(), x + tgw + 20, l1 + 2); g.fillText(fit(g, ws.join(' '), right - x - 12), x, l1 + ts * 1.2);
        } else { g.fillStyle = C.white; g.fillText(fit(g, it.t, tmax), x + tgw + 20, l1 + 2); }
        if (sub) { g.font = ss + 'px ' + FONT; g.fillStyle = C.lilac; g.fillText(fit(g, it.s, right - x - 12), x, l2); }
      });
    }
    return F.canvas;
  }

  // ---- games to watch (Standings, layouts/shortcodes/watch.html): the week's top games across sports, one row each:
  // rank, sport tag, start (ET), both sides with full-colour logos, W with its five parts as pixel bars ----
  async function buildWatch(win, btn) {
    var D; try { D = JSON.parse(btn.getAttribute('data-gfx-watch')); } catch (e) { return null; }
    var G = (D.games || []).slice(0, 15); if (!G.length) return null;
    var F = await frame(2160, 2700, 'GAMES TO WATCH :: ' + D.span, '', 'arkndjl.net/arkboard/standings#games-to-watch');
    var g = F.g, n = G.length, gap = 12, rh = Math.min(240, Math.floor((F.h - gap * (n - 1)) / n));
    var imgs = await Promise.all(G.map(function (r) { return Promise.all([r.a.l ? loadImg(r.a.l) : null, r.h.l ? loadImg(r.h.l) : null]); }));
    var big = rh >= 190, ns = big ? 64 : rh >= 160 ? 54 : 44, ss = Math.round(ns * 0.62), ls = Math.round(ns * 1.25);
    var PARTS = [['q', 'Q'], ['c', 'C'], ['s', 'S'], ['l', 'L'], ['t', 'T']];
    G.forEach(function (r, k) {
      var y = F.y + k * (rh + gap), cy = y + rh / 2;
      g.fillStyle = k === 0 ? C.well : C.face; g.fillRect(F.x, y, F.w, rh); bevel(g, F.x, y, F.w, rh, k !== 0, 3);
      // rank
      var rw = Math.round(ns * 1.9);
      g.fillStyle = C.dark; g.fillRect(F.x + 14, y + 14, rw, rh - 28); bevel(g, F.x + 14, y + 14, rw, rh - 28, false, 3);
      g.font = Math.round(ns * 1.1) + 'px ' + FONT; g.fillStyle = k < 3 ? C.teal : C.lilac; g.textAlign = 'center';
      g.fillText(String(r.rk), F.x + 14 + rw / 2, cy + 2); g.textAlign = 'left';
      // W and its parts on the right
      var bw = Math.round(ss * 1.3), bgap = Math.round(ss * 0.35), partsW = PARTS.length * bw + (PARTS.length - 1) * bgap;
      var right = F.x + F.w - 28, px0 = right - partsW, bh = rh - 28 - ss * 1.6;
      PARTS.forEach(function (pp, i) {
        var v = Math.max(0, Math.min(100, +((r.p || {})[pp[0]] || 0))), bx = px0 + i * (bw + bgap), by = y + 16;
        g.fillStyle = C.dark; g.fillRect(bx, by, bw, bh);
        var fh = Math.round(bh * v / 100 / 6) * 6;   // 6px steps: pixel bars
        g.fillStyle = v >= 75 ? C.teal : C.lilac; g.fillRect(bx, by + bh - fh, bw, fh);
        g.font = ss + 'px ' + FONT; g.fillStyle = C.lilac; g.textAlign = 'center'; g.fillText(pp[1], bx + bw / 2, y + rh - 14 - ss * 0.5); g.textAlign = 'left';
      });
      var ws = Math.round(ns * 1.45), wt = String(Math.round(r.w));
      g.font = ws + 'px ' + FONT; var wW = g.measureText('100').width, wx = px0 - 36 - wW;
      g.fillStyle = C.teal; g.textAlign = 'right'; g.fillText(wt, px0 - 36, cy + 2); g.textAlign = 'left';
      // sport tag + start on the top line, the matchup below
      var x = F.x + 14 + rw + 28, room = wx - 24 - x, l1 = y + 14 + ss * 0.9, l2 = y + rh - 18 - ls / 2;
      var tgw = nwTag(g, r.lab, x, l1, ss);
      g.font = ss + 'px ' + FONT; g.fillStyle = C.lilac; g.fillText(fit(g, r.et + ' ET', room - tgw - 20), x + tgw + 20, l1 + 1);
      var sides = [r.a, r.h], sep = r.at === false ? 'v' : '@';
      var label = function (t, short) { return (t.r ? '#' + t.r + ' ' : '') + (short && t.ab ? t.ab : t.n); };
      g.font = ns + 'px ' + FONT; g.fillStyle = C.white;
      var short = false, sepW = g.measureText(' ' + sep + ' ').width + 24, logoW = ls + 14;
      var need = function (sh) { return sides.reduce(function (a, t, i) { return a + (imgs[k][i] ? logoW : 0) + g.measureText(label(t, sh)).width; }, 0) + sepW; };
      if (need(false) > room) short = true;
      var each = (room - sepW) / 2, mx = x;
      sides.forEach(function (t, i) {
        if (i) { g.font = ns + 'px ' + FONT; g.fillStyle = C.lilac; g.fillText(' ' + sep + ' ', mx + 6, l2); mx += sepW; }
        var im = imgs[k][i]; if (im) { drawLogo(g, im, mx, l2 - ls / 2, ls, ls); mx += logoW; }
        g.font = ns + 'px ' + FONT; g.fillStyle = C.white;
        var txt0 = fit(g, label(t, short), short ? each - (im ? logoW : 0) : room);
        g.fillText(txt0, mx, l2); mx += g.measureText(txt0).width;
      });
    });
    return F.canvas;
  }

  // ---- NIL agencies (layouts/shortcodes/agencies.html, data from scripts/agencies.py): the agency card and the board, 16:9.
  // zNIL = xNIL - yNIL: teal above zero (clients worth more than they are paid), pink below (paid more than they are worth) ----
  function agData(sp) { var el = document.getElementById('agency-data-' + sp); try { return el ? JSON.parse(el.textContent) : null; } catch (e) { return null; } }
  function agTile(g, x, y, w, h, lab, val, col) {
    well(g, x, y, w, h);
    g.font = '30px ' + FONT; g.fillStyle = C.lilac; g.fillText(fit(g, lab, w - 40), x + 20, y + 38);
    var fs = Math.min(84, h - 70); g.font = fs + 'px ' + FONT; while (fs > 36 && g.measureText(val).width > w - 40) { fs -= 4; g.font = fs + 'px ' + FONT; }
    g.fillStyle = col || C.white; g.fillText(val, x + 20, y + 38 + (h - 38) / 2 + 4);
  }
  // ---- team financial card (payrolls tab, 4:5): payroll, space, efficiency, five seasons committed against the cap,
  //      the biggest contracts and the ones coming off (scripts/payrolls.py -> data/payrolls/<lg>.json) ----
  async function buildPayroll(win, btn) {
    var lg = btn.getAttribute('data-gfx-lg'), el = document.getElementById('pay-gfx-' + lg); if (!el) return null;
    var D = JSON.parse(el.textContent), sel = document.querySelector('[data-pay-team="' + lg + '"]');
    var t = D.teams.filter(function (q) { return q.tm === (sel ? sel.value : ''); })[0] || D.teams[0]; if (!t) return null;
    var LG = { nhl: 'NHL', nba: 'NBA', nfl: 'NFL', mls: 'MLS' }[lg] || lg.toUpperCase(), N = D.teams.length, mls = lg === 'mls';
    var F = await frame(2160, 2700, LG + ' :: ' + t.tm + ' payroll', win.getAttribute('data-gfx-date'), SITE + (mls ? '#mls-payrolls' : '#payrolls'));
    F.canvas._name = lg + '-' + String(t.tm).toLowerCase();
    var g = F.g, x = F.x + 40, y = F.y + 90, w = F.w - 80, dash = '—', gap = 20;
    well(g, F.x, F.y, F.w, F.h);
    var m = function (v, d) { return v == null ? dash : '$' + (+v).toFixed(d == null ? 1 : d) + 'M'; }, sg = function (v) { return v == null ? dash : (v > 0 ? '+' : v < 0 ? '−' : '') + '$' + Math.abs(v).toFixed(1) + 'M'; };
    // logo in a raised frame, the team and its line; the plaque: Eff+ where it passed, else the payroll rank
    var logo = t.logo ? await loadImg(t.logo) : D.logo ? await loadImg('/img/' + lg + '/' + String(t.tm).toLowerCase() + '.png') : null, LS = 300, ly = y - 60;
    g.fillStyle = C.face; g.fillRect(x, ly, LS, LS); bevel(g, x, ly, LS, LS, true, 6);
    g.fillStyle = C.dark; g.fillRect(x + 12, ly + 12, LS - 24, LS - 24);
    if (logo) { var lr = Math.min(224 / logo.width, 224 / logo.height); drawLogo(g, logo, x + (LS - logo.width * lr) / 2, ly + (LS - logo.height * lr) / 2, logo.width * lr, logo.height * lr); }
    else { g.font = '84px ' + FONT; g.fillStyle = C.lilac; g.textAlign = 'center'; g.fillText(String(t.tm).slice(0, 4), x + LS / 2, ly + LS / 2); g.textAlign = 'left'; }
    var pw = 330, ph = LS, tx = x + LS + 40, tw = w - LS - 40 - pw - 36;
    var good = D.ship && t.eff != null ? Math.max(0, Math.min(100, Math.round(50 + (t.eff - 100) * 2))) : null, pcol = tierCol(good) || C.teal;
    g.fillStyle = pcol; g.fillRect(x + w - pw, ly, pw, ph); bevel(g, x + w - pw, ly, pw, ph, true, 6);
    g.fillStyle = C.dark; g.textAlign = 'center'; g.font = '36px ' + FONT; g.fillText(D.ship ? 'EFF+' : 'PAYROLL', x + w - pw / 2, ly + 44);
    g.font = '120px ' + FONT; g.fillText(D.ship ? String(t.eff) : '#' + t.rk, x + w - pw / 2, ly + 140);
    g.font = '32px ' + FONT; g.fillText(D.ship ? '#' + t.rk + ' of ' + N : 'of ' + N, x + w - pw / 2, ly + 240); g.textAlign = 'left';
    var tname = / /.test(t.name || '') ? t.name : t.tm, nsz = 96; g.font = nsz + 'px ' + FONT; while (nsz > 64 && g.measureText(tname).width > tw) { nsz -= 4; g.font = nsz + 'px ' + FONT; }
    g.fillStyle = C.white; g.fillText(fit(g, tname, tw), tx, y);
    g.font = '48px ' + FONT; g.fillStyle = C.teal;
    var line = [D.label, m(t.pay) + (mls ? ' guaranteed' : D.cap ? ' · ' + Math.round(100 * t.pay / D.cap) + '% of the cap' : ''), (t.n || 0) + (mls ? ' players' : ' contracts')];
    wrap(g, line.join(' · '), tw).slice(0, 3).forEach(function (l, i) { g.fillText(l, tx, y + 110 + i * 62); });
    y = ly + LS + 50;
    var rule = function (label, right) { cardRule(g, x, y, w, label, right); y += 50; };
    // the money: payroll, room, dead money, and the value it bought
    rule('PAYROLL');
    var cells = [{ h: D.pay, t: m(t.pay), sub: mls ? 'MLSPA' : D.cap ? 'cap $' + D.cap + 'M' : '' }];
    if (lg === 'nhl') cells.push({ h: 'space', t: m(t.space, 2), color: (t.space || 0) < 0 ? C.down : C.teal }, { h: 'dead', t: m(t.dead), color: t.dead ? C.down : C.white }, { h: 'LTIR', t: m(t.ltir) });
    if (lg === 'nba') cells.push({ h: 'space', t: sg(-0 + D.cap - t.pay), color: D.cap - t.pay < 0 ? C.down : C.teal }, { h: 'tax room', t: sg(t.tax), color: t.tax < 0 ? C.down : C.teal, sub: '$' + D.tax + 'M line' }, { h: '2nd apron', t: sg(t.apron2), color: t.apron2 < 0 ? C.down : C.teal, sub: '$' + D.apron2 + 'M' });
    if (lg === 'nfl') cells.push({ h: 'cap left', t: sg(D.cap - t.pay), sub: 'active only', color: C.teal }, { h: 'coming off', t: m(t.exp), sub: t.nfa + ' contracts' });
    if (mls) cells.push({ h: 'base', t: m(t.base) });
    y += cellGrid(g, cells, x, y, w, cells.length, 200, gap) + 60;
    var vc = [{ h: D.vl + ' ' + D.vlast, t: t.val == null ? dash : (+t.val).toFixed(1), sub: 'the roster now' }];
    if (D.ship) vc.push({ h: 'surplus', t: sg(t.surp), color: (t.surp || 0) < 0 ? C.down : C.teal, sub: '$' + (+D.rate).toFixed(2) + 'M a win' }, { h: '$ a win', t: t.dpw == null ? dash : m(t.dpw), sub: 'above the minimum' });
    if (D.deal) vc.push({ h: 'risk', t: m(t.risk), color: t.risk ? C.down : C.white, sub: 'aged, after this season' });
    if (!mls && lg !== 'nfl') vc.push({ h: 'coming off', t: m(t.exp), sub: t.nfa + ' contracts' });
    if (mls) { var t3 = (t.top || []).slice(0, 3).reduce(function (a, r) { return a + r[2]; }, 0); vc.push({ h: 'top three', t: t.pay ? Math.round(100 * t3 / t.pay) + '%' : dash, sub: 'of the guaranteed pay' }, { h: 'players', t: String(t.n || 0) }); }
    rule('VALUE');
    y += cellGrid(g, vc, x, y, w, vc.length, 200, gap) + 60;
    // committed by season against this season's cap: pixel columns, the cap a lilac line
    if (!mls) {
      rule('COMMITTED', 'CAP $' + D.cap + 'M');
      var bh = 360, n = D.years.length, cw = (w - (n - 1) * 40) / n, top = Math.max(D.cap * 1.15, Math.max.apply(null, t.c)), base = y + 60 + bh;   // 60: the tallest bar's label under the heading
      var capY = Math.round(base - bh * D.cap / top);
      g.fillStyle = C.white; g.fillRect(x, capY, w, 4);
      D.years.forEach(function (yr, i) {
        var bx = Math.round(x + i * (cw + 40)), v = t.c[i] || 0, hh = Math.round(bh * v / top), blocks = Math.max(0, Math.floor(hh / 14));
        for (var k = 0; k < blocks; k++) { g.fillStyle = v > D.cap ? C.down : i === 0 ? C.teal : C.lilac; g.fillRect(bx, base - (k + 1) * 14 + 3, Math.round(cw), 11); }
        g.font = '40px ' + FONT; g.textAlign = 'center'; var lab = v ? v.toFixed(1) : '0', lw2 = g.measureText(lab).width + 20, ly2 = base - blocks * 14 - 30;
        if (ly2 + 24 > capY - 4 && ly2 - 24 < capY + 8) ly2 = capY - 34;   // a label the cap line would cross sits above it
        g.fillStyle = C.well; g.fillRect(bx + cw / 2 - lw2 / 2, ly2 - 24, lw2, 48); g.fillStyle = C.white; g.fillText(lab, bx + cw / 2, ly2);
        g.font = '32px ' + FONT; g.fillStyle = C.lilac; g.fillText(yr, bx + cw / 2, base + 34); g.textAlign = 'left';
      });
      y = base + 104;
    }
    // the biggest contracts and the ones coming off
    var half = (w - 60) / 2, lists = [['TOP CONTRACTS', t.top || [], x], ['COMING OFF', t.off || [], x + half + 60]], bottom = F.y + F.h - 40, y0 = y;
    if (mls) { half = w; lists = [['TOP EARNERS', t.top || [], x]]; }
    var most = Math.max.apply(null, lists.map(function (L) { return L[1].length; }).concat([1])), rowH = Math.max(90, Math.min(128, Math.floor((bottom - y0 - 40) / most)));
    lists.forEach(function (L) {
      var yy = y0; cardRule(g, L[2], yy, half, L[0], L[1].length ? '' : 'NONE'); yy += 72;
      L[1].forEach(function (r) {
        if (yy + 60 > bottom) return;
        var val = m(r[2], 2); g.font = '44px ' + FONT; var vw = g.measureText(val).width; g.fillStyle = C.teal; g.fillText(val, L[2] + half - vw, yy);
        g.font = '40px ' + FONT; g.fillStyle = C.white; var nm = fit(g, r[0], half - vw - 120), nmw = g.measureText(nm).width; g.fillText(nm, L[2], yy);
        g.font = '30px ' + FONT; g.fillStyle = C.lilac; g.fillText(r[1], L[2] + nmw + 16, yy + 2);
        var sub = [r[3] ? 'thru ' + r[3] : '', r[4] || '', r[5] != null ? (D.deal ? 'deal ' : 'surplus ') + sg(r[5]) : ''].filter(Boolean).join(' · ');
        g.font = '30px ' + FONT; g.fillStyle = r[5] != null && r[5] < 0 ? C.down : C.lilac; g.fillText(fit(g, sub, half), L[2], yy + 42); yy += rowH;
      });
    });
    return F.canvas;
  }
  // ---- pro team builder card (teams > team builder, 4:5): the money, five seasons committed, the verdicts on the biggest
  //      contracts and the deals ending, and the future picks (scripts/pro_builder.py -> static/data/builder/<lg>.json) ----
  // pro team builder cards (layouts/shortcodes/probuilder.html; 4:5): the plan, the window and the depth chart
  function pbLow(k) { return PB_VDN[k].toLowerCase().replace(/\((lt|st)\)/, function (m) { return m.toUpperCase(); }); }
  var PB_VDN = { E: 'EXTEND (LT)', S: 'EXTEND (ST)', W: 'LET WALK', K: 'KEEP', T: 'TRADE' }, PB_VDC = { E: C.teal, S: '#c4fbe9', W: C.down, K: C.lilac, T: '#ffd34d' };
  function pbM(v, d) { return v == null ? '—' : (v < 0 ? '−' : '') + '$' + Math.abs(+v).toFixed(d == null ? 1 : d) + 'M'; }
  function pbS(v) { return v == null ? '—' : (v > 0 ? '+' : v < 0 ? '−' : '') + '$' + Math.abs(v).toFixed(1) + 'M'; }
  function pbKey(n) { return String(n || '').normalize('NFD').replace(/[̀-ͯ]/g, '').toLowerCase().replace(/\b(jr|sr|ii|iii|iv)\b\.?/g, '').replace(/[^a-z]/g, ''); }
  function pbPh(lg, p) { return !p || !p.ph ? null : lg === 'nfl' ? 'https://static.www.nfl.com/image/upload/f_auto,q_auto,w_240/league/' + p.ph : 'https://a.espncdn.com/combiner/i?img=/i/headshots/' + lg + '/players/full/' + p.ph + '.png&w=350&h=254&scale=crop'; }
  // a verdict badge of fixed width, its middle on cy
  function pbBadge(g, vd, x, cy, bw, bh) {
    var top = Math.round(cy - bh / 2);
    g.fillStyle = PB_VDC[vd]; g.fillRect(x, top, bw, bh); bevel(g, x, top, bw, bh, true, 3);
    var fs = Math.round(bh * 0.6); g.font = fs + 'px ' + FONT;
    while (fs > 12 && g.measureText(PB_VDN[vd]).width > bw - 14) { fs -= 2; g.font = fs + 'px ' + FONT; }   // the long labels fit the fixed badge
    g.fillStyle = C.dark; g.textAlign = 'center'; g.fillText(PB_VDN[vd], x + bw / 2, top + bh / 2 + 1); g.textAlign = 'left';
  }
  function pbCore(g, x, cy, size) {
    g.font = size + 'px ' + FONT; var w = g.measureText('CORE').width + 14, h = Math.round(size * 1.3);
    var gr = g.createLinearGradient(x, cy - h / 2, x + w, cy + h / 2); gr.addColorStop(0, '#f4f2ff'); gr.addColorStop(0.55, '#c9c6e6'); gr.addColorStop(1, '#ffffff');
    g.fillStyle = gr; g.fillRect(x, Math.round(cy - h / 2), w, h); g.fillStyle = C.dark; g.fillText('CORE', x + 7, cy + 1); return w;
  }
  // the head: logo, name, a line under it, a plaque on the right
  async function pbHead(F, D, t, lg, plaque) {
    var g = F.g, x = F.x + 40, w = F.w - 80, LS = 260, ly = F.y + 30;
    var logo = t.logo ? await loadImg(t.logo) : null;
    g.fillStyle = C.face; g.fillRect(x, ly, LS, LS); bevel(g, x, ly, LS, LS, true, 6);
    g.fillStyle = C.dark; g.fillRect(x + 12, ly + 12, LS - 24, LS - 24);
    if (logo) { var lr = Math.min(196 / logo.width, 196 / logo.height); drawLogo(g, logo, x + (LS - logo.width * lr) / 2, ly + (LS - logo.height * lr) / 2, logo.width * lr, logo.height * lr); }
    else { g.font = '84px ' + FONT; g.fillStyle = C.lilac; g.textAlign = 'center'; g.fillText(String(t.tm).slice(0, 4), x + LS / 2, ly + LS / 2); g.textAlign = 'left'; }
    var pw = 420, tx = x + LS + 40, tw = w - LS - 40 - pw - 36;
    g.fillStyle = plaque.col; g.fillRect(x + w - pw, ly, pw, LS); bevel(g, x + w - pw, ly, pw, LS, true, 6);
    g.fillStyle = C.dark; g.textAlign = 'center'; g.font = '34px ' + FONT; g.fillText(plaque.h, x + w - pw / 2, ly + 42);
    var ps = 104; g.font = ps + 'px ' + FONT; while (ps > 48 && g.measureText(plaque.t).width > pw - 28) { ps -= 4; g.font = ps + 'px ' + FONT; }
    g.fillText(plaque.t, x + w - pw / 2, ly + 128); g.font = '30px ' + FONT; if (g.measureText(plaque.sub).width > pw - 24) g.font = '24px ' + FONT;
    g.fillText(plaque.sub, x + w - pw / 2, ly + 214); g.textAlign = 'left';
    var tname = t.name || t.tm, nsz = 92; g.font = nsz + 'px ' + FONT; while (nsz > 60 && g.measureText(tname).width > tw) { nsz -= 4; g.font = nsz + 'px ' + FONT; }
    g.fillStyle = C.white; g.fillText(fit(g, tname, tw), tx, ly + 70);
    g.font = '44px ' + FONT; g.fillStyle = C.teal;
    wrap(g, plaque.line, tw).slice(0, 2).forEach(function (l, i) { g.fillText(l, tx, ly + 160 + i * 58); });
    return ly + LS + 56;
  }
  // OVR (scripts/ovr.py -> static/data/ovr/<lg>.json) for the builder cards: a player's by name (team breaks a tie), the team's
  var PB_AL = { UTAH: 'UTA', WSH: 'WAS', PHX: 'PHO', BKN: 'BRK', CHA: 'CHO', SA: 'SAS', GS: 'GSW', NY: 'NYK', NO: 'NOP', LA: 'LAR', JAX: 'JAC', TB: 'TBL', NJ: 'NJD', LV: 'VGK', SJ: 'SJS' };
  async function pbOvr(lg) {
    var O = await ovrData(lg); if (!O) return { p: function () { return null; }, t: function () { return null; } };
    var by = {}; (O.p || []).forEach(function (q) { (by[pdNorm(q[0])] = by[pdNorm(q[0])] || []).push(q); });
    var tk = function (tm) { tm = String(tm || '').toUpperCase(); return O.t[tm] ? tm : O.t[PB_AL[tm]] ? PB_AL[tm] : tm; };
    return { label: O.label,
      p: function (n, tm) { var h = by[pdNorm(n)]; if (!h) return null; var k = tk(tm); return (h.filter(function (q) { return String(q[1]).toUpperCase() === k; })[0] || h[0])[2]; },
      t: function (tm) { return O.t[tk(tm)] || null; } };
  }
  // an OVR box: the number over a small OVR label, in the ramp's colour (90+ teal, 80+ white, 70+ lilac, under 70 pink)
  function pbOvrBox(g, v, x, cy, bw, bh) {
    var top = Math.round(cy - bh / 2); g.fillStyle = C.dark; g.fillRect(x, top, bw, bh); bevel(g, x, top, bw, bh, false, 3);
    g.textAlign = 'center'; g.font = Math.round(bh * 0.5) + 'px ' + FONT; g.fillStyle = v == null ? C.lilac : v >= 90 ? C.teal : v >= 80 ? C.white : v >= 70 ? C.lilac : C.down;
    g.fillText(v == null ? '—' : String(Math.round(v)), x + bw / 2, top + bh * 0.4);
    g.font = Math.max(16, Math.round(bh * 0.22)) + 'px ' + FONT; g.fillStyle = C.lilac; g.fillText('OVR', x + bw / 2, top + bh * 0.8); g.textAlign = 'left';
  }
  function pbPlaque(D, t, OV) {
    var N = D.teams.length, rk = t.valRk[0];
    if (t.tv) return { col: TV_COL[t.tv[0]], h: 'VERDICT', t: t.tv[0], sub: t.tv[1].map(function (r, i) { return String(D.years[i]).replace(/^20/, '') + ' #' + r; }).join(' · '),
      line: [D.label, (function () { var to = OV && OV.t(t.dt || t.tm); return to ? 'team OVR ' + to[0] + ' (#' + to[1] + ')' : null; })(), 'value #' + rk + ' of ' + N, pbM(t.pay) + ' · ' + Math.round(100 * t.pay / D.cap) + '% of the cap', t.coreN + ' core'].filter(Boolean).join(' · ') };
    return { col: rk <= D.window ? C.teal : t.mode === 'window' ? C.lilac : C.down, h: 'VALUE ' + D.years[0], t: '#' + rk, sub: 'of ' + N + ' · ' + t.mode.toUpperCase(),
      line: [D.label, (function () { var to = OV && OV.t(t.dt || t.tm); return to ? 'team OVR ' + to[0] + ' (#' + to[1] + ')' : null; })(), pbM(t.pay) + ' · ' + Math.round(100 * t.pay / D.cap) + '% of the cap', t.coreN + ' core'].filter(Boolean).join(' · ') };
  }
  async function buildProBuilder(win, btn) {
    var lg = btn.getAttribute('data-gfx-lg'), S = (window.__arkPro || {})[lg]; if (!S) return null;
    var D = S.D, t = S.t, P = S.P, LG = lg.toUpperCase(), cap = D.cap, gap = 20, N = D.teams.length;
    var F = await frame(2160, 2700, LG + ' :: ' + t.tm + ' team plan · ' + D.label, String(D.asof || '').slice(0, 10), SITE + '#team-builder', D.label);
    F.canvas._name = lg + '-' + String(t.tm).toLowerCase();
    var g = F.g, x = F.x + 40, w = F.w - 80, OV = await pbOvr(lg);
    well(g, F.x, F.y, F.w, F.h);
    var y = await pbHead(F, D, t, lg, pbPlaque(D, t, OV));
    var rule = function (label, right) { cardRule(g, x, y, w, label, right); y += 46; };
    rule('MONEY');
    var cells = [{ h: 'payroll', t: pbM(t.pay), sub: 'cap $' + cap + 'M' }];
    if (lg === 'nhl') cells.push({ h: 'space', t: pbM(t.space, 2), color: (t.space || 0) < 0 ? C.down : C.teal });
    else if (lg === 'nba') cells.push({ h: 'tax room', t: pbS(t.tax), color: t.tax < 0 ? C.down : C.teal, sub: 'space ' + pbS(cap - t.pay) });
    else cells.push({ h: 'cap left', t: pbS(cap - t.pay), color: C.teal, sub: 'active contracts' });
    cells.push({ h: 'coming off', t: pbM(t.exp), sub: t.nfa + ' deals' }, { h: D.years[1] + ' room', t: pbS(cap - (t.c[1] || 0)), color: cap - (t.c[1] || 0) < 0 ? C.down : C.teal, sub: 'committed ' + pbM(t.c[1]) });
    y += cellGrid(g, cells, x, y, w, cells.length, 170, gap) + 54;
    // the verdicts: two columns, every row the same height, headshot left, the badge in a fixed column on the right
    var vd = t.vd || {};
    rule('VERDICTS', ['E', 'S', 'W', 'K', 'T'].map(function (k) { return (vd[k] || 0) + ' ' + pbLow(k); }).join(' · '));
    var withV = P.filter(function (p) { return p.vd; }), half = Math.floor((w - 60) / 2), bottom;
    var cols = [['ENDING ' + D.years[0], withV.filter(function (p) { return p.left <= 1 || p.fa; }), x], ['UNDER CONTRACT', withV.filter(function (p) { return !(p.left <= 1 || p.fa); }), x + half + 60]];
    var npk = Math.min((t.picks || []).length, 14), bottom = F.y + F.h - 30 - 46 - Math.max(1, Math.ceil(npk / 7)) * 112 - 30;
    var y0 = y + 40, nMax = Math.max(cols[0][1].length, cols[1][1].length, 1), RH = Math.max(124, Math.min(200, Math.floor((bottom - y0) / Math.max(nMax, 6))));
    var rows = Math.floor((bottom - y0) / RH); if (rows < nMax) rows = Math.floor((bottom - y0 - 40) / RH);   // room for the "+N more" line
    var BW = 190, BH = 50, PH = RH - 20, OW = 84;
    // a list that runs past its column goes on under the other one when that one is short
    cols.forEach(function (L) { L[3] = y0; });
    var lgc = cols[0][1].length > cols[1][1].length ? 0 : 1, L1 = cols[lgc], L0 = cols[1 - lgc], n0 = Math.max(1, L0[1].length), room = Math.floor((bottom - y0 - n0 * RH - 104) / RH), over = L1[1].slice(rows);
    if (over.length && room > 0) { cols.push([L1[0], over, L0[2], y0 + n0 * RH + 64, room]); L1[1] = L1[1].slice(0, rows); }
    var imgs = await Promise.all(cols.map(function (L) { return Promise.all(L[1].slice(0, L[4] || rows).map(function (p) { return loadPhoto(pbPh(lg, p)); })); }));
    cols.forEach(function (L, ci) {
      g.font = '32px ' + FONT; g.fillStyle = C.lilac; g.fillText(L[0], L[2], L[3] - 36);
      var rows1 = L[4] || rows;
      L[1].slice(0, rows1).forEach(function (p, i) {
        var ry = L[3] + i * RH, cy = ry + RH / 2;
        if (i % 2) { g.fillStyle = 'rgba(36,26,58,0.45)'; g.fillRect(L[2], ry, half, RH); }
        photoFrame(g, imgs[ci][i], L[2], ry + 10, PH, PH);
        var tx = L[2] + PH + 18, tw = half - (tx - L[2]) - BW - OW - 28;
        pbOvrBox(g, OV.p(p.n, t.dt || t.tm), L[2] + half - BW - OW - 12, cy, OW, Math.min(90, RH - 30));
        var pl = p.pos + (p.age ? ' · ' + p.age : ''); g.font = '28px ' + FONT; var plw = g.measureText(pl).width + 18 + (p.core ? 100 : 0);
        for (var nf2 = 40; nf2 >= 28; nf2 -= 2) { g.font = nf2 + 'px ' + FONT; if (g.measureText(p.n).width <= tw - plw) break; } g.fillStyle = C.white; var nm = fit(g, p.n, tw - plw), nmw = g.measureText(nm).width; g.fillText(nm, tx, cy - 34);
        g.font = '28px ' + FONT; g.fillStyle = C.lilac; g.fillText(p.pos + (p.age ? ' · ' + p.age : ''), tx + nmw + 14, cy - 32);
        if (p.core) pbCore(g, tx + nmw + 28 + g.measureText(p.pos + (p.age ? ' · ' + p.age : '')).width, cy - 32, 24);
        var exp = p.left <= 1 || p.fa;
        var l2 = [p.h[0] != null ? pbM(p.h[0]) : '', exp ? (p.fst || 'FA') : 'thru ' + (p.thru || ''), exp && p.x != null ? 'xAAV ' + pbM(p.x) + (p.xt ? ' x ' + Math.round(p.xt) : '') : ''].filter(Boolean).join(' · ');
        var l3 = ['vs repl ' + pbS(p.s), p.lean ? 'leans ' + pbLow(p.lean) : '', p.fit && p.fit.length ? 'fits ' + p.fit.join(' ') : ''].filter(Boolean).join(' · ');
        g.font = '26px ' + FONT; g.fillStyle = C.lilac; g.fillText(fit(g, l2, tw), tx, cy + 8);
        g.fillStyle = p.s < 0 ? C.down : C.teal; g.fillText(fit(g, l3, tw), tx, cy + 44);
        pbBadge(g, p.vd, L[2] + half - BW, cy, BW, BH);
      });
      if (L[1].length > rows1) { g.font = '28px ' + FONT; g.fillStyle = C.lilac; g.fillText('+' + (L[1].length - rows1) + ' more', L[2], L[3] + rows1 * RH + 18); }
      if (!L[1].length) { g.font = '34px ' + FONT; g.fillStyle = C.lilac; g.fillText('none', L[2], y0 + 40); }
    });
    // the picks, one box a pick with its value
    y = bottom + 30; rule('PICKS', pbM(t.pv) + ' · #' + t.pvRk + ' of ' + N);
    var pk = (t.picks || []).slice().sort(function (a, b) { return a[0] - b[0] || a[1] - b[1]; }).slice(0, 14);
    var pc = 7, pwid = Math.floor((w - (pc - 1) * 16) / pc), phh = 96;
    pk.forEach(function (k, i) {
      var bx = x + (i % pc) * (pwid + 16), by = y + Math.floor(i / pc) * (phh + 16);
      g.fillStyle = k[1] === 1 ? C.teal : C.lilac; g.fillRect(bx, by, pwid, phh); bevel(g, bx, by, pwid, phh, true, 3);
      g.fillStyle = C.dark; g.font = '34px ' + FONT; g.fillText(fit(g, k[0] + ' R' + k[1] + (k[2] !== t.tm ? ' ' + k[2] : ''), pwid - 24), bx + 14, by + 30);
      g.font = '28px ' + FONT; g.fillText(fit(g, (k[4] ? '#' + k[4] + ' · ' : '') + pbM(k[5]) + (k[3] ? ' · cond' : ''), pwid - 24), bx + 14, by + 70);
    });
    if (!pk.length) { g.font = '34px ' + FONT; g.fillStyle = C.white; g.fillText('none on file', x, y + 30); }
    return F.canvas;
  }
  async function buildProWindow(win, btn) {
    var lg = btn.getAttribute('data-gfx-lg'), S = (window.__arkPro || {})[lg]; if (!S) return null;
    var D = S.D, t = S.t, P = S.P, LG = lg.toUpperCase(), cap = D.cap, N = D.teams.length, yrs = D.years;
    var F = await frame(2160, 2700, LG + ' :: ' + t.tm + ' window · ' + yrs[0] + ' to ' + yrs[yrs.length - 1], String(D.asof || '').slice(0, 10), SITE + '#team-builder', D.label);
    F.canvas._name = lg + '-' + String(t.tm).toLowerCase() + '-window';
    var g = F.g, x = F.x + 40, w = F.w - 80, OV = await pbOvr(lg), TO = OV.t(t.dt || t.tm);
    well(g, F.x, F.y, F.w, F.h);
    var y = await pbHead(F, D, t, lg, pbPlaque(D, t, OV));
    var rule = function (label, right) { cardRule(g, x, y, w, label, right); y += 50; };
    // value under contract by season against the league's top ten line, the window shaded
    rule('VALUE UNDER CONTRACT', D.vl + ' · TOP ' + D.window + ' SHADED');
    var n = 3, cw = Math.floor((w - (n - 1) * 60) / n), bh = 520, base = y + bh + 40;
    var tops = [0, 1, 2].map(function (i) { return D.teams.map(function (o) { return o.val[i] || 0; }).sort(function (a, b) { return b - a; }); });
    var mx = Math.max.apply(null, tops.map(function (a) { return a[0]; })) || 1;
    for (var i = 0; i < n; i++) {
      var bx = x + i * (cw + 60), v = t.val[i] || 0, inW = t.valRk[i] <= D.window, line = tops[i][D.window - 1];
      if (inW) { g.fillStyle = 'rgba(127,255,212,0.14)'; g.fillRect(bx - 20, y, cw + 40, bh + 100); }
      var blocks = Math.max(0, Math.floor(bh * Math.max(v, 0) / mx / 16));
      for (var k = 0; k < blocks; k++) { g.fillStyle = inW ? C.teal : C.lilac; g.fillRect(bx + 40, base - (k + 1) * 16 + 3, cw - 80, 12); }
      var ly = Math.round(base - bh * line / mx); g.fillStyle = C.white; g.fillRect(bx, ly, cw, 4);
      // the line's label on its own dark tag, hung from the line's right end, so it reads over a bar that reaches it
      g.font = '28px ' + FONT; var tl = 'top ' + D.window + ' ' + line.toFixed(1), tlw = Math.ceil(g.measureText(tl).width) + 20;
      g.fillStyle = C.dark; g.fillRect(bx + cw - tlw, ly + 4, tlw, 40);
      g.fillStyle = C.white; g.textAlign = 'right'; g.fillText(tl, bx + cw - 10, ly + 25);
      g.font = '56px ' + FONT; g.textAlign = 'center'; g.fillStyle = C.white;
      var vy = Math.min(base - blocks * 16, ly) - 40;                // above both the bar and the top-ten line
      g.fillText(v.toFixed(1), bx + cw / 2, Math.max(vy, y + 36));
      g.font = '40px ' + FONT; g.fillStyle = inW ? C.teal : C.lilac; g.fillText(yrs[i] + ' · #' + t.valRk[i], bx + cw / 2, base + 46); g.textAlign = 'left';
    }
    y = base + 130;
    // the timeline table: five seasons
    rule('TIMELINE');
    var byY = {}; t.picks.forEach(function (k) { (byY[String(k[0])] = byY[String(k[0])] || []).push(k); });
    function yk(s) { var a = String(s).split('-'); return a.length > 1 ? String(+a[0] + 1) : String(s); }
    var L = [['committed', yrs.map(function (s, i) { return (t.c[i] || 0).toFixed(1); })], ['cap room', yrs.map(function (s, i) { var r = cap - (t.c[i] || 0); return (r < 0 ? '−' : '+') + Math.abs(r).toFixed(0); })],
             ['contracts', t.nUnder.map(String)], ['core', yrs.map(function (s, i) { return String(P.filter(function (p) { return p.core && i < p.h.length && p.h[i] != null; }).length); })],
             ['picks', yrs.map(function (s) { var k = byY[yk(s)] || []; return k.length ? k.length + ' · ' + k.filter(function (q) { return q[1] === 1; }).length + ' R1' : '—'; })]];
    var lw = 300, ccw = Math.floor((w - lw) / yrs.length), RH = 80;
    yrs.forEach(function (s, i) { if (i < 3 && t.valRk[i] <= D.window) { g.fillStyle = 'rgba(127,255,212,0.14)'; g.fillRect(x + lw + i * ccw, y - 34, ccw, RH * (L.length + 1)); } });
    g.font = '32px ' + FONT; g.fillStyle = C.lilac; g.textAlign = 'center';
    yrs.forEach(function (s, i) { g.fillText(s, x + lw + i * ccw + ccw / 2, y); });
    y += RH;
    L.forEach(function (r) {
      g.textAlign = 'left'; g.font = '34px ' + FONT; g.fillStyle = C.lilac; g.fillText(r[0], x, y);
      g.textAlign = 'center'; g.font = '40px ' + FONT;
      r[1].forEach(function (c, i) { g.fillStyle = /^−/.test(c) ? C.down : C.white; g.fillText(c, x + lw + i * ccw + ccw / 2, y); });
      y += RH;
    });
    g.textAlign = 'left'; y += 20;
    // needs and scenarios side by side
    var half = Math.floor((w - 60) / 2);
    cardRule(g, x, y, half, 'NEEDS', D.years[1]); cardRule(g, x + half + 60, y, half, 'SCENARIOS', D.years[1]); y += 60;
    var G = D.groups, per = Math.min(G.length, 5), gw = Math.floor((half - (per - 1) * 12) / per), gh = 110;
    G.forEach(function (gp, i) {
      var z = t.need[gp], bx = x + (i % per) * (gw + 12), by = y + Math.floor(i / per) * (gh + 12);
      var lit = z != null && (z <= -0.4 || z >= 0.4);
      g.fillStyle = z == null ? C.well : z <= -1 ? C.down : z <= -0.4 ? '#c98bd8' : z < 0.4 ? C.well : z < 1 ? '#3f9d8f' : C.teal; g.fillRect(bx, by, gw, gh); bevel(g, bx, by, gw, gh, true, 3);
      g.textAlign = 'center'; g.font = '34px ' + FONT; g.fillStyle = lit ? C.dark : C.white; g.fillText(gp, bx + gw / 2, by + 34);
      g.font = '30px ' + FONT; g.fillText(tbSg(z), bx + gw / 2, by + 78); g.textAlign = 'left';
    });
    var SC = [['plan', 'verdicts'], ['all', 're-sign all'], ['walk', 'let walk'], ['space', 'max space']], sx = x + half + 60, sy = y + 10;
    var CX = [0, 300, 470, 630, 790].map(function (c) { return Math.round(c * half / 930); });
    g.font = '28px ' + FONT; g.fillStyle = C.lilac; [['payroll', 1], ['room', 2], ['value', 3], ['rank', 4]].forEach(function (h) { g.fillText(h[0], sx + CX[h[1]], sy); }); sy += 56;
    SC.forEach(function (s) { var r = t.sc[s[0]];
      g.font = '36px ' + FONT; g.fillStyle = C.white; g.fillText(s[1], sx, sy);
      g.fillText(r[0].toFixed(1), sx + CX[1], sy); g.fillStyle = r[1] < 0 ? C.down : C.teal; g.fillText((r[1] < 0 ? '−' : '+') + Math.abs(r[1]).toFixed(0), sx + CX[2], sy);
      g.fillStyle = C.white; g.fillText(r[2].toFixed(1), sx + CX[3], sy); g.fillStyle = r[4] <= D.window ? C.teal : C.white; g.fillText('#' + r[4], sx + CX[4], sy); sy += 64; });
    y = Math.max(y + Math.ceil(G.length / per) * (gh + 12), sy) + 40;
    rule('PLAN');
    var cells = [{ h: 'core share', t: t.coreSh == null ? '—' : Math.round(100 * t.coreSh) + '%', sub: t.coreN + ' core' }, { h: 'value age', t: t.vwAge == null ? '—' : t.vwAge.toFixed(1), sub: 'league ' + D.lgAge },
                 { h: 'pick capital', t: pbM(t.pv), sub: '#' + t.pvRk + ' of ' + N }, t.tv ? { h: 'verdict', t: t.tv[0], sub: 'mode ' + t.mode, color: TV_COL[t.tv[0]] } : { h: 'mode', t: t.mode.toUpperCase(), color: t.mode === 'now' ? C.teal : t.mode === 'window' ? C.lilac : C.down }];
    if (TO) cells.unshift({ h: 'team OVR', t: String(TO[0]), sub: '#' + TO[1] + ' of ' + TO[2] + ' · ' + (OV.label || D.label), color: C.teal });
    var ch = Math.max(150, Math.min(220, F.y + F.h - 30 - y));
    cellGrid(g, cells, x, y, w, cells.length, ch, 20);
    return F.canvas;
  }
  async function buildProDepth(win, btn) {
    var lg = btn.getAttribute('data-gfx-lg'), S = (window.__arkPro || {})[lg]; if (!S || !S.DEP) return null;
    var D = S.D, t = S.t, P = S.P, T = S.DEP, LG = lg.toUpperCase();
    var F = await frame(2160, 2700, LG + ' :: ' + t.tm + ' depth chart · ' + D.label, String(D.asof || '').slice(0, 10), SITE + '#team-builder', D.label);
    F.canvas._name = lg + '-' + String(t.tm).toLowerCase() + '-depth';
    var g = F.g, x = F.x + 40, w = F.w - 80, OV = await pbOvr(lg), TM = t.dt || t.tm;
    well(g, F.x, F.y, F.w, F.h);
    var y = await pbHead(F, D, t, lg, pbPlaque(D, t, OV));
    var by = {}; P.forEach(function (p) { by[pbKey(p.n)] = p; });
    var U = {}; T.units.forEach(function (u) { U[u.u || 'main'] = u.s; });
    // one node: the spot, the starter, the backup under him, a verdict strip at the foot
    function node(s, cx, cy, nw, nh, img) {
      var bx = Math.round(cx - nw / 2), byy = Math.round(cy - nh / 2), st = s[1][0], p = st && by[pbKey(st[0])];
      g.fillStyle = C.face; g.fillRect(bx, byy, nw, nh); bevel(g, bx, byy, nw, nh, true, 4);
      g.font = '26px ' + FONT; g.fillStyle = C.lilac; g.fillText(s[0], bx + 12, byy + 24);
      var ov = st ? OV.p(st[0], TM) : null, ow = 0;
      if (ov != null) { g.font = '34px ' + FONT; var os = String(ov); ow = g.measureText(os).width + 16; g.fillStyle = ov >= 90 ? C.teal : ov >= 80 ? C.white : ov >= 70 ? C.lilac : C.down; g.fillText(os, bx + nw - ow, byy + 26); }
      if (p && p.core) pbCore(g, bx + nw - 84 - ow, byy + 24, 20);
      if (img !== undefined) {   // a wide node (NHL): the headshot at the left, the name beside it, his age and term under it
        var fh = nh - 40, fw = Math.round(fh * 1.12), nx = bx + fw + 24, ns = 44; photoFrame(g, img, bx + 6, byy + 6, fw, fh);
        g.fillStyle = C.face; g.fillRect(bx + 8 + fw, byy + 6, 120, 34); g.font = '26px ' + FONT; g.fillStyle = C.lilac; g.fillText(s[0], nx, byy + 26);
        g.font = ns + 'px ' + FONT; while (ns > 30 && g.measureText(st[0]).width > nw - fw - 36) { ns -= 2; g.font = ns + 'px ' + FONT; }
        g.fillStyle = C.white; g.fillText(fit(g, st[0], nw - fw - 36), nx, byy + (nh - 34) * 0.56);
        var nt = p ? [p.age, p.thru ? 'thru ' + p.thru : ''].filter(Boolean).join(' · ') : ''; if (nt && nh >= 130) { g.font = '26px ' + FONT; g.fillStyle = C.lilac; g.fillText(fit(g, nt, nw - fw - 36), nx, byy + (nh - 34) * 0.86); }
      } else { var n1 = st ? st[0] : '—', nf1 = 32; g.font = '32px ' + FONT; while (nf1 > 24 && g.measureText(n1).width > nw - 20) { nf1 -= 2; g.font = nf1 + 'px ' + FONT; } g.fillStyle = C.white; g.fillText(fit(g, n1, nw - 20), bx + 12, byy + 60); }
      var b2 = s[1][1]; if (b2 && nh >= 130) { g.font = '24px ' + FONT; g.fillStyle = C.lilac; g.fillText(fit(g, b2[0], nw - 24), bx + 12, byy + 94); }
      if (p && p.vd) { g.fillStyle = PB_VDC[p.vd]; g.fillRect(bx + 4, byy + nh - 30, nw - 8, 26); g.font = '22px ' + FONT; g.fillStyle = C.dark; g.textAlign = 'center'; g.fillText(fit(g, PB_VDN[p.vd] + (p.h[0] != null ? ' · ' + pbM(p.h[0]) : ''), nw - 16), bx + nw / 2, byy + nh - 16); g.textAlign = 'left'; }
    }
    // the foot: OVR by unit (starters, then everyone on the chart), needs next season, the verdict counts
    var two = D.groups.length > 5, FOOT = two ? 400 : 260, bottom = F.y + F.h - 30 - FOOT - 24;
    (function () {
      var avg = function (L) { var v = L.map(function (r) { return OV.p(r[0], TM); }).filter(function (q) { return q != null; }); return v.length ? v.reduce(function (a, q) { return a + q; }, 0) / v.length : null; };
      var cells = T.units.map(function (u) { var st = u.s.map(function (q) { return q[1][0]; }).filter(Boolean), all = [].concat.apply([], u.s.map(function (q) { return q[1]; })), a1 = avg(st), a2 = avg(all);
        return { h: (u.u || 'starters').replace('special teams', 'specials'), t: a1 == null ? '—' : a1.toFixed(1), sub: 'all ' + (a2 == null ? '—' : a2.toFixed(1)) + ' · ' + all.length, color: a1 >= 80 ? C.teal : C.white }; });
      var TO = OV.t(TM), G = [{ l: 'OVR BY UNIT · ' + D.label, tint: 'rgba(127,255,212,0.10)', lc: C.teal, cells: (TO ? [{ h: 'team OVR', t: String(TO[0]), sub: '#' + TO[1] + ' of ' + TO[2], color: C.teal }] : []).concat(cells) }];
      G.push({ l: 'NEEDS ' + D.years[1], cells: D.groups.map(function (gp) { var z = t.need[gp]; return { h: gp, t: tbSg(z), sub: z == null ? '' : z >= 0.4 ? 'need' : z <= -0.4 ? 'surplus' : 'even', color: z == null ? C.lilac : z >= 0.4 ? C.teal : z <= -0.4 ? C.down : C.white }; }) });
      var vd = t.vd || {}, V = { l: 'VERDICTS', tint: 'rgba(255,211,77,0.08)', lc: '#ffd34d', cells: ['E', 'S', 'K', 'T', 'W'].map(function (k) { return { h: pbLow(k).replace(/^extend \((.*)\)$/, 'ext. $1'), t: String(vd[k] || 0), color: PB_VDC[k] }; }) };
      var fy = F.y + F.h - 30 - FOOT;
      if (two) { tbBand(g, x, fy, w, 190, [G[0], V]); tbBand(g, x, fy + 210, w, 190, [G[1]]); }
      else tbBand(g, x, fy, w, FOOT, G.concat([V]));
    })();
    if (lg === 'nfl') {
      var o = U.offense || [], d = U.defense || [], st2 = U['special teams'] || [];
      var pick = function (arr, lab) { return arr.filter(function (s) { return s[0] === lab; })[0]; };
      var nw = 252, nh = 150, sp = nw + 20, cx0 = x + w / 2;
      cardRule(g, x, y, w, 'OFFENSE'); var oy = y + 30, oh = 570;
      g.fillStyle = 'rgba(127,255,212,0.05)'; g.fillRect(x, oy, w, oh);
      var los = oy + 30 + nh / 2;
      [['LT', -2], ['LG', -1], ['C', 0], ['RG', 1], ['RT', 2]].forEach(function (q) { var s = pick(o, q[0]); if (s) node(s, cx0 + q[1] * sp, los, nw, nh); });
      var wr = o.filter(function (s) { return s[0] === 'WR'; }), te = pick(o, 'TE'), qb = pick(o, 'QB'), rb = pick(o, 'RB');
      var side = Math.round((w - 5 * sp) / 2) - 20, lx = x + side / 2 + 10, rx = x + w - side / 2 - 10;
      if (wr[0]) node(wr[0], lx, los, side, nh); if (wr[1]) node(wr[1], rx, los, side, nh);
      if (te) node(te, rx, los + 180, side, nh); if (wr[2]) node(wr[2], lx, los + 180, side, nh);
      if (qb) node(qb, cx0, los + 190, nw, nh); if (rb) node(rb, cx0, los + 360, nw, nh);
      y = oy + oh + 40; cardRule(g, x, y, w, 'DEFENSE'); var dy = y + 30, dh = 610;
      g.fillStyle = 'rgba(200,199,255,0.05)'; g.fillRect(x, dy, w, dh);
      var dl = d.filter(function (s) { return /^(DE|DT|NT|EDGE|DL|LDE|RDE|LDT|RDT)$/.test(s[0]); }).slice(0, 4), lb = d.filter(function (s) { return /LB$/.test(s[0]); }).slice(0, 3),
          cb = d.filter(function (s) { return s[0] === 'CB'; }), nb = pick(d, 'NB'), sf = d.filter(function (s) { return /^(SS|FS|S)$/.test(s[0]); });
      var l1 = dy + 30 + nh / 2;
      dl.forEach(function (s, i) { node(s, cx0 + (i - (dl.length - 1) / 2) * sp, l1, nw, nh); });
      lb.forEach(function (s, i) { node(s, cx0 + (i - (lb.length - 1) / 2) * sp, l1 + 190, nw, nh); });
      if (cb[0]) node(cb[0], lx, l1 + 95, side, nh); if (cb[1]) node(cb[1], rx, l1 + 95, side, nh);
      if (nb) node(nb, rx, l1 + 285, side, nh);
      sf.slice(0, 2).forEach(function (s, i) { node(s, cx0 + (i ? 1 : -1) * (sp * 0.75), l1 + 380, nw, nh); });
      y = dy + dh + 40; cardRule(g, x, y, w, 'SPECIAL TEAMS'); y += 30;
      var stl = st2.filter(function (s) { return /^(K|P|LS|KR|PR)$/.test(s[0]); }), sw = Math.floor((w - (stl.length - 1) * 16) / Math.max(stl.length, 1)), shh = Math.min(170, bottom - y);
      stl.forEach(function (s, i) { node(s, x + i * (sw + 16) + sw / 2, y + shh / 2, sw, shh); });
    } else if (lg === 'nhl') {
      var f = U.forwards || [], dd = U.defense || [], gg = U.goalies || [], s3 = Math.floor((w - 2 * 24) / 3);
      var nl = Math.min(4, Math.max.apply(null, f.map(function (s) { return s[1].length; }).concat([0]))), nd = Math.min(3, Math.max.apply(null, dd.map(function (s) { return s[1].length; }).concat([0])));
      var RHn = Math.max(120, Math.min(200, Math.floor((bottom - y - 3 * 70) / (nl + nd + 1)))), s2 = Math.floor((w - 24) / 2);
      var HS = {}; await Promise.all([].concat(f, dd, gg).map(function (s) { return Promise.all(s[1].slice(0, 4).map(function (r) { return loadPhoto(pbPh(lg, by[pbKey(r[0])])).then(function (im) { HS[r[0]] = im; }); })); }));
      cardRule(g, x, y, w, 'FORWARD LINES'); y += 30;
      for (var li = 0; li < nl; li++) { f.forEach(function (s, j) { var r = s[1][li]; if (r) node([s[0] + ' · L' + (li + 1), [r]], x + j * (s3 + 24) + s3 / 2, y + RHn / 2, s3, RHn - 16, HS[r[0]] || null); }); y += RHn; }
      y += 30; cardRule(g, x, y, w, 'DEFENSE PAIRS'); y += 30;
      for (var pi = 0; pi < nd; pi++) { dd.forEach(function (s, j) { var r = s[1][pi]; if (r) node([s[0] + ' · P' + (pi + 1), [r]], x + j * (s2 + 24) + s2 / 2, y + RHn / 2, s2, RHn - 16, HS[r[0]] || null); }); y += RHn; }
      y += 30; cardRule(g, x, y, w, 'GOALIES'); y += 30;
      ((gg[0] || ['G', []])[1]).slice(0, 2).forEach(function (r, j) { node([j ? 'BACKUP' : 'STARTER', [r]], x + j * (s2 + 24) + s2 / 2, y + RHn / 2, s2, RHn - 16, HS[r[0]] || null); });
    } else {
      // NBA: the five starters with headshots, then the rotation behind them
      var sl = U.main || T.units[0].s, seen = {}, st5 = sl.map(function (s) { var r = s[1].filter(function (q) { return !seen[q[0]]; })[0] || s[1][0]; if (r) seen[r[0]] = 1; return [s[0], r]; });
      cardRule(g, x, y, w, 'STARTERS'); y += 40;
      var cw5 = Math.floor((w - 4 * 20) / 5), phh5 = Math.round(cw5 * 0.9);
      var im = await Promise.all(st5.map(function (s) { return loadPhoto(pbPh(lg, s[1] && by[pbKey(s[1][0])])); }));
      st5.forEach(function (s, i) {
        var bx = x + i * (cw5 + 20), p = s[1] && by[pbKey(s[1][0])];
        photoFrame(g, im[i], bx, y, cw5, phh5);
        var ty = y + phh5 + 44;
        g.font = '30px ' + FONT; g.fillStyle = C.lilac; g.fillText(s[0], bx, ty);
        var o5 = s[1] ? OV.p(s[1][0], TM) : null, o5w = 0;
        if (o5 != null) { var o5s = 'OVR ' + o5; o5w = g.measureText(o5s).width + 14; g.fillStyle = o5 >= 90 ? C.teal : o5 >= 80 ? C.white : o5 >= 70 ? C.lilac : C.down; g.fillText(o5s, bx + cw5 - o5w + 14, ty); }
        if (p && p.core) pbCore(g, bx + cw5 - 86 - o5w, ty, 22);
        g.font = '38px ' + FONT; g.fillStyle = C.white; wrap(g, s[1] ? s[1][0] : '—', cw5).slice(0, 2).forEach(function (l, k) { g.fillText(l, bx, ty + 50 + k * 44); });
        if (p) { g.font = '28px ' + FONT; g.fillStyle = C.lilac; g.fillText(fit(g, pbM(p.h[0]) + ' · ' + (p.thru || ''), cw5), bx, ty + 150); if (p.vd) pbBadge(g, p.vd, bx, ty + 212, cw5, 52); }

      });
      y += phh5 + 330;
      cardRule(g, x, y, w, 'ROTATION'); y += 40;
      var bench = []; sl.forEach(function (s) { s[1].forEach(function (q) { if (!seen[q[0]]) { seen[q[0]] = 1; bench.push([s[0], q]); } }); });
      var cw2 = Math.floor((w - 60) / 2), BW = 190, nb2 = Math.ceil(Math.min(bench.length, 12) / 2), RH2 = Math.max(90, Math.min(320, Math.floor((bottom - y) / Math.max(nb2, 1))));
      var rows2 = Math.floor((bottom - y) / RH2), list2 = bench.slice(0, rows2 * 2);
      var im2 = await Promise.all(list2.map(function (b) { return loadPhoto(pbPh(lg, by[pbKey(b[1][0])])); }));
      list2.forEach(function (b, i) {
        var col = i % 2, bx = x + col * (cw2 + 60), ry = y + Math.floor(i / 2) * RH2, cy = ry + RH2 / 2, p = by[pbKey(b[1][0])], ph2 = RH2 - 24, pw2 = Math.min(250, Math.round(ph2 * 1.2));
        if (Math.floor(i / 2) % 2) { g.fillStyle = 'rgba(36,26,58,0.45)'; g.fillRect(bx, ry, cw2, RH2); }
        photoFrame(g, im2[i], bx, ry + 12, pw2, ph2);
        var tx2 = bx + pw2 + 20, tw2 = cw2 - pw2 - BW - 136;
        var l3 = p && p.s != null && RH2 >= 150 ? ['vs repl ' + pbS(p.s), p.lean ? 'leans ' + pbLow(p.lean) : '', p.fit && p.fit.length ? 'fits ' + p.fit.join(' ') : ''].filter(Boolean).join(' · ') : '', dy = l3 ? -18 : 0;
        g.font = '28px ' + FONT; g.fillStyle = C.lilac; g.fillText(b[0] + (p && p.age ? ' · ' + p.age : ''), tx2, cy - 36 + dy);
        g.fillStyle = C.white; g.fillText(stepFit(g, b[1][0], tw2, 40, 28), tx2, cy + 2 + dy);
        if (p) { g.fillStyle = C.lilac; g.fillText(stepFit(g, pbM(p.h[0]) + ' · ' + (p.thru || '') + (p.left <= 1 && p.x != null ? ' · xAAV ' + pbM(p.x) : ''), tw2, 28, 22), tx2, cy + 40 + dy); }
        if (l3) { g.fillStyle = p.s < 0 ? C.down : C.teal; g.fillText(stepFit(g, l3, tw2, 26, 22), tx2, cy + 76 + dy); }
        if (p && p.vd) pbBadge(g, p.vd, bx + cw2 - BW, cy, BW, 50);
        var o2 = OV.p(b[1][0], TM); if (o2 != null) pbOvrBox(g, o2, bx + cw2 - BW - 104, cy, 88, Math.min(88, RH2 - 24));
      });
    }
    return F.canvas;
  }
  async function buildAgency(win, btn) {
    var D = agData(btn.getAttribute('data-gfx-sport')); if (!D) return null;
    var a = D.agencies[+btn.getAttribute('data-gfx-i')]; if (!a) return null;
    var lab = D.sport === 'cbb' ? 'CBB' : 'CFB';
    var F = await frame(2400, 1350, a.agency + ' :: ' + lab + ' NIL agency', D.date, SITE + '#agencies');
    F.canvas._name = a.agency.normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase().replace(/[^a-z0-9]+/g, '-').replace(/^-|-$/g, '');
    var g = F.g, x = F.x, y = F.y, w = F.w, h = F.h, gap = 24, lw = Math.round(w * 0.42), rx = x + lw + gap, rw = w - lw - gap;
    // left: the name and the numbers
    // the name is the title bar's; here the rank line
    var pl = (D.fit && D.fit.plus) || {}, lead = D.fit && D.fit.lead, ldN = lead === 'agencyP' ? 'Agency+' : lead === 'dealP' ? 'Deal+' : lead === 'breakoutP' ? 'Breakout+' : '';
    var rk = lead ? D.agencies.filter(function (r) { return r[lead] != null && r.agency !== 'Family' && r.agency !== 'None'; }).indexOf(a) : -1;
    g.font = '48px ' + FONT; g.fillStyle = C.teal;
    g.fillText(fit(g, [rk >= 0 ? '#' + (rk + 1) + ' ' + ldN : '', a.n + (a.n === 1 ? ' client' : ' clients'), a.nRec ? a.nRec + (a.nRec === 1 ? ' recruit' : ' recruits') : ''].filter(Boolean).join(' · '), lw - 20), x + 10, y + 30);
    var ty = y + 84, th = Math.round((y + h - ty - 2 * gap) / 3), tw = Math.round((lw - 2 * gap) / 3);
    var pc = function (v) { return v == null ? C.white : v >= 100 ? C.teal : C.down; }, ps = function (v) { return v == null ? '—' : String(v); };
    var T = [];
    if (pl.agencyP) T.push(['AGENCY+', ps(a.agencyP), pc(a.agencyP)]);
    if (pl.dealP) T.push(['DEAL+', ps(a.dealP), pc(a.dealP)]);
    if (pl.breakoutP) T.push(['BREAKOUT+', ps(a.breakoutP), pc(a.breakoutP)]);
    // sends: clients drafted with the agency signed before the draft process (from the 2027 drafts on), then the first-rounders
    T.push(['DRAFTED', String(a.pro || 0)], ['1ST RD', String(a.pro1 || 0)], ['CLIENTS', String(a.n)], ['FV SUM', a.fv == null ? '—' : String(Math.round(a.fv))],
      ['ARK', a.ark == null ? '—' : a.ark.toFixed(1)], ['5-STAR+', String(a.ark5 || 0)], ['TOP FV', a.fvTop == null ? '—' : String(Math.round(a.fvTop))]);
    T = T.slice(0, 9);
    T.forEach(function (t, i) { agTile(g, x + (i % 3) * (tw + gap), ty + Math.floor(i / 3) * (th + gap), tw, th, t[0], t[1], t[2]); });
    // right: the clients by FV
    var L = (D.clients || []).filter(function (c) { return c.agency === a.agency; }).sort(function (p, q) { return (q.fv || 0) - (p.fv || 0); });
    well(g, rx, y, rw, h);
    var n = Math.min(L.length, L.length > 14 ? 13 : 14), hh = 56, rh = n ? Math.min(n <= 8 ? 104 : 78, Math.floor((h - hh - 24) / n)) : 78, fsz = Math.round(rh * 0.5);   // a short client list reads bigger
    var cols = [['PLAYER', rx + 30 + rh], ['POS', rx + rw * 0.50], ['TEAM', rx + rw * 0.64], ['FV', rx + rw - 90]];
    g.font = '28px ' + FONT; g.fillStyle = C.lilac;
    cols.forEach(function (c) { g.fillText(c[0], c[1], y + 36); });
    var imgs = await Promise.all(L.slice(0, n).map(function (c) { return c.logo ? loadImg(c.logo) : null; }));
    L.slice(0, n).forEach(function (c, k) {
      var cy = y + hh + k * rh + rh / 2;
      if (k % 2) { g.fillStyle = 'rgba(200,199,255,0.06)'; g.fillRect(rx + 12, cy - rh / 2, rw - 24, rh); }
      if (imgs[k]) drawLogo(g, imgs[k], rx + 24, cy - rh * 0.4, rh * 0.8, rh * 0.8);
      g.font = fsz + 'px ' + FONT; g.fillStyle = C.white; g.fillText(fit(g, c.name, cols[1][1] - cols[0][1] - 20), cols[0][1], cy);
      g.fillStyle = C.lilac; g.fillText(fit(g, c.pos || '', cols[2][1] - cols[1][1] - 12), cols[1][1], cy);
      g.fillText(fit(g, c.kind === 'recruit' ? String(c.cls) + ' ' + (c.team ? c.team : 'open') : (c.team || ''), cols[3][1] - cols[2][1] - 16), cols[2][1], cy);
      if (c.fv != null) chip(g, cols[3][1], cy, String(Math.round(c.fv)), Math.round(fsz * 0.9), c.fv);
    });
    if (L.length > n) { g.font = '28px ' + FONT; g.fillStyle = C.lilac; g.textAlign = 'right'; g.fillText('+' + (L.length - n) + ' more', rx + rw - 30, y + h - 18); g.textAlign = 'left'; }
    return F.canvas;
  }
  async function buildAgencyBoard(win, btn) {
    var D = agData(btn.getAttribute('data-gfx-sport')); if (!D) return null;
    var lab = D.sport === 'cbb' ? 'CBB' : 'CFB', pl = (D.fit && D.fit.plus) || {};
    var R = D.agencies.filter(function (r) { return r.agency !== 'Family' && r.agency !== 'None'; }).slice(0, 12);
    var F = await frame(2400, 1350, 'ARKBOARD ' + lab + ' :: NIL AGENCIES', D.date, SITE + '#agencies');
    var g = F.g, x = F.x, y = F.y, w = F.w, h = F.h, hh = 60, n = R.length, rh = n ? Math.min(96, Math.floor((h - hh - 10) / n)) : 96, fsz = Math.round(rh * 0.46);
    well(g, x, y, w, h);
    var num = [];
    var pcol = function (k) { return function (r) { return r[k] == null ? C.white : r[k] >= 100 ? C.teal : C.down; }; }, pv = function (k) { return function (r) { return r[k] == null ? '—' : String(r[k]); }; };
    if (pl.agencyP) num.push(['AGENCY+', pv('agencyP'), pcol('agencyP'), 1]);
    if (pl.dealP) num.push(['DEAL+', pv('dealP'), pcol('dealP')]);
    if (pl.breakoutP) num.push(['BREAKOUT+', pv('breakoutP'), pcol('breakoutP')]);
    num.push(['CLIENTS', function (r) { return String(r.n); }], ['FV SUM', function (r) { return r.fv == null ? '—' : String(Math.round(r.fv)); }],
      ['ARK', function (r) { return r.ark == null ? '—' : r.ark.toFixed(1); }], ['DRAFTED', function (r) { return String(r.pro || 0); }]);
    var x0 = x + w * (num.length > 5 ? 0.33 : 0.38), x1 = x + w * 0.79, step = (x1 - x0) / (num.length - 1 || 1);
    var cols = [['#', x + 30, 'l'], ['AGENCY', x + 110, 'l']];
    num.forEach(function (c, i) { cols.push([c[0], x0 + i * step, 'r']); });
    cols.push(['TOP CLIENTS', x + w * 0.81, 'l']);
    g.font = (num.length > 5 ? 26 : 30) + 'px ' + FONT; g.fillStyle = C.lilac;
    cols.forEach(function (c) { g.textAlign = c[2] === 'r' ? 'right' : 'left'; g.fillText(c[0], c[1], y + 38); }); g.textAlign = 'left';
    var logos = await Promise.all(R.map(function (r) { return Promise.all((r.top || []).map(function (p) { return p[3] ? loadImg(p[3]) : null; })); }));
    R.forEach(function (r, k) {
      var cy = y + hh + k * rh + rh / 2;
      g.fillStyle = k % 2 ? 'rgba(200,199,255,0.06)' : 'rgba(0,0,0,0)'; g.fillRect(x + 12, cy - rh / 2, w - 24, rh);
      g.font = fsz + 'px ' + FONT; g.fillStyle = k < 3 ? C.teal : C.lilac; g.fillText(String(k + 1), cols[0][1], cy);
      g.fillStyle = C.white; g.fillText(fit(g, r.agency, x0 - cols[1][1] - 120), cols[1][1], cy);
      g.textAlign = 'right';
      num.forEach(function (c, i) {
        // each number in its own cell: plus scores tinted teal, counts lilac, the lead (Agency+) dark with the teal underline
        var bw = Math.round(Math.min(step - 14, 190)), bh = Math.round(rh * 0.74), bx = Math.round(x0 + i * step + 18 - bw), by = Math.round(cy - bh / 2);
        g.fillStyle = c[3] ? C.dark : c[2] ? 'rgba(127,255,212,0.15)' : 'rgba(200,199,255,0.10)'; g.fillRect(bx, by, bw, bh);
        if (c[3]) { g.fillStyle = C.teal; g.fillRect(bx, by + bh - 4, bw, 4); }
        g.font = (c[3] ? Math.round(fsz * 1.15) : fsz) + 'px ' + FONT; g.fillStyle = c[2] ? c[2](r) : C.white; g.fillText(c[1](r), x0 + i * step, cy - (c[3] ? 2 : 0));
      });
      g.textAlign = 'left';
      var lx = cols[cols.length - 1][1], ls = Math.round(rh * 0.62);
      (r.top || []).forEach(function (p, j) { var im = logos[k][j]; if (im) drawLogo(g, im, lx, cy - ls / 2, ls, ls); lx += ls + 10; });
    });
    return F.canvas;
  }

  // ---- articleGFX (layouts/_default/single.html): an article as a 16:9 card, the title, Noah's own sentences from the
  // article (front matter gfx.quote, checked verbatim by scripts/article_gfx.py; default the first sentence), and the
  // article's own figures (its images and postcharts, in order, up to four) ----
  var FONTDATA = null;
  function fontData() {   // the site face as a data URI, so a chart's SVG drawn as an image keeps the one font
    return FONTDATA || (FONTDATA = fetch('{{ "fonts/mspgothic-pixel.woff2" | relURL }}?v=2').then(function (r) { return r.blob(); })
      .then(function (b) { return new Promise(function (res) { var fr = new FileReader(); fr.onload = function () { res(fr.result); }; fr.readAsDataURL(b); }); })
      .catch(function () { return ''; }));
  }
  var SVG_PROPS = ['fill', 'stroke', 'stroke-width', 'opacity', 'font-size', 'text-anchor', 'dominant-baseline', 'display', 'visibility'];
  async function svgImage(svg, w, h) {   // an on-page SVG chart with its computed styles inlined, rasterised at w x h
    var cl = svg.cloneNode(true), a = [svg].concat([].slice.call(svg.querySelectorAll('*'))), b = [cl].concat([].slice.call(cl.querySelectorAll('*')));
    a.forEach(function (el, i) {
      var cs = getComputedStyle(el), st = SVG_PROPS.map(function (k) { var v = cs.getPropertyValue(k); return v ? k + ':' + v : ''; }).filter(Boolean);
      st.push('font-family:"MS PGothic Pixel"'); b[i].setAttribute('style', st.join(';'));
    });
    cl.setAttribute('xmlns', 'http://www.w3.org/2000/svg'); cl.setAttribute('width', w); cl.setAttribute('height', h);
    var fd = await fontData();
    if (fd) { var css = document.createElementNS('http://www.w3.org/2000/svg', 'style'); css.textContent = '@font-face{font-family:"MS PGothic Pixel";src:url(' + fd + ') format("woff2")}'; cl.insertBefore(css, cl.firstChild); }
    var img = await loadImg('data:image/svg+xml;charset=utf-8,' + encodeURIComponent(new XMLSerializer().serializeToString(cl)));
    if (img) await new Promise(function (r) { setTimeout(r, 60); });   // the embedded face settles before the draw
    return img;
  }
  function artFigures(art) {   // the article's figures in reading order: [kind, element, aspect]
    return [].slice.call(art.querySelectorAll('.post-content img, .post-content figure.postchart svg')).map(function (el) {
      if (el.tagName.toLowerCase() === 'img') return el.naturalWidth ? ['img', el, el.naturalWidth / el.naturalHeight] : null;
      var vb = (el.getAttribute('viewBox') || '').split(/[\s,]+/).map(Number);
      return vb.length === 4 && vb[2] ? ['svg', el, vb[2] / vb[3], (el.closest('figure').querySelector('.libstudy__legend') || null)] : null;
    }).filter(Boolean).slice(0, 4);
  }
  // rows of figures (order kept, one to three a row) that fill the box best
  function figRows(F, w, h, gap) {
    var best = null, n = F.length;
    for (var m = 0; m < (1 << Math.max(0, n - 1)); m++) {
      var rows = [[F[0]]];
      for (var i = 1; i < n; i++) { if (m & (1 << (i - 1))) rows.push([F[i]]); else rows[rows.length - 1].push(F[i]); }
      if (rows.some(function (r) { return r.length > 3; })) continue;
      var hs = rows.map(function (r) { return (w - (r.length - 1) * gap) / r.reduce(function (s, f) { return s + f[2]; }, 0); });
      var tot = hs.reduce(function (s, v) { return s + v; }, 0) + (rows.length - 1) * gap, k = Math.min(1, (h - (rows.length - 1) * gap) / (tot - (rows.length - 1) * gap));
      var area = rows.reduce(function (s, r, j) { return s + r.reduce(function (s2, f) { return s2 + Math.pow(hs[j] * k, 2) * f[2]; }, 0); }, 0);
      var low = Math.min.apply(null, rows.map(function (r, j) { return Math.min.apply(null, r.map(function (f) { return Math.pow(hs[j] * k, 2) * f[2]; })); }));
      var sc = area + low;   // big, and no figure left tiny
      if (!best || sc > best.sc) best = { sc: sc, rows: rows, hs: hs.map(function (v) { return v * k; }) };
    }
    return best;
  }
  function artData(btn) { try { return JSON.parse(btn.getAttribute('data-gfx-art') || '{}'); } catch (e) { return {}; } }
  function artSentences(art) {   // the article's own text, for the default lines and the verbatim check
    var ps = [].slice.call(art.querySelectorAll('.post-content p')).filter(function (p) { return !p.closest('figure, .table-of-contents'); });
    return ps.map(function (p) { return txt(p); }).filter(Boolean);
  }
  function firstSentence(t) { var m = /^.+?[.!?](?=\s+[A-Z"(]|$)/.exec(t); return m ? m[0] : t; }
  async function buildArticle(btn) {
    var d = artData(btn), art = btn.closest('article'); if (!art || !d.t) return null;
    var body = artSentences(art), all = body.join(' ');
    // the lines: each front matter quote (a verbatim excerpt) under the heading of the section it is in; with none, the
    // first sentence of each section, cut at a comma when it runs long
    var P = [].slice.call(art.querySelectorAll('.post-content p')).filter(function (p) { return !p.closest('figure, .table-of-contents'); });
    function secOf(p) {   // the h2 before a paragraph
      var hs = [].slice.call(art.querySelectorAll('.post-content h2')), s0 = '';
      hs.forEach(function (hh) { if (hh.compareDocumentPosition(p) & Node.DOCUMENT_POSITION_FOLLOWING) s0 = txt(hh).replace(/\s*#$/, ''); });
      return s0;
    }
    var H2 = [].slice.call(art.querySelectorAll('.post-content h2')).map(function (hh) { return txt(hh).replace(/\s*#$/, ''); });
    // front matter keys: one comma list of key words for each section, in order (Noah, Nov 28: key words, not lines)
    var quotes = (d.k || []).length ? H2.map(function (hh, i) { return [hh, (d.k[i] || '').trim()]; }).filter(function (q) { return q[1]; }) : (d.q || []).map(function (q) { var p = P.filter(function (pp) { return txt(pp).indexOf(q) >= 0; })[0]; return p ? [secOf(p), q] : null; }).filter(Boolean);
    if (!quotes.length && H2.length) quotes = H2.slice(0, 8).map(function (hh) { return ['', hh]; });   // no keys: the headings are the lines, at line size
    if (!quotes.length) {
      var seen = {};
      P.forEach(function (p) {
        var sec = secOf(p); if (seen[sec] || quotes.length >= 6) return; seen[sec] = 1;
        var q = firstSentence(txt(p)); if (q.length > 110) { var c = q.indexOf(',', 40); if (c > 0 && c < 110) q = q.slice(0, c); }
        quotes.push([sec, q]);
      });
    }
    var figs = artFigures(art);
    var F = await frame(2400, 1350, 'ARTICLE' + (d.s ? ' :: ' + String(d.s).toUpperCase() : ''), d.d, d.l);
    var g = F.g, x = F.x, y = F.y, w = F.w, h = F.h, pad = 40, gap = 24;
    var lw = figs.length ? Math.round(w * (quotes.length > 5 ? 0.55 : 0.5)) : w, rx = x + lw + gap, rw = w - lw - gap;
    // figures that come out narrower than their column (tall charts) give the spare width to the text panel, so both columns end on the frame
    var lay2 = figs.length ? figRows(figs.map(function (f) { return [f[0], f[1], f[2], f[3]]; }), rw, h, gap) : null;
    if (lay2) {
      var figW = Math.max.apply(null, lay2.rows.map(function (r, j) { return r.reduce(function (s0, f) { return s0 + Math.round(Math.round(lay2.hs[j]) * f[2]); }, 0) + (r.length - 1) * gap; }));
      if (figW < rw - 8) { lw += rw - figW; rx = x + lw + gap; rw = figW; }
    }
    // left: the series tag (the part of the title before its colon), the title, then each section's heading over its line
    well(g, x, y, lw, h);
    var m = /^(.{2,24}?)\s*:\s+(.+)$/.exec(d.t), kick = m ? m[1] : '', title = m ? m[2] : d.t, cw = lw - 2 * pad, cy = y + pad;
    var kh = kick ? 64 + 28 : 0, ts, tl, fs, ls, lay, qg = 22, best = null;
    function quoteH() { return lay.reduce(function (s0, l) { return s0 + (l[0] ? ls * 1.4 : 0) + l[1].length * fs * 1.25 + qg; }, -qg); }
    outer: for (ts = 88; ts >= 56; ts -= 16) {
      g.font = ts + 'px ' + FONT; tl = wrap(g, title, cw); if (tl.length > 3) continue;
      var room = h - 2 * pad - kh - tl.length * ts * 1.2 - 24 - 4 - 32;
      for (fs = 48; fs >= 28; fs -= 4) {
        ls = fs >= 40 ? 28 : 24; g.font = fs + 'px ' + FONT;
        lay = quotes.map(function (q) { return [q[0], wrap(g, q[1], cw - 28)]; });
        if (quoteH() <= room) { best = [ts, tl, fs, ls, lay]; break outer; }
      }
    }
    if (!best) { ts = 56; g.font = ts + 'px ' + FONT; tl = wrap(g, title, cw).slice(0, 3); fs = 28; ls = 24; g.font = fs + 'px ' + FONT; lay = quotes.map(function (q) { return [q[0], wrap(g, q[1], cw - 28)]; }); }
    else {
      ts = best[0]; tl = best[1]; fs = best[2]; ls = best[3]; lay = best[4];
      // spare height goes between the sections (up to 40 px each), so the list reaches down the panel
      var spare = h - 2 * pad - kh - tl.length * ts * 1.2 - 24 - 4 - 32 - quoteH(); if (lay.length > 1 && spare > 0) qg += Math.min(40, Math.floor(spare / (lay.length - 1)));
    }
    if (kick) { tag(g, x + pad, cy, kick.toUpperCase(), C.title, C.white, 40); cy += kh; }
    g.font = ts + 'px ' + FONT; g.fillStyle = C.white; tl.forEach(function (t, i) { g.fillText(fit(g, t, cw), x + pad, cy + ts * 0.6 + i * ts * 1.2); });
    cy += tl.length * ts * 1.2 + 24;
    g.fillStyle = C.dark; g.fillRect(x + pad, cy, cw, 4); cy += 4 + 32;
    lay.forEach(function (l) {
      var lh = (l[0] ? ls * 1.4 : 0) + l[1].length * fs * 1.25;
      if (cy + lh > y + h - pad + 2) return;
      g.fillStyle = C.teal; g.fillRect(x + pad, Math.round(cy + 2), 8, Math.round(lh - 8));
      var ty = cy;
      if (l[0]) { g.font = ls + 'px ' + FONT; g.fillStyle = C.lilac; g.fillText(fit(g, l[0].toUpperCase(), cw - 28), x + pad + 28, ty + ls * 0.6); ty += ls * 1.4; }
      g.font = fs + 'px ' + FONT; g.fillStyle = C.white;
      l[1].forEach(function (t, i) { g.fillText(t, x + pad + 28, ty + fs * 0.6 + i * fs * 1.25); });
      cy += lh + qg;
    });
    if (!figs.length) return F.canvas;
    // right: the figures, each in a well
    var inset = 10, yy = y;
    var used = lay2.hs.reduce(function (s, v) { return s + v; }, 0) + (lay2.rows.length - 1) * gap; yy += Math.round((h - used) / 2);
    for (var j = 0; j < lay2.rows.length; j++) {
      var r = lay2.rows[j], fh = Math.round(lay2.hs[j]), rwid = r.reduce(function (s, f) { return s + fh * f[2]; }, 0) + (r.length - 1) * gap, xx = rx + Math.round((rw - rwid) / 2);
      for (var k = 0; k < r.length; k++) {
        var f = r[k], fw = Math.round(fh * f[2]);
        well(g, xx, yy, fw, fh);
        var iw = fw - 2 * inset, ih = fh - 2 * inset;
        if (f[0] === 'img') { g.imageSmoothingEnabled = true; g.imageSmoothingQuality = 'high'; g.drawImage(f[1], xx + inset, yy + inset, iw, ih); g.imageSmoothingEnabled = false; }
        else { var si = await svgImage(f[1], iw, ih); if (si) g.drawImage(si, xx + inset, yy + inset, iw, ih); }
        xx += fw + gap;
      }
      yy += fh + gap;
    }
    return F.canvas;
  }

  // ---- CATALOGUE outfit (ST. CLAIRE > CATALOGUE, SHUFFLE and *OUTFITS; 4:5, Noah Nov 29): the outfit as large as the card
  //      allows, in the page's own boxes, a number beside each piece, and a key under it (brand and short name only);
  //      the ST. CLAIRE logo in the board's free top-left corner (data from window.__arkOutfit in arkndjlfits.html) ----
  function shortName(t) {
    t = String(t || '').replace(/\s*\([^)]*\)/g, '').split(',')[0].replace(/\s+/g, ' ').trim();
    return t;
  }
  async function buildOutfit(btn) {
    if (!window.__arkOutfit) return null;
    var D = await window.__arkOutfit(btn.getAttribute('data-gfx-k') || ''); if (!D) return null;
    // a black frame and backdrop on this card (Noah, Nov 29), the title bar stays lilac
    var cb = C.bg, cf = C.face; C.bg = '#07060b'; C.face = '#000';
    // ST. CLAIRE in the lettering of the ST. CLAIRE banner, the site glyph before the link, his name before the handle (Noah, Nov 29)
    var word = await loadImg('{{ "img/px/stclaire-wordmark.png" | relURL }}');
    try { var F = await frame(2160, 2700, word ? ' :: CATALOGUE' : 'ST. CLAIRE :: CATALOGUE', '', 'arkndjl.net/stclaire/catalogue', D.star ? '*OUTFITS' : 'OUTFIT', { word: word, glyph: 1, right: 'NOAH DENGLER ;;; @ARKNDJL' }); } finally { C.bg = cb; C.face = cf; }
    F.canvas._name = D.ids.toLowerCase().replace(/[^a-z0-9]+/g, '-').slice(0, 60);
    var g = F.g, x = F.x, y = F.y, w = F.w, h = F.h, gap = 24, n = D.pieces.length;
    var logo = await loadImg('{{ "img/px/stclaire-logo.png" | relURL }}');
    // the key: numbered entries in two or three columns
    var kc = n <= 4 ? 2 : 3, kr = Math.ceil(n / kc), eh = 84, keyH = Math.max(kr * eh + 28, 200);
    // the board: the dark stage over the rest of the card, the outfit on a 4:5 layout as big as fits, centred
    x -= 18; w += 36; y -= 18; h += 18; var sy = y, sh = h - keyH - 12;
    g.fillStyle = '#000'; g.fillRect(x, sy, w, sh);
    // the page's dark glitch tile (scripts/catalogue_bg.py), drawn at 4x pixel for pixel
    var gl = await loadImg('{{ "img/px/catalogue-glitch.png" | relURL }}');
    if (gl) {
      var gc = document.createElement('canvas'); gc.width = gl.width * 4; gc.height = gl.height * 4;
      var gg = gc.getContext('2d'); gg.imageSmoothingEnabled = false; gg.drawImage(gl, 0, 0, gc.width, gc.height);
      g.save(); g.beginPath(); g.rect(x, sy, w, sh); g.clip(); g.translate(x, sy); g.fillStyle = g.createPattern(gc, 'repeat'); g.fillRect(0, 0, w, sh); g.restore();
    }
    bevel(g, x, sy, w, sh, false, 4);
    // every piece placed in the page's boxes on a 800 x 1000 board, then the group they make scaled up to fill the stage
    var NUM = {}; D.pieces.forEach(function (p, i) { NUM[p.id] = i + 1; });
    var tg = 96, P = 64, rects = D.board.map(function (p) {
      var c = p.crop, W0 = p.im.naturalWidth, H0 = p.im.naturalHeight, cw = (c[2] - c[0]) * W0, ch = (c[3] - c[1]) * H0;
      var X = 8 * p.box[0], Y = 10 * p.box[1], BW = 8 * p.box[2], BH = 10 * p.box[3], r = Math.min(BW / cw, BH / ch);
      return { p: p, sx: c[0] * W0, sy: c[1] * H0, cw: cw, ch: ch, X: X, Y: Y, BW: BW, BH: BH, dx: X + (BW - cw * r) / 2, dy: Y + (BH - ch * r) / 2, dw: cw * r, dh: ch * r };
    });
    var ux0 = Math.min.apply(null, rects.map(function (q) { return q.dx; })), uy0 = Math.min.apply(null, rects.map(function (q) { return q.dy; }));
    var ux1 = Math.max.apply(null, rects.map(function (q) { return q.dx + q.dw; })), uy1 = Math.max.apply(null, rects.map(function (q) { return q.dy + q.dh; }));
    var k0 = Math.min((w - 2 * P) / (ux1 - ux0), (sh - 2 * P) / (uy1 - uy0)), ox = x + (w - k0 * (ux1 - ux0)) / 2 - k0 * ux0, oy = sy + (sh - k0 * (uy1 - uy0)) / 2 - k0 * uy0;
    g.imageSmoothingEnabled = true; g.imageSmoothingQuality = 'high';
    rects.forEach(function (q) {
      ['X', 'dx'].forEach(function (f) { q[f] = ox + k0 * q[f]; }); ['Y', 'dy'].forEach(function (f) { q[f] = oy + k0 * q[f]; }); ['BW', 'BH', 'dw', 'dh'].forEach(function (f) { q[f] *= k0; });
      if (q.p.m) { g.save(); g.translate(q.dx + q.dw, q.dy); g.scale(-1, 1); g.drawImage(q.p.im, q.sx, q.sy, q.cw, q.ch, 0, 0, q.dw, q.dh); g.restore(); }   // the second shoe of a pair
      else { g.save(); if (q.p.dk) { g.shadowColor = 'rgba(216,214,255,.5)'; g.shadowBlur = 16; }   // a dark piece keeps a faint rim against the dark page, as on the site
        g.drawImage(q.p.im, q.sx, q.sy, q.cw, q.ch, q.dx, q.dy, q.dw, q.dh); g.restore(); }
      q.id = q.p.id;
    });
    g.imageSmoothingEnabled = false;
    // a lilac #n beside each piece (Noah, Nov 29: no box): left of it (middle, then top), else right, else above, else below, wherever it
    // covers no piece and no other number; on its top-left corner when there is no such place
    var NF = 'italic 40px ' + FONT, LF = 'italic 24px ' + FONT;
    // the small word over each group of accessories beside the outfit (BRACELETS, BAG, WATCH), on its column's inner edge
    var placed = [];
    g.font = LF; g.fillStyle = C.teal; g.textBaseline = 'top';
    (D.labs || []).forEach(function (l) {
      var t = l.t.toLowerCase().split('').join('\u200a'), tw0 = Math.ceil(g.measureText(t).width), LX = ox + k0 * 8 * l.x, LY = oy + k0 * 10 * l.y, X0 = l.sd > 0 ? LX : LX - tw0;
      g.fillText(t, X0, LY); placed.push({ X: X0, Y: LY, W: tw0, H: 26 });
    });
    g.textBaseline = 'middle'; g.font = NF;
    function hits(bx) { return rects.concat(placed).some(function (q) { var X = q.dx != null ? q.dx : q.X, Y = q.dy != null ? q.dy : q.Y, W = q.dw != null ? q.dw : q.W, H = q.dh != null ? q.dh : q.H; return bx.X < X + W && bx.X + bx.W > X && bx.Y < Y + H && bx.Y + bx.H > Y; }) || bx.X < x + 8 || bx.Y < sy + 8 || bx.X + bx.W > x + w - 8 || bx.Y + bx.H > sy + sh - 8; }
    // one number a piece: the two shoes of a pair share theirs, beside the pair as a whole
    var one = {}; rects.forEach(function (q) { var u = one[q.id]; if (!u) { one[q.id] = { id: q.id, dx: q.dx, dy: q.dy, dw: q.dw, dh: q.dh, col: q.p.col || 0, cx: q.p.cx || 0 }; return; }
      var x1 = Math.max(u.dx + u.dw, q.dx + q.dw), y1 = Math.max(u.dy + u.dh, q.dy + q.dh); u.dx = Math.min(u.dx, q.dx); u.dy = Math.min(u.dy, q.dy); u.dw = x1 - u.dx; u.dh = y1 - u.dy; });
    Object.keys(one).map(function (k) { return one[k]; }).sort(function (p0, q0) { return NUM[p0.id] - NUM[q0.id]; }).forEach(function (q) {
      var k = NUM[q.id]; if (!k) return;
      var t = '#' + k, tw = Math.ceil(g.measureText(t).width) + 6, th = 44, gp = 12;
      var c = [{ X: q.dx - tw - gp, Y: q.dy + q.dh / 2 - th / 2 }, { X: q.dx - tw - gp, Y: q.dy }, { X: q.dx + q.dw + gp, Y: q.dy + q.dh / 2 - th / 2 },
        { X: q.dx + q.dw + gp, Y: q.dy }, { X: q.dx, Y: q.dy - th - gp }, { X: q.dx, Y: q.dy + q.dh + gp }].map(function (o) { return { X: o.X, Y: o.Y, W: tw, H: th }; });
      // a piece that stands right of another (the jewelry beside the outfit): its number on its open side, so the gap between them
      // is left to the numbers of what is worn on the body
      var near = function (sd) { return rects.some(function (r) { if (r.id === q.id || r.dy >= q.dy + q.dh || r.dy + r.dh <= q.dy) return false; var d = sd < 0 ? q.dx - (r.dx + r.dw) : r.dx - (q.dx + q.dw); return d > -8 && d < 260; }); };
      if (near(-1) && !near(1)) c = [c[2], c[3], c[4], c[5], c[0], c[1]];
      // a piece in a side column: its number on the column's outer edge, so the numbers of a column line up
      if (q.col) { var CX = ox + k0 * 8 * q.cx; if (q.col > 0) CX = Math.min(CX, q.dx + q.dw + 84); else CX = Math.max(CX, q.dx - 84);   // never far from a narrow piece under a wide one
        c.unshift({ X: q.col > 0 ? CX + gp : CX - gp - tw, Y: q.dy + q.dh / 2 - th / 2, W: tw, H: th }); }
      // a piece worn over another (a chain, a body bag): out past whatever it lies on, left then right, level with it
      for (var aj = 1; aj <= 4; aj++) c.push({ X: q.dx + aj * (tw + 10), Y: q.dy - th - gp, W: tw, H: th });   // several chains: their numbers in a row over the neck
      // level with it first, then a line up or down, so several chains stack their numbers in the one gap beside the cloth
      for (var st = 1; st <= 30; st++) [0, 1, -1, 2, -2].forEach(function (dv) { var Y = q.dy + q.dh / 2 - th / 2 + dv * (th + 2);
        c.push({ X: q.dx - tw - gp - st * 24, Y: Y, W: tw, H: th }); c.push({ X: q.dx + q.dw + gp + st * 24, Y: Y, W: tw, H: th }); });
      var at = c.filter(function (o) { return !hits(o); })[0] || { X: q.dx + 10, Y: q.dy + 10, W: tw, H: th };
      placed.push(at);
      g.fillStyle = C.teal; g.fillText(t, at.X, at.Y + th / 2);
    });
    // the key
    var ky = sy + sh + 12; g.fillStyle = '#000'; g.fillRect(x, ky, w, keyH); bevel(g, x, ky, w, keyH, false, 4);
    var lz = Math.min(keyH - 8, 256), cw0 = Math.floor((w - 40 - (logo ? lz + 40 : 0)) / kc), oy0 = ky + Math.round((keyH - kr * eh) / 2);
    if (logo) g.drawImage(logo, x + w - 12 - lz, ky + Math.round((keyH - lz) / 2), lz, lz);   // as big as the key's box allows (Noah, Nov 29)
    // each entry: the brand, then #n :: short name (Noah, Nov 29: the one place kept minimal)
    D.pieces.forEach(function (p, i) {
      var col = Math.floor(i / kr), row = i % kr, ex = x + 24 + col * cw0, ey = oy0 + row * eh, cw1 = cw0 - 24;
      var nt = '#' + (i + 1); g.font = NF; var nw = g.measureText(nt).width;
      g.font = '22px ' + FONT; var sp = g.measureText(' :: ').width;
      g.fillStyle = C.lilac; g.fillText(fit(g, String(p.b || '').toUpperCase(), cw1 - nw - sp), ex + nw + sp, ey + 24);
      g.font = NF; g.fillStyle = C.teal; g.fillText(nt, ex, ey + 58);
      g.font = '32px ' + FONT; g.fillStyle = C.lilac; g.fillText('::', ex + nw + 12, ey + 58);
      var nx = ex + nw + 12 + g.measureText(':: ').width;
      g.fillStyle = C.white; g.fillText(fit(g, shortName(p.n), ex + cw1 - nx), nx, ey + 58);
    });
    return F.canvas;
  }


  document.addEventListener('click', async function (e) {
    var btn = e.target.closest('[data-gfx]'); if (!btn) return;
    GFX_WIN = null;
    if (btn.getAttribute('data-gfx-mode') === 'outfit') {
      btn.disabled = true; var ol = btn.textContent; btn.textContent = '…';
      try { var oc = await buildOutfit(btn); if (oc) preview(oc, 'stclaire-outfit-' + (oc._name || 'outfit')); }
      catch (err) { console.error('gfx outfit', err); } finally { btn.disabled = false; btn.textContent = ol; }
      return;
    }
    if (btn.getAttribute('data-gfx-mode') === 'article') {
      btn.disabled = true; var al = btn.textContent; btn.textContent = '…';
      try { var arc = await buildArticle(btn); if (arc) preview(arc, 'arkndjl-' + (artData(btn).n || 'article')); }
      catch (err) { console.error('gfx article', err); } finally { btn.disabled = false; btn.textContent = al; }
      return;
    }
    var win = btn.closest('.win'); if (!win) return;
    GFX_WIN = win;
    btn.disabled = true; var label = btn.textContent; btn.textContent = '…';
    try {
      var mode = btn.getAttribute('data-gfx-mode');
      if (mode === 'news') { var nc = await buildNews(win, btn); if (nc) preview(nc, 'arkndjl-news-' + btn.getAttribute('data-gfx-day')); return; }
      if (mode === 'log') { var lc = await buildLog(win, btn); if (lc) { var lk = JSON.parse(btn.getAttribute('data-gfx-log') || '{}'); preview(lc, 'arklog-' + String(lk.id || lk.n || 'row')); } return; }
      if (mode === 'logboard') { var lb = await buildBoard(win, btn); if (lb) preview(lb, 'arklog-scoreboard'); return; }
      if (mode === 'sheet') { var sc = await buildSheet(win, btn); if (sc) preview(sc, 'arkboard-process-' + String(JSON.parse(btn.getAttribute('data-gfx-sheet') || '{}').sport || 'sport').toLowerCase()); return; }
      if (mode === 'agency' || mode === 'agencyboard') { var ac = mode === 'agency' ? await buildAgency(win, btn) : await buildAgencyBoard(win, btn); if (ac) { var ad = agData(btn.getAttribute('data-gfx-sport')) || {}; preview(ac, 'arkboard-' + (ad.sport || '') + '-' + (mode === 'agency' ? 'agency-' + String(((ad.agencies || [])[+btn.getAttribute('data-gfx-i')] || {}).agency || '').toLowerCase().replace(/[^a-z0-9]+/g, '-') : 'agencies')); } return; }
      if (mode === 'probuilder') { var pb = await buildProBuilder(win, btn); if (pb) preview(pb, 'arkboard-team-builder-' + (pb._name || 'team')); return; }
      if (mode === 'prowindow') { var pw2 = await buildProWindow(win, btn); if (pw2) preview(pw2, 'arkboard-team-window-' + (pw2._name || 'team')); return; }
      if (mode === 'prodepth') { var pd = await buildProDepth(win, btn); if (pd) preview(pd, 'arkboard-depth-chart-' + (pd._name || 'team')); return; }
      if (mode === 'payroll') { var pc2 = await buildPayroll(win, btn); if (pc2) preview(pc2, 'arkboard-payroll-' + (pc2._name || 'team')); return; }
      if (mode === 'cs2-team') { var ct = await buildCsTeam(win, btn); if (ct) preview(ct, 'arkboard-cs2-team-' + (ct._name || 'team')); return; }
      if (mode === 'chart') { var ch = await buildChart(win, btn); if (ch) preview(ch, 'arkboard-chart-' + String(ch._name || 'chart').normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase().replace(/[^a-z0-9]+/g, '-').replace(/^-|-$/g, '').slice(0, 70) + (btn.hasAttribute('data-gfx-wide') ? '-wide' : '')); return; }
      if (mode === 'watch') { var wc = await buildWatch(win, btn); if (wc) preview(wc, 'arkboard-games-to-watch'); return; }
      var canvas = mode === 'term' ? await buildTerm(win, btn) : mode === 'pcard' ? await buildPCard(win, btn.closest('tr[class*="__detail"]').previousElementSibling) : mode === 'card' ? await buildCard(win, btn) : mode === 'team' ? await buildTeamCard(win, btn) : mode === 'class' ? await buildClassCard(win, btn) : mode === 'builder' ? await buildBuilder(win, btn) : mode === 'cbbplan' ? await buildCbbPlan(win, btn) : mode === 'coach' ? await buildCoach(win, btn) : mode === 'games' ? await buildGames(win, btn) : mode === 'game' ? await buildGame(win, btn) : mode === 'method' ? await buildMethod(win, btn) : mode === 'rank' ? await buildRank(win, btn) : mode === 'rq' ? await buildRQ(win, btn) : mode === 'bracket' ? await buildBracket(win, btn) : mode === 'pickem' ? await buildPickem(win, btn) : mode === 'perf' ? await buildPerf(win, btn) : mode === 'depth' ? await buildDepth(win, btn)
        : mode === 'lz-social' ? await buildSocial(win, btn) : mode === 'lz-daily' ? await buildDaily(win, btn) : mode === 'esea-box' ? await buildEseaBox(win, btn) : mode === 'esea-match' ? await buildEseaMatch(win, btn) : mode === 'esea-chart' ? await buildEseaChart(win, btn) : mode === 'esea-season' ? await buildEseaSeason(win, btn)
        : mode === 'esea-summary' ? await buildEseaSummary(win, btn)
        : mode === 'esea-bracket' ? await buildEseaBracket(win, btn)
        : mode === 'esea-stakes' ? await buildEseaStakes(win, btn)
        : mode === 'esea-fan' ? await buildFan(win, btn) : await build(win, btn);
      if (canvas) {
        var pre = SITE === 'arkndjl.net/1nt' ? '1nt-' : SITE === 'arkndjl.net/laursen_111' ? 'laursen-111-' : 'arkboard-';
        if (mode === 'lz-daily') { preview(canvas, 'laursen-111-daily-recap-' + String((JSON.parse(btn.getAttribute('data-gfx-daily') || '{}').day || {}).day || 'day')); return; }
        if (/^esea-/.test(mode || '')) { preview(canvas, pre + (btn.getAttribute('data-gfx-title') || mode).normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase().replace(/[^a-z0-9]+/g, '-').replace(/^-|-$/g, '').slice(0, 60)); return; }
        if (mode === 'term') { preview(canvas, 'arkboard-process-' + (btn.hasAttribute('data-gfx-wide') ? 'wide-' : '') + ((JSON.parse(termAttr(btn) || '{}').t) || 'term').normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase().replace(/[^a-z0-9]+/g, '-').replace(/^-|-$/g, '').slice(0, 60)); return; }
        if (mode === 'rq') { preview(canvas, 'arkboard-research-' + ((JSON.parse(btn.getAttribute('data-gfx-rq') || '{}').id) || 'card').normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase().replace(/[^a-z0-9]+/g, '-').slice(0, 60)); return; }
        var name = mode === 'class' ? 'arkboard-class-' + (canvas._name || 'school') : mode === 'agency' ? 'arkboard-agency-' + (canvas._name || 'agency') : mode === 'depth' ? 'arkboard-depth-' + (((win.__dcTeam || {}).n) || 'team').normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase().replace(/[^a-z0-9]+/g, '-') : mode === 'perf' ? 'arkboard-arklist-' + ((win.__arkPerf || {}).sport || 'all').replace(/^college-/, '') + '-' + ((win.__arkPerf || {}).day || 'latest') : mode === 'rank' ? (JSON.parse(win.getAttribute('data-gfx-rank') || '{}').name || 'arkboard-ark-top-25') : mode === 'cbbplan' ? 'arkboard-cbb-plan-' + (((window.__arkCbbBuilder || {}).current || {}).t || 'team').normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase().replace(/[^a-z0-9]+/g, '-') : mode === 'builder' ? 'arkboard-plan-' + ((window.__arkBuilder || {}).current || {}).team.normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase().replace(/[^a-z0-9]+/g, '-') : mode === 'coach' ? 'arkboard-coach-' + ((window.__arkCoaches || [])[+btn.getAttribute('data-gfx-i')] || {}).name.normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase().replace(/[^a-z0-9]+/g, '-') : mode === 'pcard' ? 'arkboard-' + ((btn.closest('tr[class*="__detail"]').querySelector('.cfb__dhead b, b') || {}).textContent || 'player').normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase().replace(/[^a-z0-9]+/g, '-') : mode === 'team' ? 'arkboard-team-' + (btn.getAttribute('data-gfx-name') || 'team').normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase().replace(/[^a-z0-9]+/g, '-') : mode === 'card' || mode === 'game' || mode === 'method' || mode === 'bracket' || mode === 'pickem' ? 'arkboard-' + (btn.getAttribute('data-gfx-name') || 'player').normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase().replace(/[^a-z0-9]+/g, '-') : pre + (btn.hasAttribute('data-gfx-top') ? (rowsWanted(win, btn) === ROWS_MAX && (btn.parentNode.querySelector('.gfx-rows select') || {}).value === 'all' ? 'all-' : 'top-' + rowsWanted(win, btn) + '-') : '') + txt(win.querySelector('.win__title-text')).normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase().replace(/[^a-z0-9]+/g, '-').replace(/^-|-$/g, '').slice(0, 60);
        preview(canvas, name);
      }
    } catch (err) {
      console.error('gfx', mode, err); btn.disabled = false; btn.textContent = 'GFX failed'; setTimeout(function () { btn.textContent = label; }, 2500); return;
    } finally { if (btn.textContent === '…') { btn.disabled = false; btn.textContent = label; } }
  });
})();
