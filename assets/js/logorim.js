// Copyright (c) 2025-2026 Noah Dengler. All rights reserved. See LICENSE.
// Dark team logos (Iowa, the Jazz, Michigan State) get a thin pale rim so they can be read on the site's windows, in
// their full colour. The list is data/dark_logos.json (scripts/dark_logos.py). A logo is marked as it loads, wherever a
// table or card puts it; the GFX cards ask the same list (window.__arkDarkLogo).
(function () {
  if (window.__arkDarkLogo) return;
  var D = {{ site.Data.dark_logos | jsonify }}, S = {};
  Object.keys(D).forEach(function (d) { D[d].split(' ').forEach(function (n) { S[d + '/' + n] = 1; }); });
  // an ESPN logo, whole or through its resizer, or one of the site's own (Hugo's resized copies add _hu_<hash> to the name)
  var RE = /\/(?:i\/teamlogos\/((?:ncaa|nba|nfl|nhl|soccer)\/500)(?:\/scoreboard)?|(img\/[a-z0-9\/]+))\/([^\/]+?)(?:_hu_?[0-9a-f]+)?\.(?:png|webp)/i;
  function dark(src) { var m = RE.exec(src || ''); return !!(m && S[(m[1] || m[2]) + '/' + m[3]]); }
  window.__arkDarkLogo = dark;
  function mark(i) { if (i && i.tagName === 'IMG') i.classList.toggle('logo-rim', dark(i.currentSrc || i.src)); }
  document.addEventListener('load', function (e) { mark(e.target); }, true);
  [].forEach.call(document.images, function (i) { if (i.complete) mark(i); });
})();
