// ARKBOARD heads: one animated pixel scene a page, on the same kit as the ARKLIBRARY scenes (assets/js/libscene.js,
// loaded first). <canvas data-libscene="nfl" height="40"> through winpane's scene="nfl". H is 40, W follows the window;
// phones crop the top 12 rows, so nothing that matters is drawn above row 12. Backdrops that never move go in K.layer.
// t counts frames at 8 a second and every scene loops. A new page = a new S.<name> here.
(function () {
  var K = window.__arkSceneKit; if (!K) return;
  var S = K.S, r = K.r, p = K.p, rnd = K.rnd, disc = K.disc, ring = K.ring, line = K.line, spr = K.spr, num = K.num, beam = K.beam;
  function lerp(a, b, f) { return a + (b - a) * f; }
  function cl(f) { return f < 0 ? 0 : f > 1 ? 1 : f; }
  // how far through the frames a..b of a loop we are, 0 to 1
  function at(k, a, b) { return cl((k - a) / (b - a)); }

  // a figure 12 px tall standing on row y: o.j jersey, o.q legs, o.h head, o.d facing (1 right, -1 left),
  // o.f running frame (null = standing), o.a arms: up | out | down
  function man(cx, y, o) {
    cx = Math.round(cx); y = Math.round(y); var d = o.d || 1, h = o.h || 'w', j = o.j, q = o.q || 'n', f = o.f == null ? -1 : o.f & 3;
    if (f < 0) { r(cx - 2, y - 4, 1, 4, q); r(cx + 1, y - 4, 1, 4, q); r(cx - 2, y - 4, 4, 1, q); }
    else if (f === 0) { r(cx - 2, y - 4, 4, 1, q); p(cx + 2 * d, y - 3, q); p(cx + 3 * d, y - 2, q); p(cx - 3 * d, y - 3, q); p(cx - 4 * d, y - 2, q); p(cx + 3 * d, y - 1, q); }
    else if (f === 2) { r(cx - 2, y - 4, 4, 1, q); p(cx + 2 * d, y - 3, q); p(cx + 2 * d, y - 2, q); p(cx - 2 * d, y - 3, q); p(cx - 3 * d, y - 2, q); p(cx - 4 * d, y - 1, q); p(cx + 2 * d, y - 1, q); }
    else { r(cx - 1, y - 4, 2, 4, q); p(cx - 2 * d, y - 2, q); }
    r(cx - 2, y - 9, 4, 5, j); p(cx - 2 * d - (d < 0 ? 1 : 0), y - 9, j);
    r(cx - 1, y - 12, 3, 3, h); if (o.v) p(cx + (d > 0 ? 2 : -1), y - 11, o.v);
    if (o.n) p(cx, y - 7, o.n);
    if (o.a === 'up') { p(cx - 3, y - 10, h); p(cx - 3, y - 11, h); p(cx - 3, y - 9, j); p(cx + 2, y - 9, j); p(cx + 3, y - 10, h); p(cx + 3, y - 11, h); }
    else if (o.a === 'out') { r(d > 0 ? cx + 2 : cx - 5, y - 8, 3, 1, j); p(cx + (d > 0 ? 5 : -6), y - 8, h); }
    else { p(cx + (d > 0 ? 2 : -3), y - 7, j); p(cx + (d > 0 ? 3 : -4), y - 6, h); }
  }
  // stands full of people between rows a and b, a darker row for each tier; cheap flashes on top each frame
  function crowd(W, a, b, seed, lo) {
    for (var j = a; j < b; j++) for (var i = 0; i < W; i++) {
      if ((j - a) % 3 === 2) { p(i, j, 'k'); continue; }
      var v = rnd(i >> 1, seed + ((j - a) / 3 | 0) * 17);
      p(i, j, v > 0.95 ? (lo ? 'h' : 'm') : v > 0.78 ? (lo ? 'b' : 'h') : v > 0.55 ? 'b' : v > 0.3 ? 'p' : 'n');
    }
  }
  function flashes(W, a, b, t, n) { for (var i = 0; i < n; i++) { if (rnd(i, t >> 1) < 0.3) { var fx = Math.floor(rnd(i + 9, t >> 1) * W), fy = a + Math.floor(rnd(i + 31, t >> 1) * (b - a)); r(fx - 1, fy, 3, 1, 'l'); r(fx, fy - 1, 1, 3, 'l'); p(fx, fy, 'w'); } } }
  function lights(x, top, base) { r(x, top + 4, 1, base - top - 4, 'm'); r(x - 5, top, 11, 5, 'n'); for (var i = 0; i < 4; i++) { r(x - 4 + i * 2 + (i > 1 ? 1 : 0), top + 1, 2, 1, 'w'); r(x - 4 + i * 2 + (i > 1 ? 1 : 0), top + 3, 2, 1, 'l'); } }
  // a board along the touchline with blocks of light sliding through it
  function ribbon(W, y, h, t) { r(0, y, W, h, 'k'); for (var i = -24; i < W + 24; i += 24) { var bx = i + (t % 48) / 2; r(bx, y + 1, 12, h - 2, (i / 24) & 1 ? 'i' : 'q'); r(bx + 14, y + 1, 4, h - 2, 'l'); r(bx + 20, y + 1, 2, h - 2, 'v'); } }

  /* ---- football ---- */
  function gridiron(W, top) {
    var st = Math.max(6, Math.round((W - 44) / 20)), mid = W >> 1, d = K.digit, i, j;       // a line every five yards, goal line to goal line
    r(0, top, W, 40 - top, 'q');
    for (i = -10; i < 10; i++) r(mid + i * st, top, st, 40 - top, i & 1 ? '#1c5450' : 'g');
    r(0, top, W, 1, 'w');
    for (i = -10; i <= 10; i++) {
      var x = mid + i * st; if (st < 14 && i % 2) continue;
      r(x, top, 1, 40 - top, i === -10 || i === 10 ? 'w' : 'm');
      if (i < 10 && st >= 14) for (j = 1; j < 5; j++) { r(x + Math.round(j * st / 5), top + 2, 1, 1, 'm'); r(x + Math.round(j * st / 5), 39, 1, 1, 'm'); }
      var yd = 50 - Math.abs(i) * 5; if (yd > 0 && yd % 10 === 0 && st >= 14) { d(x - 4, top + 3, yd / 10, 'm'); d(x + 2, top + 3, 0, 'm'); }
    }
  }
  function upright(x, y) { r(x, y - 6, 2, 6, 'i'); r(x - 5, y - 7, 12, 1, 'w'); r(x - 5, y - 18, 1, 11, 'w'); r(x + 6, y - 18, 1, 11, 'w'); p(x + 6, y - 19, 't'); }
  function pigskin(x, y, f) { x = Math.round(x); y = Math.round(y); r(x - 2, y, 5, 1, 'w'); r(x - 1, y - 1, 3, 3, 'w'); p(x + (f & 1), y, 'k'); }
  function drive(W, t, a, b) {               // the snap, a throw deep, the catch, and the run in
    var k = t % 150, y = 37, los = Math.round(W * 0.3), deep = Math.round(W * 0.66), end = W - 34, i;
    var snap = 18, rel = 44, land = 74, score = land + Math.max(16, Math.round((end - deep) / 5)), run = t >> 1;
    var qx = los - 24 - 12 * at(k, snap, 34), wx = k < snap ? los - 2 : k < land ? lerp(los - 2, deep, at(k, snap, land)) : lerp(deep, end, at(k, land, score));
    var cx = k < snap ? los + 14 : k < land ? lerp(los + 14, deep - 9, at(k, snap, land)) : lerp(deep - 9, end - 18, at(k, land, score));
    var push = k < snap ? 0 : Math.sin(k * 0.8) > 0 ? 1 : 0;
    for (i = W < 260 ? 1 : 0; i < 3; i++) {
      man(los - 3 - (2 - i) * 5 + push, 32 + i * 3, { j: a, q: 'l', h: a, v: 'k', d: 1, a: k < snap ? '' : 'out' });
      man(los + 9 - (2 - i) * 5 + push, 32 + i * 3, { j: b, q: 'n', h: b, v: 'k', d: -1, a: k < snap ? '' : 'out' });
    }
    man(cx, y - 3, { j: b, q: 'n', h: b, v: 'k', d: k < snap ? -1 : 1, f: k < snap || k >= score ? null : run + 1 });
    man(qx, y - 3, { j: a, q: 'l', h: a, v: 'k', d: 1, f: k > snap && k < 34 ? run : null, a: k > 38 && k < rel + 6 ? 'up' : 'out' });
    var won = k >= score;
    man(wx, y - (won && (k >> 2) & 1 ? 3 : 1), { j: a, q: 'l', h: a, v: 'k', d: 1, f: k < snap || won ? null : run, a: won || (k > land - 8 && k < land + 3) ? 'up' : '' });
    if (k < snap) pigskin(los + 3, 38, 0);
    else if (k < rel) pigskin(qx + 4, y - (k > 38 ? 15 : 10), 0);
    else if (k < land) { var f = at(k, rel, land); pigskin(lerp(qx + 4, wx + 2, f), lerp(y - 15, y - 12, f) - Math.sin(f * Math.PI) * 13, k); }
    else if (!won) pigskin(wx + 3, y - 8, 0);
    else pigskin(wx + 7, y - Math.abs(Math.sin((k - score) * 0.5)) * Math.max(0, 14 - (k - score)), k);
    return won ? k - score : -1;
  }
  function confetti(x, w, k, n) { for (var i = 0; i < n; i++) { var cy = (k * (0.5 + rnd(i, 4)) + rnd(i, 2) * 30) % 34, cx = x + rnd(i, 1) * w + Math.sin(k * 0.3 + i) * 2; r(cx, cy, 1 + (i + k & 1), 1, ['t', 'l', 'w', 'v'][i % 4]); } }

  S.nfl = function (W, H, t) {
    K.layer('nfl', W, H, function () { r(0, 0, W, H, 'k'); crowd(W, 0, 8, 5, true); r(0, 8, W, 3, 'n'); crowd(W, 11, 22, 40); gridiron(W, 25); });
    ribbon(W, 8, 4, t); r(0, 22, W, 3, 'n'); r(0, 22, W, 1, 'm'); flashes(W, 11, 22, t, 5);
    upright(8, 30); upright(W - 12, 30);
    var won = drive(W, t, 't', 'l'); if (won >= 0) confetti(W - 90, 90, won, 26);
  };
  S.cfb = function (W, H, t) {
    K.layer('cfb', W, H, function () {
      r(0, 0, W, 6, 'd'); r(0, 6, W, 6, 'n'); for (var i = 0; i < W; i += 2) { p(i, 5, 'n'); p(i + 1, 6, 'd'); }
      for (i = 0; i < W; i++) { var a = Math.round(4 + 3 * Math.sin(i * 0.035) + 1.5 * Math.sin(i * 0.11)); r(i, 12 - a, 1, a, 'p'); }
      r(0, 11, W, 11, 'k'); crowd(W, 12, 22, 71);
      for (i = 0; i < W; i += 34) { var bx = i + 8; r(bx, 13, 16, 7, 'k'); for (var q = 0; q < 16; q++) for (var j = 0; j < 7; j++) if (((q >> 1) + (j >> 1)) % 2 === 0) p(bx + q, 13 + j, (i / 34) & 1 ? 't' : 'l'); }     // card stunts
      gridiron(W, 25);
    });
    for (var i = 4; i < W; i += 17) { var c = ['t', 'l', 'v'][(i / 17 | 0) % 3], wv = Math.round(Math.sin(t * 0.5 + i)); r(i, 6, 1, 6, 'm'); r(i + 1, 6 + wv, 4, 1, c); r(i + 1, 7 + wv, 3, 1, c); r(i + 1, 8, 2, 1, c); }
    r(0, 22, W, 3, 'n'); r(0, 22, W, 1, 'm');
    for (i = (t >> 2) % 14; i < W; i += 14) { var up = ((t >> 2) + (i / 14 | 0)) & 1; r(i, 19 - up, 3, 3, 'w'); r(i, 22 - up, 3, 2, 'v'); p(i + 1, 18 - up, 't'); }        // the band along the wall
    upright(8, 30); upright(W - 12, 30);
    var won = drive(W, t, 'l', 't'); if (won >= 0) confetti(W - 90, 90, won, 26);
  };

  /* ---- basketball ---- */
  function hoop(x, d, net) { r(d > 0 ? x - 1 : x, 15, 2, 24, 'h'); r(d > 0 ? x : x - 6, 13, 7, 1, 'h'); r(x + 6 * d, 7, 1, 10, 'w'); r(x + 5 * d, 7, 1, 10, 'm'); r(d > 0 ? x + 7 : x - 13, 15, 7, 1, 't'); var s = net ? 1 : 0; for (var j = 0; j < 4; j++) { p(x + (8 + (j >> 1)) * d, 16 + j + s, 'w'); p(x + (12 - (j >> 1)) * d, 16 + j + s, 'w'); p(x + (10 + (j & 1)) * d, 16 + j + s, 'l'); } }
  function ball(x, y, t) { x = Math.round(x); y = Math.round(y); r(x - 2, y - 3, 5, 7, 'k'); r(x - 3, y - 2, 7, 5, 'k'); r(x - 1, y - 2, 3, 5, 's'); r(x - 2, y - 1, 5, 3, 's'); if (t & 2) r(x, y - 2, 1, 5, 'i'); else r(x - 2, y, 5, 1, 'i'); p(x - 1, y - 1, 'w'); }
  function court(W, top) {
    r(0, top, W, 40 - top, 'h'); for (var j = top + 2; j < 40; j += 3) r(0, j, W, 1, 'b'); for (var i = 0; i < W; i += 19) p(i + (i % 7), top + 4, 'm');
    r(0, top, W, 1, 'l'); var c = W >> 1; r(c, top, 1, 40 - top, 'l'); for (i = 0; i < 40; i++) { var th = i * Math.PI / 20; p(c + Math.cos(th) * 15, top + 7 + Math.sin(th) * 4, 'l'); }
    [0, W - 30].forEach(function (x) { r(x, top + 3, 30, 7, 'i'); r(x, top + 3, 30, 1, 'l'); r(x, top + 9, 30, 1, 'l'); r(x ? x : 29, top + 3, 1, 7, 'l'); });
  }
  function fastbreak(W, t, a, b) {           // one end: a dunk; back the other way: a three
    var k = t % 176, back = k >= 88, m = back ? k - 88 : k, d = back ? -1 : 1, us = back ? b : a, them = back ? a : b, y = 38, run = t >> 1;
    function X(f) { return back ? W * (1 - f) : W * f; }
    var rim = back ? 11 : W - 11, i, net = false;
    var spots = [0.2, 0.3, 0.38, 0.12];
    for (i = 0; i < 4; i++) { var mv = at(m, 0, 60) * 0.34, tx = X(spots[i] + 0.12 + mv + (i === 1 ? 0.05 : 0)); man(tx, y - 5 + i * 2, { j: i & 1 ? us : them, q: i & 1 ? us : them, h: 'w', d: i & 1 ? d : m < 58 ? d : -d, f: m < 60 ? run + i : null, a: m >= 60 && !(i & 1) ? 'up' : '' }); }
    var bx, by;
    if (!back) {
      var hx = lerp(X(0.08), rim - 14, at(m, 0, 56)), jump = m > 52 && m < 68 ? Math.sin(at(m, 52, 68) * Math.PI) * 13 : 0;
      if (m >= 56) hx = lerp(rim - 14, rim - 5, at(m, 56, 62));
      bx = m < 52 ? hx + 5 : hx + 3; by = m < 52 ? y - 2 - Math.abs(Math.cos(m * 0.8)) * 7 : m < 62 ? y - 13 - jump : Math.min(y - 1, 17 + (m - 62) * 3);
      if (m >= 62) bx = rim; net = m >= 62 && m < 68;
      man(hx, y - jump, { j: us, q: us, h: 'w', d: 1, n: 'k', f: m < 52 ? run : null, a: m > 50 && m < 70 ? 'up' : '' });
    } else {
      var sx = lerp(X(0.08), X(0.7), at(m, 0, 40)), hop = m > 40 && m < 50 ? Math.sin(at(m, 40, 50) * Math.PI) * 4 : 0;
      man(sx, y - hop, { j: us, q: us, h: 'w', d: -1, n: 'k', f: m < 40 ? run : null, a: m >= 40 && m < 72 ? 'up' : '' });
      if (m < 40) { bx = sx - 5; by = y - 2 - Math.abs(Math.cos(m * 0.8)) * 7; }
      else if (m < 46) { bx = sx - 1; by = y - 14 - hop; }
      else if (m < 66) { var f = at(m, 46, 66); bx = lerp(sx - 1, rim, f); by = lerp(y - 18, 15, f) - Math.sin(f * Math.PI) * 11; }
      else { bx = rim; by = Math.min(y - 1, 15 + (m - 66) * 3); net = m < 72; }
    }
    hoop(1, 1, back && net); hoop(W - 2, -1, !back && net); ball(bx, by, t); return net;
  }
  S.nba = function (W, H, t) {
    K.layer('nba', W, H, function () { r(0, 0, W, H, 'k'); crowd(W, 0, 24, 11); for (var i = 0; i < W; i += 2) { p(i, 0, 'k'); p(i + 1, 1, 'k'); p(i, 2, 'k'); } court(W, 28); });
    flashes(W, 2, 23, t, 6); ribbon(W, 24, 4, t);
    var c = W >> 1; r(c - 19, 0, 38, 15, 'n'); r(c - 18, 0, 36, 14, 'k'); r(c - 19, 14, 38, 1, 'm'); r(c - 6, 0, 1, 14, 'n'); r(c + 6, 0, 1, 14, 'n');
    var made = Math.floor(t / 88) % 8; num(c - 16, 3, 88 + (made + 1 >> 1) * 2, 2, 't'); num(c + 9, 3, 86 + (made >> 1) * 3, 2, 'l'); num(c - 3, 3, 23 - Math.floor((t % 88) / 8) * 2, 2, 'w'); r(c - 16, 10, 7, 1, 't'); r(c + 9, 10, 7, 1, 'l');
    fastbreak(W, t, 't', 'l');
  };
  S.cbb = function (W, H, t) {
    K.layer('cbb', W, H, function () {
      r(0, 0, W, H, 'k'); r(0, 0, W, 12, 'd'); for (var i = -10; i < W; i += 22) { line(i, 0, i + 11, 8, 'p'); line(i + 11, 8, i + 22, 0, 'p'); } r(0, 8, W, 1, 'h');
      for (i = 6; i < W; i += 26) { var c = (i / 26 | 0) % 3; r(i, 9, 9, 7, c === 0 ? 'i' : c === 1 ? 'q' : 'h'); r(i, 9, 9, 1, 'l'); r(i + 2, 11, 5, 1, 'w'); r(i + 3, 13, 3, 1, 'l'); p(i + 4, 16, c === 0 ? 'i' : c === 1 ? 'q' : 'h'); }     // banners
      court(W, 28);
    });
    for (var i = 1; i < W; i += 6) {                     // the student section, on its feet
      for (var j = 0; j < 2; j++) { var id = i * 3 + j * 57, up = Math.sin(t * 0.8 + rnd(id) * 6) > 0 ? 1 : 0, yy = 19 + j * 4 - up, col = ['v', 'i', 'h', 'q'][Math.floor(rnd(id, 2) * 4)], xx = i + j * 3; r(xx, yy + 3, 4, 28 - yy - 3, col); r(xx + 1, yy, 2, 3, 'l'); if (rnd(id, 4) < 0.4) { r(xx - 1, yy - 1 - up, 1, 4, 'l'); r(xx - 2, yy - 3 - up, 2, 2, (id & 1) ? 't' : 'w'); } }
    }
    r(0, 26, W, 2, 'k'); fastbreak(W, t, 'l', 't');
  };

  /* ---- hockey ---- */
  function skater(x, y, o) { man(x, y, { j: o.j, q: 'n', h: o.h || o.j, v: 'w', d: o.d, f: o.f == null ? null : (o.f >> 1) & 1 ? 0 : 2 }); var d = o.d; line(x + 2 * d, y - 7, x + 6 * d, y - 1, 'k'); r(Math.round(d > 0 ? x + 6 : x - 8), Math.round(y - 1), 3, 1, 'k'); r(Math.round(x) - 3, Math.round(y), 6, 1, 'm'); }
  function net(x, d, lit) { r(d > 0 ? x : x - 7, 26, 8, 1, 'v'); r(x + (d > 0 ? 7 : -7), 26, 1, 10, 'v'); for (var j = 27; j < 36; j++) for (var i = 0; i < 7; i++) if ((i + j) % 2) p(x + i * d, j, 'm'); r(d > 0 ? x : x - 7, 35, 8, 1, 'v'); if (lit) { r(x + 2 * d - 1, 20, 3, 3, 't'); p(x + 2 * d - 3, 21, 'w'); p(x + 2 * d + 3, 21, 'w'); p(x + 2 * d, 18, 'w'); } else r(x + 2 * d - 1, 21, 3, 2, 'h'); }
  function rush(W, t, a, b) {                 // three passes up the ice and a shot, then the same the other way
    var k = t % 160, back = k >= 80, m = back ? k - 80 : k, d = back ? -1 : 1, us = back ? b : a, them = back ? a : b, goal = m >= 60 && m < 76;
    function X(f) { return back ? W * (1 - f) : W * f; }
    var gl = 20, adv = at(m, 0, 54) * 0.5;
    var A = [X(0.12 + adv), 32], B = [X(0.2 + adv), 39], D = [X(0.3 + adv * 0.92), 35];
    net(gl - 9, -1, false); net(W - gl + 9, 1, false); if (goal) net(back ? gl - 9 : W - gl + 9, -d * -1, true);
    [[gl + 3, 1, a], [W - gl - 3, -1, b]].forEach(function (g) { var beat = goal && (g[1] === 1) === back; man(g[0], 36, { j: g[2], q: 'n', h: g[2], v: 'w', d: g[1], a: beat ? 'up' : 'out' }); r(g[0] - 3, 32, 2, 4, 'n'); r(g[0] + 1, 32, 2, 4, 'n'); });
    skater(D[0], D[1], { j: them, d: m < 50 ? d : -d, f: m < 54 ? t : null });
    skater(A[0], A[1], { j: us, d: d, f: m < 54 ? t + 2 : null }); skater(B[0], B[1], { j: us, d: d, f: m < 54 ? t : null });
    if (goal) { man(A[0], A[1] - ((m >> 1) & 1), { j: us, q: 'n', h: us, v: 'w', d: d, a: 'up' }); }
    var P1 = [A[0] + 7 * d, A[1] - 1], P2 = [B[0] + 7 * d, B[1] - 1], g = [back ? gl - 13 : W - gl + 13, 34], q;
    if (m < 14) q = P1; else if (m < 22) q = [lerp(P1[0], P2[0], at(m, 14, 22)), lerp(P1[1], P2[1], at(m, 14, 22))]; else if (m < 36) q = P2;
    else if (m < 44) q = [lerp(P2[0], P1[0], at(m, 36, 44)), lerp(P2[1], P1[1], at(m, 36, 44))]; else if (m < 54) q = P1; else q = [lerp(P1[0], g[0], at(m, 54, 60)), lerp(P1[1], g[1], at(m, 54, 60)) - Math.sin(at(m, 54, 60) * Math.PI) * 4];
    r(q[0] - 1, q[1], 3, 2, 'k'); if (m >= 54 && m < 60) r(q[0] - 9 * d, q[1], 5, 1, 'v'); return goal;
  }
  S.nhl = function (W, H, t) {
    K.layer('nhl', W, H, function () {
      r(0, 0, W, H, 'k'); crowd(W, 0, 21, 23);
      r(0, 21, W, 6, 'l'); r(0, 21, W, 1, 'w'); r(0, 26, W, 1, 'v'); for (var i = 4; i < W; i += 40) { r(i, 22, 22, 3, 'i'); r(i + 2, 23, 5, 1, 't'); r(i + 9, 23, 10, 1, 'w'); }
      r(0, 27, W, 13, 'l'); for (i = 0; i < W * 0.6; i++) { var sx = rnd(i, 8) * W, sy = 28 + rnd(i, 9) * 11; r(sx, sy, 2 + rnd(i, 10) * 5, 1, 'w'); }
      var c = W >> 1; r(c - 1, 27, 2, 13, 'v'); r(Math.round(W * 0.34), 27, 3, 13, 'i'); r(Math.round(W * 0.66), 27, 3, 13, 'i'); r(20, 27, 1, 13, 'v'); r(W - 21, 27, 1, 13, 'v');
      for (i = 0; i < 44; i++) { var th = i * Math.PI / 22; p(c + Math.cos(th) * 14, 33 + Math.sin(th) * 5, 'i'); } r(c - 1, 32, 3, 2, 'i');
      for (i = 18; i < W; i += 36) r(i, 13, 1, 8, 'm'); r(0, 13, W, 1, 'h');
    });
    flashes(W, 1, 12, t, 5); for (var i = 0; i < W; i += 90) line(i + 8, 20, i + 14, 14, 'h');
    rush(W, t, 'i', 'q');
  };
  S.hockey = function (W, H, t) {            // a pond at night
    var mx = Math.round(W * 0.78);
    K.layer('hockey', W, H, function () {
      r(0, 0, W, 14, 'k'); r(0, 14, W, 12, 'd'); for (var i = 0; i < W; i += 2) { p(i, 13, 'd'); p(i + 1, 14, 'k'); }
      disc(mx, 8, 5, 'l'); disc(mx + 2, 7, 4, 'w'); p(mx - 2, 9, 'm'); p(mx + 1, 6, 'l');
      for (i = 0; i < W; i++) { var a = Math.round(6 + 4 * Math.sin(i * 0.03 + 1) + 2 * Math.sin(i * 0.09)); r(i, 26 - a, 1, a, 'n'); if (a > 8) p(i, 26 - a, 'm'); }
      for (i = -4; i < W; i += 11) { var h = 9 + Math.floor(rnd(i, 3) * 8), px = i + Math.floor(rnd(i, 5) * 5); for (var j = 0; j < h; j++) { var w = Math.floor((j % 5) * 0.9 + j * 0.22); r(px - w, 26 - h + j, 2 * w + 1, 1, j % 5 === 4 ? 'p' : 'g'); if (j % 5 === 0) p(px, 26 - h + j, 'w'); if (j % 5 === 3) p(px - w, 26 - h + j, 'l'); } }
      r(0, 25, W, 2, 'w'); for (i = 0; i < W; i += 7) r(i, 24, 4, 1, 'w');
      r(0, 27, W, 13, 's'); r(0, 27, W, 1, 'm'); for (i = 0; i < W * 0.6; i++) r(rnd(i, 8) * W, 28 + rnd(i, 9) * 11, 2 + rnd(i, 10) * 6, 1, rnd(i, 1) < 0.5 ? 'w' : 'l');
    });
    K.stars(W, 12, Math.round(W / 14), t);
    for (var i = 30; i < W; i += 60) { r(i, 12, 1, 14, 'h'); var on = (t + i) % 70 > 2; r(i - 1, 11, 3, 2, on ? 'w' : 'm'); var sagx; for (var j = 4; j < 60; j += 6) { sagx = Math.round(5 * Math.sin(j / 60 * Math.PI)); p(i + j, 12 + sagx, ((j / 6 | 0) + (t >> 3)) % 3 ? 'l' : 't'); } }
    rush(W, t, 'i', 'g');
    for (i = 0; i < W / 7; i++) p((rnd(i, 1) * W + Math.sin(t * 0.08 + i) * 5 + W) % W, (rnd(i, 2) * 40 + t * (0.3 + rnd(i, 3) * 0.4)) % 40, 'w');
  };

  /* ---- soccer ---- */
  function pitch(W, top) {
    for (var i = -1; i < W / 26 + 1; i++) r(i * 26, top, 26, 40 - top, i & 1 ? '#1c5450' : 'g');
    var c = W >> 1; r(0, top, W, 1, 'l'); r(c, top, 1, 40 - top, 'l'); for (i = 0; i < 48; i++) { var th = i * Math.PI / 24; p(c + Math.cos(th) * 18, top + 7 + Math.sin(th) * 5, 'l'); }
    [[0, 34], [W - 34, 34]].forEach(function (b, k) { r(b[0], top + 2, 34, 1, 'l'); r(b[0], 38, 34, 1, 'l'); r(k ? b[0] : 33, top + 2, 1, 37 - top, 'l'); });
  }
  function goalnet(x, d, k) { for (var j = 0; j < 12; j++) for (var i = 0; i < 9 - (j < 3 ? 3 - j : 0); i++) if ((i + j) % 3 === 0 || (i - j + 12) % 3 === 0) p(x + (i + (k && j > 3 && j < 9 ? 1 : 0)) * d, 24 + j, 'h'); r(x, 23, 1, 14, 'w'); r(d > 0 ? x : x - 6, 23, 7, 1, 'w'); r(x + 8 * d, 27, 1, 10, 'm'); }
  function move(W, t, a, b) {                // four passes and a finish, one end then the other
    var k = t % 184, back = k >= 92, m = back ? k - 92 : k, d = back ? -1 : 1, us = back ? b : a, them = back ? a : b;
    function X(f) { return back ? W * (1 - f) : W * f; }
    var run = t >> 1, g = at(m, 0, 66) * 0.2, i, P = [[0.16, 32], [0.32, 38], [0.46, 31], [0.62, 37]].map(function (q) { return [X(q[0] + g), q[1]]; });
    var foe = [[0.27, 36], [0.42, 33], [0.72, 32], [0.8, 38]];
    var won = m >= 74; goalnet(9, -1, back && won && m < 80); goalnet(W - 10, 1, !back && won && m < 80);
    man(back ? W - 15 : 15, 36, { j: 'v', q: 'k', h: 'w', d: d, a: '' });
    man(back ? 15 : W - 15, 36 - (m > 70 && m < 78 ? 4 : 0), { j: 'v', q: 'k', h: 'w', d: -d, a: m > 68 ? 'up' : 'out' });
    foe.forEach(function (q, i) { man(X(q[0] + g * 0.55), q[1], { j: them, q: 'n', h: 'w', d: i > 1 ? -d : d, f: m < 66 ? run + i : null }); });
    P.forEach(function (q, i) { man(q[0], q[1] - (won && i === 3 ? (m >> 1) & 1 : 0), { j: us, q: 'k', h: 'w', d: d, f: m < 66 ? run + i : null, a: won && i > 1 ? 'up' : '' }); });
    var seg = [[0, 14, 0, 0], [14, 22, 0, 1], [22, 32, 1, 1], [32, 40, 1, 2], [40, 48, 2, 2], [48, 56, 2, 3], [56, 66, 3, 3]], bx, by, lift = 0;
    for (i = 0; i < seg.length; i++) if (m >= seg[i][0] && m < seg[i][1]) { var f = at(m, seg[i][0], seg[i][1]), u = P[seg[i][2]], v = P[seg[i][3]]; bx = lerp(u[0], v[0], f) + 5 * d; by = lerp(u[1], v[1], f) - 1; if (u !== v) lift = Math.sin(f * Math.PI) * (i === 3 ? 7 : 2); }
    if (m >= 66) { var s = at(m, 66, 74), gx = back ? 4 : W - 5; bx = lerp(P[3][0] + 5 * d, gx, s); by = lerp(P[3][1] - 1, 29, s); if (m > 76) by = Math.min(36, 29 + (m - 76) * 2); }
    by -= lift; r(bx - 1, by - 1, 3, 3, 'w'); p(bx, by, 'k'); p(bx - 1 + (t & 1) * 2, by - 1, 'm');
    return won ? m - 74 : -1;
  }
  S.soccer = function (W, H, t) {
    K.layer('soccer', W, H, function () { r(0, 0, W, H, 'k'); crowd(W, 3, 21, 61); r(0, 0, W, 3, 'n'); r(0, 2, W, 1, 'h'); for (var i = 0; i < W; i += 12) line(i, 0, i + 6, 2, 'h'); pitch(W, 25); });
    for (var i = 22; i < W; i += 70) { var wv = Math.round(Math.sin(t * 0.35 + i)), c = (i / 70 | 0) % 2 ? 't' : 'l'; r(i, 8, 1, 10, 'm'); for (var q = 0; q < 10; q++) { var s = Math.round(Math.sin(t * 0.4 + q * 0.7 + i)); r(i + 1 + q, 8 + s, 1, 6, q > 2 && q < 6 ? 'w' : c); } }
    flashes(W, 4, 20, t, 4); ribbon(W, 21, 4, t); move(W, t, 't', 'l');
  };
  S.soccerp = function (W, H, t) {           // the town ground
    K.layer('soccerp', W, H, function () {
      r(0, 0, W, 9, 'n'); r(0, 9, W, 16, 'p'); for (var i = 0; i < W; i += 2) { p(i, 8, 'p'); p(i + 1, 9, 'n'); }
      disc(Math.round(W * 0.2), 9, 5, 'l'); disc(Math.round(W * 0.2), 9, 3, 'w');
      for (i = 0; i < W; i++) { var a = Math.round(8 + 4 * Math.sin(i * 0.025) + 2 * Math.sin(i * 0.07 + 2)); r(i, 24 - a, 1, a, 'b'); }
      var bx = 2, k = 0; while (bx < W) {                  // terraces of houses, a church now and then
        var w = 10 + Math.floor(rnd(k, 1) * 6), h = 7 + Math.floor(rnd(k, 2) * 4), c = ['h', 'm', 'i'][k % 3];
        if (k % 9 === 4) { r(bx + 3, 9, 5, 15, 'h'); for (var j = 0; j < 6; j++) r(bx + 5 - (j >> 1), 3 + j, 2 * (j >> 1) + 1, 1, 'm'); r(bx + 5, 12, 1, 3, 't'); r(bx + 8, 15, 9, 9, 'h'); w = 18; }
        else { r(bx, 24 - h, w, h, c); for (j = 0; j < 4; j++) r(bx + j, 23 - h - j, w - 2 * j, 1, 'n'); r(bx + 2, 26 - h, 2, 2, k % 2 ? 't' : 'w'); r(bx + w - 4, 26 - h, 2, 2, k % 3 ? 'w' : 'd'); r(bx + w - 3, 18 - h, 2, 3, 'n'); }
        bx += w + 1 + Math.floor(rnd(k, 4) * 5); k++;
      }
      r(0, 23, W, 2, 'k'); for (i = 0; i < W; i += 3) p(i, 22, 'm'); r(0, 21, W, 1, 'm'); pitch(W, 25);
    });
    for (var i = 0; i < 4; i++) { var cx = ((i * 190 + t * 0.4) % (W + 40)) - 20; r(cx, 3 + i * 2 % 5, 14, 2, 'h'); r(cx + 3, 2 + i * 2 % 5, 7, 1, 'h'); }
    var sm = Math.round(W * 0.5); for (i = 0; i < 4; i++) p(sm + Math.sin(t * 0.1 + i) * 2, 9 - ((t * 0.4 + i * 3) % 10), 'm');
    for (i = 10; i < W; i += 23) { var up = Math.sin(t * 0.5 + i * 2) > 0.5 ? 1 : 0; r(i, 19 - up, 2, 2, 'w'); r(i - 1, 21 - up, 4, 3, ['t', 'l', 'v'][i % 3]); }
    move(W, t, 'l', 't');
  };

  /* ---- tennis ---- */
  function rally(W, t, pal) {
    var c = W >> 1, k = t % 24, far = Math.floor(t / 24) % 2, f = k / 24, L = Math.max(16, c - 150), R = Math.min(W - 16, c + 150);
    var lx = L + Math.sin(t * 0.13) * 5, rx = R + Math.cos(t * 0.11) * 5, bx = far ? lerp(rx - 6, lx + 6, f) : lerp(lx + 6, rx - 6, f);
    var by = f < 0.66 ? 30 - Math.sin(f / 0.66 * Math.PI * 0.82 + 0.3) * 13 : 38 - Math.abs(Math.sin((f - 0.66) / 0.34 * Math.PI * 0.8)) * 9;
    r(c - 1, 24, 2, 15, 'w'); for (var j = 27; j < 39; j++) for (var i = -4; i < 5; i++) if (i && (i + j) % 2) p(c + i, j, 'k');
    [[lx, 1, 't', far ? k > 20 : k < 4, 0], [rx, -1, 'l', far ? k < 4 : k > 20, 1]].forEach(function (q) {
      var go = (t >> 1) + q[4]; man(q[0], 38, { j: q[2], q: 'n', h: 'w', d: q[1], f: q[3] ? null : go, v: 'k' });
      var ax = q[0] + (q[3] ? 5 : 4) * q[1], ay = q[3] ? 28 : 33; line(q[0] + 2 * q[1], 30, ax, ay, 'm'); ring(Math.round(ax + 2 * q[1]), ay - 2, 2, 'w'); p(ax + 2 * q[1], ay - 2, 'h');
    });
    if (by > 35) r(bx - 1, 39, 3, 1, 'k'); r(bx - 1, by - 1, 3, 3, 't'); p(bx, by - 1, 'w'); if (k > 1 && k < 15) p(bx - (far ? -4 : 4), by + 1, 'q');
  }
  S.tennis = function (W, H, t) {
    var c = W >> 1, look = (Math.floor(t / 24) % 2) ? -1 : 1, hx = lerp(-1, 1, (t % 24) / 24) * look;
    K.layer('tennis', W, H, function () {
      r(0, 0, W, H, 'k'); r(0, 24, W, 5, 'n'); r(0, 24, W, 1, 'm'); r(0, 29, W, 11, 'i'); r(Math.max(0, c - 130), 30, Math.min(W, 260), 10, 'v'); r(Math.max(0, c - 130), 30, Math.min(W, 260), 1, 'w'); r(Math.max(0, c - 130), 39, Math.min(W, 260), 1, 'w');
      [c - 130, c + 129, c - 66, c + 65].forEach(function (q) { if (q > 0 && q < W) r(q, 30, 1, 10, 'w'); });
      for (var i = 10; i < W; i += 48) { r(i, 26, 14, 2, 'q'); r(i + 3, 26, 8, 1, 't'); }
    });
    for (var j = 0; j < 4; j++) for (var i = 0; i < W; i += 5) {      // heads that follow the ball
      var id = i * 5 + j * 91; if (rnd(id) < 0.12) continue; var x = i + (j & 1) * 2, y = 2 + j * 6, s = x < c ? 1 : -1, tn = Math.abs(hx) < 0.35 ? 0 : hx > 0 ? 1 : -1;
      r(x, y + 3, 4, 3, ['i', 'h', 'p', 'q', 'v'][Math.floor(rnd(id, 3) * 5)]); r(x + 1, y, 2, 3, rnd(id, 4) < 0.5 ? 'l' : 'm'); r(x + 1, y, 2, 1, rnd(id, 5) < 0.3 ? 'w' : 'n'); if (tn) p(x + (tn > 0 ? 2 : 1), y + 1, 'k');
    }
    r(c - 16, 0, 33, 11, 'n'); r(c - 15, 0, 31, 10, 'k'); var g = Math.floor(t / 192) % 5; num(c - 12, 2, [15, 30, 30, 40, 40][g], 2, 't'); num(c + 5, 2, [0, 0, 15, 15, 30][g], 2, 'l'); r(c - 12, 8, 7, 1, 't');
    rally(W, t);
  };
  S.tennisp = function (W, H, t) {
    var c = W >> 1;
    K.layer('tennisp', W, H, function () {
      r(0, 0, W, 10, 'i'); r(0, 10, W, 9, 'v'); r(0, 19, W, 10, 'm'); for (var i = 0; i < W; i += 2) { p(i, 9, 'v'); p(i + 1, 10, 'i'); p(i, 18, 'm'); p(i + 1, 19, 'v'); }
      disc(Math.round(W * 0.7), 19, 8, 'l'); disc(Math.round(W * 0.7), 19, 6, 'w');
      for (i = 0; i < W; i++) { var a = Math.round(4 + 2 * Math.sin(i * 0.04) + Math.sin(i * 0.13)); r(i, 29 - a, 1, a, 'h'); }
      r(0, 29, W, 11, 'g'); r(Math.max(0, c - 130), 30, Math.min(W, 260), 10, 'q'); r(Math.max(0, c - 130), 30, Math.min(W, 260), 1, 'w'); r(Math.max(0, c - 130), 39, Math.min(W, 260), 1, 'w');
      [c - 130, c + 129, c - 66, c + 65].forEach(function (q) { if (q > 0 && q < W) r(q, 30, 1, 10, 'w'); });
      for (i = 0; i < W; i += 16) r(i, 15, 1, 14, 'n'); r(0, 15, W, 1, 'n'); for (var j = 17; j < 29; j += 2) for (i = (j >> 1) & 1 ? 0 : 2; i < W; i += 4) p(i, j, 'h');
    });
    for (var i = 18; i < W; i += 62) {                    // palms in the wind
      var sw = Math.round(Math.sin(t * 0.12 + i) * 1.4); line(i, 29, i + 2 + sw, 9, 'n'); line(i + 1, 29, i + 3 + sw, 9, 'n'); var hx = i + 3 + sw;
      [[-9, 3], [-7, -2], [-2, -4], [4, -4], [8, -1], [10, 4]].forEach(function (q, n) { var tip = Math.round(Math.sin(t * 0.2 + n + i)); line(hx, 8, hx + q[0] * 0.6, 8 + q[1] - 1, 'g'); line(hx + q[0] * 0.6, 8 + q[1] - 1, hx + q[0], 9 + q[1] + 1 + tip, 'q'); }); r(hx - 1, 9, 3, 2, 'p');
    }
    for (i = 0; i < 3; i++) { var bx = (i * 83 + t * 0.8) % (W + 20) - 10, fl = (t + i * 3) >> 1 & 1; p(bx, 5 + i * 2, 'n'); p(bx - 1, 5 + i * 2 - fl, 'n'); p(bx + 1, 5 + i * 2 - fl, 'n'); }
    rally(W, t);
  };

  /* ---- counter-strike: one round on a desert site, the plant, the hold, the defuse ---- */
  function soldier(x, y, o) { man(x, y, { j: o.j, q: o.q, h: o.h, d: o.d, f: o.f, a: 'out', v: o.v }); var d = o.d; r(d > 0 ? x + 2 : x - 9, y - 8, 7, 1, 'k'); r(d > 0 ? x + 4 : x - 5, y - 7, 1, 2, 'k'); if (o.fire) { r(d > 0 ? x + 9 : x - 11, y - 9, 2, 3, 'w'); r(d > 0 ? x + 11 : x - 13, y - 8, 2, 1, 't'); } }
  S.cs = function (W, H, t) {
    var k = t % 200, site = Math.round(W * 0.52), i, j;
    K.layer('cs', W, H, function () {
      r(0, 0, W, 10, 'n'); r(0, 10, W, 14, 'p'); for (i = 0; i < W; i += 2) { p(i, 9, 'p'); p(i + 1, 10, 'n'); }
      disc(Math.round(W * 0.86), 7, 4, 'w');
      var bx = -4, n = 0; while (bx < W) {                // walls, domes, arches
        var w = 20 + Math.floor(rnd(n, 1) * 22), h = 13 + Math.floor(rnd(n, 2) * 12), c = n % 2 ? 'h' : 'm';
        r(bx, 32 - h, w, h, c); r(bx, 32 - h, w, 1, 'l'); r(bx + w - 1, 32 - h, 1, h, 'b'); for (i = bx; i < bx + w; i += 4) r(i, 30 - h, 2, 2, c);
        if (n % 4 === 1) { disc(bx + (w >> 1), 30 - h, 5, 'v'); r(bx + (w >> 1), 22 - h, 1, 3, 'l'); }
        for (j = 0; j < w * 0.5; j++) p(bx + rnd(j, n) * w, 34 - h + rnd(j, n + 7) * (h - 4), n % 2 ? 'b' : 'h');
        var ax = bx + (w >> 1) - 3; if (n % 3 === 0) { r(ax, 22, 8, 10, 'd'); r(ax + 1, 21, 6, 1, 'd'); r(ax + 2, 20, 4, 1, 'd'); } else { r(ax, 36 - h, 3, 4, 'd'); r(ax + 5, 36 - h, 3, 4, 'd'); r(ax, 40 - h, 8, 1, 'l'); }
        bx += w; n++;
      }
      r(0, 32, W, 8, 'b'); r(0, 32, W, 1, 'm'); for (i = 0; i < W; i += 5) p(i + (i * 7) % 4, 34 + (i * 3) % 5, i % 2 ? 'h' : 'p');
      function crate(x, y, s) { r(x, y - s, s, s, 'h'); r(x, y - s, s, 1, 'l'); r(x, y - s, 1, s, 'l'); r(x + s - 1, y - s, 1, s, 'n'); r(x, y - 1, s, 1, 'n'); line(x + 2, y - s + 2, x + s - 3, y - 3, 'n'); line(x + s - 3, y - s + 2, x + 2, y - 3, 'n'); }
      crate(site + 12, 37, 12); crate(site + 24, 37, 12); crate(site + 18, 25, 11); crate(Math.round(W * 0.2), 37, 12); crate(Math.round(W * 0.8), 37, 12);
      r(site - 26, 21, 9, 11, 'k'); K.digit(site - 23, 24, 8, 't'); p(site - 23, 24, 'k'); p(site - 21, 24, 't'); r(site - 23, 28, 1, 1, 't'); p(site - 22, 28, 'k');
    });
    var tx = k < 46 ? lerp(-6, site - 4, at(k, 0, 46)) : site - 4, plant = k >= 46 && k < 70, armed = k >= 70, t2 = lerp(-20, Math.round(W * 0.2) + 18, at(k, 0, 40));
    var dead2 = k >= 104, dead1 = k >= 132, run = t >> 1, tp = { j: 'v', q: 'n', h: 'k' }, cp = { j: 'q', q: 'k', h: 't' };
    function who(b, o) { for (var q in b) if (!(q in o)) o[q] = b[q]; return o; }
    if (!dead2) soldier(t2, 39, who(tp, { d: 1, f: k < 40 ? run : null, fire: k > 92 && k < 104 && (k & 1) })); else { r(t2 - 6, 38, 11, 2, 'v'); r(t2 - 9, 37, 3, 3, 'k'); }
    if (dead1) { r(tx - 6, 38, 11, 2, 'v'); r(tx + 5, 37, 3, 3, 'k'); }
    else if (plant) { r(tx - 3, 33, 6, 5, 'v'); r(tx - 1, 30, 3, 3, 'k'); r(tx + 3, 36, 3, 2, (k >> 1) & 1 ? 't' : 'k'); }
    else soldier(tx, 39, who(tp, { d: armed ? (k > 112 ? 1 : -1) : 1, f: k < 46 ? run : null, fire: k > 114 && k < 132 && (k & 1) }));
    var a1 = lerp(W + 8, Math.round(W * 0.8) - 6, at(k, 74, 96)), a2 = k < 150 ? lerp(W + 24, Math.round(W * 0.8) + 18, at(k, 78, 100)) : lerp(Math.round(W * 0.8) + 18, site + 8, at(k, 150, 170)), a1b = k < 140 ? a1 : lerp(Math.round(W * 0.8) - 6, site + 44, at(k, 140, 156));
    if (k >= 74) { soldier(a1b, 39, who(cp, { d: -1, v: 'k', f: k < 96 || (k > 140 && k < 156) ? run : null, fire: (k > 98 && k < 104) || (k > 118 && k < 132 && (k & 1)) }));
      if (k < 170) soldier(a2, 39, who(cp, { d: -1, v: 'k', f: k < 100 || k > 150 ? run + 1 : null })); else { r(site + 5, 33, 6, 5, 'q'); r(site + 5, 30, 3, 3, 't'); } }
    if (k > 98 && k < 104 && (k & 1)) line(a1 - 12, 31, t2 + 4, 31, 'w'); if (k > 124 && k < 132 && (k & 1)) line(a1 - 12, 31, tx + 4, 31, 'w');
    if (armed) { r(site, 37, 5, 2, 'k'); var fast = k > 150 ? 1 : 2, on = (k >> fast) & 1 && k < 192; p(site + 2, 36, on ? 't' : 'g'); if (on) { p(site + 2, 34, 't'); p(site, 35, 'q'); p(site + 4, 35, 'q'); } }
    if (k >= 192) { r(site - 1, 32, 7, 1, 't'); r(site + 5, 30, 1, 2, 't'); }
    if (k > 84 && k < 170) { var sx = Math.round(W * 0.66), g = Math.min(1, (k - 84) / 8) * (k > 150 ? 1 - (k - 150) / 20 : 1); for (i = 0; i < 9; i++) disc(Math.round(sx + Math.cos(i * 2.4) * 11 * g), Math.round(31 + Math.sin(i * 1.7 + t * 0.1) * 5 * g), Math.round((4 + i % 3) * g), i % 3 ? 'm' : 'l'); }
  };

  /* ---- baseball: a night park, the pitch, the swing, the ball gone ---- */
  S.baseball = function (W, H, t) {
    var k = t % 128, home = Math.round(W * 0.2), mound = Math.round(W * 0.46), wall = Math.round(W * 0.8), i;
    K.layer('baseball', W, H, function () {
      r(0, 0, W, 14, 'k'); r(0, 14, W, 12, 'd'); var bx = 0, n = 0;
      while (bx < W) { var w = 7 + Math.floor(rnd(n, 1) * 9), h = 6 + Math.floor(rnd(n, 2) * 13); r(bx, 24 - h, w, h, n & 1 ? 'n' : 'p'); for (var j = 26 - h; j < 22; j += 3) for (i = bx + 1; i < bx + w - 1; i += 2) if (rnd(i, j) < 0.35) p(i, j, rnd(j, i) < 0.3 ? 't' : 'm'); bx += w + 1; n++; }
      r(0, 20, W, 5, 'k'); crowd(W, 17, 22, 81);
      for (i = 0; i < W / 18 + 1; i++) r(i * 18, 28, 18, 12, i & 1 ? '#1c5450' : 'g'); for (i = -26; i < 27; i++) p(mound + i, 37 - Math.round(3 * Math.cos(i / 26 * Math.PI / 2)), 'h');
      for (i = -14; i < 15; i++) { var e = Math.round(3 * Math.cos(i / 14 * Math.PI / 2)); r(mound + i, 38 - e, 1, e + 2, 'h'); } r(mound - 2, 35, 5, 1, 'w');
      r(0, 22, W, 7, 'i'); r(0, 22, W, 1, 't'); for (i = 12; i < W; i += 62) num(i, 23, 330 + (i * 7) % 80, 3, 'm');
      r(home - 18, 36, 40, 4, 'h'); r(home + 6, 38, 5, 1, 'w'); r(home + 7, 39, 3, 1, 'w');
    });
    K.stars(W, 9, Math.round(W / 16), t); lights(Math.round(W * 0.33), 2, 20); lights(Math.round(W * 0.68), 2, 20); flashes(W, 19, 23, t, k > 60 ? 9 : 2);
    var rel = 34, hit = 46, land = 78, wind = k > 18 && k < rel;
    man(mound, 35, { j: 'l', q: 'w', h: 'i', d: -1, a: wind ? 'up' : k < rel ? '' : 'out' }); if (wind) p(mound + 1, 23, 'w');
    [[0.36, 33], [0.6, 33], [0.72, 31], [0.88, 31]].forEach(function (q, n) { man(W * q[0], q[1], { j: 'l', q: 'w', h: 'i', d: -1, f: k > hit && k < land && n > 1 ? t >> 1 : null, a: k > hit && n > 1 ? 'up' : '' }); });
    r(home - 8, 34, 5, 5, 'l'); r(home - 7, 31, 4, 3, 'i'); p(home - 3, 35, 'k');                       // the catcher
    var go = k > land - 14, bx2 = go ? lerp(home + 2, home + 60, at(k, land - 14, 127)) : home + 2;
    man(bx2, 38, { j: 't', q: 'w', h: 't', d: 1, f: go ? t >> 2 : null, a: k > hit + 4 && k < land - 14 ? 'out' : go ? 'up' : '' });
    if (k < hit) line(home + 1, 29, home - 3, 22, 'w'); else if (k < hit + 3) line(home + 4, 30, home + 12, 31, 'w'); else if (k < land - 14) line(home + 1, 29, home - 6, 26, 'w'); else r(home - 2, 39, 8, 1, 'w');
    var b = null; if (k >= rel && k < hit) { var f = at(k, rel, hit); b = [lerp(mound - 4, home + 9, f), lerp(26, 31, f)]; }
    else if (k >= hit && k < land) { f = at(k, hit, land); b = [lerp(home + 9, wall + (W - wall) * 0.5, f), lerp(31, 19, f) - Math.sin(f * Math.PI) * 17]; for (i = 1; i < 5; i++) { var g = f - i * 0.025; if (g > 0) p(lerp(home + 9, wall + (W - wall) * 0.5, g), lerp(31, 19, g) - Math.sin(g * Math.PI) * 17, i < 3 ? 'l' : 'm'); } }
    if (b) { r(b[0] - 1, b[1], 3, 1, 'w'); r(b[0], b[1] - 1, 1, 3, 'w'); } if (k >= hit && k < hit + 2) { ring(home + 9, 31, 3, 'w'); }
    if (k > land) for (i = 0; i < 3; i++) { var q = (k - land - i * 9); if (q > 0 && q < 24) { var fx = Math.round(W * [0.62, 0.9, 0.76][i]), R = Math.min(9, q * 1.2); for (var a = 0; a < 12; a++) { var th = a * Math.PI / 6; if (q < 20 || a % 2) { p(fx + Math.cos(th) * R, 10 + Math.sin(th) * R * 0.8 + q * 0.12, ['t', 'l', 'w'][i]); p(fx + Math.cos(th) * R * 0.6, 10 + Math.sin(th) * R * 0.5 + q * 0.1, 'w'); } } } }
  };

  /* ---- predictions: balls through the pegs into a bell curve, a line and its range either side ---- */
  S.predictions = function (W, H, t) {
    var c = W >> 1, i, j, bins = 13, n = 260, step = Math.floor(t / 1) % (n + 60), cnt = [], half = 34;
    K.layer('predictions', W, H, function () {
      r(0, 0, W, H, 'k'); for (i = c % 12; i < W; i += 12) for (j = 4; j < 40; j += 6) p(i, j, 'n');
      r(c - half - 2, 0, 2 * half + 5, 40, 'd'); r(c - half - 2, 0, 1, 40, 'm'); r(c + half + 2, 0, 1, 40, 'm');
      for (j = 0; j < 6; j++) for (i = -j - 1; i <= j + 1; i++) { r(c + i * 5 + (j & 1 ? 0 : 0) - (j % 2 ? 2 : 0), 3 + j * 3, 1, 1, 'l'); }
      for (i = 0; i <= bins; i++) r(c - half + 1 + i * 5, 22, 1, 18, 'p');
    });
    function bin(b) { var s = 0; for (var q = 0; q < 12; q++) s += rnd(b, q + 3) < 0.5 ? -1 : 1; return Math.max(0, Math.min(bins - 1, (bins >> 1) + s / 2)); }
    for (i = 0; i < bins; i++) cnt[i] = 0; for (i = 0; i < Math.min(step, n); i++) cnt[Math.round(bin(i))]++;
    for (i = 0; i < bins; i++) { var h = Math.round(cnt[i] * 0.27); r(c - half + 2 + i * 5, 40 - h, 4, h, i === 6 ? 't' : Math.abs(i - 6) < 3 ? 'l' : 'v'); if (h) r(c - half + 2 + i * 5, 40 - h, 4, 1, 'w'); }
    for (var b = 0; b < 5; b++) { var id = step - b; if (id < 0 || id >= n) continue; var pth = 0, y = 1 + b * 4, rows = Math.min(12, Math.round(b * 2.6)); for (var q = 0; q < rows; q++) pth += rnd(id, q + 3) < 0.5 ? -1 : 1; r(c + pth * 2.5 - 1, y, 2, 2, 'w'); }
    function wave(u) { return 20 + 7 * Math.sin(u * 0.045) + 4 * Math.sin(u * 0.13 + 1) + 2 * Math.sin(u * 0.31); }
    var L = c - half - 6, now = Math.round(L * 0.72), v = t * 0.5, prev = null;        // what happened, then the range ahead
    for (i = 4; i < L; i++) { var yy = Math.round(wave(i + v)); if (i <= now) { if (prev != null) for (j = Math.min(prev, yy); j <= Math.max(prev, yy); j++) p(i, j, 't'); p(i, yy, 't'); prev = yy; if (i % 2) for (j = yy + 2; j < 38; j += 2) p(i, j + (i & 2 ? 1 : 0), 'g'); }
      else { var w = Math.round((i - now) * 0.16 + 1), m = Math.round(wave(now + v)); for (j = -w; j <= w; j++) if ((i + j) & 1) p(i, m + j, 'i'); if (i % 3) p(i, m, 'l'); if (i % 2) { p(i, m - w, 'v'); p(i, m + w, 'v'); } } }
    r(4, 38, L - 5, 1, 'h'); r(now, 6, 1, 32, 'm'); r(now - 1, Math.round(wave(now + v)) - 1, 3, 3, 'w');
    var R0 = c + half + 8, rows2 = 5, rw = W - 6 - R0;                                   // win chances settling
    for (i = 0; i < rows2; i++) { var pr = 0.5 + 0.34 * Math.sin(t * 0.03 + i * 1.9) * (1 - i * 0.08), wd = Math.round(rw * pr), yb = 4 + i * 7; r(R0, yb, rw, 4, 'i'); r(R0, yb, wd, 4, 'l'); if (pr > 0.5) r(R0, yb, wd, 4, 't'); r(R0 + (rw >> 1), yb - 1, 1, 6, 'k'); r(R0 + wd - 1, yb - 1, 2, 6, 'w'); }
  };

  /* ---- standings: a bracket filling toward the cup from both sides ---- */
  S.standings = function (W, H, t) {
    var c = W >> 1, i, j, k = t % 150, half = 30, cols = Math.max(2, Math.min(3, Math.floor((c - half - 4) / 26))), cw = Math.floor((c - half - 4) / cols), lit = Math.floor(k / 14);
    K.layer('standings', W, H, function () { r(0, 0, W, H, 'k'); r(0, 34, W, 6, 'd'); for (i = c % 10; i < W; i += 10) for (j = 3; j < 34; j += 5) p(i, j, 'n'); });
    beam(c, -6, c - 34, c + 34, 34, 'n', (t >> 3) & 1);
    for (var s = -1; s < 2; s += 2) {
      for (var q = 0; q < cols; q++) {
        var lv = Math.max(0, 3 - Math.min(3, q)), nn = q >= cols - 1 ? 1 : q === cols - 2 ? 2 : 4, gap = 36 / nn, x0 = 3 + q * cw;
        for (i = 0; i < nn; i++) {
          var y = Math.round(gap * i + gap / 2) + 1, on = lit > q, w = cw - 14, win = Math.floor(rnd(i + q * 7, s + 3 + Math.floor(t / 150)) * 2);
          var X = s < 0 ? x0 : W - x0 - w;
          for (var u = 0; u < 2; u++) { var bright = on && u === win; r(X, y - 3 + u * 3, w, 2, bright ? 't' : on ? 'p' : 'h'); r(X + (s < 0 ? 0 : w - 3), y - 3 + u * 3, 3, 2, bright ? 'w' : 'm'); }
          var ex = s < 0 ? X + w : X - 1; if (q < cols - 1) { var y2 = nn === 1 ? y : Math.round(gap * 2 * (i >> 1) + gap) + 1, nx = nn === (q + 1 >= cols - 1 ? 1 : q + 1 === cols - 2 ? 2 : 4); if (nx) y2 = y; r(s < 0 ? ex : ex - 5, y - 1, 6, 1, on ? 'q' : 'n'); r(ex + 6 * s * -1, Math.min(y - 1, y2 - 1), 1, Math.abs(y2 - y) + 1, on ? 'q' : 'n'); r(s < 0 ? ex + 6 : ex - 12, y2 - 1, 7, 1, on ? 'q' : 'n'); }
          else r(s < 0 ? ex : ex - 11, y - 1, 12, 1, on ? 't' : 'n');
        }
      }
    }
    r(c - 24, 34, 16, 6, 'h'); r(c - 24, 34, 16, 1, 'm'); r(c + 9, 36, 16, 4, 'h'); r(c + 9, 36, 16, 1, 'm'); r(c - 8, 29, 17, 11, 'i'); r(c - 8, 29, 17, 1, 'l'); K.digit(c - 1, 32, 1, 'w'); K.digit(c - 17, 35, 2, 'l');
    var won = lit > cols, b = won && (t >> 1) & 1 ? 1 : 0, y0 = 11 - b;                 // the cup
    r(c - 6, y0, 13, 2, 'w'); r(c - 5, y0 + 2, 11, 6, 'l'); r(c - 4, y0 + 8, 9, 2, 'l'); r(c - 2, y0 + 10, 5, 2, 'm'); r(c - 1, y0 + 12, 3, 3, 'm'); r(c - 4, y0 + 15, 9, 3, 'm'); r(c - 4, y0 + 15, 9, 1, 'l');
    r(c - 3, y0 + 2, 1, 6, 'w'); r(c + 4, y0 + 2, 1, 6, 'm'); r(c - 9, y0 + 1, 3, 1, 'l'); r(c - 9, y0 + 1, 1, 5, 'l'); r(c - 9, y0 + 5, 4, 1, 'l'); r(c + 7, y0 + 1, 3, 1, 'm'); r(c + 9, y0 + 1, 1, 5, 'm'); r(c + 6, y0 + 5, 4, 1, 'm');
    spr(c - 2, y0 + 3, ['..t..', 'ttttt', '.ttt.', '.t.t.']);
    var gl = t % 40; if (gl < 5) { r(c + 5 - gl, y0 + 1 + gl, 1, 3, 'w'); r(c + 4 - gl, y0 + 2 + gl, 3, 1, 'w'); }
    if (won) confetti(c - 46, 92, k, 34);
  };
  K.init();
})();
