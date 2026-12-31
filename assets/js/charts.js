// Copyright (c) 2025-2026 Noah Dengler. All rights reserved. See LICENSE.
// Charts (players > charts on every sport page; layouts/shortcodes/charts.html): the career chart (a metric by season
// or by age, a second metric dashed on the same scale or in a panel of its own, up to six players,
// the middle half of qualified players as a band) and the scatter (every player of a season on two
// metrics). Data: /data/charts/<sport>.json (scripts/charts_build.py). One painter draws the page canvas and the GFX
// card (gfx.js buildChart reads win.__chart): paint(g, x, y, w, h, {s: block size, fs: font px, head: card heading}).
// Nothing here is typed in: metrics, seasons, filters and the qualified line all come from the file.
(function () {
  if (window.__arkCharts) return; window.__arkCharts = true;
  var FONT = '"MS PGothic Pixel", "MS PGothic", monospace';
  var C = { well: '#241a3a', grid: 'rgba(200,199,255,0.13)', zero: 'rgba(200,199,255,0.45)', lilac: '#c8c7ff', white: '#ffffff', teal: '#7fffd4', plate: 'rgba(36,26,58,0.88)', band: 'rgba(200,199,255,0.12)', mid: 'rgba(200,199,255,0.34)', cross: 'rgba(200,199,255,0.6)' };
  var SER = ['#7fffd4', '#ff66b2', '#ffe14d', '#7a8cff', '#ff8433', '#d8b4ff'], MAXP = 6, POSN = { F: 'forwards', D: 'defenders', G: 'goalies', M: 'midfielders', GK: 'keepers' };      // apart from each other for colour-blind readers too (all pairs, on the well)
  var FILES = {}, BYPOS = { nfl: 1, cfb: 1, nhl: 1, soccer: 1 };
  function fold(s) { return String(s || '').normalize('NFD').replace(/[̀-ͯ]/g, '').toLowerCase().replace(/[^a-z0-9 ]+/g, ' ').replace(/\s+/g, ' ').trim(); }
  function esc(s) { return String(s == null ? '' : s).replace(/[&<>"]/g, function (c) { return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]; }); }

  function load(sport, src) {
    return FILES[sport] || (FILES[sport] = fetch(src).then(function (r) { if (!r.ok) throw new Error('charts ' + r.status); return r.json(); }).then(function (d) {
      var ci = {}; d.cols.forEach(function (c, i) { ci[c] = i; });
      var mi = {}; d.m.forEach(function (m) { m.i = ci[m.k]; mi[m.k] = m; });
      var by = d.p.map(function () { return []; });
      d.rows.forEach(function (r) { by[r[0]].push(r); });
      var lab = {}; d.seasons.forEach(function (s) { lab[s[0]] = s[1]; });
      // search keys: folded name, his last season and how many he has, so a search lists current, longer careers first
      var who = d.p.map(function (p, i) { var rs = by[i], z = rs[rs.length - 1]; return { i: i, n: p[0], f: fold(p[0]), last: z ? z[1] : 0, k: rs.length, z: z }; });
      // a metric draws a career when some player has it in two seasons
      d.m.forEach(function (m) { m.car = by.some(function (rs) { var n = 0; for (var j = 0; j < rs.length; j++) if (rs[j][m.i] != null && ++n > 1) return true; return false; }); });
      return { sport: sport, d: d, ci: ci, mi: mi, by: by, lab: lab, who: who };
    }));
  }

  // ---------- numbers and scales ----------
  function fmt(v, m) {
    if (v == null) return '—';
    if (m.u === 'nil') { var a = Math.abs(v); return (v < 0 ? '−' : '') + '$' + (a >= 1e6 ? (a / 1e6).toFixed(a >= 1e7 ? 1 : 2) + 'M' : a >= 1e3 ? Math.round(a / 1e3) + 'K' : Math.round(a)); }
    var t = Math.abs(v).toFixed(m.d); if (Math.abs(v) >= 1000 && !m.d) t = Math.round(Math.abs(v)).toLocaleString('en-US');
    return (v < 0 && +t !== 0 ? '−' : '') + t;
  }
  function tickFmt(v, m, step) {
    if (m.u === 'nil') return fmt(v, m);
    var d = step >= 1 ? 0 : step >= 0.1 ? 1 : step >= 0.01 ? 2 : 3;
    var t = Math.abs(v).toFixed(d); if (Math.abs(v) >= 10000) t = Math.round(Math.abs(v) / 1000) + 'K';
    return (v < 0 && +t !== 0 ? '−' : '') + t;
  }
  function nice(lo, hi, n) {      // round tick values across [lo, hi]: step 1, 2 or 5 times a power of ten
    if (!(hi > lo)) { var p = Math.abs(lo) * 0.1 || 1; lo -= p; hi += p; }
    var raw = (hi - lo) / Math.max(1, n), mag = Math.pow(10, Math.floor(Math.log(raw) / Math.LN10)), f = raw / mag;
    var step = (f <= 1 ? 1 : f <= 2 ? 2 : f <= 5 ? 5 : 10) * mag, a = Math.floor(lo / step) * step, b = Math.ceil(hi / step) * step, t = [];
    for (var v = a; v <= b + step / 2; v += step) t.push(Math.abs(v) < step / 1e6 ? 0 : +v.toPrecision(12));
    return { lo: a, hi: b, step: step, t: t };
  }
  function span(vals, pad) { var lo = Infinity, hi = -Infinity; vals.forEach(function (v) { if (v != null) { if (v < lo) lo = v; if (v > hi) hi = v; } }); if (lo === Infinity) return null; var p = (hi - lo) * (pad || 0); return [lo - p, hi + p]; }
  function tight(S, r) { S.lo = Math.max(S.lo, r[0]); S.hi = Math.min(S.hi, r[1]); S.t = S.t.filter(function (v) { return v >= S.lo && v <= S.hi; }); return S; }      // end the axis at the points, not at the next round tick
  // the middle half of the sport's qualified players on a metric, a season at a time or an age at a time: {x: [q1, median, q3]}
  function middle(K, m, age, pos) {
    var id = m.k + (age ? '|age' : '|y') + (pos || ''); K.mid = K.mid || {}; if (K.mid[id]) return K.mid[id];
    var by = {}, out = {}, ai = age ? K.mi.age.i : 1;
    K.d.rows.forEach(function (r) { if (!r[2] || r[m.i] == null || r[ai] == null || (pos && K.d.dict.pos[r[K.ci.pos]] !== pos)) return; var x = age ? Math.floor(r[ai]) : r[1]; (by[x] = by[x] || []).push(r[m.i]); });
    Object.keys(by).forEach(function (x) { var a = by[x]; if (a.length < 20) return; a.sort(function (p, q) { return p - q; }); var q = function (f) { var i = (a.length - 1) * f, j = Math.floor(i); return a[j] + ((a[j + 1] == null ? a[j] : a[j + 1]) - a[j]) * (i - j); }; out[x] = [q(0.25), q(0.5), q(0.75)]; });
    return (K.mid[id] = out);
  }
  function seasonTick(l) { var m = /^(\d{4})-(\d{2})$/.exec(l); return m ? m[1].slice(2) + '-' + m[2] : /^\d{4}$/.test(l) ? "'" + l.slice(2) : l; }

  // ---------- pixel drawing ----------
  function R(v) { return Math.round(v); }
  function block(g, x, y, s) { g.fillRect(R(x - s / 2), R(y - s / 2), s, s); }
  function pxLine(g, x0, y0, x1, y1, s, dash) {      // a line as s-sized blocks; dash = [on, off] in blocks
    var dx = x1 - x0, dy = y1 - y0, n = Math.max(1, Math.ceil(Math.max(Math.abs(dx), Math.abs(dy)) / s));
    for (var i = 0; i <= n; i++) { if (dash && i % (dash[0] + dash[1]) >= dash[0]) continue; block(g, x0 + dx * i / n, y0 + dy * i / n, s); }
  }
  function marker(g, x, y, s, hollow, col) {
    var m = s * (s > 3 ? 2.5 : 3); g.fillStyle = col; g.fillRect(R(x - m / 2), R(y - m / 2), m, m);
    if (hollow) { g.fillStyle = C.well; g.fillRect(R(x - m / 2) + s, R(y - m / 2) + s, m - 2 * s, m - 2 * s); }
  }
  function text(g, t, x, y, col, align) { g.fillStyle = col; g.textAlign = align || 'left'; g.fillText(t, R(x), R(y)); g.textAlign = 'left'; }
  function plate(g, t, x, y, col, o) {       // a label on a dark plate; returns its box
    var w = g.measureText(t).width + o.fs * 0.5, h = o.fs * 1.25; g.fillStyle = C.plate; g.fillRect(R(x), R(y - h / 2), R(w), R(h)); text(g, t, x + o.fs * 0.25, y + 1, col); return [x, y - h / 2, w, h];
  }
  function hit(a, b) { return a[0] < b[0] + b[2] && b[0] < a[0] + a[2] && a[1] < b[1] + b[3] && b[1] < a[1] + a[3]; }

  // the frame every chart shares: the dark well, y grid and ticks, the plot box
  function tickW(g, o, Y) { var lw = 0; g.font = o.fs + 'px ' + FONT; Y.t.forEach(function (v) { lw = Math.max(lw, g.measureText(tickFmt(v, Y.m, Y.step)).width); }); return lw; }
  function axes(g, x, y, w, h, o, Y, yl, q) {      // q: lw = the tick column's width (two panels share one), top / right = room kept past the plot box, foot = room under it
    q = q || {}; g.fillStyle = C.well; g.fillRect(x, y, w, h);
    g.textBaseline = 'middle';
    var lw = q.lw || tickW(g, o, Y); g.font = o.fs + 'px ' + FONT;
    var P = { x: R(x + lw + o.fs * 1.1), y: R(y + o.fs * 2.1 + (q.top || 0)), w: 0, h: 0 };
    P.w = R(x + w - o.fs * 0.9 - (q.right || 0)) - P.x; P.h = R(y + h - (q.foot == null ? o.fs * 3.3 : q.foot)) - P.y;
    Y.px = function (v) { var f = (v - Y.lo) / (Y.hi - Y.lo); return P.y + P.h * (Y.m.lo ? f : 1 - f); };
    Y.t.forEach(function (v) {
      var py = R(Y.px(v)); g.fillStyle = v === 0 ? C.zero : C.grid; g.fillRect(P.x, py, P.w, Math.max(1, R(o.s / 2)));
      text(g, tickFmt(v, Y.m, Y.step), P.x - o.fs * 0.5, py + 1, C.lilac, 'right');
    });
    g.fillStyle = C.grid; g.fillRect(P.x, P.y + P.h, P.w, Math.max(1, R(o.s / 2)));
    text(g, yl, x + o.fs * 0.6, y + o.fs * 1.05, C.white);
    return P;
  }
  function empty(g, x, y, w, h, o, t) { g.fillStyle = C.well; g.fillRect(x, y, w, h); g.font = o.fs + 'px ' + FONT; g.textBaseline = 'middle'; text(g, t, x + w / 2, y + h / 2, C.lilac, 'center'); }
  // a card's heading: one big line, one small line, a key of colour swatches; returns the height it took
  function heading(g, x, y, w, o, big, small, key) {
    var hs = o.fs * 2, yy = y + hs * 0.6; g.textBaseline = 'middle';
    g.font = hs + 'px ' + FONT; var bt = big; while (g.measureText(bt).width > w && bt.length > 4) bt = bt.slice(0, -2) + '…'; text(g, bt, x, yy, C.white);
    yy += hs * 0.6 + o.fs * 0.9; g.font = o.fs + 'px ' + FONT;
    if (small) { text(g, small, x, yy, C.lilac); yy += o.fs * 1.5; }
    if (key && key.length) {
      var kx = x;
      key.forEach(function (k) {
        var tw = g.measureText(k[1]).width + o.fs * 2.2; if (kx + tw > x + w && kx > x) { kx = x; yy += o.fs * 1.5; }
        if (k[2] === 'dash') { g.fillStyle = k[0]; for (var i = 0; i < 3; i++) g.fillRect(R(kx + i * o.fs * 0.42), R(yy - o.s), R(o.fs * 0.26), o.s * 2); }
        else if (k[2] === 'band') { g.fillStyle = C.mid; g.fillRect(R(kx), R(yy - o.fs * 0.35), R(o.fs * 1.1), R(o.fs * 0.7)); }
        else if (k[2] === 'line') { g.fillStyle = k[0]; g.fillRect(R(kx), R(yy - o.s), R(o.fs * 1.1), o.s * 2); }
        else { g.fillStyle = k[0]; g.fillRect(R(kx), R(yy - o.fs * 0.35), R(o.fs * 0.7), R(o.fs * 0.7)); }
        text(g, k[1], kx + o.fs * 1.4, yy + 1, C.white); kx += tw + o.fs * 0.8;
      });
      yy += o.fs * 1.5;
    }
    return yy - y;
  }

  // ---------- career chart ----------
  function careerPaint(K, st, g, x, y, w, h, o) {
    var F = K, A = F.mi[st.a], B = st.b ? F.mi[st.b] : null, age = st.by === 'age' && F.mi.age, ai = age ? F.mi.age.i : -1;
    var S = st.players.map(function (pi, k) {
      var pts = F.by[pi].map(function (r) { return { r: r, x: age ? r[ai] : r[1], a: r[A.i], b: B ? r[B.i] : null }; }).filter(function (p) { return p.x != null && (p.a != null || p.b != null); });
      return { pi: pi, col: SER[k % SER.length], pts: pts };
    }).filter(function (s) { return s.pts.length; });
    st.hit = null;
    if (o.head) {
      var names = S.map(function (s) { return F.d.p[s.pi][0]; }), one = names.length === 1;
      var key = (one ? [] : S.map(function (s) { return [s.col, F.d.p[s.pi][0], 'sq']; })).concat(B && B.u === A.u ? [[C.white, A.l, 'line'], [C.white, B.l, 'dash']] : []);      // panels carry their own names
      var hh = heading(g, x, y, w, o, one ? names[0].toUpperCase() : A.l + (B ? ' + ' + B.l : '') + (age ? ' BY AGE' : ' BY SEASON'), one ? A.n + (B ? ' · ' + B.n : '') : '', key);
      y += hh + o.fs * 0.4; h -= hh + o.fs * 0.4;
    }
    if (!S.length) { empty(g, x, y, w, h, o, st.players.length ? 'no ' + A.l + ' on file' : 'pick a player'); return; }
    var same = B && B.u === A.u, two = B && !same && S.some(function (s) { return s.pts.some(function (p) { return p.b != null; }); }), xs = [];
    S.forEach(function (s) { s.pts.forEach(function (p) { xs.push(p.x); }); });
    if (xs.indexOf(st.hov) < 0) st.hov = null;
    var X0 = Math.min.apply(null, xs), X1 = Math.max.apply(null, xs);
    // where a position sets the scale of a metric, players who share one are read against their own position
    var ps = S.map(function (s) { var r = s.pts[s.pts.length - 1].r; return F.d.dict.pos[r[F.ci.pos]] || ''; }), pos = BYPOS[F.sport] && ps[0] && ps.every(function (p) { return p === ps[0]; }) ? ps[0] : '';
    // a panel a unit: two metrics on one scale share the plot, two on different scales are stacked, each on its own axis
    var PN = (two ? [{ m: A, k: ['a'] }, { m: B, k: ['b'] }] : [{ m: A, k: B ? ['b', 'a'] : ['a'] }]), foot = o.fs * (age ? 3.3 : 2.1), ph = (h - foot) / PN.length, lw = 0;
    PN.forEach(function (n) {
      var v = [], mid = middle(F, n.m, age, pos); n.mid = [];
      S.forEach(function (s) { s.pts.forEach(function (p) { n.k.forEach(function (k) { v.push(p[k]); }); }); });
      Object.keys(mid).map(Number).sort(function (p, q) { return p - q; }).forEach(function (x2) { if (x2 >= Math.floor(X0) && x2 <= Math.ceil(X1)) n.mid.push([x2, mid[x2]]); });
      if (n.mid.length < 2 || !v.some(function (z) { return z != null; })) n.mid = [];
      n.mid.forEach(function (z) { v.push(z[1][0], z[1][2]); });
      var r = span(v, 0.08) || [0, 1]; n.Y = tight(nice(r[0], r[1], Math.max(3, Math.min(7, Math.floor(ph / (o.fs * 3))))), r); n.Y.m = n.m; lw = Math.max(lw, tickW(g, o, n.Y));
    });
    g.fillStyle = C.well; g.fillRect(x, y, w, h);
    PN.forEach(function (n, i) { n.P = axes(g, x, y + ph * i, w, ph, o, n.Y, n.m.l + (same ? ' / ' + B.l : ''), { lw: lw, foot: o.fs * 0.8 }); });
    var P = PN[0].P, bot = PN[PN.length - 1].P, yb = bot.y + bot.h;
    // x: seasons are slots (every season from first to last, so a missed year leaves its gap); age is a scale
    var X, slots = [];
    function tickX(v, t) { PN.forEach(function (n) { g.fillStyle = C.grid; g.fillRect(R(X(v)), n.P.y, Math.max(1, R(o.s / 2)), n.P.h); }); text(g, t, X(v), yb + o.fs * 1.1, C.lilac, 'center'); }
    if (age) {
      var lo = Math.floor(X0), hi = Math.ceil(X1); if (hi === lo) hi = lo + 1;
      X = function (v) { return P.x + o.fs + (P.w - 2 * o.fs) * (v - lo) / (hi - lo); };
      var stepA = Math.max(1, Math.ceil((hi - lo) / Math.max(2, Math.floor(P.w / (o.fs * 2.6)))));
      for (var a0 = lo; a0 <= hi; a0 += stepA) tickX(a0, String(a0));
      text(g, 'Age', P.x + P.w, y + h - o.fs * 0.75, C.white, 'right');
    } else {
      slots = F.d.seasons.map(function (s) { return s[0]; }).filter(function (s) { return s >= X0 && s <= X1; });
      var gap = slots.length > 1 ? (P.w - 2 * o.fs) / (slots.length - 1) : 0;
      X = function (v) { var i = slots.indexOf(v); return slots.length > 1 ? P.x + o.fs + gap * i : P.x + P.w / 2; };
      g.font = o.fs + 'px ' + FONT;
      var sw = g.measureText('00-00').width + o.fs * 0.6, every = Math.max(1, Math.ceil(sw / Math.max(1, gap)));
      slots.forEach(function (s, i) { if (!((slots.length - 1 - i) % every)) tickX(s, seasonTick(F.lab[s])); });
    }
    // the middle half of qualified players as a stepped band with its median, behind the lines
    var any = false;
    PN.forEach(function (n) {
      if (!n.mid.length) return; any = true; var st0 = o.s * 2;
      for (var i = 1; i < n.mid.length; i++) {
        var p0 = n.mid[i - 1], p1 = n.mid[i]; if (!age && slots.indexOf(p1[0]) - slots.indexOf(p0[0]) > 1) continue; if (age && p1[0] - p0[0] > 1) continue;
        // an age's group is players from that birthday to the next, so it is set half a year on
        var xa = Math.max(P.x, X(p0[0]) + (age ? (X(1) - X(0)) / 2 : 0)), xb = Math.min(P.x + P.w, X(p1[0]) + (age ? (X(1) - X(0)) / 2 : 0));
        for (var bx = R(xa); bx < xb; bx += st0) {
          var f = Math.min(1, (bx - xa) / Math.max(1, xb - xa)), at = function (j) { return Math.round(n.Y.px(p0[1][j] + (p1[1][j] - p0[1][j]) * f) / o.s) * o.s; }, wd = Math.min(st0, R(xb) - bx);
          var t0 = Math.min(at(0), at(2)), t1 = Math.max(at(0), at(2)); g.fillStyle = C.band; g.fillRect(bx, t0, wd, t1 - t0);
          g.fillStyle = C.mid; g.fillRect(bx, at(1), wd, o.s);
        }
      }
    });
    if (any) { var bl = P.w < 420 ? 'middle half' : 'middle half of qualified ' + (pos ? (POSN[pos] || pos + (/^(OL|DL|EDGE|LS)$/.test(pos) ? '' : 's')) : 'players'); g.font = o.fs + 'px ' + FONT; text(g, bl, x + w - o.fs * 0.6, y + o.fs * 1.05, C.lilac, 'right'); g.fillStyle = C.mid; g.fillRect(R(x + w - o.fs * 1.9 - g.measureText(bl).width), R(y + o.fs * 0.7), R(o.fs * 0.8), R(o.fs * 0.7)); }
    if (st.hov != null && !o.head) PN.forEach(function (n) { g.fillStyle = C.cross; g.fillRect(R(X(st.hov)), n.P.y, 1, n.P.h); });
    PN.forEach(function (n) {
      S.forEach(function (s) {
        n.k.forEach(function (k) {
          var prev = null, dash = k === 'b' && !two ? [2, 2] : null;
          s.pts.forEach(function (p) { if (p[k] == null) return; var q = [X(p.x), n.Y.px(p[k])]; if (prev) { g.fillStyle = s.col; pxLine(g, prev[0], prev[1], q[0], q[1], o.s, dash); } prev = q; });
        });
        s.pts.forEach(function (p) { n.k.forEach(function (k) { if (p[k] == null) return; var on = !o.head && st.hov != null && p.x === st.hov; if (on) { g.fillStyle = C.white; var m = o.s * 5; g.fillRect(R(X(p.x) - m / 2), R(n.Y.px(p[k]) - m / 2), m, m); } marker(g, X(p.x), n.Y.px(p[k]), o.s, k === 'b' && !two, s.col); }); });
      });
    });
    var boxes = [];
    function put(t, tries, col, n) {      // the first spot inside the panel that is clear of every label and point already there
      g.font = o.fs + 'px ' + FONT; var tw = g.measureText(t).width + o.fs * 0.5, th = o.fs * 1.25;
      for (var i = 0; i < tries.length; i++) { var bx = [tries[i][0] - tw * tries[i][2], tries[i][1] - th / 2, tw, th]; if (bx[0] < n.P.x || bx[0] + tw > n.P.x + n.P.w + o.fs * 0.8 || bx[1] < n.P.y - th * 0.7 || bx[1] + th > n.P.y + n.P.h || boxes.some(function (q) { return hit(q, bx); })) continue; boxes.push(bx); plate(g, t, bx[0], tries[i][1], col, o); return; }
    }
    // two to four players: each name beside the last point of his line (more would crowd it, the key names them)
    if (S.length > 1 && S.length < 5) PN.forEach(function (n) {
      boxes = [];
      S.forEach(function (s) { s.pts.forEach(function (p) { n.k.forEach(function (k) { if (p[k] != null) boxes.push([X(p.x) - o.s * 1.5, n.Y.px(p[k]) - o.s * 1.5, o.s * 3, o.s * 3]); }); }); });
      S.forEach(function (s) {
        var kk = n.k[n.k.length - 1], l = s.pts.filter(function (p) { return p[kk] != null; }).pop(); if (!l) return;
        var lx = X(l.x), ly = n.Y.px(l[kk]), d = o.fs * 0.7, u = o.fs * 1.15, nm = F.d.p[s.pi][0].split(' '), sur = nm.length > 1 ? nm.slice(1).join(' ') : nm[0];
        put(sur, [[lx + d, ly, 0], [lx, ly - u, 0.5], [lx, ly + u, 0.5], [lx + o.fs * 0.8, ly - u, 1], [lx + o.fs * 0.8, ly + u, 1], [lx - d, ly - u, 1], [lx - d, ly + u, 1], [lx + o.fs * 0.8, ly - 2 * u, 1], [lx + o.fs * 0.8, ly + 2 * u, 1]], C.white, n);
      });
    });
    // one player on a card: his value at each point, where there is room
    if ((o.head || o.vals) && S.length === 1 && S[0].pts.length <= 22) PN.forEach(function (n) {
      boxes = []; var kk = n.k[n.k.length - 1];
      S[0].pts.forEach(function (p) {
        if (p[kk] == null) return; var yy = n.Y.px(p[kk]), up = n.k.length < 2 || p.b == null || yy <= n.Y.px(p.b), u = o.fs * 1.1;
        put(fmt(p[kk], n.m), up ? [[X(p.x), yy - u, 0.5], [X(p.x), yy + u, 0.5]] : [[X(p.x), yy + u, 0.5], [X(p.x), yy - u, 0.5]], C.white, n);
      });
    });
    st.hit = { P: P, X: X, S: S, slots: slots, age: age, A: A, B: B };
  }
  function careerTip(K, st, mx) {      // the season (or age) nearest the pointer: every player's line there
    var H = st.hit; if (!H) return null; var best = null, F = K;
    H.S.forEach(function (s) { s.pts.forEach(function (p) { var d = Math.abs(H.X(p.x) - mx); if (!best || d < best.d) best = { d: d, x: p.x }; }); });
    if (!best) return null;
    var rows = [];
    H.S.forEach(function (s) {
      var p = null; s.pts.forEach(function (q) { if (H.age ? Math.abs(q.x - best.x) < 0.5 : q.x === best.x) p = p && Math.abs(p.x - best.x) < Math.abs(q.x - best.x) ? p : q; });
      if (!p) return;
      rows.push('<div class="charts__tr"><i style="background:' + s.col + '"></i><b>' + esc(F.d.p[s.pi][0]) + '</b><span>' + esc(F.lab[p.r[1]] + (F.d.dict.tm[p.r[F.ci.tm]] ? ' · ' + F.d.dict.tm[p.r[F.ci.tm]] : '') + (F.mi.age && p.r[F.mi.age.i] != null ? ' · age ' + Math.floor(p.r[F.mi.age.i]) : '')) + '</span><em>' + esc(H.A.l + ' ' + fmt(p.a, H.A) + (H.B ? ' · ' + H.B.l + ' ' + fmt(p.b, H.B) : '')) + '</em></div>');
    });
    return rows.length ? { x: H.X(best.x), at: best.x, html: rows.join('') } : null;
  }

  // ---------- scatter ----------
  function scatterRows(K, st) {
    var F = K, X = F.mi[st.x], Y = F.mi[st.y], ci = F.ci, out = [];
    for (var j = 0; j < F.d.rows.length; j++) {
      var r = F.d.rows[j]; if (r[1] !== st.season || (st.qual && !r[2]) || r[X.i] == null || r[Y.i] == null) continue;
      var ok = true; for (var k in st.f) if (st.f[k] !== '' && F.d.dict[k][r[ci[k]]] !== st.f[k]) { ok = false; break; }
      if (ok) out.push(r);
    }
    return out;
  }
  function posColours(K) {      // a colour a position while the sport has few enough to read; else one colour
    var ps = K.d.dict.pos.filter(function (p) { return p; }); if (ps.length < 2 || ps.length > 5) return null;
    var m = {}; ps.slice().sort().forEach(function (p, i) { m[p] = SER[i]; }); return m;
  }
  function scatterPaint(K, st, g, x, y, w, h, o) {
    var F = K, MX = F.mi[st.x], MY = F.mi[st.y], rows = scatterRows(K, st), pc = st.f.pos ? null : posColours(K), ci = F.ci;
    st.hit = null; st.n = rows.length; st.r = null;
    if (o.head) {
      var sub = [F.lab[st.season], st.qual ? 'qualified' : 'all players'].concat(Object.keys(st.f).map(function (k) { return st.f[k]; }).filter(Boolean)).join(' · ');
      var used = {}; rows.forEach(function (r) { used[F.d.dict.pos[r[ci.pos]]] = 1; });
      var key = pc ? Object.keys(pc).filter(function (p) { return used[p]; }).map(function (p) { return [pc[p], p, 'sq']; }) : [];
      var up = function (l) { return /^[xyzp][A-Z]/.test(l) ? l : l.toUpperCase(); }, hh = heading(g, x, y, w, o, up(MY.l) + ' BY ' + up(MX.l), sub + ' · ' + MY.n + ' against ' + MX.n, key);
      y += hh + o.fs * 0.4; h -= hh + o.fs * 0.4;
    }
    if (rows.length < 2) { empty(g, x, y, w, h, o, 'no players with both numbers'); return; }
    var xv = rows.map(function (r) { return r[MX.i]; }), yv = rows.map(function (r) { return r[MY.i]; });
    var sy = span(yv, 0.06), sx = span(xv, 0.04), Y = tight(nice(sy[0], sy[1], Math.max(3, Math.min(8, Math.floor(h / (o.fs * 3))))), sy); Y.m = MY;
    var edge = o.head || w >= 520 ? o.fs * 2.6 : 0, P = axes(g, x, y, w, h, o, Y, MY.l, { top: edge, right: edge });      // edge = the strips that hold each metric's spread
    var XS = tight(nice(sx[0], sx[1], Math.max(3, Math.min(10, Math.floor(P.w / (o.fs * 4.2))))), sx); XS.m = MX;
    var px = function (v) { return P.x + P.w * (v - XS.lo) / (XS.hi - XS.lo); };
    g.font = o.fs + 'px ' + FONT;
    XS.t.forEach(function (v) { g.fillStyle = v === 0 ? C.zero : C.grid; g.fillRect(R(px(v)), P.y, Math.max(1, R(o.s / 2)), P.h); text(g, tickFmt(v, MX, XS.step), px(v), P.y + P.h + o.fs * 1.1, C.lilac, 'center'); });
    text(g, MX.l, P.x + P.w, y + h - o.fs * 0.75, C.white, 'right');
    // the spread of each metric along the plot's top and right edges
    if (edge) {
      var bw = o.s * 5, nx = Math.max(1, Math.floor(P.w / bw)), ny = Math.max(1, Math.floor(P.h / bw)), hx = [], hy = [], i1, top = edge - o.s * 3;
      xv.forEach(function (v, i) { var a1 = Math.min(nx - 1, Math.floor((px(v) - P.x) / P.w * nx)), b1 = Math.min(ny - 1, Math.floor((Y.px(yv[i]) - P.y) / P.h * ny)); hx[a1] = (hx[a1] || 0) + 1; hy[b1] = (hy[b1] || 0) + 1; });
      var peak = function (a) { return a.reduce(function (p, q) { return Math.max(p, q || 0); }, 1); }, kx = peak(hx), ky = peak(hy), bh; g.fillStyle = C.mid;
      for (i1 = 0; i1 < nx; i1++) if (hx[i1]) { bh = Math.max(o.s, Math.round(top * hx[i1] / kx / o.s) * o.s); g.fillRect(R(P.x + P.w * i1 / nx), P.y - o.s * 2 - bh, bw - o.s, bh); }
      for (i1 = 0; i1 < ny; i1++) if (hy[i1]) { bh = Math.max(o.s, Math.round(top * hy[i1] / ky / o.s) * o.s); g.fillRect(P.x + P.w + o.s * 2, R(P.y + P.h * i1 / ny), bh, bw - o.s); }
    }
    // the least-squares line and r, as the points come out
    var n = rows.length, mx = 0, my = 0; xv.forEach(function (v, i) { mx += v; my += yv[i]; }); mx /= n; my /= n;
    var sxx = 0, syy = 0, sxy = 0; xv.forEach(function (v, i) { sxx += (v - mx) * (v - mx); syy += (yv[i] - my) * (yv[i] - my); sxy += (v - mx) * (yv[i] - my); });
    if (sxx > 0 && syy > 0 && n >= 10) {
      var b = sxy / sxx, a = my - b * mx; st.r = sxy / Math.sqrt(sxx * syy);
      var x0 = XS.lo, x1 = XS.hi, cl = function (v) { return Math.max(Y.lo, Math.min(Y.hi, v)); };
      if (b) { var xa = (Y.lo - a) / b, xb = (Y.hi - a) / b; x0 = Math.max(x0, Math.min(xa, xb)); x1 = Math.min(x1, Math.max(xa, xb)); }
      g.fillStyle = C.lilac; if (x1 > x0) pxLine(g, px(x0), Y.px(cl(a + b * x0)), px(x1), Y.px(cl(a + b * x1)), o.s, [3, 3]);
    }
    var pts = rows.map(function (r) { return { r: r, x: px(r[MX.i]), y: Y.px(r[MY.i]), n: F.d.p[r[0]][0] }; });
    var q = st.q ? fold(st.q) : '', pin = st.pins || {};
    pts.forEach(function (p) { p.on = !!pin[p.r[0]] || (q && fold(p.n).indexOf(q) >= 0); });
    var d = o.s * 3, rg = Math.max(1, R(o.s / 2));      // rg = the dark rim that keeps points on top of each other apart
    pts.forEach(function (p) { if (p.on) return; g.fillStyle = pc ? pc[F.d.dict.pos[p.r[ci.pos]]] || C.lilac : C.teal; var c0 = g.fillStyle; g.globalAlpha = 1; g.fillStyle = C.well; g.fillRect(R(p.x - d / 2) - rg, R(p.y - d / 2) - rg, d + 2 * rg, d + 2 * rg); g.globalAlpha = (q || Object.keys(pin).length) ? 0.4 : 0.95; g.fillStyle = c0; g.fillRect(R(p.x - d / 2), R(p.y - d / 2), d, d); });
    g.globalAlpha = 1;
    pts.forEach(function (p) { if (!p.on) return; g.fillStyle = C.white; g.fillRect(R(p.x - d / 2) - o.s, R(p.y - d / 2) - o.s, d + 2 * o.s, d + 2 * o.s); g.fillStyle = pc ? pc[F.d.dict.pos[p.r[ci.pos]]] || C.lilac : C.teal; g.fillRect(R(p.x - d / 2), R(p.y - d / 2), d, d); });
    if (st.hov != null && !o.head) pts.forEach(function (p) { if (p.r !== st.hov) return; g.fillStyle = C.cross; g.fillRect(P.x, R(p.y), P.w, 1); g.fillRect(R(p.x), P.y, 1, P.h); g.fillStyle = C.white; g.fillRect(R(p.x - d / 2) - o.s, R(p.y - d / 2) - o.s, d + 2 * o.s, d + 2 * o.s); g.fillStyle = pc ? pc[F.d.dict.pos[p.r[ci.pos]]] || C.lilac : C.teal; g.fillRect(R(p.x - d / 2), R(p.y - d / 2), d, d); });
    // names: the picked players first, then the ends of both axes, each only where it overlaps no name already set
    var by = function (f) { return pts.slice().sort(f); }, hiY = MY.lo ? 1 : -1, cand = pts.filter(function (p) { return p.on; });
    var want = o.head ? [8, 3, 3, 3] : P.w < 420 ? [3, 1, 1, 1] : [6, 2, 2, 2];
    cand = cand.concat(by(function (a2, b2) { return hiY * (a2.r[MY.i] - b2.r[MY.i]); }).slice(0, want[0]), by(function (a2, b2) { return -hiY * (a2.r[MY.i] - b2.r[MY.i]); }).slice(0, want[1]),
      by(function (a2, b2) { return b2.r[MX.i] - a2.r[MX.i]; }).slice(0, want[2]), by(function (a2, b2) { return a2.r[MX.i] - b2.r[MX.i]; }).slice(0, want[3]));
    var placed = [], seen = {};
    cand.forEach(function (p) {
      if (seen[p.r[0]]) return; seen[p.r[0]] = 1;
      var t = p.n, tw = g.measureText(t).width + o.fs * 0.5, th = o.fs * 1.25, tries = [[p.x + d, p.y], [p.x - d - tw, p.y], [p.x - tw / 2, p.y - th * 0.85], [p.x - tw / 2, p.y + th * 0.85]];
      var best = null;
      for (var i = 0; i < tries.length; i++) {      // the side where the plate hides the fewest points
        var bx = [tries[i][0], tries[i][1] - th / 2, tw, th];
        if (bx[0] < P.x || bx[0] + tw > P.x + P.w + o.fs * 0.6 || bx[1] < P.y - th / 2 || bx[1] + th > P.y + P.h + th / 2) continue;
        if (placed.some(function (b2) { return hit(b2, bx); })) continue;
        var k = 0; pts.forEach(function (q2) { if (q2 !== p && hit([q2.x - d / 2, q2.y - d / 2, d, d], bx)) k++; });
        if (!best || k < best.k) best = { k: k, bx: bx, y: tries[i][1] };
      }
      if (!best || (best.k > 1 && !p.on)) return;
      placed.push(best.bx); plate(g, t, best.bx[0], best.y, p.on ? C.teal : C.white, o);
    });
    if (st.r != null) text(g, 'r ' + st.r.toFixed(2).replace(/^(-?)0\./, '$1.').replace('-', '−') + ' · n ' + n, x + w - o.fs * 0.6, y + o.fs * 1.05, C.lilac, 'right');
    st.hit = { P: P, pts: pts, MX: MX, MY: MY };
  }
  function scatterNear(st, mx, my, rad) { var H = st.hit, best = null; if (!H) return null; H.pts.forEach(function (p) { var dd = (p.x - mx) * (p.x - mx) + (p.y - my) * (p.y - my); if (dd <= rad * rad && (!best || dd < best.dd)) best = { dd: dd, p: p }; }); return best && best.p; }

  // ---------- the window ----------
  function opts(sel, list, val) { sel.innerHTML = list.map(function (o) { return '<option value="' + esc(o[0]) + '"' + (o[2] ? ' title="' + esc(o[2]) + '"' : '') + '>' + esc(o[1]) + '</option>'; }).join(''); if (val != null) sel.value = val; if (sel.selectedIndex < 0) sel.selectedIndex = 0; }
  function setup(win) {
    if (win.__chartsOn) return; win.__chartsOn = true;
    var sport = win.getAttribute('data-charts'), view = win.getAttribute('data-view'), bar = win.querySelector('form'), box = win.querySelector('.charts__plot'), cv = box.querySelector('canvas'), tip = box.querySelector('.charts__tip');
    var count = win.querySelector('[data-charts-count]'), asof = win.querySelector('[data-charts-asof]'), e = bar.elements, K = null, st = null;
    function size() { var w = Math.floor(box.clientWidth); return w ? [w, Math.round(Math.max(280, Math.min(560, w * (w < 520 ? 0.95 : 0.56))))] : null; }
    function paint() {
      if (!K) return; var z = size(); if (!z) return;
      var dpr = Math.max(1, Math.round(window.devicePixelRatio || 1)); cv.width = z[0] * dpr; cv.height = z[1] * dpr; cv.style.height = z[1] + 'px';
      var g = cv.getContext('2d'); g.setTransform(dpr, 0, 0, dpr, 0, 0); g.imageSmoothingEnabled = false;
      var o = { s: 2, fs: z[0] < 520 ? 12 : 14 };
      (view === 'career' ? careerPaint : scatterPaint)(K, st, g, 0, 0, z[0], z[1], o);
      status();
    }
    function status() {
      if (view === 'career') { var ys = []; st.players.forEach(function (pi) { K.by[pi].forEach(function (r) { ys.push(r[1]); }); }); count.textContent = st.players.length + (st.players.length === 1 ? ' player' : ' players') + (ys.length ? ' · ' + K.lab[Math.min.apply(null, ys)] + ' to ' + K.lab[Math.max.apply(null, ys)] : ''); }
      else count.textContent = (st.n || 0) + ' players' + (st.r != null ? ' · r ' + st.r.toFixed(2) : '');
    }
    function card() {       // what gfx.js buildChart draws: the same painter at card size
      var F = K, name;
      if (view === 'career') name = st.players.map(function (pi) { return F.d.p[pi][0]; }).slice(0, 3).join('-') + '-' + st.a; else name = st.y + '-by-' + st.x + '-' + st.season;
      var ys = []; if (view === 'career') st.players.forEach(function (pi) { F.by[pi].forEach(function (r) { ys.push(r[1]); }); });
      return { paint: function (g, x, y, w, h, o) { var keep = st.hit; (view === 'career' ? careerPaint : scatterPaint)(K, st, g, x, y, w, h, o); st.hit = keep; }, name: sport + '-' + view + '-' + name,
        tab: view === 'career' ? (ys.length ? seasonSpan(F, ys) : '') : F.lab[st.season], stamp: (F.d.asof || '').slice(0, 10) };
    }
    function seasonSpan(F, ys) { var a = F.lab[Math.min.apply(null, ys)], b = F.lab[Math.max.apply(null, ys)]; return a === b ? a : a.slice(0, 4) + '-' + (/-(\d\d)$/.test(b) ? b.slice(0, 2) + b.slice(-2) : b); }
    win.__chart = function () { return K && st ? card() : null; };

    function start(F) {
      K = F; var d = F.d;
      if (asof) asof.textContent = d.asof ? 'updated ' + String(d.asof).slice(0, 10) : '';
      if (d.qual) { var ql = bar.querySelector('[data-charts-qual]'); if (ql) ql.title = d.qual; }
      if (view === 'career') startCareer(); else startScatter();
      bar.hidden = false; paint();
      if (window.ResizeObserver) new ResizeObserver(function () { paint(); }).observe(box);
      window.addEventListener('resize', paint);
    }
    function mlist(pred) { return K.d.m.filter(pred).map(function (m) { return [m.k, m.l, m.n]; }); }

    function startCareer() {
      var d = K.d, car = function (m) { return m.car; };
      st = { a: d.def.career[0], b: d.def.career[1], by: 'season', players: [] };
      opts(e.a, mlist(car), st.a);
      function seconds() { opts(e.b, [['', 'none']].concat(mlist(function (m) { return m.car && m.k !== st.a; })), st.b && st.b !== st.a ? st.b : ''); st.b = e.b.value; }
      seconds();
      if (!K.mi.age || !K.mi.age.car) e.by.closest('label').hidden = true;
      // open on this season's best qualified player by the default metric
      var A = K.mi[st.a], best = null; d.rows.forEach(function (r) { if (r[1] === d.cur && r[2] && r[A.i] != null && (!best || (A.lo ? r[A.i] < best[A.i] : r[A.i] > best[A.i]))) best = r; });
      if (best) st.players = [best[0]];
      var chips = win.querySelector('.charts__chips'), list = win.querySelector('.charts__sug'), cur = -1, found = [];
      function drawChips() {
        chips.innerHTML = st.players.map(function (pi, k) { return '<button type="button" class="charts__chip" data-pi="' + pi + '" title="remove"><i style="background:' + SER[k % SER.length] + '"></i>' + esc(K.d.p[pi][0]) + '<span aria-hidden="true">×</span></button>'; }).join('');
        e.q.placeholder = st.players.length >= MAXP ? 'six players at most' : st.players.length ? 'add a player' : 'player'; e.q.disabled = st.players.length >= MAXP;
      }
      function suggest() {
        var q = fold(e.q.value); found = []; cur = -1;
        if (q.length >= 2) {
          K.who.forEach(function (p) { if (st.players.indexOf(p.i) >= 0) return; var at = p.f.indexOf(q); if (at < 0) return; found.push({ p: p, s: (at === 0 || p.f.charAt(at - 1) === ' ' ? 0 : 1) }); });
          found.sort(function (a, b) { return a.s - b.s || b.p.last - a.p.last || b.p.k - a.p.k || (a.p.f < b.p.f ? -1 : 1); }); found = found.slice(0, 8);
        }
        list.innerHTML = found.map(function (f, i) { var z = f.p.z, tm = z ? K.d.dict.tm[z[K.ci.tm]] : '', ps = z ? K.d.dict.pos[z[K.ci.pos]] : ''; return '<li role="option" data-i="' + i + '"><b>' + esc(f.p.n) + '</b><span>' + esc([tm, ps, z ? K.lab[z[1]] : ''].filter(Boolean).join(' · ')) + '</span></li>'; }).join('');
        list.hidden = !found.length;
      }
      function add(i) { var f = found[i]; if (!f || st.players.length >= MAXP) return; st.players.push(f.p.i); e.q.value = ''; suggest(); drawChips(); paint(); }
      function mark() { [].forEach.call(list.children, function (li, i) { li.classList.toggle('is-on', i === cur); }); }
      e.q.addEventListener('input', suggest);
      e.q.addEventListener('keydown', function (ev) {
        if (ev.key === 'ArrowDown' || ev.key === 'ArrowUp') { if (!found.length) return; ev.preventDefault(); cur = (cur + (ev.key === 'ArrowDown' ? 1 : -1) + found.length) % found.length; mark(); }
        else if (ev.key === 'Enter') { ev.preventDefault(); add(cur < 0 ? 0 : cur); }
        else if (ev.key === 'Escape') { list.hidden = true; }
      });
      list.addEventListener('mousedown', function (ev) { var li = ev.target.closest('li'); if (li) { ev.preventDefault(); add(+li.getAttribute('data-i')); } });
      e.q.addEventListener('blur', function () { setTimeout(function () { list.hidden = true; }, 150); });
      e.q.addEventListener('focus', suggest);
      chips.addEventListener('click', function (ev) { var b = ev.target.closest('[data-pi]'); if (!b) return; st.players = st.players.filter(function (pi) { return pi !== +b.getAttribute('data-pi'); }); drawChips(); paint(); });
      e.a.addEventListener('change', function () { st.a = e.a.value; st.b = K.d.pair[st.a] || (st.b === st.a ? '' : st.b); seconds(); paint(); });
      e.b.addEventListener('change', function () { st.b = e.b.value; paint(); });
      e.by.addEventListener('change', function () { st.by = e.by.value; paint(); });
      bar.addEventListener('reset', function () { setTimeout(function () { st.a = d.def.career[0]; st.b = d.def.career[1]; st.by = 'season'; st.players = best ? [best[0]] : []; e.a.value = st.a; seconds(); e.by.value = 'season'; drawChips(); paint(); }, 0); });
      drawChips();
      function move(ev) {
        var b = cv.getBoundingClientRect(), t = careerTip(K, st, ev.clientX - b.left); if (!t) { tip.hidden = true; return; }
        if (st.hov !== t.at) { st.hov = t.at; paint(); }
        tip.innerHTML = t.html; tip.hidden = false; var tw = tip.offsetWidth; tip.style.left = Math.max(4, Math.min(b.width - tw - 4, t.x + 12 + tw > b.width ? t.x - tw - 12 : t.x + 12)) + 'px'; tip.style.top = '8px';
      }
      cv.addEventListener('pointermove', move); cv.addEventListener('pointerdown', move);
      cv.addEventListener('pointerleave', function (ev) { if (ev.pointerType === 'mouse') { tip.hidden = true; st.hov = null; paint(); } });
    }

    function startScatter() {
      var d = K.d;
      st = { x: d.def.scatter[0], y: d.def.scatter[1], season: d.cur, qual: 1, f: {}, q: '', pins: {} };
      opts(e.season, d.seasons.slice().reverse().map(function (s) { return [s[0], s[1]]; }), st.season);
      function has(m) { var n = 0; for (var j = 0; j < d.rows.length; j++) { var r = d.rows[j]; if (r[1] === st.season && r[m.i] != null && ++n >= 10) return true; } return false; }
      function metrics() {
        var l = mlist(has); if (!K.mi[st.x] || !has(K.mi[st.x])) st.x = (l[0] || [])[0]; if (!K.mi[st.y] || !has(K.mi[st.y]) || st.y === st.x) st.y = ((l.filter(function (m) { return m[0] !== st.x; })[0]) || l[0] || [])[0];
        opts(e.x, l, st.x); opts(e.y, l, st.y);
      }
      var fsel = {}; d.flt.forEach(function (f) { fsel[f[0]] = e['f_' + f[0]]; st.f[f[0]] = ''; });
      function filters() {       // the choices a season holds, each filter listing what the others leave
        d.flt.forEach(function (f) {
          var k = f[0], seen = {}; d.rows.forEach(function (r) { if (r[1] !== st.season || (st.qual && !r[2])) return; for (var o2 in st.f) if (o2 !== k && st.f[o2] !== '' && d.dict[o2][r[K.ci[o2]]] !== st.f[o2]) return; var v = d.dict[k][r[K.ci[k]]]; if (v) seen[v] = 1; });
          var vals = Object.keys(seen).sort(); if (k === 'pos' && window.__arkPosSort) window.__arkPosSort(vals); if (st.f[k] && !seen[st.f[k]]) st.f[k] = '';
          if (fsel[k]) { opts(fsel[k], [['', 'any']].concat(vals.map(function (v) { return [v, v]; })), st.f[k]); fsel[k].closest('label').hidden = vals.length < 2; }
        });
      }
      metrics(); filters();
      var keyBox = win.querySelector('.charts__key');
      function key() { var pc = st.f.pos ? null : posColours(K); if (keyBox) keyBox.innerHTML = pc ? Object.keys(pc).map(function (p) { return '<span><i style="background:' + pc[p] + '"></i>' + esc(p) + '</span>'; }).join('') : ''; }
      key();
      function again() { filters(); key(); paint(); }
      e.x.addEventListener('change', function () { st.x = e.x.value; paint(); });
      e.y.addEventListener('change', function () { st.y = e.y.value; paint(); });
      e.season.addEventListener('change', function () { st.season = +e.season.value; st.pins = {}; metrics(); again(); });
      e.qual.addEventListener('change', function () { st.qual = e.qual.value === '1' ? 1 : 0; again(); });
      d.flt.forEach(function (f) { if (fsel[f[0]]) fsel[f[0]].addEventListener('change', function () { st.f[f[0]] = fsel[f[0]].value; again(); }); });
      e.q.addEventListener('input', function () { st.q = e.q.value.trim().length >= 2 ? e.q.value : ''; paint(); });
      bar.addEventListener('reset', function () { setTimeout(function () { st.x = d.def.scatter[0]; st.y = d.def.scatter[1]; st.season = d.cur; st.qual = 1; st.q = ''; st.pins = {}; for (var k in st.f) st.f[k] = ''; e.season.value = st.season; e.qual.value = '1'; metrics(); again(); }, 0); });
      function show(ev) {
        var b = cv.getBoundingClientRect(), p = scatterNear(st, ev.clientX - b.left, ev.clientY - b.top, ev.pointerType === 'mouse' ? 12 : 22); if ((p ? p.r : null) !== (st.hov || null)) { st.hov = p ? p.r : null; paint(); }
        if (!p) { tip.hidden = true; cv.style.cursor = ''; return null; }
        var H = st.hit, r = p.r, tm = d.dict.tm[r[K.ci.tm]], ps = d.dict.pos[r[K.ci.pos]];
        tip.innerHTML = '<div class="charts__tr"><b>' + esc(p.n) + '</b><span>' + esc([tm, ps].filter(Boolean).join(' · ')) + '</span><em>' + esc(H.MY.l + ' ' + fmt(r[H.MY.i], H.MY) + ' · ' + H.MX.l + ' ' + fmt(r[H.MX.i], H.MX)) + '</em></div>';
        tip.hidden = false; cv.style.cursor = 'pointer'; var tw = tip.offsetWidth, th = tip.offsetHeight;
        tip.style.left = Math.max(4, Math.min(b.width - tw - 4, p.x + 14 + tw > b.width ? p.x - tw - 14 : p.x + 14)) + 'px'; tip.style.top = Math.max(4, Math.min(b.height - th - 4, p.y - th - 10 < 4 ? p.y + 14 : p.y - th - 10)) + 'px';
        return p;
      }
      cv.addEventListener('pointermove', show);
      cv.addEventListener('pointerleave', function (ev) { if (ev.pointerType === 'mouse') { tip.hidden = true; st.hov = null; paint(); } });
      cv.addEventListener('click', function (ev) { var p = show(ev); if (!p) return; if (st.pins[p.r[0]]) delete st.pins[p.r[0]]; else st.pins[p.r[0]] = 1; paint(); });   // a click keeps his name on the chart (and on the card)
    }

    // the file is fetched once the window is on screen (its tab is open), and once for both windows of a sport
    function go() { load(sport, win.getAttribute('data-src')).then(start).catch(function (err) { console.error('charts', err); count.textContent = 'chart data did not load'; }); }
    if (box.clientWidth) go();
    else if (window.ResizeObserver) { var ro = new ResizeObserver(function () { if (box.clientWidth) { ro.disconnect(); go(); } }); ro.observe(box); }
    else go();
  }
  // a player's career for the GFX player card (gfx.js buildPCard): the sport's own first metric, over two seasons or more.
  // Two players of one name are told apart by the team of the newest season, else nobody is drawn.
  window.__arkCareerOf = function (name, team) {
    var win = document.querySelector('.win[data-charts][data-view="career"]'); if (!win) return Promise.resolve(null);
    return load(win.getAttribute('data-charts'), win.getAttribute('data-src')).then(function (K) {
      var f = fold(name), hits = K.who.filter(function (p) { return p.f === f; }), t = fold(team).split(' ')[0], a = K.mi[K.d.def.career[0]], b = K.mi[K.d.def.career[1]];
      if (hits.length > 1) hits = hits.filter(function (p) { return p.z && t && fold(K.d.dict.tm[p.z[K.ci.tm]]) === t; });
      if (hits.length !== 1 || K.by[hits[0].i].filter(function (r) { return r[a.i] != null; }).length < 2) return null;
      return { label: a.l + (b ? ' · ' + b.l : ''), paint: function (g, x, y, w, h, o) { careerPaint(K, { a: a.k, b: b && (b.u === a.u || h > 900) ? b.k : '', by: 'season', players: [hits[0].i] }, g, x, y, w, h, o); } };
    }).catch(function () { return null; });
  };
  function init() { [].forEach.call(document.querySelectorAll('.win[data-charts]'), setup); }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', init); else init();
  document.addEventListener('ark:lazy', init);
})();
