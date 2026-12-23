# Design rules

## Look

- Pixel art for site elements (icons, bars, badges, flags, stars, tiles). Y2K, retro and analog on purpose, as the
  opposite of minimalist "frictionless" design.
- Palette: purple, teal (aquamarine) and lilac. Page background `#4a3b6b`; lilac `#c8c7ff` / `#9a8cc4`; teal
  `#7fffd4`; iris `#5b46c2` (`--iris` in style.css, the browser theme-color) for GFX title bars, tags, chips and row hover (Noah, Nov 29: replaced the plum `#57068c`
  everywhere; white text 6.8:1, teal 5.5:1); platinum `#b9f2ff` for ARK stars. NYU violet `#57068c` only on the NYU badge.
- One font everywhere: MS PGothic (the site's pixel cut, `static/fonts/mspgothic-pixel.woff2`). No second face in
  pages, GFX or guides.
- ARKBOARD heads: no animated scene across a page's head (Noah, Dec 23, on the ones tried that day). Each page keeps its small
  sprite beside the sources, and a page top stays short (two rows of page links, one head).
- No emoji anywhere: pages, GFX, news, log rows.
- Team logos are full colour and full resolution, never pixelated (the one exception to the pixel look). Never add
  `image-rendering: pixelated` or a point-filter step to logos.
- ARK stars are flat platinum; 5-star+ adds the stepped ice-to-white shimmer everywhere it shows (boards, cards,
  GFX). Industry stars stay lilac. Reduced motion = still.
- Star buttons (favorites) use the one `--ark-star` sprite at 9 or 18 px only, never a fractional scale.

## GFX cards

- Table, player and team cards are 4:5 (2160 x 2700; Noah, Nov 28); brackets stay portrait. A player card or a mock draft card (trades under the
  table) may run taller than 4:5 when its content needs the room (Noah, Dec 7). Log, scoreboard, sport sheet,
  news, article, agency and wide glossary cards are 16:9; glossary explainer cards are 4:5 (1920 x 2400) and 16:9, and every glossary entry has one with a chart.
- Clean layout: no overlap, no wrap, no cut text; text as big as fits.
- Every table GFX keeps name, position, class, team logo and FV; the sorted column and the weekly move column are
  added and never dropped. Full-league GFX show every team (32 / 30).
- Table GFX rows (Noah, Nov 30): any count up to 100 keeps every column. One panel to 34 rows; past that the planner in
  `build` (gfx.js) takes the fewest 4:5 cards on which no column goes and text stays at 32 px or more (50 rows = one
  card, 100 = two numbered cards; two panels side by side only when nothing is lost). A board that renders one page of
  rows sets `table.__gfxRows(n)` so the graphic can read past it; a new paged board does the same.
- Column groups are visibly boxed or tinted (the class rankings pattern): count, rate, value and delta columns drawn
  in tinted cells, the lead metric in the dark cell with the teal underline (`colKind` in `assets/js/gfx.js`).
- Table GFX reading aids (Dec 23): the title opens with the sport; numbers in a column line up on the decimal point; when the
  lead column is ranked high to low its underline is a bar, each value's share of the longest (pink below zero), and stays a
  plain underline on a FV chip, a seed, an ascending sort or a column that is all but level; a matchup cell shows both logos.
- Game card (Dec 23): logos, projected score, win chance, then tiles; what each side has (goalie, quarterback, Elo, price) is
  one row with a side each. Percents of one pair or triple always add to 100 (`pct100`), on brackets too.
- A name or label that runs long steps its type down before it is cut (`stepFit`), and a short list never leaves half a card
  empty: rows grow, or the long list goes on under the short one.
- Player cards colour percentiles in five tiers. A projection card (recruits) shows predictive numbers only.
- Before showing Noah a GFX or screenshot, check the pixel font actually loaded (`document.fonts`), or render it
  from live arkndjl.net. A local build can fall back to a monospace face.

## Mobile

- Every page and tab must work on a phone: no page-level sideways scroll, a pinned label column on wide tables
  (`assets/js/mobile.js` does it), tap targets 24 px or more. Check phone width before merging a layout change.

- Resumes (Noah, Dec 8): the downloadable resumes on /about/ keep Noah's own resume layout (black on white, Arial), the one thing on
  the site allowed off-theme. Built by scripts/resume_build.py; see CLAUDE.md "Resumes".
- Dark logos (Dec 23): a team logo too dark for the windows keeps its full colour and takes a thin pale rim, on the pages
  (`assets/js/logorim.js`) and on GFX cards (`rimLogo` in gfx.js), from one list, `data/dark_logos.json`. After new teams or
  logos rerun `python3 scripts/dark_logos.py`; never swap in a white version of a logo.
- Player cards with room left (Dec 23): a card whose table has few numbers stays 4:5 and draws his career chart in the space
  (`__arkCareerOf` in charts.js); a player with under two seasons on file keeps the shorter card.
