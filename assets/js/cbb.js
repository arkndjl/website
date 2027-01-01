// Copyright (c) 2025-2026 Noah Dengler. All rights reserved. See LICENSE.
(function () {
  if (window.__arkCbb) return; window.__arkCbb = true;
  var PER = 50, NOW = null, PAST = null, OVERSEAS = {}, WKFROM = null;
  // a player's stable key for links (#<board>:p=<key>): his ESPN id, else his Basketball-Reference page, else name and team
  function slug(s) { return String(s || '').toLowerCase().replace(/[^a-z0-9]+/g, '-').replace(/^-|-$/g, ''); }
  function pid(r) {
    var l = r.links || {}, m = /\/id\/(\d+)/.exec(l.espn || ''), b = /\/players\/([^/.]+)/.exec(l.bbref || '');
    return m ? 'e' + m[1] : b ? 'b' + b[1] : slug(r.name + ' ' + r.team) + (r.season ? '-' + r.season : '');
  }
  window.__arkCbbPid = pid;
  function esc(s) { return String(s == null ? '' : s).replace(/[&<>"]/g, function (c) { return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]; }); }
  function f1(x) { return x == null ? '' : (+x).toFixed(1); }
  // the provisional badge (partials/prov.html, the same on every board); why = the tooltip's reason
  var PROV = {{ partial "prov.html" (dict "why" "@@") | jsonify }};
  function prov(why) { return PROV.replace('@@', esc(why)); }
  function sgn(x) { var s = Math.abs(+x).toFixed(1); return (+s === 0 ? '' : x > 0 ? '+' : '−') + s; }
  function inches(h) { var m = /^(\d)\D+(\d+(?:\.\d+)?)/.exec(h || ''); return m ? m[1] * 12 + +m[2] : ''; }
  // measured height (barefoot, quarter inches) and weight with the listing and source mix on hover (scripts/measure.py)
  function ftin(x) { var q = Math.round(x * 4) / 4, ft = Math.floor(q / 12), i = q - 12 * ft; return ft + "' " + (+i.toFixed(2)) + '"'; }
  function mixTxt(m) { return Object.keys(m || {}).map(function (k) { return k + ' ' + Math.round(m[k] * 100) + '%'; }).join(', '); }
  function size(r, past) {
    if (r.mht == null || past) return esc(r.ht || '—') + (past ? '' : ' / ' + esc(r.wt || '—'));
    var m = r.msrc || {}, t = 'listed ' + (r.ht || '—') + ' / ' + (r.wt || '—') + '; height: ' + mixTxt(m.ht || m) + (m.wt ? '; weight: ' + mixTxt(m.wt) : '');
    return '<span title="' + esc(t) + '">' + esc(ftin(r.mht)) + ' / ' + (r.mwt != null ? Math.round(r.mwt) : '—') + '</span>';
  }
  function pct(x) { return x == null ? '' : x < 0.005 ? '&lt;1%' : Math.min(99, Math.round(x * 100)) + '%'; }
  var dim = '<span class="cfb__dim">—</span>';
  var CLS = { 1: 'Fr', 2: 'So', 3: 'Jr', 4: 'Sr', 5: 'Gr' };
  var ROLEPOS = { 'Pure PG': 'G', 'Scoring PG': 'G', 'Combo G': 'G', 'Wing G': 'G', 'Wing F': 'F', 'Stretch 4': 'F', 'PF/C': 'C', 'C': 'C' };
  // projected NBA position (scripts/cbb_nbapos.py, display only): npos = [odds at PG..C, expected position, change group, its odds].
  // Shown: the top three at 10%+ (held out, a position shown at 10%+ took 5%+ of his NBA minutes 84% of the time; at 5%+, 77%)
  var NPOS = ['PG', 'SG', 'SF', 'PF', 'C'];
  function nposLine(r) {
    return r.npos ? r.npos[0].map(function (v, k) { return [v, NPOS[k]]; }).filter(function (x) { return x[0] >= 0.1; })
      .sort(function (a, b) { return b[0] - a[0]; }).slice(0, 3).map(function (x) { return x[1] + ' ' + Math.round(x[0] * 100) + '%'; }).join(' · ') : '';
  }
  function moveChip(r) { return r.npos && r.npos[2] ? '<span class="cfb__movechip" title="NBA position: ' + esc(nposLine(r)) + '. ' + esc(r.npos[2]) + ' ' + Math.round(r.npos[3] * 100) + '%">⇄' + esc(r.npos[2]) + '</span>' : ''; }
  function face(src, w) { return src ? 'https://a.espncdn.com/combiner/i?img=' + encodeURIComponent(src.replace(/^https?:\/\/a\.espncdn\.com/, '')) + '&w=' + w + '&h=' + Math.round(w * 0.727) + '&scale=crop&cquality=60' : null; }
  // a row with no photo (or one that fails) keeps the neutral frame so names line up; a card without one drops it
  function faceHtml(src, cls, w) { var u = face(src, w), row = cls === 'pxframe--row'; return u || row ? '<span class="pxframe ' + cls + '"><img src="' + esc(u || '/img/face.svg') + '" alt="" loading="lazy" onerror="' + (row ? 'this.onerror=null;this.src=\'/img/face.svg\'' : 'this.parentNode.remove()') + '"></span>' : ''; }
  function tierOf(v) { return Math.max(20, Math.floor(v / 5) * 5); }   // chip colour: the 5-point band the FV sits in
  // badges (scripts/cbb_badges.py, the football board's medals): [name, tier letter, percentile, stat], best first, from
  // last college season, percentiles within his role family (guards, wings, bigs); only badges that predicted NBA value
  // beyond the FV model held out (scripts/cbb_badge_backtest.py)
  var TIER = { p: 'Platinum', g: 'Gold', s: 'Silver', b: 'Bronze' }, FAM = { 'Pure PG': 'guards', 'Scoring PG': 'guards', 'Combo G': 'guards', 'Wing G': 'wings', 'Wing F': 'wings', 'Stretch 4': 'bigs', 'PF/C': 'bigs', 'C': 'bigs' };
  function nth(n) { var t = n % 100 >= 11 && n % 100 <= 13 ? 'th' : ['th', 'st', 'nd', 'rd'][n % 10] || 'th'; return n + t; }
  function badgeLine(b, r) { return TIER[b[1]] + ' ' + b[0] + ': ' + nth(b[2]) + ' pct among ' + (FAM[r.role] || 'his role') + ', ' + b[3] + ' last season (regressed by volume)'; }
  function medals(r) { return r.bdg && r.bdg.length ? '<span class="cfb__medals" title="' + esc(r.bdg.map(function (b) { return badgeLine(b, r); }).join('\n') + '\npredictive of NBA value beyond FV; not in FV') + '">' + r.bdg.slice(0, 4).map(function (b) { return '<i class="cfb__medal cfb__medal--' + b[1] + '"></i>'; }).join('') + '</span>' : ''; }
  function badgeChips(r) { return r.bdg && r.bdg.length ? '<p class="cfb__badges">' + r.bdg.map(function (b) { return '<span class="cfb__bdg cfb__bdg--' + b[1] + '" title="' + esc(badgeLine(b, r)) + '">' + TIER[b[1]] + ' ' + esc(b[0]) + '</span>'; }).join('') + '</p>' : ''; }
  function outcome(r) {
    if (r.outcome == null && !r.draft) return '<span class="cfb__dim" title="career not finished: no NBA role to score yet">' + (r.intl && r.june ? 'June board #' + r.june : 'open') + '</span>';
    var pick = r.draft ? ' · #' + r.pick + " '" + String(r.draft).slice(2) : '';
    var xp = r.nbaRole && /^peak ARKPM ([+-][\d.]+)/.exec(r.nbaRole);
    return '<span title="' + esc((r.nbaRole || 'not yet scored') + (r.draft ? ', pick ' + r.pick + ' in ' + r.draft : r.intl ? (r.june ? ', June board #' + r.june : '') : ', undrafted')) + '">' +
      (r.outcome != null ? '<span class="fv-chip" data-fv="' + tierOf(r.outcome) + '">' + r.outcome + '</span> ' : '') + '<span class="cfb__dim">' +
      (r.outcome == null ? 'in NBA' : xp ? 'ARKPM ' + xp[1] : r.outcome > 20 ? 'NBA' : 'non-NBA') + pick + '</span></span>';
  }
  // a D-II / D-III player (static/data/cbb-lowdiv.json): the 20 floor until he reaches D-I, D-1% in place of xARKPM
  // this season's ARKPM (rARKPM, scripts/cbb_tabs.py board_cols; BPM when the column is missing); a dash under BPM_MIN minutes, pARKPM and xARKPM on hover
  var BPM_MIN = 50;
  function bpmNow(r) { var n = r.now; return n && n.bpm != null && n.gp * n.mpg >= BPM_MIN ? (r.xpm != null ? r.xpm : n.bpm) : null; }
  function bpmCell(r) {
    var b = bpmNow(r), n = r.now, m = n ? Math.round(n.gp * n.mpg) : 0;
    var t = (n ? m + ' min this season' : 'no D-I minutes this season') + (r.pxpm != null ? '; pARKPM ' + sgn(r.pxpm) : '') + (r.xbpm != null ? '; xARKPM ' + sgn(r.xbpm) : '');
    return '<td class="cfb__num" title="' + esc(t) + '">' + (b == null ? dim : '<span class="' + (b >= 0 ? '' : 'cfb__down') + '">' + sgn(b) + '</span>') + '</td>';
  }
  // college OVR (static/data/ovr/cbb.json, scripts/cbb_ovr.py): the 0-99 grade of next season's college production, read from pxn
  function covCell(r) {
    return '<td class="cfb__num"' + (r.covV != null ? ' title="pARKPM ' + esc(sgn(r.covV)) + '"' : '') + '>' + (r.cov == null ? dim : r.cov) + '</td>';
  }
  var LOWTAG = { 'D-II': 'NCAA Division II', 'D-III': 'NCAA Division III' };
  function rowHtml(r, rk, prk, past, up) {
    var fv = r.fv, tier = tierOf(r.fv);
    return '<tr data-i="' + r.i + '">' +
      '<td class="cfb__rk"' + (rk !== r.ovr ? ' title="#' + r.ovr + ' overall"' : '') + '>' + rk + '</td>' +
      '<td class="cfb__name">' + faceHtml(r.photo, 'pxframe--row', 96) + '<button type="button" class="cfb__who" aria-expanded="false">' + esc(r.name) + '</button>' + medals(r) +
      (r.src === 'bt' ? prov('not on the preseason board (in this season\'s box scores only). Graded up from the 20 floor on height, weight and BMI, class, age, recruiting rank, conference and team, then on his line as the minutes come in') : r.new && !past && !(r.now && r.now.gp * r.now.mpg >= BPM_MIN) ? '<span class="cfb__divtag" title="newcomer: no D-I minutes yet (graded on recruiting and size until his line comes in)">NEW</span>' : '') +
      (r.intl ? '<span class="cfb__divtag cfb__divtag--intl" title="international: graded on the draft boards and his pro league line, adjusted for league strength and minutes">INTL</span>' : '') +
      (r.low ? '<span class="cfb__divtag" title="' + esc(LOWTAG[r.div] || r.div) + ': D-1% ' + pct(r.d1P) + '">' + esc(r.div) + '</span>' + prov('below D-I: graded on his projected first D-I season, its class and D-1%') : '') + '</td>' +
      '<td class="fv cfb__g"><span class="fv-chip" data-fv="' + tier + '" title="mean outcome ' + (+r.fvx).toFixed(2) + '">' + fv + '</span></td>' +
      (past || !WKFROM ? '' : r.wkm ? window.__wk.pos(r.wk, r.wr, r.w0, WKFROM) : window.__wk.none) +
      '<td class="cfb__pos-cell cfb__g"' + (r.role ? ' title="' + esc(r.role) + ' (Barttorvik role, last season)"' : '') + '>' + esc(r.pos) + (prk ? '<span title="rank at position, players in view, by FV">' + prk + '</span>' : '') +
        moveChip(r) + (r.role ? '<span class="cfb__dim gfx-off">·' + esc(r.role) + '</span>' : '') + '</td>' +
      '<td class="cfb__team">' + (r.logo ? '<img class="cfb__logo" src="' + esc(r.logo) + '" alt="" width="20" height="20" loading="lazy">' : '') + '<span>' + esc(r.team) + '</span></td>' +
      '<td>' + esc(r.cls || '—') + '</td>' +
      (past ? '' : '<td class="cfb__num">' + (r.age != null ? (+r.age).toFixed(1) : r.ageEst != null ? '<span class="cfb__dim" title="estimated from class year (no birth date yet)">~' + f1(r.ageEst) + '</span>' : '—') + '</td>') +
      '<td class="cfb__num">' + size(r, past) + '</td>' +
      '<td class="cfb__num cfb__g">' + (r.nbaP == null ? dim : pct(r.nbaP)) + '</td>' +
      (past ? '<td>' + outcome(r) + '</td>' : up ? '<td class="cfb__num">' + (r.d1P == null ? dim : pct(r.d1P)) + '</td>' : bpmCell(r) + covCell(r)) + '</tr>';
  }

  // historical comps (static/data/cbb-comps.json, scripts/cbb_comps.py): his nearest preseason profiles on the 2009-19
  // boards and what they did in the NBA. Fetched with the first open dropdown. A comp file row: [name, school, season,
  // class, FV, NBA role, pick, draft year]
  var COMPS_URL = null, COMPS = {};
  var COMP_TIP = 'comps: the nearest preseason profiles on the 2009-19 boards (players out of college by 2020), each player once. Returners by last-season production (BPM, PORPAG), age and seasons played, recruiting rank, height and conference; newcomers by recruiting rank and grades, height and class (weights picked by how well the comps\' NBA outcomes predict, classes held out). The shares are his 100 nearest; the three shown are his nearest who reached the NBA. Descriptive: the comp mix did not improve FV held out, so it does not move FV.';
  var COMP_TIP_INTL = 'comps: the nearest draft-day profiles among the 2009-20 internationals on the final boards (277), each player once, by June board rank, the international model\'s out-of-fold E[FV] and position group. The shares are his 50 nearest; the three shown are his nearest who reached the NBA. Descriptive: does not move FV.';
  function compsHtml(r) { return r.src === 'bt' || r.low ? '' : '<div class="cfb__comps" data-comps="' + esc(r.name + '|' + r.team) + '"' + (r.intl ? ' data-comps-intl' : '') + '></div>'; }
  function compRow(c) {
    var pick = c[6] ? '#' + c[6] + " '" + String(c[7]).slice(2) : 'undrafted';
    return '<li><b>' + esc(c[0]) + '</b> <span class="cfb__dim">' + [esc(c[1]), (c[2] - 1) + '-' + String(c[2]).slice(2), esc(c[3])].filter(Boolean).join(' ') + '</span> · <span class="fv-chip" data-fv="' + tierOf(c[4]) + '">' + Math.round(c[4]) + '</span> ' + esc(c[5]) + ' · ' + pick + '</li>';
  }
  function fillComps(root) {
    var el = root && root.querySelector('[data-comps]'); if (!el || !COMPS_URL) return;
    var intl = el.hasAttribute('data-comps-intl'), u = intl ? COMPS_URL.replace(/cbb-comps\.json$/, 'cbb-comps-intl.json') : COMPS_URL;
    (COMPS[u] || (COMPS[u] = window.__arkJson(u).catch(function () { return null; }))).then(function (d) {
      var e = d && d.players[el.getAttribute('data-comps')]; if (!e) { el.remove(); return; }
      var m = e[e.length - 1], pc = function (x) { return Math.round(x * 100) + '%'; }, near = e.slice(0, -1);
      el.title = intl ? COMP_TIP_INTL : COMP_TIP;
      el.innerHTML = '<p class="cfb__past"><span class="cfb__pastk">Comps</span><span>his ' + m[0] + ' nearest profiles: ' + pc(m[1]) + ' NBA, ' + pc(m[2]) + ' NBA starters (FV 45+), ' + pc(m[3]) + ' All-Star level (FV 60+)</span></p>' +
        (near.length ? '<ul class="cfb__compl">' + near.map(function (x) { return compRow(d.pool[x[0]]); }).join('') + '</ul>' : '');
    });
  }

  // what the FV inputs add up to, and the steps from there to the headline (FV inputs audit, Nov 2 2026)
  function n2(x) { return (+x).toFixed(2); }
  function toFv(r) {
    return (r.fvg != null ? 'grade ' + (+r.fvg).toFixed(1) + ' → ' : '') + 'FV ' + r.fv + ', the mean of that grade\'s outcome odds (' + n2(r.fvx) + ')' + (r.fv - r.fvx > 0.6 ? ' with the top of the scale stretched' : '');
  }
  function fvNote(r, sum) {
    var s = (sum >= 0 ? '+ ' : '− ') + n2(Math.abs(sum));
    if (r.src === 'bt') return 'provisional grade (not on the preseason board): each bar is its move in the grade above the 20 floor, so 20 ' + s + ' = ' + toFv(r) +
      '. The drivers are a ridge fit of the board\'s grades on its low-information players; this season\'s line, graded by the board\'s model, takes over as his minutes come in.';
    var who = r.intl ? 'an average international' : 'an average D-I ' + (r.new ? 'newcomer' : 'returner');
    var add = r.e != null ? ' (' + n2(r.e - sum) + ') ' + s + ' = E[FV] ' + n2(r.e) : ' (inputs sum ' + s + ')';
    if (r.intl) return 'each bar: its share of E[FV] over ' + who + add + '; the board rank enters as the June rank it predicts, averaged over its spread. ' +
      'E[FV] goes to the D-I grade whose college players went on to what it expects (his model\'s out-of-fold calibration): ' + toFv(r) + '.';
    return 'each bar: its share of E[FV] over ' + who + add + (r.w > 0 ? '; in season each input blends its preseason and this-season shares by minutes' : '') +
      '. Draft-board consensus and combine testing are stages on top of the model. E[FV] = 20 + 10 x P(30+) + 10 x P(40+) + 10 x P(50+) + (mean FV of 60+ careers - 50) x P(60+), each rung a logistic fit on 2009-16 preseason boards against the FV each NBA career earned on peak ARKPM (BPM and DPM, 50/50). ' +
      'One fixed calibration map (2009-16 boards simulated with preseason information), not the rank on this board, takes E[FV] to ' + toFv(r) + '.';
  }
  // FV inputs as a waterfall that ends on the headline: the level the bars start from, the bars, the steps after them
  // (calibration map, scale), then FV. The method note is the box's hover title only.
  function fvStep(lab, v, lvl, tip) {
    if (v == null || !isFinite(v) || (!lvl && Math.abs(v) < 0.05)) return '';
    var w = Math.min(50, Math.abs(v) / 4 * 50);
    return '<li class="cfb__step" title="' + esc(tip || '') + '"><span class="cfb__bk">' + lab + '</span><span class="cfb__meter">' + (lvl ? '' : '<i class="' + (v < 0 ? 'is-neg' : '') + '" style="' +
      (v < 0 ? 'right:50%' : 'left:50%') + ';width:' + w + '%"></i>') + '</span><span class="cfb__bv">' + (lvl ? (+v).toFixed(lvl === 2 ? 0 : 1) : (v > 0 ? '+' : '') + v.toFixed(2)) + '</span></li>';
  }
  function fvBox(r, bars, sum) {
    var base = r.src === 'bt' ? 20 : r.e != null ? r.e - sum : r.fvx != null ? r.fvx - sum : null;
    return '<details class="cfb__nums"><summary title="' + esc(fvNote(r, sum)) + '">FV inputs</summary><ul class="cfb__parts">' + fvStep('start', base, 1, 'the comparison player every bar is measured against') + bars +
      (r.fvx != null && base != null ? fvStep('map', r.fvx - base - sum, 0, 'the inputs to the mean outcome of the grade they calibrate to') + fvStep('scale', r.fv - r.fvx, 0, 'the mean outcome on the board scale: the top is stretched, then rounded') : '') +
      fvStep('FV', r.fv, 2) + '</ul></details>';
  }
  // the scouting report: this season's line to date (in season), last season's line, recruiting grades, + strengths and − concerns, and the FV inputs
  function detailHtml(r, cols, width) {
    var L = r.last, g = r.rec || {}, rep = r.report || {};
    var links = [['ESPN', r.links && r.links.espn], ['Barttorvik', r.links && r.links.bt], ['On3', r.links && r.links.on3]].filter(function (l) { return l[1]; })
      .map(function (l) { return '<a href="' + esc(l[1]) + '" rel="noopener">' + l[0] + ' ↗</a>'; }).join(' · ');
    var li = function (xs, cls) { return (xs || []).map(function (x) { return '<li class="' + cls + '">' + esc(x) + '</li>'; }).join(''); };
    var parts = (r.parts || []).slice().sort(function (a, b) { return Math.abs(b[1]) - Math.abs(a[1]); }), sum = 0;
    var bars = parts.map(function (p) {
      var v = p[1], w = Math.min(50, Math.abs(v) / 4 * 50); sum += v;
      return '<li><span class="cfb__bk">' + esc(p[0]) + '</span><span class="cfb__meter"><i class="' + (v < 0 ? 'is-neg' : '') + '" style="' +
        (v < 0 ? 'right:50%' : 'left:50%') + ';width:' + w + '%"></i></span><span class="cfb__bv">' + (v > 0 ? '+' : '') + v.toFixed(2) + '</span></li>';
    }).join('');
    var recLine = g.on3rk || g.rk247 || g.on3 || g.r247 ? 'recruit: ' + [g.on3 != null ? 'On3 ' + (+g.on3).toFixed(1) + (g.on3rk ? ' (No. ' + g.on3rk + ')' : '') : '',
      g.r247 != null ? '247 ' + (+g.r247).toFixed(4) + (g.rk247 ? ' (No. ' + g.rk247 + ')' : '') : ''].filter(Boolean).join(' · ') + (g.cls ? ', class of ' + g.cls : '') : g.bt ? 'recruit score ' + g.bt + ' (Barttorvik)' : 'unranked recruit';
    function lineOf(L) {
      return L.season + ' at ' + esc(L.team) + ': ' + L.gp + ' G, ' + L.mpg + ' mpg' + (L.ppg != null ? ', ' + L.ppg + ' pts, ' + L.rpg + ' reb, ' + L.apg + ' ast' : '') + ' · BPM ' + sgn(L.bpm) + ' (' + sgn(L.obpm) + ' O, ' + sgn(L.dbpm) + ' D) · ORtg ' + L.ortg +
        ' · usage ' + L.usg + '%' + (L.ts != null ? ' · TS ' + L.ts + '%' : '') + ' · 3P ' + L.tp + '% on ' + L.tpa + ' · FT ' + L.ft + '%';
    }
    // in season (scripts/cbb_live.py): this season's line to date, and how much of his grade it carries by now
    var line = (r.now ? lineOf(r.now) + '. this season carries ' + Math.round(r.w * 100) + '% of his grade, by minutes played' + (L ? '.</p><p class="cfb__role">' + lineOf(L) : '') : L ? lineOf(L) : 'no D-I season yet');
    return '<tr class="cfb__detail"><td colspan="' + cols + '"><div class="cfb__dwrap" style="width:' + width + 'px">' + faceHtml(r.photo, 'pxframe--card', 280) +
      '<p class="cfb__dhead"><b>' + esc(r.name) + '</b> · ' + esc(r.pos) + (r.role ? ' (' + esc(r.role) + ')' : '') + ' · ' + esc(r.team) + ' · FV ' + r.fv + (r.posRank ? ' (' + r.pos + r.posRank + ')' : '') +
      ' · NBA ' + pct(r.nbaP) + (r.pxpm != null ? ' · pARKPM ' + sgn(r.pxpm) : '') + (r.xbpm != null ? ' · xARKPM ' + sgn(r.xbpm) : '') + (links ? ' · ' + links : '') + '</p>' + badgeChips(r) +
      '<p class="cfb__role">' + line + '.</p>' + (OVERSEAS[r.name] ? overseasLine(OVERSEAS[r.name]) : '') + '<p class="cfb__role">' + esc(recLine) + '.</p>' +
      (r.npos ? '<p class="cfb__role">' + moveChip(r) + 'NBA position: ' + esc(nposLine(r)) + '.</p>' : '') + window.arkFvo(r.fvd, 'cbb') + compsHtml(r) +
      '<div class="cfb__report"><div><h4>+ strengths</h4><ul>' + (li(rep.plus, 'is-plus') || '<li class="cfb__dim">none</li>') + '</ul></div>' +
      '<div><h4>− concerns</h4><ul>' + (li(rep.minus, 'is-minus') || '<li class="cfb__dim">none</li>') + '</ul></div></div>' +
      fvBox(r, bars, sum) + '</div></td></tr>';
  }
  // before D-I: his last overseas line (scripts/cbb_intl.py), shown only; too few players have taken this path to test it as an FV input
  function overseasLine(o) {
    return '<p class="cfb__role">before D-I: ' + o.season + ' at ' + esc(o.team) + ' (' + esc(o.lg) + '): ' + o.gp + ' G, ' + o.mpg + ' mpg, ' + o.ppg + ' pts · Game Score per 100 ' +
      sgn(o.gmsc) + ' (' + sgn(o.gmscEl) + ' at EuroLeague level) · <a href="' + esc(o.url) + '" rel="noopener">Basketball-Reference ↗</a> <span class="cfb__dim">(not in FV)</span>.</p>';
  }
  // an international's report: his pro line (raw and at EuroLeague level), where the boards have him, and the FV inputs
  function intlDetail(r, cols, width) {
    var L = r.last, rep = r.report || {};
    var li = function (xs, cls) { return (xs || []).map(function (x) { return '<li class="' + cls + '">' + esc(x) + '</li>'; }).join(''); };
    var parts = (r.parts || []).slice().sort(function (a, b) { return Math.abs(b[1]) - Math.abs(a[1]); }), sum = 0;
    var bars = parts.map(function (p) {
      var v = p[1], w = Math.min(50, Math.abs(v) / 4 * 50); sum += v;
      return '<li><span class="cfb__bk">' + esc(p[0]) + '</span><span class="cfb__meter"><i class="' + (v < 0 ? 'is-neg' : '') + '" style="' +
        (v < 0 ? 'right:50%' : 'left:50%') + ';width:' + w + '%"></i></span><span class="cfb__bv">' + (v > 0 ? '+' : '') + v.toFixed(2) + '</span></li>';
    }).join('');
    var line = L ? L.season + ' at ' + esc(L.team) + ' (' + esc(L.lg) + (L.other && L.other.length ? '; also ' + esc(L.other.join(', ')) : '') + '): ' + L.gp + ' G, ' + L.mpg + ' mpg, ' +
      L.ppg + ' pts, ' + L.rpg + ' reb, ' + L.apg + ' ast · Game Score per 100 ' + sgn(L.gmsc) + ' (' + sgn(L.gmscEl) + ' at EuroLeague level) · TS ' + L.ts + '%' +
      (L.tp != null ? ' · 3P ' + L.tp + '% on ' + L.tpa : '') + (L.ft != null ? ' · FT ' + L.ft + '%' : '') + ' · ' + L.stl + ' stl, ' + L.blk + ' blk per 100'
      : 'no tracked pro line';
    var link = r.links && r.links.bbref ? ' · <a href="' + esc(r.links.bbref) + '" rel="noopener">Basketball-Reference ↗</a>' : '';
    return '<tr class="cfb__detail"><td colspan="' + cols + '"><div class="cfb__dwrap" style="width:' + width + 'px">' +
      '<p class="cfb__dhead"><b>' + esc(r.name) + '</b> · ' + esc(r.pos) + ' · ' + esc(r.team) + ' · FV ' + r.fv + (r.posRank ? ' (' + r.pos + r.posRank + ')' : '') + ' · NBA ' + pct(r.nbaP) + link + '</p>' +
      '<p class="cfb__role">' + line + '.</p><p class="cfb__role">draft boards: consensus No. ' + r.cons + ', on ' + r.boards + ' of 7 boards.</p>' +
      '<div class="cfb__report"><div><h4>+ strengths</h4><ul>' + (li(rep.plus, 'is-plus') || '<li class="cfb__dim">none</li>') + '</ul></div>' +
      '<div><h4>− concerns</h4><ul>' + (li(rep.minus, 'is-minus') || '<li class="cfb__dim">none</li>') + '</ul></div></div>' +
      fvBox(r, bars, sum) + compsHtml(r) + '</div></td></tr>';
  }
  // a D-II / D-III player's report: his line at that level and what moves his D-1%
  function lowDetail(r, cols, width) {
    var L = r.last, rep = r.report || {};
    var li = function (xs, cls) { return (xs || []).map(function (x) { return '<li class="' + cls + '">' + esc(x) + '</li>'; }).join(''); };
    var parts = (r.parts || []).slice().sort(function (a, b) { return Math.abs(b[1]) - Math.abs(a[1]); });
    var bars = parts.map(function (p) {
      var v = p[1], w = Math.min(50, Math.abs(v) / 1.5 * 50);
      return '<li><span class="cfb__bk">' + esc(p[0]) + '</span><span class="cfb__meter"><i class="' + (v < 0 ? 'is-neg' : '') + '" style="' +
        (v < 0 ? 'right:50%' : 'left:50%') + ';width:' + w + '%"></i></span><span class="cfb__bv">' + (v > 0 ? '+' : '') + v.toFixed(2) + '</span></li>';
    }).join('');
    var lines = (L || []).map(function (x) {
      return x.season + ' at ' + esc(x.team) + ' (' + esc(x.div) + '): ' + x.gp + ' G, ' + x.mpg + ' mpg, ' + x.ppg + ' pts, ' + x.rpg + ' reb, ' + x.apg + ' ast · Game Score per 40 ' + f1(x.gs40) +
        (x.ts != null ? ' · TS ' + x.ts + '%' : '') + (x.tpa ? ' · 3P ' + x.tp + '% on ' + x.tpa : '') + (x.ft != null ? ' · FT ' + x.ft + '%' : '');
    });
    return '<tr class="cfb__detail"><td colspan="' + cols + '"><div class="cfb__dwrap" style="width:' + width + 'px">' + faceHtml(r.photo, 'pxframe--card', 280) +
      '<p class="cfb__dhead"><b>' + esc(r.name) + '</b> · ' + esc(r.pos) + ' · ' + esc(r.team) + ' (' + esc(r.div) + ') · FV ' + r.fv + ' · D-1% ' + pct(r.d1P) + (r.pbpm != null ? ' · <span title="projected first D-I season: BPM shrunk by minutes (D-I arrivals from below D-I average about −4)">D-I BPM ' + sgn(r.pbpm) + '</span>' : '') + ' · NBA ' + pct(r.nbaP) +
      (r.links && r.links.espn ? ' · <a href="' + esc(r.links.espn) + '" rel="noopener">ESPN ↗</a>' : '') + '</p>' +
      (lines.length ? lines.map(function (x) { return '<p class="cfb__role">' + x + '.</p>'; }).join('') : '<p class="cfb__role">no line yet.</p>') +
      '<div class="cfb__report"><div><h4>+ D-1%</h4><ul>' + (li(rep.plus, 'is-plus') || '<li class="cfb__dim">none</li>') + '</ul></div>' +
      '<div><h4>− D-1%</h4><ul>' + (li(rep.minus, 'is-minus') || '<li class="cfb__dim">none</li>') + '</ul></div></div>' +
      '<details class="cfb__nums"><summary title="each bar: its move in the log-odds of D-1% against an average ' + esc(r.div) + ' player (' + pct(r.base) +
      '). FV = 20 + D-1% x what D-I arrivals with his projected first season and class became">D-1% inputs</summary><ul class="cfb__parts">' + bars + '</ul></details></div></td></tr>';
  }
  function pastDetail(r, cols) {
    return '<tr class="cfb__detail"><td colspan="' + cols + '"><div class="cfb__dwrap"><p class="cfb__dhead"><b>' + esc(r.name) + '</b> · ' + esc(r.team) + ' · ' + esc(r.cls) +
      ' · graded FV ' + r.fv + (r.intl ? ' on draft day after the ' : r.preRk ? ' at the end of the ' : ' before the ') + (r.season - 1) + '-' + String(r.season).slice(2) + ' season' + (r.preRk ? ' (preseason FV ' + r.preFv + ', #' + r.preRk + ')' : '') + (r.nbaP == null ? '' : ' · NBA ' + pct(r.nbaP)) + '</p><p class="cfb__role">outcome: ' +
      (r.outcome != null ? 'FV ' + r.outcome + ', ' + esc(r.nbaRole) : 'not yet scored') + (r.draft ? ' · drafted ' + r.draft + ', pick ' + r.pick : r.intl ? (r.june ? ' · June board #' + r.june : '') : ' · undrafted') +
      '.</p><p class="cfb__dim">' + (r.intl ? 'international: the draft-day grade of the international model.' : r.season <= 2016 ? 'graded out of fold: the model that graded this board never saw his class.' : 'graded forward: fit on 2009-16 boards only.') + '</p></div></td></tr>';
  }

  var KEY = {
    rk: function (r) { return r.ovr; }, name: function (r) { return r.name; }, team: function (r) { return r.team; },
    fv: function (r) { return r.fvx; }, wk: function (r) { return r.wkm && r.wk != null ? r.wk : null; }, pos: function (r) { return r.pos + String(r.ovr).padStart(6, '0'); },
    cls: function (r) { return r.elig; }, age: function (r) { return r.age != null ? r.age : r.ageEst; }, ht: function (r) { return r.mht != null ? r.mht + 1.17 : inches(r.ht) || null; },
    nbaP: function (r) { return r.nbaP; }, xbpm: function (r) { return r.xbpm; }, bpm: function (r) { return bpmNow(r); }, cov: function (r) { return r.cov; }, d1P: function (r) { return r.d1P; }, out: function (r) { return r.outcome == null ? (r.draft ? 25 : -1) : r.outcome + (r.pick ? (61 - r.pick) / 100 : 0); }
  };

  function setup(w) {
    var bar = w.querySelector('[data-cbb-bar]'), body = w.querySelector('tbody'), id = w.getAttribute('data-cbb'),
        count = w.querySelector('[data-cbb-count]'), none = w.querySelector('[data-cbb-none]'), loading = w.querySelector('[data-cbb-loading]'),
        pager = w.querySelector('[data-cbb-pager]'), atEl = w.querySelector('[data-cbb-page]'), ofEl = w.querySelector('[data-cbb-pages]'),
        asof = w.querySelector('[data-cbb-asof]'), asof0 = asof ? asof.textContent : '',
        open = null, openP = '', pos = '', page = 0, match = [], recs = [], byI = {}, RK = {}, PRK = {}, past = false, up = false;
    var chips = [].slice.call(bar.querySelectorAll('[data-pos]'));
    function cols() { return [].slice.call(w.querySelectorAll('thead th')).filter(function (t) { return !t.hidden; }).length; }
    function val(n) { var el = bar.elements[n]; return !el ? '' : el.type === 'checkbox' ? (el.checked ? '1' : '') : el.value; }
    function setPos(p) { pos = p; chips.forEach(function (c) { var on = c.dataset.pos === p; c.classList.toggle('is-on', on); c.setAttribute('aria-pressed', on); }); }
    // the level select: D-I, international, D-II / D-III. Below D-I, D-1% takes xARKPM's place (no D-I line to project)
    function lvlOk(r, l) { return !l || (l === 'd1' ? !r.intl && !r.low : l === 'intl' ? r.intl : l === 'low' ? r.low : l === 'd2' ? r.div === 'D-II' : l === 'd3' ? r.div === 'D-III' : true); }
    function useCols(l) {
      up = !past && /^(low|d2|d3)$/.test(l || '');
      w.querySelectorAll('[data-cbb-up]').forEach(function (t) { t.hidden = !up; });
      w.querySelectorAll('[data-cbb-d1]').forEach(function (t) { t.hidden = past || up; });
    }
    function show() {
      open = null; openP = '';
      var pages = Math.max(1, Math.ceil(match.length / PER));
      page = Math.min(Math.max(page, 0), pages - 1);
      body.innerHTML = match.slice(page * PER, page * PER + PER).map(function (r) { return rowHtml(r, RK[r.i], PRK[r.i], past, up); }).join('');
      // the table GFX past one page (assets/js/gfx.js build): the next n rows from the top of this page, logos kept
      body.parentNode.__gfxRows = function (n) { return match.slice(page * PER, page * PER + n).map(function (r) { return rowHtml(r, RK[r.i], PRK[r.i], past, up); }).join(''); };
      // every matching row for the GFX card's percentiles and "#k of N" (assets/js/gfx.js pcAll), built off the page on demand, photos left out
      var gfxAll = null, list = match; body.parentNode.__gfxOff = page * PER; body.parentNode.__gfxN = list.length;
      body.parentNode.__gfxAll = function () { if (!gfxAll) { var b = document.createElement('tbody'); b.innerHTML = list.map(function (r) { return rowHtml(r, RK[r.i], PRK[r.i], past, up); }).join('').replace(/<img[^>]*>/g, ''); gfxAll = [].slice.call(b.rows); } return gfxAll; };
      atEl.textContent = page + 1; ofEl.textContent = pages; pager.hidden = pages < 2;
    }
    function apply(keepPage) {
      var q = val('q').trim().toLowerCase(), cls = val('cls'), age = parseFloat(val('age')), fv = parseFloat(val('fv')),
          conf = val('conf'), team = val('team'), role = val('role'), nw = val('nw'), lvl = past ? '' : val('lvl'), uc = val('uc'), mv = val('mv');
      useCols(lvl);
      var view = recs.filter(function (r) {
        var a = r.age != null ? r.age : r.ageEst;
        return (!pos || r.pos === pos) && (!cls || String(r.elig) === cls) && (!uc || r.elig <= 2) && (isNaN(age) || (a != null && a <= age)) && (isNaN(fv) || r.fv >= fv) &&
          (!conf || r.conf === conf) && (!team || r.team === team) && (!role || r.role === role) && (!nw || r.new) && lvlOk(r, lvl) && (!mv || (r.npos && r.npos[2]));
      });
      // RK and the position rank count only the players in view (this tab plus its filters); RK in the sorted column's order, the position rank in FV order
      RK = {}; PRK = {}; var seen = {};
      view.slice().sort(function (a, b) { return a.ovr - b.ovr; }).forEach(function (r, i) { RK[r.i] = i + 1; PRK[r.i] = seen[r.pos] = (seen[r.pos] || 0) + 1; });
      if (cur !== 'rk') { var th = ths.filter(function (t) { return t.dataset.sort === cur; })[0];   // RK follows the sort
        window.__rr(view, '_rk', dir, !(th && th.hasAttribute('data-num')) && cur !== 'out' || /^(rk|age|cls)$/.test(cur) ? 1 : -1, KEY[cur] || function (r) { return r[cur]; });
        view.forEach(function (r) { RK[r.i] = r._rk; }); }
      match = q ? view.filter(function (r) { return r._q.indexOf(q) >= 0; }) : view;
      if (!keepPage) page = 0;
      count.textContent = match.length + (match.length === recs.length ? '' : ' of ' + recs.length) + ' players';
      none.hidden = match.length > 0;
      var k = (pos ? 1 : 0) + ['cls', 'uc', 'age', 'fv', 'conf', 'team', 'role', 'nw', 'lvl', 'mv'].filter(function (x) { return val(x); }).length;
      bar.querySelector('[data-cbb-active]').textContent = k ? '(' + k + ')' : '';
      show(); writeHash();
    }
    function writeHash() {
      var s = [];
      if (pos) s.push('pos=' + pos);
      ['q', 'season', 'team', 'cls', 'uc', 'age', 'fv', 'conf', 'role', 'nw', 'lvl', 'mv'].forEach(function (k) { var v = val(k); if (v) s.push(k + '=' + encodeURIComponent(v)); });
      if (cur !== 'rk' || dir !== 1) s.push('s=' + cur, 'd=' + dir);
      if (openP) s.push('p=' + openP);
      var h = s.length ? '#' + id + ':' + s.join('&') : '', at = location.hash.indexOf('#' + id + ':') === 0 ? location.hash : '';
      if (h !== at && (h || at)) history.replaceState(null, '', location.pathname + location.search + h);
    }
    var want = {};   // s, d and p from a shared link, used once the rows are in
    function readHash() {
      if (location.hash.indexOf('#' + id + ':') !== 0) return false;
      location.hash.slice(id.length + 2).split('&').forEach(function (kv) {
        var i = kv.indexOf('='), k = kv.slice(0, i), v = decodeURIComponent(kv.slice(i + 1)), el = bar.elements[k];
        if (k === 'intl' && v === '1') { k = 'lvl'; v = 'intl'; el = bar.elements.lvl; }   // links from before the level select
        if (k === 's' || k === 'd' || k === 'p') want[k] = v;
        else if (k === 'pos') setPos(v); else if (el) { if (el.type === 'checkbox') el.checked = v === '1'; else el.value = v; }
      });
      if (want.s && ths.some(function (t) { return t.dataset.sort === want.s; })) { cur = want.s; dir = want.d === '-1' ? -1 : 1; }
      return true;
    }
    // open a player's report from the link: his page of the board, his row, the report under it
    function openWanted() {
      var p = want.p; want = {}; if (!p) return;
      var k = -1; match.some(function (r, j) { if (pid(r) === p) { k = j; return true; } return false; });
      if (k < 0) return;
      page = Math.floor(k / PER); show();
      var tr = body.querySelector('tr[data-i="' + match[k].i + '"]');
      if (tr) { tr.click(); setTimeout(function () { tr.scrollIntoView({ block: 'center' }); }, 80); }
    }
    // the season select: the live board, or a past season's last board (scripts/cbb_past_end.py) with its outcome column
    function useSeason() {
      var yr = val('season');
      past = !!yr;
      w.querySelectorAll('[data-cbb-now]').forEach(function (t) { t.hidden = past; });
      w.querySelectorAll('[data-cbb-then]').forEach(function (t) { t.hidden = !past; });
      w.querySelectorAll('[data-cbb-wk]').forEach(function (t) { t.hidden = past || !WKFROM; });
      loading.hidden = false;
      return (past ? loadPast(w.getAttribute('data-cbb-past')) : loadNow(w.getAttribute('data-cbb-src'), w.getAttribute('data-cbb-intl'), w.getAttribute('data-cbb-low'))).then(function (all) {
        // international leagues join the conf select once (the D-I conferences come from the page build)
        var cs = bar.elements.conf;
        if (!past && cs && !cs.querySelector('[data-intl]')) all.filter(function (r) { return r.intl; }).map(function (r) { return r.conf; })
          .filter(function (c, i, a) { return c && a.indexOf(c) === i; }).sort().forEach(function (c) { var o = document.createElement('option'); o.textContent = c; o.setAttribute('data-intl', ''); cs.appendChild(o); });
        recs = past ? all.filter(function (r) { return r.season === +yr; }) : all.slice();
        w.querySelectorAll('[data-cbb-wk]').forEach(function (t) { t.hidden = past || !WKFROM; });
        byI = {}; recs.forEach(function (r) { byI[r.i] = r; });
        if (asof) { asof.textContent = past ? (recs.some(function (r) { return r.preRk; }) ? 'end of season ' : 'preseason ') + (yr - 1) + '-' + String(yr).slice(2) + ', top ' + recs.length + ' · ' + (yr <= 2016 ? 'out of fold' : 'forward test') : asof0.replace(/ stale$/, ''); if (window.__arkFreshSet) window.__arkFreshSet(asof, asof.getAttribute('data-asof'), 'cbb', !past); }
        loading.hidden = true; resort(); openWanted();
      });
    }
    var ths = [].slice.call(w.querySelectorAll('th[data-sort]')), cur = 'rk', dir = 1;
    function resort() {
      var th = ths.filter(function (t) { return t.dataset.sort === cur; })[0], num = th && th.hasAttribute('data-num'), get = KEY[cur] || function (r) { return r[cur]; };
      recs.sort(function (a, b) {
        var x = get(a), y = get(b);
        if (num || cur === 'out') { x = x == null || x === '' ? NaN : +x; y = y == null || y === '' ? NaN : +y; if (isNaN(x)) return isNaN(y) ? a.ovr - b.ovr : 1; if (isNaN(y)) return -1; return (x - y) * dir || (a.ovr - b.ovr); }
        return String(x == null ? '' : x).localeCompare(String(y == null ? '' : y)) * dir || (a.ovr - b.ovr);
      });
      ths.forEach(function (h) { h.removeAttribute('aria-sort'); });
      if (th) th.setAttribute('aria-sort', dir > 0 ? 'ascending' : 'descending');
      apply();
    }
    ths.forEach(function (th) {
      th.tabIndex = 0;
      function go() {
        var k = th.dataset.sort, asc = !th.hasAttribute('data-num') && k !== 'out' || /^(rk|age|cls)$/.test(k);
        dir = k === cur ? -dir : (asc ? 1 : -1); cur = k; resort();
      }
      th.addEventListener('click', go);
      th.addEventListener('keydown', function (e) { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); go(); } });
    });
    var tg = bar.querySelector('[data-cbb-toggle]');
    tg.addEventListener('click', function () { var on = bar.classList.toggle('is-open'); tg.setAttribute('aria-expanded', on); });
    var typing = null;
    bar.addEventListener('input', function (e) { clearTimeout(typing); if (e.target.name === 'q') typing = setTimeout(function () { apply(); }, 150); });
    bar.addEventListener('change', function (e) { if (e.target.name === 'season') useSeason(); else if (e.target.name !== 'q') apply(); });
    bar.addEventListener('reset', function () { setTimeout(function () { setPos(''); useSeason(); }); });
    chips.forEach(function (c) { c.addEventListener('click', function () { setPos(pos === c.dataset.pos ? '' : c.dataset.pos); apply(); }); });
    pager.querySelectorAll('[data-cbb-step]').forEach(function (b) { b.addEventListener('click', function () {
      page += +b.getAttribute('data-cbb-step'); show();
      if (w.getBoundingClientRect().top < 0) w.scrollIntoView({ block: 'start' });
    }); });
    body.addEventListener('click', function (e) {
      if (e.target.closest('a')) return;
      var tr = e.target.closest('tr'); if (!tr || tr.classList.contains('cfb__detail')) return;
      var was = open && open.previousElementSibling === tr;
      if (open) { open.remove(); open = null; }
      body.querySelectorAll('.cfb__who[aria-expanded="true"]').forEach(function (b) { b.setAttribute('aria-expanded', 'false'); });
      openP = ''; if (was) return writeHash();
      var sc = w.querySelector('.cfb__scroll'), r = byI[tr.dataset.i];
      openP = pid(r); writeHash();
      tr.insertAdjacentHTML('afterend', past ? pastDetail(r, cols()) : (r.intl ? intlDetail : r.low ? lowDetail : detailHtml)(r, cols(), Math.max(260, sc.clientWidth - 30)));
      open = tr.nextElementSibling; if (!past) fillComps(open);
      var who = tr.querySelector('.cfb__who'); if (who) who.setAttribute('aria-expanded', 'true');
    });
    bar.hidden = false;
    if (readHash()) {
      var panel = w.closest('[data-tab]'), group = panel && panel.parentElement.closest('[data-wintabs]');
      var tab = group && group.querySelector('[data-wintab="' + panel.getAttribute('data-tab') + '"]');
      if (tab) tab.click();
      if (!want.p) setTimeout(function () { w.scrollIntoView({ block: 'start' }); });
    }
    useSeason();
  }

  function rows(d) { return d.rows.map(function (a, i) { var r = { i: i }; d.cols.forEach(function (c, j) { r[c] = a[j]; }); r._q = (r.name + ' ' + r.team).toLowerCase(); return r; }); }
  // the D-I board plus the internationals (static/data/cbb-intl.json, scripts/cbb_intl.py) and the D-II / D-III players
  // (static/data/cbb-lowdiv.json, scripts/cbb_lowdiv.py), one board in FV order (below D-I: after the D-I players at the
  // same FV, by D-1%); the board still shows if either extra file fails to load
  function loadNow(src, intl, low) {
    COMPS_URL = src.replace(/cbb-all\.json$/, 'cbb-comps.json');
    if (!NOW) NOW = Promise.all([window.__arkJson(src),
                                 intl ? window.__arkJson(intl).catch(function () { return null; }) : null,
                                 low ? window.__arkJson(low).catch(function () { return null; }) : null,
                                 window.__arkJson(src.replace(/cbb-all\.json$/, 'ovr/cbb.json')).catch(function () { return null; })]).then(function (ds) {
      var rs = rows(ds[0]);
      if (ds[3]) { var OV = {}; ds[3].p.forEach(function (p) { OV[p[0] + '|' + p[1]] = p; }); rs.forEach(function (r) { var p = OV[r.name + '|' + r.team]; if (p) { r.cov = p[2]; r.covV = p[3]; } }); }
      // weekly FV change (scripts/board_moves.py): the D-I rows carry w0, the extra files don't
      WKFROM = ds[0].wkFrom || null; rs.forEach(function (r) { r.wkm = 1; });
      if (ds[1]) {
        var n = rs.length;
        OVERSEAS = ds[1].overseas || {};
        rows(ds[1]).forEach(function (r) { r.i += n; r._q += ' ' + String(r.conf || '').toLowerCase() + ' international'; rs.push(r); });
      }
      if (ds[2]) {
        var m = rs.length;
        rows(ds[2]).forEach(function (r) { r.i += m; r.low = 1; r._q += ' ' + String(r.div || '').toLowerCase(); rs.push(r); });
      }
      if (ds[1] || ds[2]) {
        rs.sort(function (a, b) { return b.fvx - a.fvx || (a.low ? 1 : 0) - (b.low ? 1 : 0) || (a.low ? b.d1P - a.d1P : 0) || (a.intl ? 1 : 0) - (b.intl ? 1 : 0) || a.ovr - b.ovr; });
        rs.forEach(function (r, k) { r.ovr = k + 1; });
      }
      window.__arkCbbRecs = rs; return rs;
    });
    return NOW;
  }
  function loadPast(src) {
    if (!PAST) PAST = window.__arkJson(src).then(function (d) {
      return rows(d).map(function (r) {
        // past rows: role = what his NBA career was; the Barttorvik role he played that season is role0
        r.nbaRole = r.role; r.role = r.role0; r.ovr = r.rk; r.elig = { Fr: 1, So: 2, Jr: 3, Sr: 4 }[r.cls] || 1; r.pos = r.pos || ROLEPOS[r.role0] || '—'; return r;
      });
    });
    return PAST;
  }
  function init() { document.querySelectorAll('[data-cbb]').forEach(setup); }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', init); else init();
})();
