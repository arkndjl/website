// Copyright (c) 2025-2026 Noah Dengler. All rights reserved. See LICENSE.
// Process page finish (layouts/shortcodes/procview.html loads it): the charts in study and glossary windows (svg.libchart,
// written by scripts/library_build.py and scripts/arklog.py) and the process.exe tallies.
//  - x-axis labels that run into each other are thinned to every 2nd, 3rd... label (the first is always kept)
//  - a chart draws in from its axis the first time it is seen (static/style.css lc-wait / lc-draw)
//  - the tallies beside the low-poly view count up once
// Reduced motion: labels are still thinned, nothing moves.
(function () {
  if (window.__arkProcess) return; window.__arkProcess = true;
  var still = window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches;
  function thin(svg) {
    var rows = {}, ticks = svg.querySelectorAll('text.lc-tick[text-anchor="middle"]');
    for (var i = 0; i < ticks.length; i++) { var y = ticks[i].getAttribute('y'); (rows[y] = rows[y] || []).push(ticks[i]); }
    Object.keys(rows).forEach(function (y) {
      var t = rows[y]; if (t.length < 3) return;
      t.sort(function (a, b) { return +a.getAttribute('x') - +b.getAttribute('x'); });
      var box = t.map(function (e) { return e.getBBox(); });
      if (!box[0].width) return;
      for (var step = 1; step < t.length; step++) {
        var ok = true, last = null;
        for (var k = 0; k < t.length; k += step) { if (last && box[k].x < last.x + last.width + 3) { ok = false; break; } last = box[k]; }
        if (ok) break;
      }
      for (k = 0; k < t.length; k++) t[k].style.display = k % step ? 'none' : '';
    });
  }
  var io = 'IntersectionObserver' in window ? new IntersectionObserver(function (list) {
    list.forEach(function (en) {
      if (!en.isIntersecting) return;
      var box = en.target; io.unobserve(box);   // the chart's box is watched: a chart clipped to nothing never counts as seen
      [].forEach.call(box.querySelectorAll('svg.libchart'), function (svg) {
        thin(svg);
        if (svg.classList.contains('lc-wait')) { svg.classList.remove('lc-wait'); svg.classList.add('lc-draw'); }
      });
    });
  }, { threshold: 0.15 }) : null;
  function scan(root) {
    var all = (root || document).querySelectorAll('svg.libchart:not([data-lc])');
    for (var i = 0; i < all.length; i++) {
      var svg = all[i]; svg.setAttribute('data-lc', '');
      if (!io) { thin(svg); continue; }
      if (!still) svg.classList.add('lc-wait');
      io.observe(svg.parentNode);
    }
  }
  // the tallies count up in a dozen steps; each cell keeps its final width so nothing beside it moves
  function count() {
    if (still) return;
    var dds = document.querySelectorAll('.procview__n dd');
    [].forEach.call(dds, function (dd) {
      var txt = dd.textContent.trim(), end = +txt.replace(/,/g, ''); if (!isFinite(end) || end < 2) return;
      dd.style.minWidth = Math.ceil(dd.getBoundingClientRect().width) + 'px';
      var n = 0, steps = 12;
      dd.textContent = '0';
      var t = setInterval(function () { n++; dd.textContent = n >= steps ? txt : Math.round(end * n / steps).toLocaleString('en-US'); if (n >= steps) clearInterval(t); }, 60);
    });
  }
  function init() {
    scan(); count();
    document.addEventListener('ark:lazy', function (e) { scan(e.detail); });
    new MutationObserver(function (list) {
      for (var i = 0; i < list.length; i++) for (var j = 0; j < list[i].addedNodes.length; j++) {
        var a = list[i].addedNodes[j]; if (a.nodeType === 1 && a.querySelector && (a.matches('svg.libchart') || a.querySelector('svg.libchart'))) { scan(a.parentNode || document); }
      }
    }).observe(document.body, { subtree: true, childList: true });
  }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', init); else init();
})();
