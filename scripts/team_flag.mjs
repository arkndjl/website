#!/usr/bin/env node
// Copyright (c) 2025-2026 Noah Dengler. All rights reserved. See LICENSE.
// A CS team's flag from its five's nationalities (Noah, Nov 30): 3 of the 5 from one country = that country,
// else 3 of the 5 from North America = US, else EU. Unknown countries count as no one; with fewer than three
// known there is no flag. fetch_esea.mjs writes `tflags` in data/esea.json (team id -> [code, how]) from the five who
// played the most of the team's league maps this season (FACEIT player country).
//
//   node scripts/team_flag.mjs --test
export const NA = new Set(['us', 'ca', 'mx', 'pr', 'vi', 'gt', 'bz', 'sv', 'hn', 'ni', 'cr', 'pa', 'cu', 'do', 'ht', 'jm', 'bs', 'bb', 'tt', 'ag', 'dm', 'gd', 'kn', 'lc', 'vc', 'bm', 'gl']);

// codes: the five's ISO codes (lowercase or not, nulls allowed). Returns [flag, how] or null.
export function teamFlag(codes) {
  const cc = (codes || []).slice(0, 5).map(c => (c ? String(c).toLowerCase() : null)).filter(Boolean);
  if (cc.length < 3) return null;
  const n = {}; for (const c of cc) n[c] = (n[c] || 0) + 1;
  const [top, k] = Object.entries(n).sort((a, b) => b[1] - a[1])[0];
  if (k >= 3) return [top, `${k} of ${cc.length} ${top.toUpperCase()}`];
  const na = cc.filter(c => NA.has(c)).length;
  if (na >= 3) return ['us', `${na} of ${cc.length} North American`];
  return ['eu', `no country or North America has 3 of ${cc.length}`];
}

if (process.argv.includes('--test')) {
  const t = (c, want) => { const got = teamFlag(c)?.[0] ?? null; if (got !== want) { console.error('FAIL', c, got, want); process.exitCode = 1; } };
  t(['dk', 'us', 'us', 'us', 'us'], 'us');
  t(['DK', 'DK', 'DK', 'se', 'no'], 'dk');
  t(['ca', 'us', 'mx', 'br', 'br'], 'us');
  t(['ca', 'ca', 'ca', 'us', 'us'], 'ca');
  t(['br', 'br', 'ar', 'cl', 'us'], 'eu');
  t(['fr', 'de', 'pl', 'se', 'fi'], 'eu');
  t(['us', 'us', null, null, null], null);
  t(['us', 'ca', 'mx', null, null], 'us');
  t([], null);
  if (!process.exitCode) console.log('team_flag: 9 cases ok');
}
