#!/usr/bin/env node
// Copyright (c) 2025-2026 Noah Dengler. All rights reserved. See LICENSE.
// A CS team's flag from its five's nationalities (Noah, Nov 30): 3 of the 5 from one country = that country's flag,
// else 3 of the 5 from one region = the region's flag (NA, SA, ASIA, OCE, AF; a European majority keeps the EU flag),
// else EU. Unknown countries count as no one; with fewer than three known there is no flag. Region flags are the
// pixel sprites px-flag-r-<region> (scripts/pixelart.py; "r-" because na, sa and af are also country codes).
// fetch_esea.mjs writes `tflags` in data/esea.json (team id -> [code, how]) from the five who played the most of the
// team's league maps this season (FACEIT player country).
//
//   node scripts/team_flag.mjs --test
const R = {
  'r-na': 'us ca mx pr vi gt bz sv hn ni cr pa cu do ht jm bs bb tt ag dm gd kn lc vc bm gl',
  'r-sa': 'ar bo br cl co ec gy py pe sr uy ve fk gf',
  eu: 'al ad at by be ba bg hr cy cz dk ee fo fi fr de gi gr hu is ie im it xk lv li lt lu mt md mc me nl mk no pl pt ro ru sm rs sk si es se ch ua gb va tr ge am az kz',
  'r-asia': 'cn jp kr kp tw hk mo mn in pk bd lk np bt mv id my sg th vn ph kh la mm bn tl ae sa qa kw bh om ye iq ir jo lb sy il ps af uz tm tj kg',
  'r-oce': 'au nz fj pg nc pf ws to vu sb ki fm mh pw nr tv',
  'r-af': 'za ng eg ma dz tn ly ke gh et tz ug rw sn ci cm ao mz zm zw bw na mg mu sd ss so dj er ml ne td bf bj tg gn sl lr gm gw cv mr ga cg cd cf gq st sc km ls sz mw bi',
};
export const REGION = {};
for (const [r, cs] of Object.entries(R)) for (const c of cs.split(' ')) REGION[c] = r;
export const NA = new Set(R['r-na'].split(' '));
const LAB = { 'r-na': 'North American', 'r-sa': 'South American', eu: 'European', 'r-asia': 'Asian', 'r-oce': 'Oceanian', 'r-af': 'African' };

// codes: the five's ISO codes (lowercase or not, nulls allowed). Returns [flag, how] or null.
export function teamFlag(codes) {
  const cc = (codes || []).slice(0, 5).map(c => (c ? String(c).toLowerCase() : null)).filter(Boolean);
  if (cc.length < 3) return null;
  const top = a => { const n = {}; for (const c of a) n[c] = (n[c] || 0) + 1; return Object.entries(n).sort((x, y) => y[1] - x[1])[0] || [null, 0]; };
  const [c, k] = top(cc);
  if (k >= 3) return [c, `${k} of ${cc.length} ${c.toUpperCase()}`];
  const [r, kr] = top(cc.map(x => REGION[x]).filter(Boolean));
  if (kr >= 3) return [r, `${kr} of ${cc.length} ${LAB[r]}`];
  return ['eu', `no country or region has 3 of ${cc.length}`];
}

if (process.argv.includes('--test')) {
  const t = (c, want) => { const got = teamFlag(c)?.[0] ?? null; if (got !== want) { console.error('FAIL', c, got, want); process.exitCode = 1; } };
  t(['dk', 'us', 'us', 'us', 'us'], 'us');
  t(['DK', 'DK', 'DK', 'se', 'no'], 'dk');
  t(['ca', 'us', 'mx', 'br', 'br'], 'r-na');
  t(['ca', 'ca', 'ca', 'us', 'us'], 'ca');
  t(['br', 'br', 'ar', 'cl', 'us'], 'r-sa');
  t(['fr', 'de', 'pl', 'se', 'fi'], 'eu');
  t(['au', 'nz', 'au', 'us', 'ca'], 'r-oce');
  t(['kr', 'jp', 'cn', 'us', 'br'], 'r-asia');
  t(['us', 'ca', 'br', 'ar', 'de'], 'eu');
  t(['us', 'us', null, null, null], null);
  t(['us', 'ca', 'mx', null, null], 'r-na');
  t([], null);
  const nIso = Object.keys(REGION).length;
  if (!process.exitCode) console.log(`team_flag: 12 cases ok (${nIso} countries in regions)`);
}
