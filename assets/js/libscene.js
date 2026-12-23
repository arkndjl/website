// ARKLIBRARY scenes: one animated pixel scene a category, drawn on a small canvas (one canvas pixel = one art pixel,
// scaled up whole by CSS). <canvas data-libscene="music"> anywhere on a page; the hub tiles and each category page's
// head use the same drawing. A scene is S.<name>(W, H, t): W follows the canvas's width (the focal piece is centred,
// the rest repeats to the edges), H is 56, t counts frames at 8 a second. Site palette only. Nothing moves under
// prefers-reduced-motion, and a canvas off screen is not drawn. A new category = a new S.<name>.
(function () {
  if (window.__arkLibScene) return; window.__arkLibScene = true;
  var C = { k: '#0e0b16', d: '#1a1330', n: '#241a3a', p: '#3a2d56', b: '#4a3b6b', h: '#5a4a80', i: '#5b46c2', v: '#7a66de', m: '#9a8cc4',
            l: '#c8c7ff', w: '#f1f0ff', t: '#7fffd4', q: '#2f8f86', g: '#1f5f5a', s: '#b9f2ff' };
  var x = null, H = 56;
  function r(a, b, w, h, c) { x.fillStyle = C[c] || c; x.fillRect(Math.round(a), Math.round(b), w, h); }
  function p(a, b, c) { r(a, b, 1, 1, c); }
  function rnd(a, b) { var v = Math.sin((a + 1) * 127.1 + (b || 0) * 311.7) * 43758.5453; return v - Math.floor(v); }
  function disc(cx, cy, R, c) { for (var j = -R; j <= R; j++) { var w = Math.floor(Math.sqrt(R * R + R * 0.8 - j * j)); r(cx - w, cy + j, 2 * w + 1, 1, c); } }
  function ring(cx, cy, R, c) { for (var a = 0; a < 64; a++) { var th = a * Math.PI / 32; p(cx + Math.round(Math.cos(th) * R), cy + Math.round(Math.sin(th) * R), c); } }
  function line(x0, y0, x1, y1, c) { var n = Math.max(Math.abs(x1 - x0), Math.abs(y1 - y0)) || 1; for (var i = 0; i <= n; i++) p(x0 + (x1 - x0) * i / n, y0 + (y1 - y0) * i / n, c); }
  // a sprite from rows of characters: a letter is a palette key, "." is empty
  function spr(a, b, rows, flip) { for (var j = 0; j < rows.length; j++) for (var i = 0; i < rows[j].length; i++) { var ch = rows[j][flip ? rows[j].length - 1 - i : i]; if (ch !== '.') p(a + i, b + j, ch); } }
  // a dithered cone of light from (x0, y0) down to the span xl..xr at y1
  function beam(x0, y0, xl, xr, y1, c, odd) { for (var y = y0; y <= y1; y++) { var f = (y - y0) / (y1 - y0 || 1), a = Math.round(x0 + (xl - x0) * f), b = Math.round(x0 + (xr - x0) * f); for (var i = a; i <= b; i++) if (((i + y) & 1) === (odd ? 1 : 0)) p(i, y, c); } }
  var DIG = ['111101101101111', '010110010010111', '111001111100111', '111001111001111', '101101111001001', '111100111001111', '111100111101111', '111001001001001', '111101111101111', '111101111001111'];
  function digit(a, b, d, c) { var s = DIG[d]; for (var i = 0; i < 15; i++) if (s[i] === '1') p(a + i % 3, b + (i / 3 | 0), c); }
  function num(a, b, v, n, c) { var s = String(v); while (s.length < n) s = '0' + s; for (var i = 0; i < s.length; i++) digit(a + i * 4, b, +s[i], c); }
  function stars(W, top, n, t) { for (var i = 0; i < n; i++) { var sx = Math.floor(rnd(i, 3) * W), sy = Math.floor(rnd(i, 7) * top), ph = (t + Math.floor(rnd(i, 11) * 40)) % 40; p(sx, sy, ph < 3 ? 'w' : (rnd(i, 5) < 0.4 ? 'm' : 'h')); } }
  function walker(a, b, t, c, flip) { var f = (t >> 1) & 1; spr(a, b, ['.' + c + c + '.', '.' + c + c + '.', c + c + c + c, c + c + c + c, '.' + c + c + '.', '.' + c + c + '.', f ? c + '..' + c : '.' + c + c + '.', f ? c + '..' + c : '.' + c + c + '.'], flip); }

  var S = {};

  S.art = function (W, H, t) {
    r(0, 0, W, 41, 'p'); r(0, 0, W, 2, 'n'); r(0, 4, W, 1, 'k');
    r(0, 41, W, 1, 'm'); r(0, 42, W, 14, 'n');
    for (var y = 45; y < 56; y += 4) { r(0, y, W, 1, 'd'); for (var q = (y * 7) % 23; q < W; q += 23) p(q, y - 2, 'd'); }
    var gap = 40, n = Math.max(1, Math.floor((W - 6) / gap)), x0 = Math.round((W - n * gap) / 2) + 6, on = Math.floor(t / 20) % n, mid = Math.floor(n / 2);
    for (var i = 0; i < n; i++) {
      var fx = x0 + i * gap, lit = i === on, kind = ((i - mid) % 5 + 5) % 5;
      beam(fx + 14, 6, fx - 3, fx + 31, 38, lit ? 'h' : 'b', i & 1);
      r(fx + 12, 4, 5, 2, 'k'); r(fx + 13, 6, 3, 1, lit ? 'w' : 'm');
      r(fx - 1, 9, 30, 24, 'k'); r(fx, 10, 28, 22, lit ? 'w' : 'l'); r(fx + 1, 11, 26, 20, 'm'); r(fx + 2, 12, 24, 18, 'k');
      var a = fx + 2, b = 12;
      if (kind === 0) {            // a crown over scrawl
        r(a, b, 24, 18, 'n');
        spr(a + 7, b + 3, ['t...t...t', 't...t...t', 'tt.ttt.tt', 'ttttttttt', 'ttttttttt']);
        r(a + 3, b + 11, 9, 1, 'l'); r(a + 14, b + 11, 6, 1, 'm'); r(a + 5, b + 13, 13, 1, 'm'); r(a + 3, b + 15, 6, 1, 'l'); r(a + 12, b + 15, 8, 1, 'v');
        r(a + 2, b + 2, 3, 3, 'v'); p(a + 3, b + 3, 'k');
      } else if (kind === 1) {     // a ring split in two
        r(a, b, 24, 18, 'i');
        disc(a + 12, b + 9, 7, 'w'); r(a + 12, b + 2, 8, 15, 'i');
        for (var j = -7; j <= 7; j++) { var hw = Math.floor(Math.sqrt(56 - j * j)); r(a + 12, b + 9 + j, hw + 1, 1, 'k'); }
        disc(a + 12, b + 9, 3, 't'); r(a + 12, b + 6, 4, 7, 'l'); p(a + 12, b + 9, 'k');
      } else if (kind === 2) {     // four panels
        var cs = ['t', 'l', 'v', 'm'];
        for (var g = 0; g < 4; g++) { var gx = a + (g % 2) * 12, gy = b + (g >> 1) * 9; r(gx, gy, 12, 9, cs[g]); r(gx + 4, gy + 2, 4, 5, 'k'); r(gx + 5, gy + 3, 2, 3, cs[(g + 2) % 4]); }
      } else if (kind === 3) {     // a banded triangle under a sun
        r(a, b, 24, 18, 'd');
        for (var k = 0; k < 13; k++) r(a + 12 - k, b + 5 + k, 2 * k + 1, 1, ['w', 't', 't', 'l', 'l', 'v', 'v', 'i', 'i', 'm', 'm', 'h', 'h'][k]);
        disc(a + 12, b + 3, 2, 'w'); p(a + 8, b + 3, 'l'); p(a + 16, b + 3, 'l'); p(a + 12, b, 'l');
      } else {                     // a face in blocks
        r(a, b, 24, 18, 'm');
        r(a + 7, b + 2, 10, 14, 'l'); r(a + 12, b + 2, 5, 14, 'w'); r(a + 5, b + 6, 3, 6, 'v'); r(a + 9, b + 6, 2, 2, 'k'); r(a + 14, b + 5, 2, 2, 'k');
        r(a + 11, b + 7, 2, 5, 'i'); r(a + 9, b + 13, 6, 1, 'k'); r(a + 17, b + 4, 3, 9, 'n');
      }
      r(fx + 10, 35, 8, 2, 'n'); r(fx + 11, 35, 6, 1, 'l');
    }
    var wx = Math.floor(t / 2) % (W + 24) - 12, stop = wx % gap > 16 && wx % gap < 22;
    walker(wx, 44, stop ? 0 : t, 'k'); p(wx + 1, 44, 'd'); r(wx - 1, 52, 6, 1, 'd');
  };

  S.music = function (W, H, t) {
    var cx = W >> 1;
    r(0, 0, W, H, 'k'); r(0, 50, W, 6, 'n'); r(0, 50, W, 1, 'h');
    for (var i = 0, bx = 2; bx < W - 3; bx += 4, i++) {
      if (bx > cx - 62 && bx < cx + 60) continue;
      var hgt = 3 + Math.floor((0.5 + 0.5 * Math.sin(t * 0.55 + i * 1.3)) * (0.5 + 0.5 * Math.sin(t * 0.21 + i * 0.47)) * 34 + rnd(i, t >> 1) * 5);
      for (var y = 0; y < hgt; y += 2) r(bx, 48 - y, 3, 1, y > 26 ? 't' : y > 14 ? 'l' : y > 6 ? 'v' : 'i');
      r(bx, 48 - hgt - 2, 3, 1, 'w');
    }
    var beat = (t % 4) < 2;
    [cx - 58, cx + 42].forEach(function (sx, k) {
      r(sx, 12, 17, 38, 'n'); r(sx, 12, 17, 1, 'm'); r(sx, 12, 1, 38, 'm'); r(sx + 16, 12, 1, 38, 'k');
      disc(sx + 8, 20, 3, 'h'); disc(sx + 8, 20, 1, 'k');
      disc(sx + 8, 36, beat ? 7 : 6, 'm'); disc(sx + 8, 36, beat ? 5 : 4, 'p'); disc(sx + 8, 36, 2, beat ? 'l' : 'k');
      var ny = 9 - ((t + k * 9) % 18) / 2, nx = sx + 6 + Math.round(Math.sin((t + k * 5) * 0.5) * 2);
      if (ny > -6) spr(nx, Math.round(ny), k ? ['..ll', '..l.', '..l.', 'lll.', 'lll.'] : ['.ttt', '.t.t', '.t.t', 'tt.tt', 'tt.tt']);
    });
    r(cx - 36, 18, 72, 32, 'p'); r(cx - 36, 18, 72, 1, 'l'); r(cx - 36, 18, 1, 32, 'l'); r(cx + 35, 18, 1, 32, 'k'); r(cx - 36, 49, 72, 1, 'k');
    r(cx - 34, 46, 68, 3, 'n');
    var rx = cx - 9, ry = 33;
    disc(rx, ry, 13, 'n'); disc(rx, ry, 12, 'k'); ring(rx, ry, 9, 'p'); ring(rx, ry, 6, 'p');
    var a = t * 0.42;
    for (var g = 5; g <= 11; g++) { p(rx + Math.round(Math.cos(a) * g), ry + Math.round(Math.sin(a) * g), g % 2 ? 'm' : 'h'); p(rx - Math.round(Math.cos(a) * g), ry - Math.round(Math.sin(a) * g), 'h'); }
    disc(rx, ry, 3, 't'); p(rx + Math.round(Math.cos(a) * 2), ry + Math.round(Math.sin(a) * 2), 'k'); p(rx, ry, 'w');
    var wob = (t % 16) < 8 ? 0 : 1;
    disc(cx + 25, 24, 3, 'm'); disc(cx + 25, 24, 1, 'w');
    line(cx + 25, 24, cx + 6, 37 + wob, 'l'); line(cx + 26, 24, cx + 7, 38 + wob, 'm'); r(cx + 3, 36 + wob, 4, 3, 'w');
    r(cx + 20, 40, 4, 4, 'k'); r(cx + 21, 41, 2, 2, beat ? 't' : 'q'); r(cx + 27, 40, 4, 4, 'k'); r(cx + 28, 41, 2, 2, 'l');
    r(cx + 20, 46, 11, 1, 'h');
  };

  S.screen = function (W, H, t) {
    var cx = W >> 1, i, j;
    r(0, 0, W, H, 'k');
    r(0, 0, W, 7, 'n'); r(0, 49, W, 7, 'n'); r(0, 7, W, 1, 'h'); r(0, 48, W, 1, 'h');
    for (i = -8; i < W + 8; i += 8) { r(i + (t % 8), 2, 4, 3, 'm'); r(i + 8 - (t % 8), 51, 4, 3, 'm'); }
    for (i = 0; i < W; i += 11) {                       // rows of seats, lit from the screen
      if (i > cx - 40 && i < cx + 32) continue;
      r(i, 38, 9, 10, 'd'); r(i + 1, 37, 7, 1, 'd'); r(i + 1, 38, 7, 1, (t + i) % 23 < 2 ? 'h' : 'p'); r(i, 44, 9, 1, 'n');
    }
    r(cx - 33, 44, 3, 4, 'm'); r(cx + 30, 44, 3, 4, 'm');
    line(cx - 6, 10, cx - 16, 1, 'm'); line(cx + 2, 10, cx + 12, 1, 'm'); p(cx - 16, 1, 'w'); p(cx + 12, 1, 'w');
    r(cx - 34, 10, 68, 35, 'p'); r(cx - 34, 10, 68, 1, 'l'); r(cx - 34, 10, 1, 35, 'l'); r(cx + 33, 10, 1, 35, 'd'); r(cx - 34, 44, 68, 1, 'd');
    var sx = cx - 30, sy = 13, sw = 46, sh = 28, ch = Math.floor(t / 36) % 4, f = t % 36;
    r(sx - 1, sy - 1, sw + 2, sh + 2, 'k'); r(sx, sy, sw, sh, 'd');
    if (f < 3) {                                         // changing channel
      for (j = 0; j < sh; j++) for (i = 0; i < sw; i++) { var v = rnd(i + j * 53, t); p(sx + i, sy + j, v > 0.66 ? 'l' : v > 0.33 ? 'h' : 'k'); }
    } else if (ch === 0) {                               // colour bars
      var bars = ['w', 'l', 't', 'q', 'v', 'i', 'n'];
      for (i = 0; i < 7; i++) r(sx + Math.round(i * sw / 7), sy, Math.round((i + 1) * sw / 7) - Math.round(i * sw / 7), 20, bars[i]);
      for (i = 0; i < 7; i++) r(sx + Math.round(i * sw / 7), sy + 20, Math.round((i + 1) * sw / 7) - Math.round(i * sw / 7), 3, bars[6 - i]);
      r(sx, sy + 23, sw, 5, 'k'); r(sx + 8, sy + 23, 8, 5, 'w'); r(sx + 26, sy + 23, 6, 5, 'h');
    } else if (ch === 1) {                               // film leader
      r(sx, sy, sw, sh, 'm'); r(sx + 22, sy, 1, sh, 'n'); r(sx, sy + 14, sw, 1, 'n');
      ring(sx + 23, sy + 14, 12, 'k'); ring(sx + 23, sy + 14, 10, 'k');
      var a = (f / 11) * Math.PI * 2 - Math.PI / 2; line(sx + 23, sy + 14, sx + 23 + Math.round(Math.cos(a) * 12), sy + 14 + Math.round(Math.sin(a) * 12), 'k');
      var d = 3 - Math.floor(f / 11); if (d < 1) d = 1;
      r(sx + 19, sy + 9, 9, 11, 'm'); for (i = 0; i < 15; i++) if (DIG[d][i] === '1') r(sx + 20 + (i % 3) * 2, sy + 9 + (i / 3 | 0) * 2, 2, 2, 'k');
    } else if (ch === 2) {                               // dunes under two moons
      r(sx, sy, sw, sh, 'n'); r(sx, sy + 10, sw, 4, 'p');
      for (i = 0; i < 9; i++) p(sx + Math.floor(rnd(i, 1) * sw), sy + Math.floor(rnd(i, 2) * 9), (t + i * 5) % 20 < 2 ? 'w' : 'm');
      disc(sx + 33, sy + 6, 4, 'l'); disc(sx + 24, sy + 4, 2, 'w');
      for (i = 0; i < sw; i++) { var h1 = Math.round(8 + 4 * Math.sin((i + f * 0.3) * 0.16)), h2 = Math.round(5 + 3 * Math.sin((i - f * 0.5) * 0.23 + 2)); r(sx + i, sy + sh - h1, 1, h1, 'h'); p(sx + i, sy + sh - h1, 'm'); r(sx + i, sy + sh - h2, 1, h2, 'b'); p(sx + i, sy + sh - h2, 'l'); }
    } else {                                             // static
      for (j = 0; j < sh; j++) for (i = 0; i < sw; i++) { var u = rnd(i * 3 + j * 71, t >> 1); p(sx + i, sy + j, u > 0.8 ? 'w' : u > 0.55 ? 'm' : u > 0.3 ? 'p' : 'k'); }
    }
    var roll = (t * 2) % (sh + 10) - 5; if (roll >= 0 && roll < sh) for (i = 0; i < sw; i += 2) p(sx + i + (roll & 1), sy + roll, 'w');
    p(sx, sy, 'k'); p(sx + sw - 1, sy, 'k'); p(sx, sy + sh - 1, 'k'); p(sx + sw - 1, sy + sh - 1, 'k');
    r(cx + 19, 13, 12, 28, 'n');
    disc(cx + 25, 18, 3, 'm'); line(cx + 25, 18, cx + 25 + Math.round(Math.cos(ch * 1.5) * 2), 18 + Math.round(Math.sin(ch * 1.5) * 2), 'k');
    disc(cx + 25, 27, 3, 'm'); p(cx + 25, 25, 'k');
    for (j = 33; j < 40; j += 2) r(cx + 21, j, 8, 1, 'h');
    p(cx + 29, 41, f < 3 ? 'w' : 't');
    r(cx - 28, 45, 5, 3, 'm'); r(cx + 23, 45, 5, 3, 'm');
  };

  S.games = function (W, H, t) {
    var i, s = t * 2, hx = Math.round(W * 0.3);
    r(0, 0, W, 46, 'd'); r(0, 30, W, 16, 'n');
    stars(W, 26, 22, t);
    for (i = 0; i < W; i++) {                                // far hills, then near ones
      var a = Math.round(7 + 5 * Math.sin((i + s * 0.25) * 0.05) + 3 * Math.sin((i + s * 0.25) * 0.13)); r(i, 46 - a, 1, a, 'p');
      var b = Math.round(4 + 3 * Math.sin((i + s * 0.5) * 0.09 + 1)); r(i, 46 - b, 1, b, 'b');
    }
    for (i = 0; i < 4; i++) { var cxx = ((i * 97 - Math.floor(s * 0.15)) % (W + 30) + W + 30) % (W + 30) - 15, cy = 6 + (i * 7) % 14; r(cxx, cy, 12, 3, 'h'); r(cxx + 2, cy - 2, 6, 2, 'h'); r(cxx + 3, cy + 3, 7, 1, 'p'); }
    r(0, 46, W, 2, 'q'); r(0, 48, W, 8, 'k');
    for (i = -16; i < W + 16; i += 8) { var gx = i - (s % 8); p(gx + 2, 46, 't'); p(gx + 6, 47, 'g'); r(gx, 49, 7, 3, 'p'); r(gx + 4, 53, 7, 3, 'p'); }
    var gap = 72, off = s % gap, jump = 0;
    for (i = -1; i < W / gap + 2; i++) {
      var ox = i * gap - off + 40, id = Math.floor(s / gap) + i, kind = ((id % 3) + 3) % 3;
      if (kind === 2) { r(ox - 6, 30, 20, 4, 'i'); r(ox - 6, 30, 20, 1, 'l'); r(ox - 6, 33, 20, 1, 'n'); }
      else { r(ox, 38, 8, 8, 'h'); r(ox, 38, 8, 1, 'l'); r(ox, 38, 1, 8, 'l'); r(ox + 7, 38, 1, 8, 'n'); r(ox, 45, 8, 1, 'n'); line(ox + 1, 39, ox + 6, 44, 'p'); line(ox + 6, 39, ox + 1, 44, 'p'); }
      var gy = kind === 2 ? 22 : 24, sp = (t >> 1) % 4, gw = [5, 3, 1, 3][sp], got = ox + 4 < hx - 2;      // a gem over each one, gone once passed
      if (!got) { r(ox + 4 - (gw >> 1), gy + 1, gw, 3, 't'); r(ox + 4 - Math.max(0, (gw >> 1) - 1), gy, Math.max(1, gw - 2), 5, 't'); p(ox + 4, gy + 1, 'w'); }
      else if (ox + 4 > hx - 12) { var e = hx - 2 - (ox + 4); p(ox + 4, gy - e, 'w'); p(ox + 2 - (e >> 1), gy + 2, 't'); p(ox + 6 + (e >> 1), gy + 2, 't'); }
      var dd = ox + 4 - (hx + 4); if (kind !== 2 && dd > -14 && dd < 14) jump = Math.max(jump, Math.round(14 * (1 - (dd * dd) / 196)));
    }
    var hy = 36 - jump, f = jump ? 2 : (t >> 1) & 1;
    spr(hx, hy, ['..llll..', '.llllll.', '.lkklkl.', '.llllll.', 'ttttttt.', '.iiiiit.', '.iiiii..', '.iiiii..',
      f === 2 ? '.m...m..' : f ? '.mm.....' : '...mm...', f === 2 ? 'm.....m.' : f ? '.m...mm.' : '..m..m..']);
    if (!jump && (t & 3) === 0) p(hx - 2, 45, 'm');
    r(hx + 1, 46, 6, 1, 'g');
    for (i = 0; i < 3; i++) spr(3 + i * 7, 3, ['l.l.l'.replace(/l/g, i < 3 ? 'l' : 'h'), 'lllll', 'lllll', '.lll.', '..l..']);
    spr(W - 34, 3, ['.t.', 'ttt', 'ttt', '.t.']); num(W - 29, 3, Math.floor(s / gap) * 10 + 120, 6, 'w');
  };

  S.books = function (W, H, t) {
    var cx = W >> 1, i, k, cols = ['i', 'v', 'h', 'm', 'q', 'p', 'l', 'b', 'i', 'g'];
    r(0, 0, W, H, 'd');
    function shelf(base, row, lo, hi) {
      r(0, base, W, 3, 'h'); r(0, base, W, 1, 'm'); r(0, base + 3, W, 1, 'k');
      var bx = 1 - Math.floor(rnd(row, 9) * 3); k = 0;
      while (bx < W) {
        var w = 3 + Math.floor(rnd(k, row) * 4), h = 13 + Math.floor(rnd(k, row + 20) * 9), c = cols[Math.floor(rnd(k, row + 40) * cols.length)], skip = bx + w > lo && bx < hi;
        if (!skip) {
          if (rnd(k, row + 60) < 0.07) { bx += 4; k++; continue; }           // a gap
          var pull = row === 0 && k % 11 === 5 ? [0, 0, 1, 2, 3, 3, 3, 3, 2, 1, 0, 0][Math.floor(t / 2) % 48] || 0 : 0;
          var by = base - h - pull;
          r(bx, by, w, h, c); r(bx, by, 1, h, c === 'l' ? 'w' : 'm'); r(bx + w - 1, by, 1, h, 'n');
          var ink = c === 'l' || c === 'm' ? 'n' : (k % 3 ? 'l' : 't');
          r(bx + 1, by + 2, w - 2, 1, ink); if (h > 16) r(bx + 1, by + h - 4, w - 2, 1, ink); if (w > 4) r(bx + 2, by + 6, w - 4, 4, ink === 'n' ? 'p' : 'd');
          if (pull) r(bx, base - pull, w, pull, 'k');
        }
        bx += w; k++;
      }
    }
    shelf(24, 0, cx + 20, cx + 34); shelf(51, 1, cx - 30, cx + 30);
    r(0, 55, W, 1, 'k');
    // a plant in the gap on the upper shelf
    r(cx + 24, 18, 6, 6, 'm'); r(cx + 24, 18, 6, 1, 'l'); line(cx + 27, 17, cx + 23, 10, 'q'); line(cx + 27, 17, cx + 27, 8, 't'); line(cx + 27, 17, cx + 31, 11, 'q'); p(cx + 22, 10, 't'); p(cx + 32, 11, 't');
    // the reading niche: an open book on a stand, a candle beside it
    r(cx - 30, 28, 60, 23, 'k'); r(cx - 30, 28, 1, 23, 'n'); r(cx + 29, 28, 1, 23, 'n');
    var fl = t % 6, gl = fl < 3 ? 13 : 12;
    for (var a = 0; a < 40; a++) { var th = a * Math.PI / 20, rr = gl - (a & 1) * 3; p(cx + 20 + Math.round(Math.cos(th) * rr), 35 + Math.round(Math.sin(th) * rr * 0.8), 'n'); }
    beam(cx + 20, 33, cx - 22, cx + 10, 50, 'n', 0);
    r(cx + 16, 48, 9, 2, 'm'); r(cx + 18, 47, 5, 1, 'l'); r(cx + 19, 38, 3, 9, 'w'); r(cx + 19, 38, 1, 9, 'l'); p(cx + 20, 37, 'k');
    spr(cx + 19, 32, fl < 2 ? ['.t.', '.w.', 'tww', 'twt', '.t.'] : fl < 4 ? ['..t', '.w.', 'wwt', 'twt', '.t.'] : ['.t.', '.wt', 'tw.', 'twt', '.t.']);
    r(cx - 20, 46, 30, 2, 'h'); r(cx - 7, 48, 4, 3, 'h');
    r(cx - 21, 36, 16, 10, 'l'); r(cx - 5, 36, 16, 10, 'w'); r(cx - 21, 45, 32, 1, 'm'); r(cx - 5, 36, 1, 10, 'm'); r(cx - 22, 37, 1, 9, 'i'); r(cx + 11, 37, 1, 9, 'i');
    for (i = 0; i < 4; i++) { r(cx - 19, 38 + i * 2, 12 - (i === 3 ? 5 : 0), 1, 'm'); r(cx - 3, 38 + i * 2, 12 - (i === 1 ? 4 : 0), 1, 'm'); }
    r(cx - 2, 44, 2, 5, 't');
    var tp = t % 40;
    if (tp >= 32) { var st = tp - 32, px = cx + 9 - st * 4, lift = [2, 4, 5, 6, 6, 5, 4, 2][st]; r(Math.max(cx - 20, px), 36 - lift, 3, 10 + lift, 'w'); r(Math.max(cx - 20, px), 36 - lift, 1, 10 + lift, 'm'); }
    for (i = 0; i < 6; i++) { var dy = 30 + ((i * 9 + Math.floor(t / 3)) % 18), dx = cx - 24 + ((i * 17) % 40) + Math.round(Math.sin((t + i * 9) * 0.2)); if (dx < cx + 14) p(dx, dy, i % 2 ? 'h' : 'p'); }
  };

  S.architecture = function (W, H, t) {
    var cx = W >> 1, i, j;
    r(0, 0, W, 20, 'k'); r(0, 20, W, 16, 'd'); r(0, 36, W, 16, 'n');
    for (i = 0; i < W; i += 2) { p(i + 1, 19, 'd'); p(i, 35, 'n'); }
    stars(W, 30, Math.round(W / 5), t);
    var mx = W - 26; disc(mx, 10, 6, 'l'); disc(mx + 3, 8, 5, 'k'); p(mx - 3, 12, 'm');
    var sh = (t % 120); if (sh < 10) line(20 + sh * 5, 4 + sh * 2, 26 + sh * 5, 6 + sh * 2, sh < 8 ? 'w' : 'm');
    var bx = -3, k = 0;
    while (bx < W) {                                          // the street's other buildings, windows going on and off
      var w = 9 + Math.floor(rnd(k, 1) * 9), h = 12 + Math.floor(rnd(k, 2) * 22), c = k % 2 ? 'p' : 'b';
      if (!(bx + w > cx - 34 && bx < cx + 34)) {
        r(bx, 52 - h, w, h, c); r(bx, 52 - h, w, 1, 'h'); r(bx + w - 1, 52 - h, 1, h, 'n');
        if (rnd(k, 3) < 0.4) { r(bx + 2, 52 - h - 3, 3, 3, c); p(bx + 3, 52 - h - 5, 'm'); }
        for (j = 52 - h + 3; j < 49; j += 5) for (i = bx + 2; i < bx + w - 3; i += 4) { var lit = rnd(k * 31 + i, j + Math.floor((t + rnd(i, j) * 60) / 60)) < 0.45; r(i, j, 2, 3, lit ? (rnd(i, j) < 0.3 ? 't' : 'l') : 'd'); }
      }
      bx += w + 1; k++;
    }
    // the cathedral: two spires, a nave, a rose window
    function spire(sx, top, crane) {
      r(sx, top + 10, 9, 42 - top, 'm'); r(sx, top + 10, 1, 42 - top, 'l'); r(sx + 8, top + 10, 1, 42 - top, 'h');
      for (j = 0; j < 10; j++) { var hw = Math.round(j * 0.45); r(sx + 4 - hw, top + j, 2 * hw + 1, 1, 'm'); p(sx + 4 - hw, top + j, 'l'); }
      p(sx + 4, top - 1, 'w'); p(sx + 4, top - 2, 'w'); p(sx + 3, top - 1, 'l'); p(sx + 5, top - 1, 'l');
      for (j = top + 14; j < 44; j += 9) { r(sx + 3, j, 3, 5, 'k'); p(sx + 4, j - 1, 'k'); r(sx + 4, j + 1, 1, 4, (t + j) % 50 < 44 ? 't' : 'q'); r(sx, j + 7, 9, 1, 'h'); }
      if (crane) {
        r(sx + 10, top - 4, 1, 14, 'l'); r(sx + 4, top - 4, 16, 1, 'l'); p(sx + 10, top - 5, 'w');
        var hk = 4 + Math.round(3 + 3 * Math.sin(t * 0.12)); r(sx + 18, top - 3, 1, hk, 'm'); r(sx + 17, top - 3 + hk, 3, 2, 't');
      }
    }
    spire(cx - 21, 5, false); spire(cx + 12, 9, true);
    r(cx - 12, 26, 24, 26, 'l'); r(cx - 12, 26, 24, 1, 'w'); r(cx + 11, 26, 1, 26, 'm');
    for (j = 0; j < 9; j++) { r(cx - j * 1.4, 17 + j, Math.round(j * 2.8) + 1, 1, 'l'); p(cx - Math.round(j * 1.4), 17 + j, 'w'); }
    p(cx, 15, 'w'); r(cx - 1, 14, 3, 1, 'w'); p(cx, 13, 'w');
    var ph = Math.floor(t / 4) % 4;
    disc(cx, 32, 5, 'k'); disc(cx, 32, 4, ['i', 'v', 't', 'v'][ph]); ring(cx, 32, 2, ['t', 'l', 'w', 'l'][ph]); p(cx, 32, 'w');
    for (i = 0; i < 4; i++) { var th = i * Math.PI / 2 + ph * Math.PI / 8; p(cx + Math.round(Math.cos(th) * 4), 32 + Math.round(Math.sin(th) * 4), 'k'); p(cx + Math.round(Math.cos(th + Math.PI / 4) * 4), 32 + Math.round(Math.sin(th + Math.PI / 4) * 4), 'k'); }
    r(cx - 3, 43, 7, 9, 'k'); r(cx - 2, 42, 5, 1, 'k'); p(cx, 41, 'k'); r(cx, 44, 1, 8, 'i');
    r(cx - 9, 41, 3, 7, 'k'); p(cx - 8, 40, 'k'); r(cx - 8, 42, 1, 6, 't'); r(cx + 7, 41, 3, 7, 'k'); p(cx + 8, 40, 'k'); r(cx + 8, 42, 1, 6, 't');
    r(cx - 12, 38, 24, 1, 'm');
    r(0, 52, W, 4, 'k'); r(0, 52, W, 1, 'h');
    for (i = 14; i < W; i += 38) { if (i > cx - 30 && i < cx + 30) continue; r(i, 45, 1, 7, 'm'); r(i - 1, 44, 3, 2, 'w'); beam(i, 46, i - 4, i + 4, 51, 'h', i & 1); }
  };

  S.brands = function (W, H, t) {
    var i, j, sw = 38, n = Math.ceil(W / sw) + 1, x0 = Math.round((W - Math.floor(W / sw) * sw) / 2) - sw, flick = Math.floor(t / 24);
    r(0, 0, W, H, 'k');
    var goods = [
      ['........ll..', '.......lll..', '...lllllll..', '.tlllllllll.', 'ttllllllllll', 'wwwwwwwwwwww'],                 // a sneaker
      ['...llll...', '..l....l..', '.vvvvvvvv.', '.vvvttvvv.', '.vvvvvvvv.', '.vvvvvvvv.'],                              // a bag
      ['..mmmmmmm..', '.mmtmmmlmm.', 'mmtttmmmlmm', 'mmmtmmmmmmm', 'mm..mmm..mm'],                                       // a controller
      ['...ww...', '...ww...', '..llll..', '..ltll..', '..ltll..', '..llll..', '..llll..'],                               // a bottle
      ['..vvvvv...', '.vvvvvvv..', '.vvtvvvv..', 'vvvvvvvvvv', '..........'] ];                                             // a cap
    for (i = 0; i < n; i++) {
      var sx = x0 + i * sw, id = ((i % 5) + 5) % 5, dark = i % 2, on = !(flick % n === i && (t % 24) < 6 && (t & 1));
      r(sx, 4, sw - 1, 43, dark ? 'n' : 'p'); r(sx, 4, sw - 1, 1, 'h'); r(sx + sw - 2, 4, 1, 43, 'd');
      r(sx + 4, 6, sw - 9, 9, 'k'); r(sx + 4, 6, sw - 9, 1, 'd');
      var sc = on ? (i % 3 === 0 ? 't' : i % 3 === 1 ? 'l' : 'w') : 'p', gx = sx + (sw >> 1) - 1;
      if (id === 0) { spr(gx - 3, 7, ['...#...', '...#...', '#######', '.#####.', '..###..', '.##.##.', '.#...#.'].map(function (q) { return q.replace(/#/g, sc); })); }
      else if (id === 1) { for (j = 0; j < 4; j++) { r(gx - j, 7 + j, 2 * j + 1, 1, sc); r(gx - j, 13 - j, 2 * j + 1, 1, sc); } r(gx - 1, 9, 3, 3, 'k'); }
      else if (id === 2) { ring(gx, 10, 3, sc); r(gx - 8, 10, 4, 1, sc); r(gx + 5, 10, 4, 1, sc); }
      else if (id === 3) { line(gx + 2, 7, gx - 2, 10, sc); line(gx - 2, 10, gx + 2, 10, sc); line(gx + 2, 10, gx - 2, 13, sc); }
      else { r(gx - 7, 8, 3, 5, sc); r(gx - 2, 8, 3, 5, sc); r(gx + 3, 8, 3, 5, sc); r(gx - 7, 10, 13, 1, sc); }
      for (j = 0; j < sw - 3; j++) { var st = ((j / 3) | 0) % 2; r(sx + 1 + j, 17, 1, 5, st ? (dark ? 'v' : 'i') : 'l'); if (j % 6 < 5) p(sx + 1 + j, 22, st ? (dark ? 'v' : 'i') : 'l'); }
      r(sx + 1, 17, sw - 3, 1, 'w');
      r(sx + 3, 25, 22, 19, 'k'); r(sx + 3, 25, 22, 1, 'm'); r(sx + 3, 25, 1, 19, 'm'); r(sx + 4, 26, 20, 17, 'd');
      beam(sx + 14, 26, sx + 7, sx + 21, 40, 'n', i & 1);
      r(sx + 8, 40, 12, 3, 'h'); r(sx + 8, 40, 12, 1, 'm');
      var g = goods[id]; spr(sx + 14 - (g[0].length >> 1), 40 - g.length - ((Math.floor(t / 6) + i) % 8 === 0 ? 1 : 0), g);
      line(sx + 5, 33, sx + 9, 27, 'p'); p(sx + 21, 28, 'm'); p(sx + 22, 29, 'm');
      r(sx + 27, 27, 8, 20, 'k'); r(sx + 28, 28, 6, 19, dark ? 'p' : 'n'); r(sx + 29, 30, 4, 7, 'd'); p(sx + 29, 31, 'm'); p(sx + 32, 39, 'l');
      var sway = Math.round(Math.sin(t * 0.25 + i) * 1.2); line(sx + 31, 23, sx + 31 + sway, 26, 'm'); r(sx + 30 + sway, 26, 3, 4, 't'); p(sx + 31 + sway, 27, 'k');
    }
    r(0, 47, W, 9, 'h'); r(0, 47, W, 1, 'm'); r(0, 52, W, 1, 'p'); for (i = (t >> 3) % 2; i < W; i += 14) { r(i, 48, 1, 4, 'p'); r(i + 7, 53, 1, 3, 'p'); }
    var wx = W + 10 - Math.floor(t / 2) % (W + 26);
    walker(wx, 42, t, 'k', true); r(wx - 3, 46, 3, 4, 'l'); p(wx - 2, 45, 'l'); r(wx - 3, 46, 3, 1, 'w'); r(wx - 1, 50, 6, 1, 'p');
    var wy = Math.floor(t / 3) % (W + 60) - 30; walker(wy, 44, t + 1, 'n'); r(wy - 1, 52, 6, 1, 'p');
  };

  S.sports = function (W, H, t) {
    var cx = W >> 1, i, j;
    r(0, 0, W, 14, 'k'); stars(W, 10, Math.round(W / 9), t);
    for (j = 14; j < 36; j++) for (i = 0; i < W; i++) {       // the stands
      var row = ((j - 14) / 3) | 0, v = rnd(i >> 1, row * 17 + ((j - 14) % 3 === 2 ? 99 : 0));
      if ((j - 14) % 3 === 2) { p(i, j, 'k'); continue; }
      var fl = rnd(i + j * 97, Math.floor(t / 2)) > 0.9975;
      p(i, j, fl ? 'w' : v > 0.82 ? 'l' : v > 0.6 ? 'm' : v > 0.4 ? 'h' : v > 0.2 ? 'i' : 'p');
    }
    r(0, 13, W, 1, 'm');
    for (i = 3; i < W - 3; i += 9) { if (i > cx - 30 && i < cx + 24) continue; var wv = Math.round(Math.sin(t * 0.5 + i * 0.4)), c = ['t', 'l', 'v'][(i / 9 | 0) % 3]; r(i, 8, 1, 6, 'm'); r(i + 1, 8 + wv, 4, 1, c); r(i + 1, 9 + wv, 3, 1, c); r(i + 1, 10 + wv, 2, 1, c); p(i + 1, 11 + wv, c); }
    [Math.round(W * 0.1), Math.round(W * 0.9)].forEach(function (lx, k) {      // floodlights
      beam(lx, 6, lx + (k ? -Math.round(W * 0.42) : -8), lx + (k ? 8 : Math.round(W * 0.42)), 40, 'h', k);
      r(lx, 8, 1, 28, 'm'); r(lx - 5, 2, 11, 6, 'n'); for (j = 0; j < 2; j++) for (i = 0; i < 4; i++) r(lx - 4 + i * 2 + (i > 1 ? 1 : 0), 3 + j * 2, 2, 2, (t + i + j) % 30 === 0 ? 'l' : 'w');
      p(lx - 6, 4, 'l'); p(lx + 6, 4, 'l');
    });
    r(cx - 28, 1, 56, 13, 'n'); r(cx - 27, 2, 54, 11, 'k'); r(cx - 28, 1, 56, 1, 'm');
    var sec = 599 - (Math.floor(t / 8) % 600), home = 21 + (Math.floor(t / 320) % 3) * 3;
    num(cx - 24, 5, home, 2, 't'); num(cx + 17, 5, 17, 2, 'l');
    num(cx - 11, 5, Math.floor(sec / 60), 2, 'w'); if ((t >> 2) & 1) { p(cx - 2, 6, 'w'); p(cx - 2, 8, 'w'); } num(cx, 5, sec % 60, 2, 'w');
    r(cx - 24, 11, 7, 1, 'q'); r(cx + 17, 11, 7, 1, 'h');
    r(cx - 6, 14, 2, 3, 'm'); r(cx + 4, 14, 2, 3, 'm');
    r(0, 36, W, 2, 'k'); r(0, 37, W, 1, 'm');
    for (i = -1; i < W / 16 + 1; i++) r(i * 16 + (cx % 16), 38, 8, 18, 'g'), r(i * 16 + 8 + (cx % 16), 38, 8, 18, 'q');
    r(0, 38, W, 18, 'rgba(14,11,22,.35)');
    r(0, 40, W, 1, 'w'); r(cx, 40, 1, 16, 'w');
    for (i = 0; i < 40; i++) { var th = i * Math.PI / 20; p(cx + Math.round(Math.cos(th) * 14), 50 + Math.round(Math.sin(th) * 5), 'w'); }
    r(cx - 1, 49, 3, 2, 'w');
    r(6, 42, 1, 12, 'w'); r(6, 42, 14, 1, 'w'); r(6, 53, 14, 1, 'w'); r(19, 42, 1, 12, 'w');
    r(W - 7, 42, 1, 12, 'w'); r(W - 20, 42, 14, 1, 'w'); r(W - 20, 53, 14, 1, 'w'); r(W - 20, 42, 1, 12, 'w');
    var span = W - 30, ph = (t * 3) % (2 * span), bxp = 15 + (ph < span ? ph : 2 * span - ph), hop = Math.abs(Math.sin(ph * Math.PI / (span / 3)));
    r(bxp - 1, 52, 4, 1, 'g'); disc(bxp, Math.round(50 - hop * 16), 1, 'w'); p(bxp, Math.round(50 - hop * 16), (t & 2) ? 'l' : 'm');
  };

  S.events = function (W, H, t) {
    var cx = W >> 1, i, j;
    r(0, 0, W, H, 'k'); r(0, 26, W, 8, 'd'); r(0, 34, W, 8, 'n'); r(0, 42, W, 14, 'p');
    for (i = 0; i < W; i += 2) { p(i, 33, 'n'); p(i + 1, 41, 'p'); }
    for (i = 1; i < W; i += 4) p(i, 1, (i / 4 + t) % 3 < 1 ? 'w' : 'h');
    for (i = 0; i < W; i += 6) { if (i > cx - 52 && i < cx + 52) continue; var sag = Math.round(2 * Math.sin((i % 48) * Math.PI / 48)); p(i, 8 + sag, (i / 6 + (t >> 2)) % 4 < 1 ? 't' : (i / 6) % 2 ? 'l' : 'v'); p(i + 3, 8 + sag, 'p'); }
    r(cx - 46, 4, 92, 3, 'm'); r(cx - 46, 4, 92, 1, 'l'); for (i = cx - 44; i < cx + 44; i += 4) p(i, 6, 'n');
    r(cx - 46, 4, 2, 40, 'h'); r(cx + 44, 4, 2, 40, 'h');
    r(cx - 44, 7, 88, 33, 'n');
    var lamps = [-36, -18, 0, 18, 36], cols = ['t', 'l', 'v', 'l', 't'];
    for (i = 0; i < 5; i++) {
      var lx = cx + lamps[i], sw = Math.sin(t * 0.14 + i * 1.3) * 16, tx = lx + sw;
      beam(lx, 9, Math.round(tx - 7), Math.round(tx + 7), 39, cols[i] === 'v' ? 'i' : cols[i] === 't' ? 'q' : 'h', i & 1);
      r(lx - 2, 7, 5, 2, 'k'); r(lx - 1, 9, 3, 1, cols[i] === 'v' ? 'l' : cols[i]);
    }
    r(cx - 46, 40, 92, 5, 'm'); r(cx - 46, 40, 92, 1, 'w'); r(cx - 46, 44, 92, 1, 'h');
    r(cx - 43, 22, 9, 18, 'k'); r(cx - 42, 23, 7, 16, 'p'); disc(cx - 39, 27, 2, 'm'); disc(cx - 39, 34, 3, (t % 4) < 2 ? 'l' : 'm');
    r(cx + 34, 22, 9, 18, 'k'); r(cx + 35, 23, 7, 16, 'p'); disc(cx + 38, 27, 2, 'm'); disc(cx + 38, 34, 3, (t % 4) < 2 ? 'l' : 'm');
    var bob = (t >> 1) & 1;
    // drums at the back, a guitar to the left, a singer at the mic
    disc(cx + 16, 34, 4, 'k'); ring(cx + 16, 34, 4, 'l'); r(cx + 9, 27 + bob, 5, 1, 'l'); r(cx + 11, 28 + bob, 1, 8, 'm'); r(cx + 21, 30, 4, 4, 'k'); r(cx + 21, 30, 4, 1, 'l');
    spr(cx + 14, 22, ['.ww.', '.ww.', 'wwww', 'w..w']); line(cx + 14, 25, cx + 11, 27 + bob * 2, 'w'); line(cx + 17, 25, cx + 21, 28 - bob, 'w');
    spr(cx - 22, 26 + bob, ['.ll.', '.ll.', 'llll', 'llll', '.ll.', '.ll.', '.ll.', 'l..l', 'l..l', 'l..l', 'l..l']); line(cx - 24, 34 + bob, cx - 14, 29 + bob, 't'); r(cx - 25, 33 + bob, 3, 3, 't');
    spr(cx - 3, 24 - bob, ['.ww.', '.ww.', 'wwww', 'wwww', '.ww.', '.ww.', '.ww.', '.ww.', 'w..w', 'w..w', 'w..w', 'w..w']); line(cx, 27 - bob, cx + 3, 24 - bob, 'w'); r(cx + 4, 25, 1, 15, 'm'); p(cx + 4, 24, 'l');
    // the crowd, two rows deep
    for (j = 0; j < 2; j++) for (i = -2 + j * 3; i < W + 4; i += 6) {
      var id = i * 7 + j * 131, hb = Math.round(Math.sin(t * 0.7 + rnd(id) * 6)) > 0 ? 1 : 0, hy = 45 + j * 4 - hb + Math.floor(rnd(id, 2) * 2), c = j ? 'k' : 'd';
      disc(i, hy, 2, c); r(i - 3, hy + 3, 7, 56 - hy, c);
      if (rnd(id, 5) < 0.34) { var up = (t + Math.floor(rnd(id, 6) * 8)) % 8 < 5; r(i - 3, hy - (up ? 5 : 3), 1, up ? 8 : 6, c); if (rnd(id, 8) < 0.5) r(i + 3, hy - (up ? 4 : 3), 1, up ? 7 : 6, c); if (rnd(id, 9) < 0.25) r(i - 4, hy - (up ? 7 : 5), 3, 2, up ? 'w' : 'l'); }
      p(i - 1, hy - 1, j ? 'n' : 'h');
    }
  };

  // a backdrop that never moves, painted once a width and copied in (a crowd is thousands of pixels)
  var kept = {};
  function layer(key, W, h, fn) {
    var k = key + ':' + W, c = kept[k];
    if (!c) { c = kept[k] = document.createElement('canvas'); c.width = W; c.height = h; var was = x; x = c.getContext('2d'); fn(); x = was; }
    x.drawImage(c, 0, 0);
  }
  // the drawing kit, for scenes kept in their own file (assets/js/boardscene.js: one a sport, 40 px tall)
  window.__arkSceneKit = { S: S, r: r, p: p, rnd: rnd, disc: disc, ring: ring, line: line, spr: spr, beam: beam, digit: digit, num: num, stars: stars, layer: layer, init: init };

  function mount(cv) {
    var name = cv.getAttribute('data-libscene'), fn = S[name]; if (!fn || cv.__lib) return; cv.__lib = true;
    var H = +cv.getAttribute('height') || 56;
    var ctx = cv.getContext('2d'), t = Math.floor(rnd(name.length, 4) * 40), W = 0, seen = true, timer = null;
    var still = window.matchMedia && matchMedia('(prefers-reduced-motion: reduce)').matches;
    function size() {
      var box = cv.parentElement.clientWidth; if (!box) return;
      var want = +cv.getAttribute('data-scale') || (box >= 840 ? 4 : box >= 520 ? 3 : 2), w = Math.ceil(box / want);
      if (w === W) return; W = w; cv.width = W; cv.height = H; cv.style.width = W * want + 'px'; cv.style.height = H * want + 'px'; draw();
    }
    function draw() { if (!W) return; x = ctx; fn(W, H, t); }
    function tick() { if (!seen || document.hidden) return; t++; draw(); }
    function run(on) { if (still) return; if (on && !timer) timer = setInterval(tick, 125); if (!on && timer) { clearInterval(timer); timer = null; } }
    size(); window.addEventListener('resize', size);
    if (window.ResizeObserver) new ResizeObserver(size).observe(cv.parentElement);
    if (window.IntersectionObserver) new IntersectionObserver(function (es) { seen = es[0].isIntersecting; run(seen); }).observe(cv); else run(true);
    cv.__frame = function (n) { t = n; draw(); };
  }
  function init() { document.querySelectorAll('canvas[data-libscene]').forEach(mount); }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', init); else init();
  document.addEventListener('ark:lazy', init);
})();
