# Section rules

## Menu

- Top menu (Nov 29): about/contact, donate, ST. CLAIRE, ARKBOARD, 1NT, LAURSEN_111, ARKLIBRARY, process, your favs;
  "Show more" holds the rest (eephus.io, ARKLOG). Social icons are purple pixel tiles.

## Process

- By sport (Noah, Nov 28): Process has one page a sport (cfb, nfl, cbb, nba, hockey, soccer, tennis, cs2) that describes how
  its models, FV, metrics and OVR are built and links the Metrics, Models and Research entries instead of repeating them, then
  the sport sheet and its tests from ARKLOG. Text in Noah's voice in `research/bysport.json`, no fit numbers typed in.
- Glossary (Noah, Nov 29): every metric and term shown on the site has its own entry and a GFX card with a chart from
  live files. A value metric's card shows it against the public metrics of its kind on the same held-out test.

## 1NT and LAURSEN_111

- Headline rank = ARK Ranking (world rank) across pages and GFX; standings rank is supplementary; no power rank.
- ESEA playoffs show as Bo3 double elimination: series win %, series spread, projected maps, upper and lower
  bracket, reward chips on GFX. Forfeit wins count as wins.
- Use the real 1NT logo (disco ball, lilac band), never a redrawn one. No jerseys, stickers or 1NT brand kit on the
  site unless Noah asks again. 1NT is player-owned.
- 1NT and LAURSEN_111 stats come from one synced source.
- 1NT charts cover the last five seasons (S55 on), except the world rank chart, which keeps the full history; the
  rolling form table shows the current roster only; accolades and MVPs share one tab (Noah, Dec 1 2026).
- Road to pro is private and never on the public page (Noah, Nov 30 2026).
- A team is out of the ESEA playoffs at its second series loss (double elimination). Once 1NT is out, the page shows
  the finish and the next season (`esea/over.html`) until the next season's matches exist.
- MVPs (Noah, Nov 30): a map MVP a map and a series MVP a series of two or more maps, always counted and labelled apart
  (`scripts/series_mvp.mjs`). The box score card charts only the half and overtime scores FACEIT reports, never invented rounds.
- LAURSEN_111 daily recap (Nov 30): his own recap counts pugs and ESEA maps together, each day read against his 20 games
  before it; FACEIT elo with the FACEIT icon, no stars (CLAUDE.md, LAURSEN_111 daily recap).
  League matches and PUGs are always shown apart (a league series as one result with the ESEA mark, the PUG record beside it).
- Caster hub (Noah, Nov 30): 1NT > caster holds what the caster reads on air and the OBS browser sources; its numbers are
  the preview's own, never a second model (CLAUDE.md, Caster hub).
- 1NT numbers (Noah, Nov 30): no star grade anywhere; a player or five is shown by FACEIT elo beside the pixel FACEIT mark in teal.
  Everything shown on 1NT and the caster hub is from official maps only (league, cups, qualifiers; no pugs, no scrims): roles,
  plus stats, form, lineups, map records. Plus stats change form only through the held-out test on league maps
  (`scripts/research/plus_nov30/test.mjs`); Role+ is a player against the Main players in his role (100 = the average one).

## ST. CLAIRE (/stclaire/)

- Noah's art home: Music, Art, CATALOGUE. WAVE is private (never on the public site), like the style guide. The most stylistic part of the site: Y2K, neo-gothic, cyber transcendentalism,
  low-poly; lilac and aquamarine over black and charcoal, no dark purple in the art; MS PGothic only; no flavour text.
- Each thing gets its own page with its own design, not a shared template.
- The style guide is private and never on the public site.
- CATALOGUE backgrounds are simple, dark and glitched (no gothic windows). Pieces Noah owns carry the lilac site glyph
  on PIECES and RATINGS. Outfit, cutout, CREED and ratings rules are in CLAUDE.md (CATALOGUE cutouts).
- CATALOGUE sports apparel is New York teams only (Noah, Dec 7 2026): no pro team from outside New York in pieces,
  outfits or ratings (`away()` in scripts/arkcatalog.py drops them on every run). College gear stays.

## MY BOARDS

- Noah's own draft-cycle boards, one file each in data/myboards/, kept by cycle with the older ones (Noah, Dec 7 2026).
  Details in CLAUDE.md (ARKLIST > boards). Never fill a board with model output; the grades and ranks are his.

## ARKLIBRARY

- Album and artist lists stay in sync; rules in CLAUDE.md.
- A hub with a tile a category and a page a category (Noah, Dec 20 2026), each with its own pixel scene and title bars in
  the site palette. Lists of works are newest first by release date by default; lists of people keep their typed order.

## Hidden pages

- Franchise Fantasy (Madden 05 look, "coming soon") and the ST. CLAIRE style guide never appear in ARKLOG, news,
  search or menus.

## Predictions

- The only place for picks. Picks alerts are off unless Noah asks again. Board changes update on the site without
  chat posts.
