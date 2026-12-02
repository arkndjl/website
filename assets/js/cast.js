// Copyright (c) 2025-2026 Noah Dengler. All rights reserved. See LICENSE.
// The caster hub (1NT > caster, layouts/shortcodes/n1cast.html) and its OBS scenes (/1nt/cast/?s=<scene>, layouts/_default/cast.html).
// One renderer for both: every element with data-cast="<part>" is drawn from /data/cast.json (scripts/cast.mjs, the preview's
// own numbers) and live/1nt.json (scripts/nt_live.mjs: veto, map scores, box scores), and drawn again when either changes.
// Parts: head, bug, wp, tape, maps, veto, players, lineups, duels (data-n = one duel), player (data-p = his name), form, common, path,
// keys, box (data-m = one map), sources. Player stats are official maps only (the `off` lines scripts/cast.mjs reads).
// FACEIT's Data API has no round-by-round score, so the live half moves on the veto and on each finished map.
(function () {
  if (window.ArkCast) return;
  var C = window.ArkCast = { d: null, live: null }, REPO = 'arkndjl/website', FILE = 'live/1nt.json';
  var PLUS = ['Entry+', 'Duel+', 'Multi+', 'Clutch+', 'Util+', 'AWP+', 'Surv+'],
      PLUS_T = ['opening duels: round value, share won, and opening kills a round', 'fights after the opening duel won, and kills a round', 'multi-kill rounds by size, and kills a round', 'kills in clutch situations a round', 'utility damage, enemies flashed, and flash and utility successes a round', 'AWP kills a round and share of kills', 'deaths a round against the rounds his team lost'];

  function esc(s) { return String(s == null ? '' : s).replace(/[&<>"']/g, function (c) { return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]; }); }
  function f(x, n) { return x == null || !isFinite(x) ? '–' : (+x).toFixed(n == null ? 0 : n); }
  function sg(x, n) { return x == null || !isFinite(x) ? '–' : (x > 0 ? '+' : x < 0 ? '−' : '') + Math.abs(x).toFixed(n == null ? 0 : n); }
  function clamp(x, a, b) { return Math.max(a, Math.min(b, x)); }
  var FI = '<svg class="cast-fi" viewBox="0 0 9 9" aria-hidden="true"><path d="M7 0h2v1h-2zM6 1h3v1h-3zM5 2h4v1h-4zM4 3h5v1h-5zM0 4h9v2h-9zM6 6h3v3h-3z"/></svg>';
  function elo(x) { return x == null ? '–' : '<span class="cast-elo" title="FACEIT elo">' + FI + f(x) + '</span>'; }
  function logo(t, cls) { return t.logo ? '<img class="cast-logo ' + (cls || '') + '" src="' + esc(t.logo) + '" alt="">' : ''; }
  // the team flag (3 of 5 one country, else 3 of 5 one region, else EU): its pixel rects ride in cast.json
  function flag(t) { var f = t && t.flag; return f && f.svg ? '<svg class="cast-flag" viewBox="0 0 16 11" shape-rendering="crispEdges" role="img" aria-label="' + esc(f.c.replace(/^r-/, '').toUpperCase()) + '"><title>' + esc(f.c.replace(/^r-/, '').toUpperCase() + ' · ' + f.how) + '</title>' + f.svg + '</svg>' : ''; }
  function when(ms) {
    try { return new Date(ms).toLocaleString('en-US', { timeZone: 'America/New_York', weekday: 'short', month: 'short', day: 'numeric', hour: 'numeric', minute: '2-digit' }) + ' ET'; } catch (e) { return ''; }
  }
  function tier(v) { return v == null ? '' : v >= 115 ? ' is-5' : v >= 105 ? ' is-4' : v >= 95 ? ' is-3' : v >= 85 ? ' is-2' : ' is-1'; }

  // ---- the series from here: P(1NT wins) given maps won, lost and each remaining map's chance
  function series(bo, won, lost, ps, avg) {
    var need = (bo + 1) / 2;
    function go(w, l, i) {
      if (w >= need) return 1; if (l >= need) return 0;
      var p = ps[i] != null ? ps[i] : avg;
      return p * go(w + 1, l, i + 1) + (1 - p) * go(w, l + 1, i + 1);
    }
    return go(won, lost, won + lost);
  }
  function mapP(d, m) { for (var i = 0; i < d.maps.length; i++) if (d.maps[i].map === m) return d.maps[i].p / 100; return null; }
  function liveOf(d) { var L = C.live; return L && d.match && L.id === d.match.id ? L : null; }
  // the win chance at each step so far: before the veto, after it, after each finished map
  function wpSteps(d) {
    var L = liveOf(d), bo = d.match.bo, out = [{ k: 'PRE', p: d.p.win }], avg = (d.p.map != null ? d.p.map : 50) / 100;
    if (!L || !L.picks || !L.picks.length) return out;
    var ps = L.picks.map(function (m) { return mapP(d, m); });
    out.push({ k: 'VETO', p: Math.round(100 * series(bo, 0, 0, ps, avg)) });
    var w = 0, l = 0;
    (L.maps || []).forEach(function (m, i) {
      if (m.win == null) return;
      if (m.win) w++; else l++;
      out.push({ k: 'M' + (i + 1), s: (m.map || L.picks[i] || '') + ' ' + f(m.us) + '-' + f(m.them), p: Math.round(100 * series(bo, w, l, ps, avg)), win: m.win });
    });
    if (L.winner) out[out.length - 1].p = L.winner === 'us' ? 100 : 0;
    else if (L.p != null && out.length) out[out.length - 1].p = L.p;
    return out;
  }
  function nowP(d) { var s = wpSteps(d); return s[s.length - 1].p; }

  // ---- parts
  var P = {};

  P.head = function (d) {
    var L = liveOf(d), u = d.us, t = d.them, p = nowP(d), won = L ? L.won : 0, lost = L ? L.lost : 0,
        st = !L ? 'UPCOMING' : L.winner ? 'FINAL' : /ONGOING|READY|CONFIGURING|VOTING|CAPTAIN/.test(L.status || '') ? 'LIVE' : 'UPCOMING';
    function side(x, cls) {
      return '<div class="cast-hd__team ' + cls + '">' + logo(x, 'cast-logo--l') + '<div class="cast-hd__id"><b>' + flag(x) + esc(x.name) + '</b><span class="cast-k">' +
        (x.world != null ? 'world #' + x.world + ' · ' : '') + (x.seed != null ? 'seed ' + x.seed + ' · ' : '') + esc(x.rec || '') + '</span></div></div>';
    }
    var chips = '';
    if (L && L.picks && L.picks.length) chips = '<div class="cast-hd__maps">' + L.picks.map(function (m, i) {
      var r = (L.maps || [])[i], done = r && r.win != null, cur = !done && i === won + lost && !L.winner;
      return '<span class="cast-chip' + (done ? (r.win ? ' is-w' : ' is-l') : cur ? ' is-cur' : '') + '"><i>' + (i + 1) + '</i>' + esc(m) + (r && (r.us || r.them) ? ' <b>' + f(r.us) + '-' + f(r.them) + '</b>' : '') + '</span>';
    }).join('') + '</div>';
    return '<div class="cast-hd">' + side(u, 'is-us') +
      '<div class="cast-hd__mid"><span class="cast-k">' + esc(d.match.stage || '') + ' · Bo' + d.match.bo + '</span><span class="cast-hd__score"><b>' + won + '</b><i>:</i><b>' + lost + '</b></span>' +
      '<span class="cast-tag' + (st === 'LIVE' ? ' is-live' : '') + '">' + st + '</span><span class="cast-k">' + esc(when(d.match.at)) + '</span></div>' + side(t, 'is-them') + '</div>' + chips +
      '<div class="cast-wpbar" role="img" aria-label="1NT ' + p + '% to win"><i style="width:' + clamp(p, 0, 100) + '%"></i><span>' + esc(u.name) + ' ' + f(p) + '%</span><span>' + f(100 - p) + '% ' + esc(t.name) + '</span></div>';
  };

  // between matches in the playoffs: the bracket slot 1NT waits in, and each side that can still land there
  P.pending = function (d) {
    var q = d.pending, u = q.us, pw = q.pWin != null ? Math.round(q.pWin * 100) : null;
    var pc = function (x) { return x == null ? '' : Math.round(x * 100) + '%'; };
    return '<div class="cast-hd"><div class="cast-hd__team is-us">' + logo(u, 'cast-logo--l') + '<div class="cast-hd__id"><b>' + flag(u) + esc(u.name) + '</b><span class="cast-k">' +
      (u.world != null ? 'world #' + u.world + ' · ' : '') + (u.seed != null ? 'seed ' + u.seed + ' · ' : '') + esc(u.rec || '') + '</span></div></div>' +
      '<div class="cast-hd__mid"><span class="cast-k">' + (q.g === 2 ? 'lower' : q.g === 3 ? 'grand final' : 'upper') + ' round ' + q.r + ' · ' + esc(q.n) + ' · Bo' + q.bo + '</span>' +
      '<span class="cast-tag">UPCOMING</span><span class="cast-k">' + esc(q.at ? when(q.at) : '') + '</span></div>' +
      '<div class="cast-hd__team is-them"><div class="cast-hd__id"><b>' + esc(q.opp || '') + '</b><span class="cast-k">' + (q.from && q.from.at ? esc(when(q.from.at)) : '') + '</span></div></div></div>' +
      (q.cands.length ? '<div class="cast-pend">' + q.cands.map(function (x) {
        return '<div class="cast-pend__c">' + logo(x, '') + '<div class="cast-hd__id"><b>' + flag(x) + esc(x.name) + '</b><span class="cast-k">' + (x.world != null ? 'world #' + x.world + ' · ' : '') + (x.seed != null ? 'seed ' + x.seed : '') + '</span></div>' +
          '<div class="cast-pend__n"><b>' + pc(x.p) + '</b><span class="cast-k">to be here</span></div><div class="cast-pend__n"><b>' + pc(x.pw) + '</b><span class="cast-k">' + (x.pw != null ? '1NT wins' : '') + '</span></div></div>';
      }).join('') + '</div>' : '') +
      (pw != null ? '<div class="cast-wpbar" role="img" aria-label="1NT ' + pw + '% to win"><i style="width:' + clamp(pw, 0, 100) + '%"></i><span>' + esc(u.name) + ' ' + pw + '%</span><span>' + (100 - pw) + '% ' + esc(q.opp || '') + '</span></div>' : '');
  };

  // scorebug: one bar for the top of the game feed
  P.bug = function (d) {
    var L = liveOf(d), p = nowP(d), won = L ? L.won : 0, lost = L ? L.lost : 0, need = (d.match.bo + 1) / 2, cur = L && L.picks ? L.picks[won + lost] : null, g = gsiOf(d);
    function pips(n, cls) { var s = ''; for (var i = 0; i < need; i++) s += '<i class="' + (i < n ? 'is-on ' + cls : '') + '"></i>'; return '<span class="cast-pips">' + s + '</span>'; }
    return '<div class="cast-bug"><div class="cast-bug__t is-us">' + logo(d.us) + '<b>' + flag(d.us) + esc(d.us.name) + '</b>' + pips(won, 'is-us') + '<span class="cast-bug__p">' + f(p) + '%</span></div>' +
      '<div class="cast-bug__mid">' + (g ? '<b class="cast-bug__r"><i class="is-us">' + g.su + '</i> : <i class="is-them">' + g.st + '</i></b>' : '') + '<span>Bo' + d.match.bo + (cur && !(L && L.winner) ? ' · map ' + (won + lost + 1) + ' ' + esc(cur) : L && L.winner ? ' · final' : '') + '</span>' +
      '<div class="cast-wpbar cast-wpbar--s"><i style="width:' + clamp(p, 0, 100) + '%"></i></div></div>' +
      '<div class="cast-bug__t is-them"><span class="cast-bug__p">' + f(100 - p) + '%</span>' + pips(lost, 'is-them') + '<b>' + esc(d.them.name) + flag(d.them) + '</b>' + logo(d.them) + '</div></div>';
  };

  P.wp = function (d) {
    var s = wpSteps(d), slots = 2 + d.match.bo, W = 320, H = 120, x0 = 26, x1 = W - 22, y0 = 8, y1 = H - 26, dx = (x1 - x0) / (slots - 1),
        X = function (i) { return x0 + i * dx; }, Y = function (p) { return y1 - (y1 - y0) * p / 100; }, g = '', path = '', dots = '', lab = '';
    [0, 25, 50, 75, 100].forEach(function (v) { g += '<line class="' + (v === 50 ? 'cast-ax is-mid' : 'cast-ax') + '" x1="' + x0 + '" x2="' + x1 + '" y1="' + Y(v) + '" y2="' + Y(v) + '"/><text class="cast-axt" x="' + (x0 - 4) + '" y="' + (Y(v) + 3) + '" text-anchor="end">' + v + '</text>'; });
    var names = ['PRE', 'VETO']; for (var i = 1; i <= d.match.bo; i++) names.push('MAP ' + i);
    names.forEach(function (n, i) { lab += '<text class="cast-axt" x="' + X(i) + '" y="' + (H - 12) + '" text-anchor="middle">' + n + '</text>'; });
    s.forEach(function (q, i) {
      path += (i ? ' H' + X(i) + ' V' + Y(q.p) : 'M' + X(0) + ' ' + Y(q.p));
      dots += '<rect class="cast-dot' + (q.win === false ? ' is-l' : '') + '" x="' + (X(i) - 3) + '" y="' + (Y(q.p) - 3) + '" width="6" height="6"><title>' + esc(q.k + (q.s ? ' ' + q.s : '') + ': 1NT ' + q.p + '%') + '</title></rect>' +
        '<text class="cast-pt" x="' + X(i) + '" y="' + (Y(q.p) + (q.p > 85 || (i && q.p < s[i - 1].p) ? 13 : -6)) + '" text-anchor="middle">' + q.p + '</text>';
      if (q.s) lab += '<text class="cast-axt ' + (q.win ? 'is-w' : 'is-l') + '" x="' + X(i) + '" y="' + (H - 2) + '" text-anchor="middle">' + esc(q.s) + '</text>';
    });
    return '<svg class="cast-svg" viewBox="0 0 ' + W + ' ' + H + '" role="img" aria-label="1NT win chance through the series">' + g + lab + '<path class="cast-line" d="' + path + '"/>' + dots + '</svg>';
  };

  P.tape = function (d) {
    var u = d.us, t = d.them, last = function (x) { return (x.res || []).slice(-5); }, wins = function (x) { return last(x).filter(function (r) { return r.r === 'W'; }).length; };
    var rows = [
      ['World rank', u.world, t.world, [1000, 1], 0, 'one ladder of ARK-rated teams and this season\'s ESEA fives'],
      ['Seed', u.seed, t.seed, [48, 1], 0, 'playoff seed from the regular season'],
      ['FACEIT', u.elo, t.elo, [1800, 3200], 0, 'mean FACEIT elo of the expected five'],
      ['RWA', u.rwa, t.rwa, [-12, 12], 1, 'round wins added by the expected five, a map, on league maps'],
      ['ARK', u.ark, t.ark, [0.8, 1.2], 2, 'mean ARK rating of the expected five on official maps, 1.00 = league average'],
      ['Last 5', wins(u), wins(t), [0, 5], 0, 'wins in the last five matches'],
      ['Map win', d.p.map, d.p.map == null ? null : 100 - d.p.map, [0, 100], 0, 'chance to win an average map of this series'],
      ['Series win', d.p.win, d.p.win == null ? null : 100 - d.p.win, [0, 100], 0, 'chance to win the series']
    ];
    return '<div class="cast-tape"><div class="cast-tape__h"><span>' + logo(u) + flag(u) + esc(u.name) + '</span><span></span><span>' + esc(t.name) + flag(t) + logo(t) + '</span></div>' + rows.map(function (r) {
      if (r[1] == null && r[2] == null) return '';
      var lo = r[3][0], hi = r[3][1], n = function (v) { return v == null ? 0 : clamp((v - lo) / (hi - lo), 0.04, 1) * 100; }, a = n(r[1]), b = n(r[2]), ua = a > b, ub = b > a,
          pct = r[0] === 'Map win' || r[0] === 'Series win' ? '%' : '', pre = r[0] === 'World rank' ? '#' : '';
      var v = function (x) { return x == null ? '–' : pre + (r[0] === 'RWA' ? sg(x, 1) : f(x, r[4])) + pct; };
      return '<div class="cast-tape__r" title="' + esc(r[5]) + '"><span class="cast-tape__v' + (ua ? ' is-up' : '') + '">' + v(r[1]) + '</span><span class="cast-tape__b is-us"><i style="width:' + a + '%"></i></span>' +
        '<span class="cast-tape__k">' + (r[0] === 'FACEIT' ? FI : '') + r[0] + '</span><span class="cast-tape__b is-them"><i style="width:' + b + '%"></i></span><span class="cast-tape__v' + (ub ? ' is-up' : '') + '">' + v(r[2]) + '</span></div>';
    }).join('') + '</div>';
  };

  P.maps = function (d) {
    var L = liveOf(d), picks = L && L.picks ? L.picks : [], ms = d.maps.slice().sort(function (a, b) { return b.p - a.p; });
    var bar = function (x, cls) { var n = x.w + x.l; return '<span class="cast-maps__b ' + cls + (n ? '' : ' is-none') + '"><i style="width:' + (n ? clamp(x.w / n * 100, 4, 100) : 0) + '%"></i><b>' + (n ? x.w + '-' + x.l : 'not played') + '</b></span>'; };
    return '<div class="cast-maps"><div class="cast-maps__h"><span title="official maps this season: wins, losses and the share won">' + esc(d.us.name) + ' W-L</span><span>map</span><span title="official maps in the last 90 days: wins, losses and the share won">' + esc(d.them.name) + ' W-L</span><span title="1NT\'s chance to win the map">1NT %</span><span title="projected veto, 1NT first">veto</span></div>' +
      ms.map(function (m) {
        var pi = picks.indexOf(m.map), v = m.veto, vt = pi >= 0 ? '<span class="cast-chip is-cur">map ' + (pi + 1) + '</span>' : v ? '<span class="cast-vt is-' + v.act + '">' + v.i + ' ' + v.act + (v.by ? ' ' + (v.by === 'us' ? esc(d.us.name) : 'opp') : '') + '</span>' : '';
        return '<div class="cast-maps__r' + (pi >= 0 ? ' is-pick' : '') + '">' + bar(m.us, 'is-us') + '<span class="cast-maps__n">' + esc(m.map) + '</span>' + bar(m.them, 'is-them') +
          '<span class="cast-maps__p"><span class="cast-meter"><i style="width:' + clamp(m.p, 0, 100) + '%"></i></span>' + f(m.p) + '</span><span>' + vt + '</span></div>';
      }).join('') + '</div>';
  };

  P.veto = function (d) {
    var L = liveOf(d);
    function rail(title, tiles) { return '<div class="cast-rail"><span class="cast-k">' + title + '</span><ol>' + tiles.join('') + '</ol></div>'; }
    function tile(i, act, by, map, p, extra) {
      return '<li class="is-' + act + (by ? ' by-' + by : '') + '"><span class="cast-k">' + i + ' · ' + act + '</span><b>' + esc(map) + '</b><span class="cast-rail__by">' + (by === 'us' ? esc(d.us.name) : by === 'them' ? esc(d.them.name) : '&nbsp;') + '</span>' +
        (extra || (p != null && act !== 'ban' ? '<span class="cast-rail__p">1NT ' + f(p) + '%</span>' : '<span class="cast-rail__p">&nbsp;</span>')) + '</li>';
    }
    var out = '';
    if (L && L.picks && L.picks.length) out += rail('played', L.picks.map(function (m, i) {
      var r = (L.maps || [])[i], sc = r && r.win != null ? '<span class="cast-rail__p ' + (r.win ? 'is-w' : 'is-l') + '">' + f(r.us) + '-' + f(r.them) + '</span>' : null;
      return tile('map ' + (i + 1), 'pick', null, m, mapP(d, m) * 100, sc);
    }));
    (d.orders || []).forEach(function (o) {
      var ps = {}; (o.maps || []).forEach(function (m) { ps[m.map] = m.p; });
      var tiles = (o.seq || []).map(function (s, i) { return tile(i + 1, s.act, s.by, s.map, ps[s.map]); });
      if (o.decider) tiles.push(tile((o.seq || []).length + 1, 'decider', null, o.decider, ps[o.decider]));
      out += rail('projected · ' + esc(o.weStart ? d.us.name : d.them.name) + ' first · 1NT ' + f(o.p) + '%', tiles);
    });
    return '<div class="cast-veto">' + out + '</div>';
  };

  // how his jobs split: AWP, entry, support, lurker, rifler (shares of 100)
  var MIX = ['awp', 'entry', 'support', 'lurker', 'rifler'];
  function mixbar(m, lab) {
    if (!m) return '';
    var t = MIX.map(function (k) { return k + ' ' + (m[k] || 0) + '%'; }).join(' · ');
    return '<span class="cast-mix" title="' + t + '">' + MIX.map(function (k) { return m[k] ? '<i class="is-' + k + '" style="flex:' + m[k] + '">' + (lab && m[k] >= 16 ? k + ' ' + m[k] : '') + '</i>' : ''; }).join('') + '</span>';
  }
  function who(d, n) { for (var i = 0; i < d.players.length; i++) if (d.players[i].n === n) return d.players[i]; return null; }
  function roleBase(d, role) { return (d.roles || {})[/AWP/.test(role || '') ? 'AWPer' : role || 'rifler'] || null; }

  P.players = function (d) {
    var cols = [['Player', 'n'], ['Team', 't'], ['Role', 'role'], ['FACEIT', 'elo', 0, 'FACEIT elo'],
      ['Role+', 'rp', 0, 'his own job against the players who do it: AWP+ among AWPers, Entry+ among entries, Util+ among supports, Clutch+ among lurkers, Duel+ among riflers; 100 = the average one'],
      ['ARK', 'ark', 2, 'ARK rating on official maps, 1.00 = league average'],
      ['RWA', 'rwa', 1, 'round wins added a map, career league maps'], ['K/D', 'kd', 2, 'official maps'], ['ADR', 'adr', 1, 'official maps'], ['Maps', 'maps', 0, 'official maps in the last 90 days (league, cups, qualifiers; no pugs or scrims)'], ['FACEIT', 'elo', 0, 'FACEIT elo']];
    var h = cols.map(function (c, i) { return '<th data-k="' + i + '"' + (c[3] ? ' title="' + esc(c[3]) + '"' : '') + (i < 3 ? ' class="is-left"' : '') + '>' + c[0] + '</th>'; }).join('') +
      PLUS.map(function (n, i) { return '<th data-k="' + (cols.length + i) + '" title="' + esc(PLUS_T[i] + ' on official maps, 100 = league average') + '">' + n + '</th>'; }).join('');
    var b = d.players.map(function (p) {
      return '<tr class="is-' + p.t + '">' + cols.map(function (c, i) {
        var v = p[c[1]];
        if (c[1] === 't') return '<td class="is-left" data-v="' + esc(p.t === 'us' ? d.us.name : d.them.name) + '">' + logo(p.t === 'us' ? d.us : d.them, 'cast-logo--s') + '</td>';
        if (c[1] === 'role') return '<td class="is-left cast-role" data-v="' + esc(v || '') + '"><span>' + esc(v || '–') + '</span>' + mixbar(p.mix) + '</td>';
        if (i < 3) return '<td class="is-left' + (i ? '' : ' cast-nm') + '" data-v="' + esc(v || '') + '">' + esc(v || '–') + '</td>';
        if (c[1] === 'rp') return '<td class="cast-heat' + tier(v) + '" data-v="' + (v == null ? '' : v) + '">' + f(v) + '</td>';
        return '<td data-v="' + (v == null ? '' : v) + '">' + (c[1] === 'elo' ? elo(v) : c[1] === 'rwa' ? sg(v, 1) : f(v, c[2])) + '</td>';
      }).join('') + p.plus.map(function (v) { return '<td class="cast-heat' + tier(v) + '" data-v="' + (v == null ? '' : v) + '">' + f(v) + '</td>'; }).join('') + '</tr>';
    }).join('');
    return '<div class="wintable__scroll cast-scroll"><table class="cast-tbl cast-sort"><thead><tr>' + h + '</tr></thead><tbody>' + b + '</tbody></table></div>';
  };

  // lineups: the two fives as cards (OBS scene)
  P.lineups = function (d) {
    function col(t, x) {
      return '<div class="cast-lu is-' + t + '"><div class="cast-lu__h">' + logo(x) + '<b>' + flag(x) + esc(x.name) + '</b><span class="cast-k">' + elo(x.elo) + ' · RWA ' + sg(x.rwa, 1) + '</span></div><div class="cast-lu__p is-k"><span></span><span></span><span>FACEIT</span><span>Role+</span><span>ARK</span><span>K/D</span><span>ADR</span></div>' +
        d.players.filter(function (p) { return p.t === t; }).slice(0, 5).map(function (p) {
          return '<div class="cast-lu__p"><b>' + esc(p.n) + '</b><span class="cast-lu__r"><span class="cast-k">' + esc(p.role || '') + '</span>' + mixbar(p.mix) + '</span>' + elo(p.elo) + '<span class="cast-heat' + tier(p.rp) + '">' + f(p.rp) + '</span><span>' + f(p.ark, 2) + '</span><span>' + f(p.kd, 2) + '</span><span>' + f(p.adr, 0) + '</span></div>';
        }).join('') + '</div>';
    }
    return '<div class="cast-lus">' + col('us', d.us) + col('them', d.them) + '</div>';
  };

  function radar(a, b, solo) {
    var n = 7, R = 40, cx = 50, cy = 50, pt = function (v, i) { var r = R * clamp(((v == null ? 100 : v) - 70) / 60, 0.05, 1), th = -Math.PI / 2 + i * 2 * Math.PI / n; return (cx + r * Math.cos(th)).toFixed(1) + ',' + (cy + r * Math.sin(th)).toFixed(1); },
        ring = function (v) { var s = []; for (var i = 0; i < n; i++) s.push(pt(v, i)); return s.join(' '); }, ax = '', lab = '';
    for (var i = 0; i < n; i++) {
      var th = -Math.PI / 2 + i * 2 * Math.PI / n;
      ax += '<line class="cast-ax" x1="' + cx + '" y1="' + cy + '" x2="' + (cx + R * Math.cos(th)).toFixed(1) + '" y2="' + (cy + R * Math.sin(th)).toFixed(1) + '"/>';
      lab += '<text class="cast-axt" x="' + (cx + (R + 7) * Math.cos(th)).toFixed(1) + '" y="' + (cy + (R + 7) * Math.sin(th) + 2).toFixed(1) + '" text-anchor="middle">' + PLUS[i].replace('+', '').toUpperCase() + '</text>';
    }
    return '<svg class="cast-svg cast-radar" viewBox="-6 -4 112 108" role="img" aria-label="plus stats, 100 = league average">' + [70.01, 100, 130].map(function (v) { return '<polygon class="cast-ring' + (v === 100 ? ' is-mid' : '') + '" points="' + ring(v) + '"/>'; }).join('') + ax + lab +
      '<polygon class="cast-poly ' + (solo ? 'is-base' : 'is-them') + '" points="' + b.map(pt).join(' ') + '"/><polygon class="cast-poly is-' + (solo || 'us') + '" points="' + a.map(pt).join(' ') + '"/></svg>';
  }
  P.duels = function (d, el) {
    var one = el && el.getAttribute('data-n'), list = d.duels.filter(function (x, i) { return !one || +one === i + 1; });
    return '<div class="cast-duels' + (one ? ' is-one' : '') + '">' + list.map(function (m) {
      var a = who(d, m.us), b = who(d, m.them); if (!a || !b) return '';
      var e = a.elo != null && b.elo != null ? a.elo - b.elo : null, gap = null;
      a.plus.forEach(function (v, i) { var w = b.plus[i]; if (v != null && w != null && (gap == null || Math.abs(v - w) > Math.abs(a.plus[gap] - b.plus[gap]))) gap = i; });
      var line = function (k, x, y, n, t) { return '<div class="cast-duel__s" title="' + t + '"><span class="' + (x > y ? 'is-up' : '') + '">' + f(x, n) + '</span><span class="cast-k">' + k + '</span><span class="' + (y > x ? 'is-up' : '') + '">' + f(y, n) + '</span></div>'; };
      return '<div class="cast-duel"><div class="cast-duel__h"><span class="is-us"><b>' + esc(a.n) + '</b><span class="cast-k">' + esc(a.role || '') + ' · ' + elo(a.elo) + '</span></span><span class="cast-duel__e' + (e > 0 ? ' is-us' : e < 0 ? ' is-them' : '') + '" title="FACEIT elo, 1NT minus opponent">' + sg(e, 0) + '</span>' +
        '<span class="is-them"><b>' + esc(b.n) + '</b><span class="cast-k">' + elo(b.elo) + ' · ' + esc(b.role || '') + '</span></span></div>' +
        '<div class="cast-duel__m">' + mixbar(a.mix) + mixbar(b.mix) + '</div>' + radar(a.plus, b.plus) +
        line('Role+', a.rp, b.rp, 0, 'his own job against the players who do it, 100 = the average one') + line('ARK', a.ark, b.ark, 2, 'ARK rating on official maps') +
        (gap != null ? line(PLUS[gap], a.plus[gap], b.plus[gap], 0, 'the widest gap between the two') : '') + '</div>';
    }).join('') + '</div>';
  };

  // one player: his role and its split, the grade, and his plus stats against the average player in the same role
  P.player = function (d, el) {
    var want = el && el.getAttribute('data-p');
    if (want === 'all') return '<div class="cast-pcs">' + d.players.map(function (q) { return card(d, q); }).join('') + '</div>';
    return card(d, who(d, want) || d.players[0]);
  };
  function card(d, p) {
    var x = p.t === 'us' ? d.us : d.them, rb = roleBase(d, p.role);
    var tile = function (k, v, t) { return '<div title="' + (t || '') + '"><b>' + v + '</b><span class="cast-k">' + k + '</span></div>'; };
    return '<div class="cast-pc is-' + p.t + '"><div class="cast-pc__h">' + logo(x, 'cast-logo--l') + '<div><b>' + esc(p.n) + '</b><span class="cast-k">' + esc(x.name) + ' · ' + esc(p.role || '') + '</span>' + mixbar(p.mix, 1) + '</div></div>' +
      '<div class="cast-pc__b"><div class="cast-pc__t">' + tile('FACEIT', elo(p.elo), 'FACEIT elo') + tile('Role+', f(p.rp), 'his own job against the players who do it') + tile('ARK', f(p.ark, 2), 'official maps') +
      tile('RWA', sg(p.rwa, 1), 'round wins added a map') + tile('K/D', f(p.kd, 2), 'official maps') + tile('ADR', f(p.adr, 1), 'official maps') + tile('maps', f(p.maps), 'official maps, last 90 days') + (function () { var bi = -1; (p.plus || []).forEach(function (v, i) { if (v != null && (bi < 0 || v > p.plus[bi])) bi = i; }); return bi < 0 ? '' : tile(PLUS[bi], f(p.plus[bi]), 'his highest plus stat, on official maps'); })() + '</div>' +
      '<div class="cast-pc__r">' + radar(p.plus, rb ? rb.avg : [100, 100, 100, 100, 100, 100, 100], p.t) + '<span class="cast-k">' + (rb ? 'against the average ' + esc(/AWP/.test(p.role || '') ? 'AWPer' : p.role || 'rifler') + ' (' + rb.n + ')' : 'against league average') + '</span></div></div></div>';
  }

  P.form = function (d) {
    function strip(x, cls) {
      var res = x.res || [], w = res.filter(function (r) { return r.r === 'W'; }).length;
      return '<div class="cast-form ' + cls + '"><div class="cast-form__h">' + logo(x) + '<b>' + esc(x.name) + '</b><span class="cast-k">' + w + '-' + (res.length - w) + '</span></div><div class="cast-form__c">' + res.map(function (r) {
        var m = r.s ? (r.s[0] - r.s[1]) * 5 : (r.rf || 0) - (r.ra || 0), h = clamp(Math.abs(m) / 13 * 100, 8, 100);
        return '<span class="' + (r.r === 'W' ? 'is-w' : 'is-l') + '" title="' + esc(r.r + ' ' + (r.s ? r.s[0] + '-' + r.s[1] + ' maps' : f(r.rf) + '-' + f(r.ra)) + ' v ' + (r.opp || '') + (r.map ? ' · ' + r.map : '')) + '"><i style="height:' + h + '%"></i></span>';
      }).join('') + '</div></div>';
    }
    return '<div class="cast-forms">' + strip(d.us, 'is-us') + strip(d.them, 'is-them') + '</div>';
  };

  P.common = function (d) {
    if (!d.common.length) return '<p class="cast-none">no common opponent this season</p>';
    var cell = function (r) { return '<td class="' + (r.r === 'W' ? 'is-w' : 'is-l') + '">' + r.r + ' ' + (r.s ? r.s[0] + '-' + r.s[1] : f(r.rf) + '-' + f(r.ra)) + (r.map ? ' <span class="cast-k">' + esc(r.map) + '</span>' : '') + '</td>'; };
    return '<div class="wintable__scroll cast-scroll"><table class="cast-tbl"><thead><tr><th class="is-left">Opponent</th><th>' + esc(d.us.name) + '</th><th>' + esc(d.them.name) + '</th></tr></thead><tbody>' +
      d.common.map(function (c) { return '<tr><td class="is-left cast-nm">' + esc(c.opp) + '</td>' + cell(c.us) + cell(c.them) + '</tr>'; }).join('') + '</tbody></table></div>';
  };

  P.path = function (d) {
    var p = d.path; if (!p) return '<p class="cast-none">no bracket</p>';
    var node = function (cls, k, x) { return x ? '<div class="cast-path__n ' + cls + '"><span class="cast-k">' + k + '</span><b>' + esc(x.n) + '</b><span>v ' + esc(x.opp || 'TBD') + '</span><span class="cast-k">' + (x.at ? esc(when(x.at)) : '') + '</span></div>' : ''; };
    var odds = (p.odds || []).filter(function (o) { return o.p < 1; });
    return '<div class="cast-path"><div class="cast-path__now"><span class="cast-k">tonight</span><b>' + esc(d.us.name) + ' v ' + esc(d.them.name) + '</b><span>' + f(nowP(d)) + '% · ' + f(100 - nowP(d)) + '%</span></div>' +
      '<div class="cast-path__f">' + node('is-w', 'win', p.win) + node('is-l', 'lose', p.lose) + '</div></div>' +
      (odds.length ? '<div class="cast-odds">' + odds.map(function (o) { return '<div title="chance 1NT plays this bracket match"><span class="cast-k">' + esc(o.n) + '</span><span class="cast-odds__b' + (o.g === 1 ? ' is-ub' : '') + '"><i style="width:' + clamp(o.p * 100, 1, 100) + '%"></i></span><span>' + (o.p * 100 < 1 ? '<1' : f(o.p * 100)) + '%</span></div>'; }).join('') + '</div>' : '') +
      '<div class="cast-rw">' + (p.reward || []).map(function (r) { return '<span class="cast-chip">top ' + r.top + ' · ' + esc(r.s) + '</span>'; }).join('') + '</div>';
  };

  P.keys = function (d, el) {
    var one = el && el.getAttribute('data-n');
    if (one === 'rotate') { var i = Math.floor(Date.now() / 12000) % Math.max(1, d.keys.length); return '<p class="cast-lower">' + esc(d.keys[i] || '') + '</p>'; }
    return '<ul class="cast-keys">' + d.keys.map(function (k) { return '<li>' + esc(k) + '</li>'; }).join('') + '</ul>';
  };

  // interview topics: the numbers that stand out, before the match from league maps and after each map from its box score
  P.topics = function (d) {
    var L = liveOf(d), pre = [], post = [], PL = ['Entry+', 'Duel+', 'Multi+', 'Clutch+', 'Util+', 'AWP+', 'Surv+'];
    d.players.filter(function (p) { return p.t === 'us'; }).forEach(function (p) {
      var rb = roleBase(d, p.role), hi = null, lo = null; if (!rb || !p.maps) return;
      p.plus.forEach(function (v, i) { var b = rb.avg[i]; if (v == null || b == null || (i === 5 && !/AWP/.test(p.role || ''))) return; var g = v - b; if (hi == null || g > hi[1]) hi = [i, g, v, b]; if (lo == null || g < lo[1]) lo = [i, g, v, b]; });
      var nm = /AWP/.test(p.role || '') ? 'AWPer' : p.role || 'rifler';
      if (hi && hi[1] >= 8) pre.push([hi[1], p.n + ': ' + PL[hi[0]] + ' ' + hi[2] + ' against ' + hi[3] + ' for the average ' + nm + ', over ' + p.maps + ' official maps']);
      if (lo && lo[1] <= -8) pre.push([-lo[1] - 1, p.n + ': ' + PL[lo[0]] + ' ' + lo[2] + ' against ' + lo[3] + ' for the average ' + nm]);
      if (p.rp != null && Math.abs(p.rp - 100) >= 10) pre.push([Math.abs(p.rp - 100), p.n + ': Role+ ' + p.rp + ' as ' + (nm === 'AWPer' || nm === 'entry' ? 'an ' : 'a ') + nm]);
    });
    d.maps.forEach(function (m) { var n = m.us.w + m.us.l; if (n >= 3 && (m.us.w / n >= .7 || m.us.w / n <= .3)) pre.push([8 + n, m.map + ': ' + d.us.name + ' ' + m.us.w + '-' + m.us.l + ' this season, ' + f(m.p) + '% to win it against ' + d.them.name]); });
    d.duels.forEach(function (m) { var a = who(d, m.us), b = who(d, m.them); if (a && b && a.rp != null && b.rp != null && Math.abs(a.rp - b.rp) >= 8) pre.push([Math.abs(a.rp - b.rp) * .8, a.n + ' (' + f(a.rp) + ' Role+) against ' + b.n + ' (' + f(b.rp) + '), both ' + (a.role === b.role ? a.role + 's' : 'in the same spot')]); });
    (L && L.box ? L.box : []).forEach(function (m) {
      m.players.filter(function (p) { return p.t === 'us'; }).forEach(function (p) {
        var q = who(d, p.n), v = q ? vs(p.adr, q.adr) : null;
        if (v != null && Math.abs(v) >= 20) post.push([Math.abs(v), p.n + ' on ' + m.map + ': ' + p.k + '-' + p.d + ', ' + f(p.adr, 0) + ' ADR, ' + sg(v, 0) + '% against his league ADR (' + f(q.adr, 1) + ')']);
        if (p.cl >= 2) post.push([30 + p.cl * 5, p.n + ' on ' + m.map + ': ' + p.cl + ' clutch rounds won']);
        if (p.ent >= 5) post.push([20 + p.ent * 3, p.n + ' on ' + m.map + ': ' + p.ent + ' opening duels won']);
      });
      post.push([25, m.map + ': ' + d.us.name + ' ' + f(m.us) + '-' + f(m.them) + (function () { var x = d.maps.filter(function (y) { return y.map === m.map; })[0]; return x ? ', ' + f(x.p) + '% before the match' : ''; })()]);
    });
    var ul = function (t, a) { return a.length ? '<p class="cast-k">' + t + '</p><ul class="cast-keys">' + a.sort(function (x, y) { return y[0] - x[0]; }).slice(0, 8).map(function (x) { return '<li>' + esc(x[1]) + '</li>'; }).join('') + '</ul>' : ''; };
    return (ul('after the map', post) + ul('before the match', pre)) || '<p class="cast-none">nothing stands out yet</p>';
  };
  P.box = function (d, el) {
    var L = liveOf(d), bx = L && L.box ? L.box : [], one = el && el.getAttribute('data-m');
    if (one) bx = one === 'last' ? bx.slice(-1) : bx.filter(function (x, i) { return +one === i + 1; });
    if (!bx.length) return '<p class="cast-none">box scores post here as each map finishes</p>';
    var cols = [['K', 'k'], ['D', 'd'], ['A', 'a'], ['+/−', null, 'kills minus deaths'], ['ADR', 'adr', 'damage a round'], ['HS%', 'hs'], ['3K+', 'k3', 'rounds with three or more kills'], ['Entry', 'ent', 'opening duels won'], ['Clutch', 'cl', '1v1 and 1v2 rounds won'], ['MVP', 'mvp', 'round MVPs']];
    return bx.map(function (m) {
      var top = m.players.slice().sort(function (a, b) { return (b.k - b.d) + b.adr / 20 - ((a.k - a.d) + a.adr / 20); })[0];
      return '<div class="cast-box"><div class="cast-box__h"><b>' + esc(m.map || '') + '</b><span class="' + (m.win ? 'is-w' : 'is-l') + '">' + esc(d.us.name) + ' ' + f(m.us) + '-' + f(m.them) + ' ' + esc(d.them.name) + '</span></div>' +
        '<div class="wintable__scroll cast-scroll"><table class="cast-tbl cast-sort"><thead><tr><th class="is-left" data-k="0">Player</th><th class="is-left" data-k="1">Team</th>' + cols.map(function (c, i) { return '<th data-k="' + (i + 2) + '"' + (c[2] ? ' title="' + esc(c[2]) + '"' : '') + '>' + c[0] + '</th>'; }).join('') + '</tr></thead><tbody>' +
        m.players.slice().sort(function (a, b) { return (a.t === 'us' ? 0 : 1) - (b.t === 'us' ? 0 : 1) || b.k - a.k; }).map(function (p) {
          return '<tr class="is-' + p.t + (p === top ? ' is-top' : '') + '"><td class="is-left cast-nm" data-v="' + esc(p.n) + '">' + esc(p.n) + '</td><td class="is-left" data-v="' + esc(p.t) + '">' + logo(p.t === 'us' ? d.us : d.them, 'cast-logo--s') + '</td>' +
            cols.map(function (c) { var v = c[1] ? p[c[1]] : p.k - p.d; return '<td data-v="' + v + '">' + (c[1] ? f(v, c[1] === 'adr' ? 1 : 0) : sg(v)) + '</td>'; }).join('') + '</tr>';
        }).join('') + '</tbody></table></div></div>';
    }).join('');
  };

  // ---- live rounds from the caster's own CS2 client (static/1nt/gsi/1nt-gsi.mjs on his machine, read only with ?gsi=1)
  function gsiOf(d) {
    var G = C.gsi; if (!G || !G.players || !G.players.length || Date.now() - Date.parse(G.asof) > 10 * 60e3) return null;
    var side = {}, n = { CT: 0, T: 0 };
    G.players.forEach(function (p) { var q = who(d, p.n); if (q && q.t === 'us' && n[p.team] != null) n[p.team]++; });
    var us = n.T > n.CT ? 'T' : 'CT', sc = function (k) { return (k === 'CT' ? G.ct : G.t) || { score: 0 }; };
    return { G: G, us: us, su: sc(us).score, st: sc(us === 'CT' ? 'T' : 'CT').score,
      rows: G.players.filter(function (p) { return p.team === 'CT' || p.team === 'T'; }).map(function (p) { var q = who(d, p.n) || {}, h = p.h[G.half - 1] || {}; return { p: p, h: h, t: p.team === us ? 'us' : 'them', base: q.adr == null ? null : q.adr, role: q.role || null }; }) };
  }
  function vs(x, base) { return x == null || !base ? null : Math.round((x / base - 1) * 100); }
  // this map by player: the whole map and the current half, with ADR against his own league ADR
  P.live = function (d) {
    var g = gsiOf(d); if (!g) return '<p class="cast-none">waiting for the CS2 relay</p>';
    var G = g.G, H = 'H' + G.half, cols = [['Player', 0], ['K', 0], ['D', 0], ['A', 0], ['ADR', 'damage a round this map'], ['League', 'his ADR on official maps'], ['v league', 'this map against his league ADR'], ['Util', 'grenades thrown this map'],
      [H + ' K', 'kills this half'], [H + ' ADR', 'damage a round this half'], [H + ' v league', 'this half against his league ADR'], [H + ' util', 'grenades thrown this half']];
    var pct = function (v) { return '<td class="cast-heat' + (v == null ? '' : v >= 25 ? ' is-5' : v >= 10 ? ' is-4' : v <= -25 ? ' is-1' : v <= -10 ? ' is-2' : '') + '" data-v="' + (v == null ? '' : v) + '">' + (v == null ? '–' : sg(v, 0) + '%') + '</td>'; };
    var td = function (v, n) { return '<td data-v="' + (v == null ? '' : v) + '">' + f(v, n) + '</td>'; };
    return '<div class="cast-live__h"><b class="is-us">' + esc(d.us.name) + ' ' + g.su + '</b><span class="cast-k">' + esc(String(G.map || '').replace(/^de_/, '')) + ' · round ' + G.round + ' · half ' + G.half + '</span><b class="is-them">' + g.st + ' ' + esc(d.them.name) + '</b></div>' +
      '<div class="wintable__scroll cast-scroll"><table class="cast-tbl cast-sort"><thead><tr>' + cols.map(function (c, i) { return '<th data-k="' + i + '"' + (c[1] ? ' title="' + c[1] + '"' : '') + (i ? '' : ' class="is-left"') + '>' + c[0] + '</th>'; }).join('') + '</tr></thead><tbody>' +
      g.rows.sort(function (a, b) { return (a.t === 'us' ? 0 : 1) - (b.t === 'us' ? 0 : 1) || (b.p.adr || 0) - (a.p.adr || 0); }).map(function (r) {
        var p = r.p, h = r.h;
        return '<tr class="is-' + r.t + '"><td class="is-left cast-nm" data-v="' + esc(p.n) + '">' + esc(p.n) + '</td>' + td(p.k) + td(p.d) + td(p.a) + td(p.adr, 1) + td(r.base, 1) + pct(vs(p.adr, r.base)) + td(p.util) + td(h.k) + td(h.adr, 1) + pct(vs(h.adr, r.base)) + td(h.util) + '</tr>';
      }).join('') + '</tbody></table></div>';
  };
  // one line at a time for round breaks and pauses: the biggest numbers of the half, a new one every 12 seconds
  function facts(d) {
    var g = gsiOf(d), out = []; if (!g) return out;
    var H = g.G.half === 1 ? 'first half' : 'second half';
    g.rows.forEach(function (r) {
      var h = r.h, p = r.p; if (!h.rounds || h.rounds < 4) return;
      var v = vs(h.adr, r.base);
      if (v != null && Math.abs(v) >= 20) out.push({ w: Math.abs(v) + (r.t === 'us' ? 10 : 0), t: r.t, n: p.n, big: sg(v, 0) + '%', k: 'ADR v league', line: h.k + ' kills and ' + f(h.adr, 0) + ' ADR in the ' + H + ' · league ADR ' + f(r.base, 1) });
      if (h.util >= h.rounds * 2.5) out.push({ w: 20 + h.util / h.rounds * 8, t: r.t, n: p.n, big: f(h.util), k: 'util thrown', line: f(h.util) + ' grenades in ' + h.rounds + ' rounds of the ' + H });
      if (h.k >= h.rounds) out.push({ w: 40 + h.k * 2, t: r.t, n: p.n, big: f(h.k), k: 'kills', line: h.k + ' kills in ' + h.rounds + ' rounds of the ' + H + (h.adr != null ? ' · ' + f(h.adr, 0) + ' ADR' : '') });
    });
    return out.sort(function (a, b) { return b.w - a.w; }).slice(0, 8);
  }
  P.pop = function (d) {
    var fs = facts(d); if (!fs.length) return '';
    var x = fs[Math.floor(Date.now() / 12e3) % fs.length];
    return '<div class="cast-pop is-' + x.t + '"><div class="cast-pop__b"><b>' + x.big + '</b><span class="cast-k">' + x.k + '</span></div><div class="cast-pop__t"><b>' + esc(x.n) + '</b><span>' + esc(x.line) + '</span></div></div>';
  };

  // the OBS browser sources: every scene, and a card for each player of the two fives
  P.sources = function (d, el) {
    var base = el.getAttribute('data-base') || '/1nt/cast/', S = [['bug', 'scorebug'], ['matchup', 'matchup'], ['maps', 'map pool'], ['veto', 'veto'], ['lineups', 'lineups'], ['wp', 'win chance'], ['form', 'form'], ['path', 'bracket path'], ['box', 'box score, last map'], ['lower', 'lower third'], ['rotate', 'pre-show loop']];
    S.push(['bug&gsi=1', 'scorebug with rounds (relay)'], ['live&gsi=1', 'this map, live (relay)'], ['pop&gsi=1', 'pop-up stat (relay)']);
    (d.duels || []).forEach(function (m, i) { S.push(['duel&n=' + (i + 1), 'duel: ' + m.us + ' v ' + m.them]); });
    (d.players || []).forEach(function (p) { S.push(['player&p=' + encodeURIComponent(p.n), 'player: ' + p.n]); });
    return '<div class="cast-src">' + S.map(function (x) { var u = base + '?s=' + x[0]; return '<div><a href="' + esc(u) + '&bg=1" target="_blank" rel="noopener">' + esc(x[1]) + '</a><button type="button" data-cast-copy="' + esc(u) + '">copy</button></div>'; }).join('') + '</div>';
  };

  // ---- draw, sort, poll
  function draw() {
    var d = C.d; if (!d) return;
    [].forEach.call(document.querySelectorAll('[data-cast]'), function (el) {
      var fn = P[el.getAttribute('data-cast')]; if (!fn) return;
      var name = el.getAttribute('data-cast'), win = el.closest('.win.cast'), html;
      if (d.match) { html = fn(d, el); if (win) win.hidden = false; }
      else {
        // no match on file: the hub keeps its head window (the bracket slot 1NT waits in, when there is one) and the scene
        // list; an OBS scene draws the slot once
        var lead = name === 'head' || (!win && el === el.parentElement.querySelector('[data-cast]'));
        html = name === 'sources' ? fn(d, el) : lead ? (d.pending ? P.pending(d) : '<p class="cast-none">no match scheduled</p>') : '';
        if (win) win.hidden = !(lead || name === 'sources');
      }
      if (el.__h !== html) { el.__h = html; el.innerHTML = html; if (el.__sort) sortBy(el, el.__sort[0], el.__sort[1]); }
    });
    [].forEach.call(document.querySelectorAll('[data-cast-asof]'), function (el) {
      var L = liveOf(d); el.textContent = (L ? 'live file ' + ago(L.asof) + ' · ' : '') + 'preview ' + ago(d.asof);
    });
  }
  function ago(t) { var m = Math.round((Date.now() - Date.parse(t)) / 60e3); return isNaN(m) ? '' : m < 1 ? 'just now' : m < 90 ? m + ' min ago' : Math.round(m / 60) + ' h ago'; }
  function sortBy(el, k, dir) {
    [].forEach.call(el.querySelectorAll('table.cast-sort'), function (tb) {
      var rows = [].slice.call(tb.tBodies[0].rows);
      rows.sort(function (a, b) {
        var x = a.cells[k].getAttribute('data-v'), y = b.cells[k].getAttribute('data-v'), nx = parseFloat(x), ny = parseFloat(y);
        if (x === '') return 1; if (y === '') return -1;
        return (isNaN(nx) || isNaN(ny) ? x.localeCompare(y) : nx - ny) * dir;
      }).forEach(function (r) { tb.tBodies[0].appendChild(r); });
      [].forEach.call(tb.tHead.rows[0].cells, function (th, i) { if (i === k) th.setAttribute('aria-sort', dir > 0 ? 'ascending' : 'descending'); else th.removeAttribute('aria-sort'); });
    });
  }
  document.addEventListener('click', function (e) {
    var th = e.target.closest && e.target.closest('table.cast-sort th[data-k]'); if (!th) return;
    var el = th.closest('[data-cast]'), k = +th.getAttribute('data-k'), cur = el.__sort, dir = cur && cur[0] === k ? -cur[1] : (k < 3 ? 1 : -1);
    el.__sort = [k, dir]; sortBy(el, k, dir);
  });
  document.addEventListener('click', function (e) {
    var b = e.target.closest && e.target.closest('[data-cast-copy]'); if (!b) return;
    var u = new URL(b.getAttribute('data-cast-copy'), location.href).href, done = function () { var t = b.textContent; b.textContent = 'copied'; setTimeout(function () { b.textContent = t; }, 1200); };
    if (navigator.clipboard && navigator.clipboard.writeText) navigator.clipboard.writeText(u).then(done, function () {}); else { var i = document.createElement('input'); i.value = u; document.body.appendChild(i); i.select(); try { document.execCommand('copy'); done(); } catch (x) {} i.remove(); }
  });

  function getJSON(u, opt) { return fetch(u, opt || { cache: 'no-store' }).then(function (r) { if (!r.ok) throw new Error(r.status); return r.json(); }); }
  function loadCast() { return getJSON((window.__castBase || '') + '/data/cast.json?t=' + Math.floor(Date.now() / 6e4)).then(function (d) { C.d = d; draw(); }).catch(function () {}); }
  // a match is hot from 30 minutes before the start until 20 minutes after its result
  function hot() {
    var d = C.d; if (!d || !d.match) return false;
    var now = Date.now(), L = liveOf(d);
    if (L && L.winner) return now < Date.parse(L.asof) + 20 * 60e3;
    return now > d.match.at - 30 * 60e3 && now < d.match.at + 6 * 3600e3;
  }
  // live/1nt.json: GitHub's API serves the file within a minute of the commit but allows 60 reads an hour from one address, so it
  // is read every 150 s while the match is hot (and shared between the hub's windows and scenes through local storage); the raw
  // host (cached 5 minutes) covers the rest and any refusal.
  function loadLive() {
    var h = hot(), key = 'ark-cast-live', c = null;
    try { c = JSON.parse(localStorage.getItem(key) || 'null'); } catch (e) { c = null; }
    if (c && Date.now() - c.t < (h ? 140e3 : 280e3)) { C.live = c.v; draw(); return Promise.resolve(); }
    var raw = function () { return getJSON('https://raw.githubusercontent.com/' + REPO + '/main/' + FILE); };
    var api = function () { return getJSON('https://api.github.com/repos/' + REPO + '/contents/' + FILE + '?ref=main', { headers: { Accept: 'application/vnd.github.raw+json' } }); };
    return (h ? api().catch(raw) : raw()).then(function (v) {
      C.live = v; try { localStorage.setItem(key, JSON.stringify({ t: Date.now(), v: v })); } catch (e) {}
      draw();
    }).catch(function () {});
  }
  C.draw = draw; C.parts = P;
  C.start = function () {
    loadCast().then(loadLive);
    setInterval(function () { loadLive(); }, 30e3);
    setInterval(loadCast, 5 * 60e3);
    setInterval(draw, 12e3);   // rotating lower third, "ago" stamps
    // the caster's own machine only: ?gsi=1 (or ?gsi=<port>) reads the local relay every two seconds
    var gq = new URLSearchParams(location.search).get('gsi');
    if (gq) { var gu = 'http://127.0.0.1:' + (+gq > 1 ? +gq : 3111) + '/state', gp = function () { getJSON(gu).then(function (v) { C.gsi = v; draw(); }).catch(function () {}); }; gp(); setInterval(gp, 2e3); }
  };
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', C.start); else C.start();
})();
