# arkndjl.net

## Standing rules (read first; detail in docs/rules/)

- Keep rules in two places: when a standing rule changes, update this file or `docs/rules/` and project memory in the
  same thread. A weekly sync and each monthly PROCESS batch check the two against each other. The repo is public:
  secrets, private client or business work, personal contact details and betting stakes stay in memory only.
- Design ([docs/rules/design.md](docs/rules/design.md)): pixel art, purple / teal / lilac (iris #5b46c2 for bars and tags, no plum), one font (MS PGothic), no
  emoji, team logos full colour, ARK stars platinum with the 5-star+ shimmer, table/player/team GFX 4:5 (other cards 16:9; player and mock draft cards may run taller, Noah, Dec 7), no overlap, boxed
  column groups, every page works on a phone. A table GFX keeps every column at any row count (to 100): past one card it is a numbered
  set of 4:5 cards, never a narrower table (Noah, Nov 30; `__gfxRows` on paged boards).
- Copy ([docs/rules/copy-voice.md](docs/rules/copy-voice.md)): minimal text, no blurbs; everything published in Noah's
  voice (academic, his own words, Oxford commas, no LLM phrasing or marketing); ARKLOG never logs copy cleanups or
  mentions AI; one PROCESS #N article a month; every article gets an articleGFX card (each section's key words, a comma list).
- Models ([docs/rules/models-tests.md](docs/rules/models-tests.md)): ship only what passes out-of-sample tests, point
  in time; the held read passes at |t| >= `bar.t` in data/gate_bar_research.json (2.45 on Dec 26, refit every 28 days; it
  replaces Holm; Noah, Dec 26); 2026-27 is a lockbox; everyone shown gets an FV (provisional with the tag when no model grades him); every failed or deferred test with a later look goes in data/retests.json; cross-sport rule; predictive metric in predictive contexts, descriptive in
  descriptive; FV is absolute 20-80 true talent, mean headline, never class-relative or a shared cross-sport scale. Replacement levels are refit on a schedule and by position (`scripts/repl_levels.py`, weekly; a split ships only after it passes).
- Names ([docs/rules/metrics.md](docs/rules/metrics.md)): our metrics carry ARK (ARKPM, ARKV, ARKSV, ARKRWA, ARKPA, VORA for VORX; ARK WAB,
  ARK OVR with the OVR column header; pWAR, FV, WAR, GAR kept); old names stay as aliases (Noah, Dec 18).
- Contexts: the metric a board, card, or post leads with in each context is listed on Process > Applying ARKMETRICS
  (`research/arkmetrics.json`, section below); a new board follows it and adds its row there.
- Boards: no stat-toggle tables; every stat is a sortable column (header click ranks by it), phones scroll with the
  name pinned, filters only for row subsets; new boards follow this (Noah, Nov 28).
- Position dropdowns run in their sport's position order, never a-z (Noah, Dec 31): `posSort` in assets/js/tablefilter.js
  (the charts filter reads it too); a new position code goes in `POS_ORDER`.
- Boards ([docs/rules/boards.md](docs/rules/boards.md)), metric definitions ([docs/rules/metrics.md](docs/rules/metrics.md)),
  sections ([docs/rules/sections.md](docs/rules/sections.md)), posting schedule and shipping
  ([docs/rules/workflow.md](docs/rules/workflow.md)): merge when done, then `python3 scripts/check_live.py`; retrigger
  the build if not live in about 20 minutes.

## OVR (pro players, 0-99; Nov 28)

- The pro counterpart of FV: `scripts/ovr.py` reads each sport's most predictive rate (NBA pARKPM, NHL pWAR a 60 on a full season by
  F / D / G starter TOI, NFL pXP/60, soccer p/90 on a full season, tennis ARK log-odds by tour, CS2 ARKRWA) and maps it on one
  shared scale (below), floor 20
  (Noah, Nov 28: the line beat two slopes on next-season value, `topend.py`, NBA r .69 to .79; team OVR keeps two slopes). Anchors and weights in
  `data/ovr_fit.json` (`--fit`, from past seasons and `research/ovr_research.json`); rows in `data/ovr/<sport>.json`, board
  `layouts/shortcodes/ovr.html`, the "overall" board (Noah, Nov 28: leaders > overall on NBA / NFL / NHL / soccer / CS2, tennis ATP /
  WTA overall; old OVR hashes ALIASed): OVR leftmost and leading its GFX, then the rate and every OVR input and projection (`xcols` /
  `xc` per sport in ovr.py), R chip for rookies, OUT chip for a player out all season who is on today's injury list (NBA / NHL, from
  last season's file); process-refresh.yml reruns it. An input ships only through the OVR gate (`scripts/research/ovr_nov28/`):
  better on next-season rate, next-season value r or team R2 at t >= 2, worse on none past 1. Rookie draft-FV prior failed
  (retest `ovr_rookie_fv_prior`); NFL, tennis and CS2 ideas untested (`ovr_nfl_ideas`, `ovr_tennis_cs2_ideas`).
- Team OVR (`ovrteams.html`, ARK Ranking > team OVR on NBA / NHL / NFL / CS2): player rates weighted by minutes (NFL snaps, CS2 top five
  by maps) on the same points (replacement roster 60, median team 75, best team 97); minutes beat prior minutes, depth slots and equal
  weights held out (`scripts/research/ovr_nov28/team.py`, NBA R2 .699, NHL .522).
- Cards: `static/data/ovr/<sport>.json` (written by ovr.py) puts an OVR tile on pro player cards in a predictive context (`pcOvr` in gfx.js) and team
  OVR in the team card's line, with OVR beside each key player (`teamOvr`; ESPN short keys in its AL map).
- OVR as a team-model input failed (NBA identical to pARKPM, NHL t .92; `team.py --input`) and as an FV anchor (draft FV ranks
  third-season OVR below the pre-draft rank, t -3.94; `fv_anchor.py`): retests `ovr_team_input`, `ovr_fv_anchor`, `ovr_nhl_shrink_pwar`.
- Scale (Noah, Nov 28): one scale for every league, set by rank and teams (`PER_TEAM`, `TEAMS`, `ASTAR`, `ASTEP` in ovr.py): the 4th-best
  player on an average team (rank 4 x teams; tennis 128, a Slam draw) is 80, rank 0.8 x teams (NBA 24) is 86, soft cap above 90 (`KNEE`);
  NHL goalies keep median starter 80 to season best (`PSLOPE`). `shared.py`:
  NBA value r .792 to .794 (t 14.0), NHL .557 to .558 (t 3.1), team R2 flat; the k22 middle spread before it cost .802 to .792 (`spread.py`).
  The explainer shows NBA / NFL / NHL / soccer, each league's best player with its logo and OVR at ranks 10, 50, 100 and replacement (`cols` in buildExplain / buildWide); the overall GFX shows team logos (`Team!` in ovr.html gfxCols, logo r[5] on explainer rows).
- Round 2 (`round2.py`, Nov 28): minutes a game (`role`) shipped NBA + NHL F, age x rate (`ageP`) NBA; `research_par` in ovr.py reads
  round2's beta when it shipped. Round 3 (`round3.py`, Nov 28; read first when it shipped): teammates' minutes-weighted P (`tmq`,
  `teammates()` in ovr.py) NBA + NHL F + soccer, top-end P x |P| (`conv`) NBA + NHL D, earlier-season games share (`avail`) and age by
  position (`posAge`) NBA; peak and spread failed everywhere (retest `ovr_round3_ideas`). Round 4 context (`round4.py`, Nov 28; read first when it shipped):
  off-ice 5v5 xG share (`sys`) NHL F + D (MoneyPuck; zone starts `dz` passed for F on the old pWAR only), packed in `scripts/data/nhl_ctx.json.gz`
  (`nhl_ctx()` in ovr.py refreshes the current season); PP / PK share failed (retest `ovr_round4_ideas`); OVR beats pWAR as NHL team input
  after it (t 2.19). Refit on pWAR round 2 (Nov 28): NHL F now this season's WAR by minutes (`holisticN`) + `role` + last season's
  `trend` + `sys` (career shrink and `tmq` no longer pass, pWAR shrinks by parts); D `shrink` + `conv` + `sys`; soccer unchanged. NFL OL: its own team-margin slope failed (t 2.50, `ol.py`, retest `nfl_ol_credit`); the line's within-position weight was .7
  under the half blend (`NFL_WPOS`, now empty: every position is fully within since Jan 1 2027). Injury tags draw on the OVR GFX. NFL stays one scale across positions (`scripts/research/nfl_poscredit_nov28/`, per-group slopes
  t -.25; RB slope -1.68 vs 2.09 pooled, retest `nfl_rb_credit`).
- NFL OVR is graded within position (Noah, Jan 1 2027; a half blend Nov 28 to Jan 1): the z of his pXP/60 against his position (`NFL_W` 1 in
  ovr.py; K / P / LS pooled), on the shared scale by rank, so every position's best can reach the top. Within position lost held out (next-season
  value r .395 to .324, t -5.65, `posscale.py`; the half blend read .387, `blend.py`); his call over the cost (retest `nfl_ovr_posscale`). Team OVR reads the raw rate.
- First-year (Noah, Nov 28): the CHL / AHL first-year tab moved from hockey prospects to NHL > rookies (`MOVED` in wintabs.html sends
  the old hash there); NHL rookies and first-year show OVR (`scripts/rookies.py`). Among first-year NHL skaters OVR beat pWAR for D
  (value r .260 to .290, t 2.07) and tied for F (`firstyear.py`); draft FV on top passed for F (t 2.45) and shipped on Noah's call
  (`fyadj` in ovr.py, centred on the first-year average; retest `ovr_firstyear_fv_nhl` checks it with 2026-27).
- Ties (Noah, Nov 28): equal OVR is ordered by this season's minutes / TOI (NHL against the group median), then the unrounded grade
  (`tiebreak()` in ovr.py, `sk` = the board's sort key). Minutes passed among tied pairs on next-season value (NBA t 3.61, NHL F 6.88, D
  4.17, soccer 6.75); the current descriptive rate lost (NBA ARKPM t -6.70); NFL snaps t 1.88, so NFL ties go by the unrounded grade
  (retest `ovr_tiebreak_nfl`).
- Rookie GFX (Noah, Dec 8): no OVR on the rookies / first-year / next up table GFX; its slot after the ranked number holds playing time (NBA MP, NHL TOI, soccer Min, NFL snaps, first-year GP; `mk` in rookies.html). The page keeps its OVR column.
- Placement (Noah, Nov 28): an OVR column on every pro player board after the lead metrics (`ovrjs.html` for JS boards, `ovrmap.html`
  + `ovrof.html` for Hugo ones: the shared name key at the team, `ovrkey.html`; no OVR = a dash, sorted last) and team OVR on each ARK Ranking (`ovrteammap.html`); on player cards the OVR tile shows only in a predictive context
  (projection / OVR tab or a predictive sort, `pcPredCtx` in gfx.js). Explainer card: `ovr()` in `scripts/glossary_gfx.py`.
  Since Dec 15 (Noah: whatever works mathematically) that takes in NBA matchups, NBA on/off, pro backup watch (OVR and the starter's,
  St OVR) and the predictive awards in every pro sport (not on coach races). The conviction awards get none: they rank this
  season's value alone, a descriptive board, and OVR is the forward read (predictive metric in predictive contexts only).

## College OVR (CFB and CBB board OVR columns; Noah, Jan 1 2027)

- FV stays the 20-80 grade of NFL value; college OVR is the 0-99 grade of the college production we expect next season, and FV is
  never an input. `scripts/cfb_ovr.py` (cfb-board.yml after the declare tracker, `--test` in the build gate) -> `static/data/ovr/cfb.json`
  (the pro card shape: name, team, OVR, rate, 1 = no graded season), joined by name|team in cfb.js (`cov`, the OVR column after WAR)
  and read by `pcOvr` on CFB cards. Rate = next season's college WAR at a full share (CWAR_V + SAV_W x z) from the fit in
  `data/cfb_ovr_fit.json` (`scripts/research/college_ovr_jan01/cfb.py --ship`, `prereg.md` first): PFN seasons n, n-1, n-2 at 1 / .7 / .5
  by games share, shrunk by K, + years in college + HS index (the ARK stars pack), pedigree counting most where he has played least;
  no graded season = the group's first-season line on HS index and years. Held out 2019-24: rate error 1.238 to 1.002 (t -8.02, 6 of 6),
  team SRS t -6.18, backups 1.192 to 1.019 (t -5.16); seasons alone failed the team guard (t 2.24). Scale: ovr.py's (80 at rank 4 x FBS
  teams, 86 at .8 x teams) graded within position like NFL OVR (`W_POS` 1). FBS only, no K / P. Rows: `node scripts/research/metric_audit_nov24/cfb/export.mjs`.
- CBB: `scripts/cbb_ovr.py` (cbb-board.yml after cbb_live.py, `--test` in the build gate) -> `static/data/ovr/cbb.json`, the board's `pxn`
  (board pARKPM for a returner, the preseason xARKPM prior for a newcomer, blended in season) on ovr.py's scale pooled like NBA OVR, anchored
  on this season's rotation players (5+ games, 10+ minutes a game), 80 at rank 4 x D-I teams; column OVR after ARKPM (`cov` in cbb.js,
  now view only), `pcOvr` on CBB cards. `scripts/research/college_ovr_jan01/cbb.py` -> res_cbb.json: next-season ARKPM error 11.34 this
  season's ARKPM, 5.17 core pARKPM (t -20.46), 5.04 board pARKPM (t -10.37, 18 of 18); newcomer prior from ctx_nov27 r1b (t 25.2).
  Internationals and players below D-I get none.

## Applying ARKMETRICS and the metric audit of Dec 17 (Process > Applying ARKMETRICS, /process/#all-sports; Noah, Dec 17)

- The page: which metric leads in which context, a sport at a time. `research/arkmetrics.json` is the registry, edited by hand: one row a
  sport and context (`c` from its `contexts` list, D descriptive or P predictive; `pick`, `g` = its glossary term, `also`, `test`, `src` =
  file:dotted.key of the held-out number, `u` = the measure, `where` = page#tab) and `boards` (every tab with its context, default sort and
  lead column). `scripts/arkmetrics.py` reads each number from its file into `data/arkmetrics.json` (process-refresh.yml after
  library_build.py; `--test` in the build gate: the registry's shape is an error, a dead glossary link, tab or source number a warning),
  `layouts/shortcodes/procapply.html` draws it, and library_build.py puts the tabs on the page (`all sports`, then `<sport> metrics`;
  `#applying-arkmetrics` ALIASed). Nothing on it is typed. A pick changes only through a held-out test; a new board or a changed default
  sort gets its row in `boards` in the same PR.
- The sport passes: `scripts/research/arkmetrics_dec17/<sport>/` (`prereg.md` first, `results.json`, `handoff.json` = the audit of every
  metric, context, board and card). Shipped: NBA pARKPM's 80% range (`sxsd`, `pxpm_sd()` in nba_xpm.py, fit by hand in
  `scripts/nba_pxpm_interval.py --fit`; log loss 1.663 to 1.658, t -3.84); CBB ARK WAB and Q1 on the ranking and tournament tables
  (`cbb_tourney.live`) and the returning tab led by Ret+In VORA (`rin`; next-season rating R2 .706 against .027 for Ret Min%); NFL ARKV/60
  (`xv60` in nfl_rate.py, the descriptive rate: R2 .508 against .379 for rXP/60, t -5.39); CFB RB pARKSV/60 (`add_psv_rb`, K 300 carries, t
  -9.73) and ARK WAB (`scripts/cfb_wab.py`, season-only SRS, bubble = 12th-best FBS team); NHL pWAR's calibration reads forwards' relative
  on-ice shot attempts and defencemen's game score (`XCOMPS` in nhl_players.py; skaters r .580 to .591, team R2 .388 to .406, so pWAR is
  the predictive pick for a skater and a team, goalies stay on Marcel WAR); soccer keepers' ARKSV on shots on target only (`gkt`, `kGkT`;
  split-half r .064 to .102) with p/90, 1Y / 3Y and the public comparison refit on it; tennis SPW+ / RPW+ on the two sides of pARKPA and
  rSPW+ / rRPW+ over 52 weeks (`Model.pside` / `rside`), ATP OVR = ARK + rARKPA + age (`tennis_par()` in ovr.py); CS2 sARKRWA beside RAR.
- Failed or waiting (all in data/retests.json): NBA three-point luck in pARKPM (passed on players, failed its team guard), O-ARKPM by usage,
  a single-game value (passed, no page shows game lines yet); CBB game-BPM count against Game Score, the team shift by minutes a game
  (passed, waits on a rebuild of cbb_xpm_hist); NFL pXP/60 by component (t -1.92 on the board's rows, the fit script adopts `marcelC` by
  itself at t <= -2), kicker rates; CFB position weights by repeat; NHL goalie terms; soccer ARKSV by side, keeper memory and club change
  in p/90; tennis ARKPA by surface, WTA OVR inputs; pro CS2 on the ARK Rating's form (lost to season ARKRWA, t -12.9).
- OVR after the audit (`scripts/research/arkmetrics_dec17/ovr/`, `prereg.md` first): every group kept its inputs with weights refit on the
  changed metrics (`refit.py --ship`, then `ovr.py --fit`). The rounds rerun from the start picked other forms; only soccer's passed the
  gate against the kept form and its p did not survive Holm over the five groups (retest `ovr_inputs_dec17`). The Nov 28 and Nov 30 OVR
  tests for NBA and NHL had read the unfinished 2026-27 file as the outcome of 2025-26 rows: `rows(last=2025)` in
  `scripts/research/ovr_nov28/nba.py` / `nhl.py` now stops at 2025-26 (retest `ovr_nov28_lockbox_rows`). A research loader that globs
  season files names its last season, never "the newest file".
- Calls after the audit (Noah, Dec 18): true freshmen tabs lead with FV (CFB and CBB, a prospect board, never the season stat). The
  tennis serve + return tabs lead with and rank by rARKPA, his call left to the context: the tab is the last 52 weeks, so its lead is
  the 52-week number with rSPW+ / rRPW+, and ARKPA (every earlier match, half-life a year) sits with SPW+ / RPW+, the forecast pair;
  on the held-out half of a season ARKPA read R2 .141 against .135 (t -4.58), the cost of the season-only lead.
- A metric's board file can trail its code: a column or chart metric that reads a new key is drawn only once the rows carry it
  (`xv60` in charts_build.py, `srwa`, `rin`, `wab`), so a merge never waits on a board run.
- Glossary adds: lines appended to a term that is itself an add are applied after the adds (`_late` in library_glossary.py).
- A season game BPM has seen the game it is scored on, so a who-sat-out test rates on odd games and scores on even ones. Barttorvik's
  season csv and the NHL stats API's old query form are not read around (`_logs` in nhl_data.py uses the site's own form).

## MY BOARDS and writing (ARKBOARD > "ARKLIST / my boards+articles", boards and writing groups; Noah, Dec 7)

- Noah's own boards, made by hand before each draft cycle and kept by cycle, apart from the model's FV boards (his evaluations only,
  nothing fitted). One file a board in `data/myboards/<id>.json` (sport, cycle, ver, date, title, `post` = the article it ran in, `cols`
  after RK and Player, `rows` best first, `rk` null = unranked, `note` = a row's hover), drawn by `layouts/shortcodes/myboard.html`;
  `content/arkboard-arklist.md` holds one line a board (it was its own page for an hour; /arkboard/my-boards/ redirects): a side tab a sport's draft, subtabs a cycle and version, newest first. His writing is the `writing` tab (`mywriting.html`: every post, sport read from its tags, nothing moved). ARKLIST is the one section of his own work, the rest of ARKBOARD is model based (Noah, Dec 7).
  The first five (NBA 2026 v1, v2, v3 and final, MLB 2026 hitters v1) were read from their articles, and the final from the college basketball page's old past boards tab, by `scripts/myboards_import.py`. Order in the section (Noah, Dec 7): ARKLIST all sports, then the boards, then the rest. His boards no longer sit on any sport page, which is model only.
- A board still being made sets `live` and `cmp` (cbb for the NBA draft): the page adds the model's FV and Δ MOD (model rank minus his,
  + = he has him higher, like Δ IND) from the live board. Earlier boards are never compared (the model today is not the model then).
  Every column is sortable, filters only Pos / Team, no stat toggles, columns every row has.

## Resumes (about / contact > resume.exe; Noah, Dec 8)

- Three resumes as PDF and DOCX in `static/resume/`: finance and baseball R&D (one page each) and holistic (every detail, any length),
  built by `scripts/resume_build.py` from one master, `data/resume/master.json`, on Noah's own layout (`scripts/data/resume/template.docx`;
  contact lines in `header.json`, no phone, Noah's call). Nothing is ever lost (Noah, Dec 8): every detail lives in the master, also
  what no one-pager carries; a bullet keeps its fullest text, `in` names the versions that carry it with their own wording, `order`
  places it per version. New details go into the master first. Wording is kept tight (Noah, Dec 11): no clause that explains a result's consequence ("so it stays descriptive") and no fact twice on one version; the holistic
  takes its tighter wording as `in.full.text` while `text` keeps the fullest. The resumes keep his original style: the one thing on the site
  allowed off-theme (Noah, Dec 8).
- Priority (Noah, Dec 8): each one-pager keeps his order for its audience; a bullet's `drop` (higher = cut first) says what goes when a
  page runs over (finance: food service, service, misc, work, then Publishing; baseball R&D: food service, service, work, misc, then
  NIL contracts). Bullets with no `drop` are never cut. The fit tightens line spacing first, then cuts.
- Live numbers are placeholders (`{x_followers}`, floored to the hundred) filled from the site's files; process-refresh.yml rebuilds only
  when a source or a number changed (`--need`), installing LibreOffice on those runs. New work goes in with each PROCESS #N refresh,
  only from Noah's own words and the live sites. `--test` in the build gate (no phone, page counts, every bullet in a version).

## ARKLIBRARY (content/arklibrary.md)

- A page a category (Noah, Dec 20): /arklibrary/ is the hub (a tile a category) and each category has its own page,
  /arklibrary/<name>/ (art, music, screen, games, books, architecture, brands, sports, events). Every list still lives in
  `content/arklibrary.md`, one `{{< desk tab="<name>" >}}` block a category; `layouts/_default/library.html` draws the hub and
  each `content/arklibrary-<name>.md` (`section = "<name>"`) from it (`partials/libdata.html`), with find.exe over the whole
  library on every page. Old tab links (`/arklibrary/#music`, `#albums`, `#music:q=<name>`) are sent on to the category's page.
  Each category has its own animated pixel scene (`S.<name>` in `assets/js/libscene.js`, on its page head and its hub tile) and
  its own title bars (`.lib--<name>` in style.css), site palette only. A new category = a desk block, a content file, a scene
  and a `.lib--<name>` line.
- Lists of works are sorted by release date, newest first, by default (Noah, Dec 20): `sort="date"` on the winlist (and on the
  gallery) orders the rows at build time by the year or date in the third column, so a new row can be typed anywhere in its
  list; the sort bar is date / a-z. Lists of people keep the order they are typed in.
- Keep music artists and albums in sync: when an album is added to `albums.exe`, add its artist
  to the music `artists.exe` list too, with a photo (`p-<slug>` in scripts/fetch_covers.py).
  Albums credited to several acts (e.g. "Julian Casablancas + The Voidz") need each act listed.
- Artist photos come from Deezer. Check that the photo is the same Deezer artist as the album's
  (several artists share names); pin the artist id (`("deezer", "<id>")`) when the name search
  picks someone else.

## CATALOGUE cutouts (ST. CLAIRE > CATALOGUE; Noah, Nov 29)

- Every piece is a whole, solid cut: no part of it knocked out to the background, nothing half see-through, no stray bits.
  `scripts/catalogue_check.py` (build gate) fails a cut with holes, bleed or loose bits; real gaps (chains, straps) go in its
  OPEN list and clear acrylic in CLEAR only after a look. The tiles keep each piece clear of the caption and the small NEW tag.
- Finish (Noah, Nov 29): after a new cut, `python3 scripts/catalogue_refine.py` (rim alpha set again against the store photo kept under
  the clear pixels, loose bits dropped, tight crop, 4 clear px on every side; the gate fails any other margin). It never fills or
  removes part of a piece: leftover background inside a cut (floor shadow, a model's neck) is fixed by hand after a look, since
  segmentation models and colour floods both took parts of pieces when tried. Save cuts with `exact=True` so the photo stays under them.
  Same file names, so the outfit layout (which reads each cut's alpha in the browser) needs nothing.
- SHUFFLE tab (was OUTFITS; Noah, Nov 29): `layouts/shortcodes/arkndjlfits.html`, after `arkndjlcatalog` in content/arkndjl-catalog.md; `#shuffle`
  opens it (old `#outfits:<ids>` links too). *OUTFITS (`#outfits`) is every outfit Noah starred (a star beside check / X, his key only; `fitstars` in worker/site.js, a star is also his check,
  replacing an X, and moves on to the next outfit like a check), in a random order drawn once a visit (its own SHUFFLE redraws it), each card opening in SHUFFLE. The check / X buttons, their counts, piece stars and RATINGS are private (Noah, Nov 29): they show only when the page holds his rating key, checked against the worker's SHA-256 (`PRIV` in arkndjlfits.html), so only he votes; the page refetches /api/fits each minute. The browser reads each wearable cutout's colours (OKLab k-means) and scores outfits on colour rules (hue harmony,
  palette size, neutral anchor, value contrast, near misses such as black on navy, saturation balance, echo); shuffle shows only
  82 and up (`THRESH`). A rule set, not a fitted model (no labels to test on). Never edits data/arkcatalog.json.
- Outfit ratings (Noah, Nov 29): a check and an X for everyone (`/api/fits` in worker/site.js; visitors one vote an outfit, 300 a day
  per IP; Noah's carry his rating key, kept only in memory, opened once with `?rate=<key>`). No jacket over a hoodie, sweater or zip
  (one outer layer). `scripts/outfits_fit.py` (process-refresh.yml) refits the seven weights on his votes (visitors at .3), shrunk
  to the hand weights; ships at 40 of his votes (10 each way) when held-out log loss beats the hand weights at t <= -2, and the line
  when its held-out accuracy holds; `data/outfits_fit.json`, retest `outfits_weights`. Votes never change what a shuffle draws (Noah, Nov 29): no piece is weighted by checks or Xs, an outfit rated X can come up again, and visitors are not shown his checked outfits first (the 7-in-10 `noahPick` is gone).
- Piece types (Noah, Nov 29): every wearable piece is tagged by rules (cat, aes = street / fan / heritage / band / lux / basic, team,
  formality 1-3; `tag()` in outfits_fit.py -> `data/outfits_tags.json`). Type pairs (cat x cat, aes x aes, same team / two teams,
  formality spread) enter as ridge terms on top of the colour score; they ship at 60 of Noah's votes when held-out log loss beats
  colour alone at t <= -2 (`types` in data/outfits_fit.json, top and bottom pairs with lift), retest `outfits_types`.
- Piece stars (Noah, Nov 29): 1-5 in half steps, every piece starts at 2.5. One logistic of every vote on the colour score and a
  term a piece (adjusted plus-minus: no credit for strong partners), Noah's votes 1, visitors .3, each piece shrunk to 0 (`piece_stars`,
  `PIECE_LAMBDA` 6, a star = .5 log-odds); `pieces` in data/outfits_fit.json, and the page refits the same model live on every vote
  (`liveStars` in arkndjlfits.html; keep its constants equal to the Python ones). Drawn as ARK stars on the OUTFITS list and RATINGS (never on the PIECES
  tiles; Noah, Nov 29), hover gives the votes behind them.
- RATINGS tab (was STARS; Noah, Nov 29; private, key only): PIECES | SHUFFLE | *OUTFITS | RATINGS, `#ratings` (old `#stars` too); every wearable piece ranked by its piece stars (ties by the unrounded term),
  columns rank, piece (pinned), slot, stars, term, and Noah's / visitors' N and CHK% (`y` / `yv` in `pieces`), and * = outfits with it Noah starred; every header sorts.
- Outfit GFX (Noah, Nov 29): a GFX button on SHUFFLE and on every *OUTFITS card draws a 4:5 card (`buildOutfit` in gfx.js from
  `window.__arkOutfit` in arkndjlfits.html), kept minimal (Noah): black frame, the outfit scaled to fill the stage, a teal italic #n
  beside each piece (no box), a key of brand over "#n :: short name" (no price, no link), the ST. CLAIRE logo as big as the key allows, ST. CLAIRE in the
  banner lettering on the title bar (`static/img/px/stclaire-wordmark.png`, from the banner's `word.py`), the site glyph before the link, and "NOAH DENGLER ;;; @ARKNDJL". On *OUTFITS each
  card's small GFX button and his star (key only) sit in its bottom bar, never over the outfit: unstarring takes it out of *OUTFITS and keeps his check; it stays dimmed until the list is drawn again.
- Outfit layout (Noah, Nov 29): one layout for SHUFFLE, *OUTFITS and the card (`layout()` / `cm()` in arkndjlfits.html), at true size:
  each kind has a real measure (top length, pants length, shoe length, cap width) and pieces line up on the garment, not the photo's
  edges (`shape()` in `read()`: the torso's axis, neckline, hem, the neck under a hood, the waistband, each leg's hem). Every garment and shoe shows whole (Noah, Nov 29):
  pieces are set against each other's outlines (`p` in `shape()`, `under()` / `beside()` in `layout()`), never over one another; only a worn
  bag or necklace may cover cloth. Down the body's axis: waistband right under the top's hem, a shoe under each leg (moved apart until both show);
  photos that already show a pair are listed in `PAIR` (a new pair photo goes there). The jacket sits left of the outfit, clear of it.
  The body's axis on a top is the median of three reads (hem, neck, widest rows); a hat sits on a hood; pants or shorts shot at a tilt are turned level
  from the waistband's slope before anything reads them (`level()`, 2.5 to 15 degrees); under shorts the shoes stay at the ankles.
  Jewelry stacks (Noah, Nov 29): a shuffle draws 0 to 5 pieces of jewelry, one watch at most, and one bag or other accessory at most; several necklaces hang layered, each a
  step longer; on the card the numbers of worn pieces sit in the gap beside the cloth and side jewelry is numbered on its open side. Only necklaces lie on the outfit (`WORN`; Noah, Nov 29): every necklace, chain and pendant photographed
  hanging goes over the neck, from where the collar meets it, sized so its two strands leave the photo a neck's width apart (a chain laid flat or a
  pendant with no chain is in `FLAT` and stays beside). Everything else goes beside the outfit: every bag, belts, wallets, pouches, rings, bracelets,
  earrings, watches, jewelry larger than life so the detail shows. Dark pieces keep a faint rim against the dark page (board, *OUTFITS and card).
  Tops and jackets are sized on the cloth, not the photo: neck to hem on the body's axis is the back length (`cm()`),
  so a hood does not shrink the hoodie under it.
- Accessory labels (Noah, Nov 29): beside the outfit the accessories stand in groups by kind, each under a small lowercase teal italic word that counts them
  (bracelet / bracelets, bag, watch, rings; its room is a fixed share of the board, `LABPH` / `LABPW`, so the word never touches a piece at any tile size; `kind()` / `plural()` in arkndjlfits.html, `labs` on the layout), flush on one column's inner edge; a second
  column on the left only when the first is taller than the outfit and no jacket stands there. On the card the numbers of a column line up on its outer edge.
- Outfit accessories (Noah, Nov 29): only what is worn or carried on the body. The catalogue types books, mugs, magnets and bobbleheads as "acc"
  too, so an "acc" row enters outfits only when its name or maker says bag, pouch, wallet, card case, belt or glasses (`$worn` in arkndjlfits.html);
  a new kind of wearable goes in that list. Socks and arm sleeves stay out. All jewelry is in.
- CREED tab (Noah, Nov 29; `#creed`, `arkndjlcreed.html` before `arkndjlfits` in content/arkndjl-catalog.md, button in arkndjlfits): philosophy in Noah's own words only
  (`data/creed.json`, from his answers, an all-caps dashed list in the third person, academic; never add ideas), keywords (his list, site, inspirations, ARKLIBRARY, catalogue; hyphenated, caps), palette read from the cutouts
  (`scripts/creed_palette.py` -> `data/creed_palette.json`: piece medians in OKLab, lilac by hue, iris the site #5b46c2, iridescent the coffee table's bands),
  brands and anti-brands grids (`catbrands.html` partial, `data/catalogue_brands.json`).
- Teams (Noah, Nov 29, rule of thumb): an outfit with pieces from two franchises loses 10 points a team past the first (`TEAM_PEN`),
  not a block; once the type pairs ship, their fitted `team:two` term replaces it.

## Caster hub (1NT > caster, /1nt/#caster; Noah, Nov 30)

- For 1NT's caster: twelve windows (`layouts/shortcodes/n1cast.html`: match, win chance, tape, maps, veto, players, duels, form, path,
  common opponents, keys, box score) and the OBS browser sources at `/1nt/cast/?s=<scene>` (`layouts/_default/cast.html`, transparent
  1920 x 1080; `&pos=top|bottom`, `&w=<px>`; scenes listed in cast_obs.exe). One renderer draws both: `assets/js/cast.js`
  (`P.<part>`), styles `layouts/partials/castcss.html`, sized in em so a scene scales. A new part = a `P.<name>`, a window and a scene.
- Data: `scripts/cast.mjs` cuts `static/data/cast.json` from the preview in data/esea.json (esea.yml reruns it; nothing fetched,
  fitted or typed, a finished match is held an hour); the live half is `live/1nt.json` (`scripts/nt_live.mjs`: picks, each map's
  score, each finished map's box score). FACEIT's Data API has no round-by-round score, so the hub moves on the veto and each map.
  The page reads the live file from GitHub's API every 150 s while a match is hot (60 reads an hour an address), else the raw host.
  `node scripts/cast.mjs --test` after a change; `node scripts/nt_live.mjs --dump <match id>` prints any room's state.
- Official maps only, all of 1NT (Noah, Nov 30): every number shown on the 1NT page and the caster hub is from official maps (league,
  cups and qualifiers under a team name, last 90 days; no pugs, no scrims): roles, plus stats, Role+, the rolling form table,
  lineups, map records. `rollingRole()` in `scripts/fetch_esea.mjs` reads a role from official maps only (none under 100 official
  rounds); the `off` line (`offLine()`) is each roster row's official line. LAURSEN_111 keeps its own pug windows. The role
  is the page's one rule (`roleFrom()`: AWPer at 25% sniper kills, else the highest of entry / support / lurker, else rifler) and
  `mix` is its split, drawn as a bar. Role+ (`rolePlus()`, `ROLE_BASE`): his role's own plus stat against the Main players in that
  role, 100 = the average one, 10 = one SD. Player cards: `P.player`, `/1nt/cast/?s=player&p=<name>`, radar against the role average.
  No win chance reads pugs: the player grade has had no weight since Nov 30 (`PREVIEW_W.rating` 0). The map chance is league only (`mapDevs`).
- Plus stats (Nov 30; `PLUS` / `plus()` in fetch_esea.mjs): baseline = Main players with 200+ rounds over the archive's last three
  seasons (`research/esea_matches.json.gz`), 100 = average, 10 = one SD. Forms picked held out (`scripts/research/plus_nov30/test.mjs`
  -> `research/plus_nov30.json`: first half of a player's league maps predicting the stat's target in his second, t >= 2 on Main
  and again on Advanced + Intermediate): Entry+ value + share + opening kills (r .403 to .423), Duel+ share shrunk by 80 + KPR,
  Multi+ + KPR (.589 to .609), Clutch+ = clutch kills a round (.055 to .290; conversion % did not repeat), Util+ damage + flashed +
  successes (.722 to .773), Surv+ deaths against team rounds lost (.472 to .574), all but Duel+ and Clutch+ shrunk by 150 rounds;
  AWP+ unchanged (retest `plus_awp_variants`). A new form ships only through that test.
- Live rounds (Nov 30, Mikey's idea): CS2 Game State Integration on the caster's own client. `static/1nt/gsi/1nt-gsi.mjs` (Node, no packages,
  `--test`) is a relay he runs on his machine with `gamestate_integration_1nt_cast.cfg` in CS2's cfg folder; it counts kills, damage and
  grenades thrown by half and serves `http://127.0.0.1:3111/state`. A scene or the hub reads it only with `?gsi=1` (`gsiOf()` in cast.js):
  round score on the scorebug, `P.live` (this map, ADR against his league ADR) and `P.pop` (one stat at a time for round breaks). Never poll
  localhost without the flag. cast_topics (`P.topics`) lists interview topics from league numbers and each map's box score; topics from demo
  files wait on demo access (FACEIT's Downloads API or the .dem files).
- MVPs and the box score card (Noah, Nov 30): a map MVP a map (best map ARK Rating on 1NT) and a series MVP a series of two or more played maps
  (`scripts/series_mvp.mjs`, `--test`; `smvp` on the match row, `seriesMvps` on the season rows: best series ARK Rating, map rating weighted by rounds,
  among players in half the series' rounds; ties to more kills). The two are always counted and labelled apart (MVP / SERIES MVP, S MVP column).
  Box score GFX = `buildEseaMatch` in gfx.js from `layouts/partials/esea/boxgfx.html` (16:9: logos, team and player flags, ranks, mean FACEIT
  elo with the FACEIT badge, both tables, round differential, team totals, MVP panel). The chart draws only the scores FACEIT reports (`h` on
  a map: first half, second half, overtime; a map without them is one segment), never invented rounds. Opponent logos are same-origin copies
  in `static/img/1nt/opp/` (this season's opponents, kept by fetch_esea.mjs). Process entry "Map MVP / series MVP (1NT)".
- Country flags (Noah, Nov 30): every country has a pixel flag, so no player's flag comes up missing. Every country is cut from
  the flag-icons SVGs by `scripts/px_flags_auto.mjs` on a 32 x 22 grid (half-unit pixels in the same 16 x 11 `px-flag-<code>`
  box; a colour rare on the flag, a star or an emblem, outweighs the field in its cell; hand fixes in its `FIX`) into
  `scripts/data/px_flags_auto.json` (rerun by hand, then `scripts/pixelart.py`). The flags drawn by hand in pixelart.py stay
  for the codes the file leaves out (region plates, EU, IL). The GFX draws the code in a tag if one is ever missing.
- FACEIT elo, no stars (Noah, Nov 30): no star grade anywhere on 1NT (pages, caster scenes, fanGFX / teamGFX). A player or a five
  is shown by FACEIT elo beside the pixel FACEIT mark in teal (`px-faceit` in scripts/pixelart.py; `esea/elo.html`, `elo()` in
  cast.js, `drawElo()` in gfx.js), column label "FACEIT". `grade()` / `talent` in fetch_esea.mjs stay as the win model's input only.
- Logo (Noah, Nov 30): 1NT's logo is the team's own (the disco ball, `static/img/1nt/1nt-logo.webp`, and the 800 px copy
  `1nt-logo-800.webp` that `n1Logo` in gfx.js draws on cards), on every page, card and scene; never the pixel redraw (`px-1nt`).

## LAURSEN_111 daily recap (stats > daily_report.exe; Nov 30)

- `scripts/lz_daily.mjs` cuts `data/lz_daily.json` from data/esea.json (esea.yml reruns it; nothing fetched): his PUGs and the ESEA
  maps he played by ET day (a day runs to 6 AM), last 14 days played. Unlike the 1NT pages and the caster hub, his own recap counts
  pugs. Each day: six numbers (ARKRWA, Rating, K/D, ADR, HS%, KPR) against his 20 games before the day (point in time, `base` / `vs`,
  z in standard errors), FACEIT elo change from `pugs.trend` (FACEIT icon, never stars), Role+ and the plus stats on the day's rounds
  (`plusOf()`, the same formulas as `plus()` in fetch_esea.mjs on `plusBase.B` / `.S`; keep the two equal; no Clutch+ on a pug day, pug rows carry no clutch kills), chips (ace, 4K, 3K, opening
  duels, clutches, team MVPs, best game), ARKRWA by game against the baseline, the day by map. Descriptive, no gate.
  `node scripts/lz_daily.mjs --test` after a change.
- League and PUGs apart (Noah, Nov 30): never one record for the day. Each league series is one result with the ESEA mark
  (`static/img/1nt/esea-mark.svg`, the league's own logo in its green #0E9648; `partials/esea/lgmark.html`, chips `esea/lzrec.html`), the PUG record
  beside it ("W 2-1" and "pugs 0-1"); `lg` / `pug` on each day hold each kind's line against his games of that kind before. The table and
  the card group league maps and PUGs under their own lines, and league columns on the ARKRWA chart are tinted with the mark under them.
- Page: `esea part="daily"` in layouts/shortcodes/esea.html (`lzd__` styles). GFX: `buildDaily` in gfx.js (mode `lz-daily`, 4:5),
  drawn from the day's own JSON on the button. A new stat = a field in lz_daily.mjs, a cell on the page and on the card.

## 1NT page layout (content/1nt.md; Dec 1)

- Tabs with subtabs (one home a window, no table twice): matchday (match, bracket, stakes) | season (results, standings, scouting) |
  roster (players, stats, lineups) | history (seasons, world rank, form, milestones) | accolades (trophy case, mvps, division ranks) |
  next events | watch | 1NTERLYTICS (maps, economy, model) | caster | road to pro (private). One season table: finishes.exe
  (history > seasons). A new window goes into the subtab it belongs to. No method text on the page (Process only).
- Between playoff series `next` is empty until FACEIT opens the room: `layouts/partials/esea/pending.html` reads 1NT's bracket slot
  (time, the series that feeds it, each side that can land there with its share) for matchday.exe, the hero strip and the record
  tile; `pending()` in scripts/cast.mjs gives the caster hub and the OBS scenes the same (`P.pending` in cast.js; the hub hides its
  empty windows). `cur.opps` in scripts/esea_playoffs.mjs adds 1NT's series chance against each side.
- A team is out of the playoffs at its second series loss (double elimination; scripts/esea_milestones.py reads `bracket.odds.po.out`
  while the season runs). S59 rankings rank by world rank (data/esea_world.json), never a power rank.

## LAURSEN_111 page layout (content/laursen_111.md; Dec 2)

- Views of one thing sit as subtabs: social (followers, twitch, youtube, tiktok, insights) and stats (profile, daily, pugs, splits,
  with 1NT: his 1NT career line and division ranks). achievements holds the wall and results.exe. The old hashes still open
  (`#social`, `#stats`, `#clips`, `#1nt`). A new window goes into the subtab it belongs to.
- Counts are read, never typed: the profile's ESEA seasons tile counts `results.esea` in data/cs.json plus the live season
  (csprofile.html, the same as lzwall.html); the live row of results.exe reads the season's division, record and playoff state
  from n1seasons. Between playoff series the hero's NEXT LIVE reads the bracket slot (`esea/pending.html`).
- Daily recap card: a game's number on the rating chart sits above the line on a plate of its column's colour, never on the map tag.

## 1NT accolades (1NT > accolades, /1nt/#accolades; Noah, Nov 30)

- `scripts/esea_accolades.py` -> `data/esea_accolades.json` (esea.yml after milestones; `--test`), drawn by `layouts/shortcodes/n1acc.html`
  (trophy case shelf, player awards, league finishes, cups) with pixel trophies `layouts/partials/px/trophy.html`. Nothing typed: finishes,
  playoffs and division ranks from data/esea_milestones.json, cups from the FACEIT history under the 1NT name, prize money from FACEIT's
  Season Finals table. A player honor = top 10 or top 10% of the division pool on ARKRWA, ARK, ADR, K/D, KPR or HS%. MVP counts live in the
  MVP tracker, not here. The playoff seed = the final regular-season standing (Seed column, shelf cups).
- MVP tracker (1NT > accolades, one tab with the trophy case since Dec 1, Noah; old `#mvps` ALIASed): `mapLog` in data/esea.json (fetch_esea.mjs: every official 1NT map from the history file and
  this season, map MVP and each player's [name, ARKRWA, ARK, rounds], `smvp` from `scripts/series_mvp.mjs` on 2+ map series) ->
  `scripts/esea_mvps.py` -> `data/esea_mvps.json` -> `layouts/shortcodes/n1mvp.html` (mvp_count.exe, mvp_tracker.exe; player_form.exe
  on the history tab: ARKRWA and ARK map by map, 10-map rolling line by rounds). Map MVPs and series MVPs are separate awards, never summed.

## 1NT next events (1NT > next events, /1nt/#next-events; Noah, Nov 30)

- `scripts/next_events.mjs` -> `data/next_events.json` (esea.yml step, pulls once every 3 hours; `--test` in the build gate), drawn by
  `layouts/shortcodes/n1events.html`: upcoming North American events 1NT can enter, cash prizes only. FACEIT championships (Data API
  upcoming list: region NA, every game server location in North America, a region lock or a signed-up field at least half
  North American (Noah, Dec 1: the TimHunt Cup was NA servers with a mostly Russian field), a 5v5 premade event, a public join policy, a cash amount in the organiser's text; FACEIT's own cups pay
  points and never show), ESEA League's next season (registration window from the team-leagues web API), bo3.gg open qualifiers in
  North America and the ESEA Season Finals while 1NT has a path (`bracket.odds.po`). Invite and closed events are left out.
- Eligibility is read for 1NT's five (most official maps this season, FACEIT elo -> level): skill and elo caps that the five break drop
  the event; other conditions show as notes. Prize, entry fee and the signup link are read from the description, else the FACEIT page.
- The pixel check = registered: FACEIT subscriptions (the 1NT team, or a team with three of its members), an S<N> league name in 1NT's
  tournaments, or an id in `registered` of `data/next_events_manual.json`; events no source lists go in its `events`. Rows past their
  start hide in the browser. Columns sort; the strip filters subsets (open, league, qualify, registered).

## 1NT game model (preview win chance, league pricer, bracket odds; Nov 30)

- Map chance = sig(.316 x FACEIT logit + 14.2 x ARKRWA gap) in `scripts/fetch_esea.mjs` (`RWA_W`), a Bo3 compounded, then the series
  shrink (Noah's call, Nov 30): series logit x c, c read from `data/esea_game_research.json` temperature.bo3.c_now (`SERIES_T`,
  `seriesT()`; preview, `quote()` and so the bracket sim). Held Main series said at 80%+ won 79% of 70; the out-of-sample fit missed
  the gate in Main (t -0.34), retest `esea_series_shrink`.
- Tests: `scripts/research/esea_game_nov30/` (`prereg.md` first; `feats.py` builds point-in-time rows for every league match in
  research/esea_matches.json.gz, then `test_a.py` slope, `test_b.py` inputs, `test_a2.py` shrink -> `data/esea_game_research.json`).
  Failed Nov 30: the slope from earlier seasons, world rating, form (60 / 180 day, last five), season residual, record, team Elo,
  head to head, continuity, experience, rest, side 1, playoffs, the likely maps' value (`test_c.py`, `esea_likely_maps`); a curve on the gap beat a line but tied the live model (retests
  `esea_rwa_slope`, `esea_game_inputs`, `esea_top_curve`). The slope climbs by season (the archive starts at season 53), so fit
  walk forward on the two seasons before, never pooled.
- Pugs (Nov 30, `test_d.py`): the elo grade left the win chance (`PREVIEW_W` rating 0; FACEIT elo alone was neutral on the forward
  log, t .46). League-only map splits (`leagueMapDevs` in scripts/esea_five.mjs) tied the lifetime FACEIT splits and neither beat no
  map term; Noah switched the map chance and the veto tool to league only (Nov 30): `mapDevs` reads the archive plus this season's
  maps (names cached in rounds.json `MP`, 60 a run), K and coefficient from data/esea_game_research.json official.map (.105, so the
  edges are small). Retests `esea_official_maps`, `esea_official_grade`.
- Playoff stakes (Noah, Nov 30): once the bracket is drawn `s59_stakes` shows the playoffs: odds of Advanced, Season Finals and the
  title, series wins each takes through the upper and the lower bracket, win / lose this series, the finish split, prizes kept
  (`scripts/esea_playoffs.mjs` -> `bracket.odds.po` in data/esea.json; `--test` in the build gate). stakesGFX (4:5, `buildEseaStakes` in
  gfx.js, mode `esea-stakes`, the button in the stakes window): 1NT's path a round through the upper and the lower bracket with the drop a
  loss takes, each target's odds and series wins, win / lose this series, the finish split, the Season Finals prizes, all read from
  `bracket.odds.po`, `bracket.gfx` and `format`; a new stakes number = a field in the button's JSON and a block on the card.

## ARKRWA and ARK Rating (ESEA; Noah's question, Nov 30)

- Which leads (`scripts/research/rwa_ark_nov30/`, `prereg.md` first -> `data/rwa_ark_research.json`): ARK Rating leads every
  descriptive 1NT and LAURSEN_111 surface (box scores, daily recap and its card, the MVP tracker's columns, form charts, season tables
  and cards, milestones; one map R2 .91 against .51, season round share r .959 against .809), ARKRWA leads every forecast (preview,
  scouting, team ARKRWA, league pricer, caster matchup; next match log loss .6021 against .6564, next season r .679 against .630).
  The pro CS2 board has only ARKRWA. A new 1NT table or card picks its lead column by this rule; `headSeason` in data/esea_rwa.json.
  Noah's call (Nov 30): ARK Rating is the default and the headline number on every table and card, the match day card and the
  caster hub included (ARK first, ARKRWA right after it, smaller on a card), and picks every award (map MVP, series MVP:
  `scripts/series_mvp.mjs`, the map sort in fetch_esea.mjs). ARKRWA is always shown beside it as the support number and drives the
  forecasts as a model input (win chance, team ARKRWA), never as the headline of a player row.
- ARKRWA form (shipped Nov 30, taken down Dec 1): each stat shrunk on its own (`s` .25), 32 opponent passes (`it`) and the match
  gap x n / (n + `unc` 100) passed held out (.6021 to .5886, t -3.76) and then failed the registered confirm on matches after
  every fit (`confirm.py`: 335 season 59 matches .6448 to .6498, t 1.17; the page's forward log .6067 to .6235, t 2.47). The
  form before it stands: one shrink k 15, preview slope 14.2, Bo3 shrink c .536. The code paths stay behind the settings
  (`s`, `it`, `unc`, `slope` in data/esea_rwa_fit.json, written only by `ship.py`); retest `esea_rwa_form_s60`. The league
  archive is added to, never replaced: a fresh pull dropped 2,644 earlier matches, so new matches are merged in by id.
- ARK Rating keeps its weights: refits on team sums passed on the held map and failed as ARKRWA row values (t 2.46); the credit split
  inside a five waits on round data from demos (retest `esea_ark_weights_split`). Failed ARKRWA settings: retest `esea_rwa_settings`.
- Pro CS2 ARKRWA (`cross_cs2.py`): 32 opponent passes shipped Dec 1 (`"it": 32` in `DEF` of scripts/cs2_players.py; the rating's own
  test t -6.62, the series model check `cross_cs2_game.py` all series log loss .5946 to .5905, top 50 .6486 to .6478); the
  stat-by-stat and match shrinks failed on tune (retest `cs2_rwa_stab_unc`). ARKRWA beside the world rating passed on NA (t -4.79) and needs every
  region's box lines to ship (retest `arkrank_rwa_input`).

## ARKRANK world (1NT's world rank, CS2 Tiers 5 and 6; Nov 30)

- `scripts/esea_world.py` -> `data/esea_world.json` (esea-research.yml, Mondays): every region's ESEA results through
  `scripts/esea_rate.py`, a player Elo with no pro players inside it, each region's division levels fit on the results
  (`fit_gaps`, refit every run), then one offset a region onto the pro scale from players whose pro lineup matches their
  ESEA five by three names (`bridges`, `link`; a name alone is never a bridge). Settings in `data/esea_rate_fit.json`,
  written only by `scripts/research/arkrank_nov30/world.py` (tune seasons 54-55, held 56 on: log loss .687 to .652,
  t -4.94). World rank (Noah, Nov 30) is one ladder of ARK's pool and this season's ESEA fives of every region (`w` / `now.vrs`; an ESEA team already on the ARK board counts once); `a` / `now.ark` keep the ARK Ranking equivalent, which seats a five on the CS2 board. The weekly chart and the world milestones are rebuilt from it each run, point in time. A forfeit win counts as a win.
- The file is replaced only when `check()` passes, and the run ends red otherwise or when the region file is over nine
  days old. esea.yml starts the workflow when the file is over eight days old; data/freshness.json lists it under esea.
  `python3 scripts/esea_world.py --test` after a change (build gate). Process entry "World rank".
- Round 2 (Noah, Nov 30; `scripts/research/arkrank_nov30/factors.py` -> `data/arkrank_factors.json`, read through
  `esea_rate.factors()`): eleven terms tried held out beside the two ratings. Shipped: playoff
  series won last season for ESEA fives (4.7 Elo each, t -3.31). Head to head over the trailing year passed on the three-term
  model (t -3.86) and moved the pro ARK order until Dec 21, when it failed beside ARKRWA (t 3.73, top 50 2.62; `retest` in the
  file takes it out, retest `arkrank_h2h_series`). Failed: prize money, paid placements, team Elo, S-tier titles,
  a region constant (pro); team Elo, head to head, win share, division title (ESEA); retests `arkrank_factors_pro` / `_esea`.
  Idle limit (the idle time past which under half of fives come back with three of the same five): pro 60 days counted back
  from the last Valve series on file (`arkPool.idle` in data/cs2.json), ESEA 90 days; retest `arkrank_idle`. One five once:
  an ESEA team is dropped when it shares its name or three players with a ranked pro team, or three players with a later
  ESEA team (`dedup` in data/esea_world.json).
- North America rank (Noah, Nov 30): `nar` / `narOf` on `now` and each week = 1NT on the ladder of ARK-rated teams Valve lists in
  the Americas outside South America (the board's flag) and the active NA ESEA fives, by week the same way as the world rank.
  Chart: `layouts/partials/esea/wrchart.html` (world_rank.exe), drawn in the browser at the window's pixel size: world (lilac) and
  North America (teal) in a panel each on its own axis (Noah, Nov 30: round ranks at both ends, best at the top, the rank today written at the
  end of the line; the last week carries `now`, so the line ends on the rank shown everywhere else), regular-season bands (iris), playoff bands (gold), pixel icons for season start,
  playoffs, promoted, relegated and best rank, a square a playoff series, a week readout on hover or tap. A new milestone = a
  7 x 7 bitmap in `IC`, a colour in `COL`, a `marks.push` and a legend row.
  chartGFX (16:9, `buildEseaChart` in gfx.js, mode `esea-chart`): the same `draw()` (`window.__wrk`) at the card's size, painted rect by rect, with both ranks and the key.
- Board (Noah, Nov 30): Counter-Strike > ARK Ranking lists the whole ladder (`cs2rank.html`): pro teams at their world rank (`pro[k].w` in
  data/esea_world.json, their place among pro teams plus the ESEA fives seated ahead) and every active ESEA five (`teams[id].on`), Prize
  (Valve's ledger, trailing 365 days; ESEA amounts are not on file) and Titles (S-tier events for pro teams, division playoff titles for
  ESEA fives) as sortable columns, and a Region filter (Europe, North America, South America, Asia, Oceania; Valve's region split by flag,
  an ESEA five by its league region). Every row carries `data-tk` (the ARK key, or the FACEIT team id for an ESEA five). `pro` is rewritten
  only when esea_world.py runs.
- Board flags (Noah, Nov 30): every row has one. A pro team's flag is its five's (`team_flag()` in cs2_players.py, the 1NT rule of
  scripts/team_flag.mjs with the same region lists: 3 of 5 one country, else 3 of 5 one region = `r-na` / `r-sa` / `r-asia` / `r-oce` /
  `r-af`, else `eu`); a mixed or unknown five outside Europe takes its Valve region's plate on the board. An ESEA five takes `tflags`
  in data/esea.json when it has one, else its league region's plate. `px/flag.html` draws region plates (`data-flag` carries the code).
  Plates (Noah, Nov 30; `scripts/pixelart.py`): a colour a region, teal NA, red SA, orange ASIA, purple OCE, yellow AF (blue is the EU
  flag's, never a plate's), letters set by hand on an even width so they sit dead centre.

## Pro CS2 series chance: player terms, start levels, settings guard (Dec 21)

- The chance is player Elo, VRS points, the team map rating, the five's ARKRWA, and their round share beyond it (`Live.terms()` and
  `RoundShare` in scripts/cs2_players.py: a ridge regression of every map on its ten players, solved on the 1st and 16th;
  held .58793 to .58700, t by month -2.54). A shipped term stays on until a refit reads it worse (`term_on()`: held log loss not
  lower on every series, or the top 50 worse at t >= 1 by month). Until Dec 21 every refit had to clear the ship gate again, and
  ARKRWA was out of the ARK Ranking from Dec 1 with nothing saying so.
- Not shipped: a new pro started at his ESEA rating on the pro scale (`scripts/cs2_start.py`, `start` in data/cs2_fit.json; held
  t -3.35). The ESEA archive starts in April 2025, so tune held three such players and its sign could not be read, and the test
  tied players from lineups seen after the series it scored (retest `cs2_esea_start_level`). Everyone starts at `mu_new`.
- Every fitted block writes the settings it was fit on (`on`); `scripts/cs2_sig.py` lists the ones left behind and its command,
  and the build gate fails on them. After a change to the rating's or the Elo's settings run what it names in the same PR. The full
  player fit takes about two minutes since the rating pass sums by map side.
- No fit reads an outcome after Nov 10 2026 (`LOCK`). Tests and failures: `scripts/research/audit_dec21/cs2/` (`prereg.md` first;
  retests `cs2_weights_by_known`, `cs2_repeat_series_copy`, `cs2_between_snapshots`, `cs2_esea_start_level`, `cs2_dec21_confirm`).
  The event odds and Pick'Em read the same chance: Swiss stages 9.645 to 8.928 held (t -3.07), bracket titles 1.586 to 1.629 (t 1.25).

## CS2 team cards (ARK Ranking dropdown and teamGFX; Noah, Nov 30)

- A click on a CS2 ARK Ranking row opens the team dropdown (`layouts/partials/cs2teamjs.html`; the row carries `data-tk`, the
  cs2.json key for an ARK team and the FACEIT team id for an ESEA five) with a teamGFX button: `buildCsTeam` in gfx.js, 4:5,
  mode `cs2-team`, `data-gfx-tk`. The 1NT page has the same button beside the season GFX and in the preview (key `1nt`); the
  old pick/ban teamGFX is gone. Card: rank plaque (world rank when the pack has one, else ARK rank), tiles, trend (1NT world rank by week, else series win
  share by month) and last ten, trophy case (pixel cups by event tier: S gold, A platinum, B lilac, else teal; medals and arrows for ESEA playoff runs
  and promotions), finishes, accolades, roster (ARKRWA, or FACEIT elo / level with the px-faceit10 badge, never stars), roster
  moves, map pool, results, upcoming. A roster flag is the player board's, else bo3.gg's player directory (`nat_of`). Every rank on the card and dropdown is the world rank, pro teams too, never Valve's (Noah, Nov 30). A new box = a list in the pack and a `tbCol` in buildCsTeam and a `box()` in the partial.
- Data: `scripts/cs2_teamcards.py` -> `static/data/cs2teams/<0-f>.json` (shard = the key's character codes summed, mod 16;
  the same in gfx.js `csShard` and the partial) and `data/cs2_teamcards.json`; cs2.yml reruns it after a `--pull` of bo3.gg's
  events with every placement and prize (`scripts/data/cs2_tourn.json.gz`, 60 days back each run, `--full` for all), esea.yml
  after the accolades. Official matches only. Every accolade is counted from the rows in the pack, never typed. 1NT's trophy
  case and totals come from `data/esea_accolades.json`, its results and record from data/esea.json. A scheduled series' win
  chance is the board's two Elo figures (pro) or the league log's line (NA ESEA). FACEIT avatars draw only when saved under
  static/img/1nt/opp (no CORS header on FACEIT's host). `--test` after a change (build gate).

## Futures boards and the market consensus (Predictions > futures; Noah, Dec 1)

- Market odds are a consensus, not one venue (Noah, Dec 1): awards, futures and every other market number may read
  Polymarket US, Kalshi, Novig and sportsbook or public prices together wherever that makes the market number more accurate
  or improves a prediction model (since Dec 26 the served number is DraftKings alone again: the consensus read t -2.06 against
  Polymarket, under the ship bar; `SERVED` in futures_markets.py, every venue still logged, retest `fwd_futures_consensus`). A data-source rule only: picks stay paper, free and with no real money, and a market
  input still enters a model only through its held-out gate (2026-27 stays a lockbox).
- `scripts/futures_board.py <nfl|nba|cfb|cbb>` -> `data/futures_board_<sport>.json` (nfl.yml, nba-xpm.yml, cfb-board.yml,
  cbb-board.yml; `--test` in the build gate): the season sim beside the market for NFL Super Bowl / playoffs / conference /
  division, NBA title / playoffs / conference, CFB title / 12-team playoff (`cfp`) / conference, CBB title / tournament
  field (`bid`) / Final Four (`f4`) / conference regular season (`conf`) / conference tournament (`conft`). A row keeps the
  first board's shape: `f` = our chance, `fDk` = the market's with the vig out (the name kept from when it was DraftKings
  alone), `fSrc` = the venues behind it (DK, K, N, PM). No venue lists the team = null, never 0. Top level: `books`,
  `read` (when the prices were read), `slots`, `priced`, `raw`. TLS Fantasy reads these files; keep the shape.
- The consensus is a rule set, not a fit (`scripts/futures_markets.py`): an exchange mid counts at weight 1 inside a 6 cent
  spread, 6 / spread past it, nothing past 30 cents or one-sided off the edge of the book; DraftKings is de-vigged alone by
  the power method; a team's number is the weighted mean of its venues' log-odds, then each market and group is moved by
  one log-odds shift to its slots (1 winner, 7 NFL and 8 NBA playoff teams a conference, 12 CFP, 4 Final Four), the share
  of teams nobody lists taken from the sim. A qualifier market that lists too little of its field (the CBB tournament
  field) stays as raw mids and is named in `raw`. A new venue = a reader in `collect()`; a new market = a row in `MK` and
  each venue's map (`PM`, `KX`, `NV`, `DK`).
- History: each board is logged once a day to `scripts/data/snaps/futures/<sport>-<yyyy-mm>.jsonl` (our chance, the
  consensus and each venue's own quote, a row a market), from Dec 2 2026. Blend weights by sport and market are fit from
  it after each season (retests `fwd_futures_blend_<sport>`).

## Games priced by days ahead (team files; Dec 2)

- A game left on a team's schedule (`static/data/teams/<sport>.json`, which TLS Fantasy reads) is priced off today's ratings, so a
  game months out carried tonight's spread. `horizon()` in `scripts/team_detail.py` (through `schedules(..., sport=)`) keeps
  b(h) = floor + (1 - floor) x 2^(-h / tau) of the margin h days ahead and widens the miss by k, read from
  `data/horizon_research.json`, only where `ship` is true: CBB (held-out log loss 15+ days ahead .5812 to .5803, t -5.97) and CFB
  (.6276 to .6224, t -2.84). NFL (t -1.82), NBA (t -1.06) and NHL (t 8.57, worse) stay flat; soccer and CS2 not run (retests
  `horizon_nfl`, `horizon_nba`, `horizon_nhl`, `horizon_soccer`). Study `scripts/research/horizon_dec02/` (`prereg.md` first; the held
  seasons take their own level and same-day miss, so a stale miss cannot pass as distance). Season sims already draw rating change.

## Soccer while Understat is down (Noah, Dec 15)

- Understat has served nothing since Nov 1 2026. Once it trails a big-five league by 9 finished matches (`US_BEHIND` in
  soccer_games.py, the GAR stand-in's rule), the matches it lacks take FotMob's xG, line-ups and shots from the public
  match pages (`fm_lineup` in soccer_data.py) in the game model, the injury term and the lineups tab, and Understat's rows
  win again as soon as it posts them. The weights stay the Understat fit (`xgSource` in data/soccer_games_fit.json): held
  out from Nov 1 of 2022-23 to 2025-26, log loss .9778 against .9793 frozen (t -2.17), and a refit on FotMob was no better
  (t -.99; `scripts/research/soccer_fmb5_dec15/`). Kept under the ship bar (Dec 26, `FM_STANDIN`): an outage fix on Noah's call, the
  weights were fit with xG on every match, and without it the big five are served with none.

## Tennis: one id a player, the season past the archive, the draw (Jan 2 2027)

- One id a player: `scripts/tennis_ids.py` (`--test` in the build gate) folds the archive's doubles (some 640: Mensik, Landaluce) and the ids
  Tennis Abstract, the WTA API and the weekly feed open under a second spelling; `dup` in scripts/data/tennis_idmap.json.gz ({dropped:
  kept}) is read by the prospects board on its frozen base. Twins stay apart (Jia Jing / Jia Xiang Lu). A new tennis source goes through `settle()`.
- The archive stops in May 2026: seasons from 2026 on are `scripts/tennis_seasons.py` (tennis.yml -> scripts/data/tennis_seasons.json.gz),
  the same formula as alltime.py (`values()`), read by players > charts and the all-time lists; a year has a value from 10 matches.
- ESPN lists the whole bracket with TBD under ids -3 / -4, its match ids are not in bracket order, and the two tours share tournament ids
  (`kind` is keyed `tour:tid`). Event odds read a player against TBD as already through to that round (`entry` in tennis_events.py).
- xHold / xBreak take a slope a side (`data/tennis_xhold.json`, `scripts/research/audit_jan02/tennis/xhold.py --ship`; t -6.41, 12 of 12).
  Failed beside the match blend: ace rate, points by certainty, home country (retest `tennis_match_ace_home`); the January prospect grade averaged
  with October's (t 2.0, worse). A year's turn moves prospects about .5 down on past seasons by design.
## Soccer seasons turning over (Jan 2 2027)

- ESPN moves MLS, Norway and Sweden to the new year weeks or months before a match: the odds (`build()` in soccer_games.py) and the tables
  (`not_started()` in fetch_standings.py) keep last season until the new one has clubs or matches. A league's format lives in `SPRINT` / `SPLIT` /
  `REL`, its tiebreak in `first_tie()`. `python3 scripts/soccer_selftest.py` after a change (build gate); ids and ties are in docs/rules/metrics.md.

## Market value and lineup credit in the player metrics (Dec 23; `scripts/research/flagship_dec23/`, `prereg.md` first)

- Seven tests on the lead metrics. Shipped: soccer p/90 and 1Y / 3Y GAR read ln of his Transfermarkt value less the season's mean
  (`mv` in data/soccer_pg90_cal.json, `v` / `vm` in `proj_x`; `ln_values()` in soccer_players.py), so both run after `soccer_mv.attach`;
  p/90 t -11.23, club R2 .633 to .660. OVR and the backup watch are refit on it (`soccer_readers.py --ship`, `backup_age_fit.py --soccer`,
  now fit on `pg90`, the number it is served). A projection refit needs the public dump's `player_valuations.csv.gz` and `--snaps`.
- Failed: NHL contracts and on / off split in pWAR, NBA salary and closing-line player states in pARKPM, the soccer on-pitch split
  (retests `nhl_pwar_deals`, `nhl_pwar_onoff_split`, `nba_pxpm_salary`, `nba_pxpm_closing_states`, `soccer_p90_onpitch_split`).
- NBA ARKPM's own lineup layer is on the board on Noah's call (Dec 23): next-season team R2 .677 to .688, 9 of 9 pairs, though the
  within-team read (t -2.60) missed Holm over the seven; retest `arkpm_within_season_layer` reads 2026-27 and takes it off if it fails.
  `scripts/nba_credit.py` -> data/nba_credit.json: a ridge on that season's stints alone (penalty 5,000, prior = ARKPM's sides), team
  mean out, x .5, seasons 2013-14 on; nba-xpm.yml refits it daily before `nba_within.py`, `--test` in the build gate. On a row `tw` =
  the layer, `t0` = O / D / net ARKPM before it; `layer()`, `nolayer()`, `nolayer_vorx()` in nba_xpm.py. VORA and every board read the
  layered number, payroll surplus too (t -3.26 to -3.59).
- What reads `t0`, each after its own gate (`arkpm_layer.py`, `arkpm_layer_prereg.md` first): pARKPM's defensive side (`dboard()`, player t
  19.2), the MVP and DPOY voter models (`before()` in awards_nba.py, t .19 and .68), OVR's research rows, and both stint ridges. The awards
  pages show the layered VORA and D-ARKPM (`svorx`, `sdxpm`). A new model that takes ARKPM tests both (retest `arkpm_layer_readers`).

## CBB game model: served on the inputs it was fit on (Dec 9)

- Two inputs had drifted from the footing their weights were fit on, found by setting this season's live inputs beside their
  history (`scripts/research/cbb_prior_fv_dec09/`, `cbb_bpi_refit_dec09/`, `prereg.md` first in each). The prior's `fvtop` read the
  board's FV models of the day while its weights were fit on the Oct 30 models: `cbb_games.player_fv` now reads a frozen copy
  (`scripts/data/cbb_prior_fvfit.json`). A history rebuilt on newer models replaces that file and refits the prior in the same
  change (the rebuild with every current driver lost held out, retest `cbb_prior_fv_full`).
- The Nov 23 refit ran with no ESPN forecast cache (`scripts/.cache/cbb/bpi`, unpacked from the shared folder's
  team-models/cbb_bpi_cache.tgz): `bpi` was its stand-in on every row, `home` dropped as collinear, and the weights (eff -.54, bpi
  1.56) were served with real forecasts for 16 days. Replayed on past seasons that state cost .49 a lined game (t 22.6); the live
  gap to the close was .45. Weights refit with the forecasts in and `home` back (eff .71, home 3.30, bpi .31; tune t -3.44, held
  lined 9.040 to 9.026, t -3.29). That refit had no Barttorvik game logs: inj, pinj and the fit file's test blocks stay the Nov 23
  fit's until the full refit (retest `cbb_bpi_input_full_data`; `bpiRefit` in data/cbb_games_fit.json says so).
- Guards: `cbb_games.py --fit` stops under 90% forecast coverage (`bpi_cover`, `CBB_NO_BPI=1` fits with the forecast out), and
  `--smoke` (build gate) fails a fit that carries `bpi` without `home` and any live prior input off its history by half an sd
  (`prior_drift`). `cbb_tourney.home_edge` no longer adds a flat 3 when the fit has no home weight.
- Rule (all sports): an input with a stand-in or a model it reads from another file is fit and served the same way, and the fit
  records which it saw. The other game models are checked the same way under retest `game_input_drift_gate`.
- Against the public ratings (Dec 9; `scripts/research/cbb_vs_public_dec09/`, `prereg.md` first): `walks.py base` then `compare.py`
  scores the game model, the ARK Ranking's own margin (the efficiency stand-in in the forecast's place), ESPN's forecast and the
  close on the lined games between two D-I teams that all of them have (2015-16 to 2025-26: close 8.880, model 8.944, rank 8.966,
  ESPN 9.162) into `data/cbb_vs_public_research.json`. KenPom and EvanMiya are never read around their paywall or bot check: a
  system joins as one `{game id: margin}` file in `scripts/.cache/cbb/vs_public/systems/` (never committed, their numbers are
  licensed), from KenPom's paid API (retest `cbb_vs_kenpom_miya`).
- By rank (Dec 9; `walks.py snap` then `massey.py <MMasseyOrdinals.csv>`, the Kaggle file Noah downloads by hand with MTeams,
  MSeasons and MTeamSpellings in `scripts/.cache/cbb/vs_public/massey/`, never committed): every system read from its ranks
  alone on one curve (normal quantile, slope and home court fit on the other seasons), ours ranked on the same days from the
  published rating's parts (`ranks` in the research file). 2015-16 to 2025-26: ARK 9.009, KenPom 9.074 (t 6.60), Barttorvik 9.118,
  ESPN BPI 9.140; from 2021-22: ARK 9.069, EvanMiya 9.111 (t 2.93), KenPom 9.115. The efficiency part alone ties KenPom (9.066): the
  lead is the market gap, Elo and game control. Card: `gfx.py <outdir> <tag>` (4:5 and 16:9, from the research file). `control_ratings.ratings(snap=)` keeps each morning's team ratings for it.
- The games this model calls D-I (`d1` in `matrices`) include every game Barttorvik lists against a non-D-I school (5% of rows,
  mean margin 34): an all-games gain is read beside the lined games before it is believed. Failed Dec 9: AP poll votes as a prior
  term or a game column (`scripts/cbb_polls_hist.py` keeps every poll), a second efficiency with the prior worth 2 games, weights
  fit on D-I against D-I games only, and a running slope of the season's closes on the model's spread (retests `cbb_poll_inputs`,
  `cbb_eff_light_prior`, `cbb_fit_d1_only`, `cbb_market_stretch`).
- Round 2 (Dec 9, `round2.py`, eight more, all failed): a faster or carried market gap, line-move and cover memory, overtime
  as a regulation tie, holiday home court, letdown / lookahead spots, sd by pace (retests `cbb_market_memory_round2`,
  `cbb_spots_ot_break`). A column built from a team's next game counts only games on the schedule beforehand: inside a bracket
  the next game exists only for the winner, and the lookahead column passed on that leak until it was read without it.

## NBA game model: season rosters and the market player filter (Dec 22)

- A season opens on its opening rosters alone (`OPEN_MIN` in nba_games.py): the history had kept every departed player on his
  old team (55 a team on opening night 2025-26), so the play chances were measured on men who were gone. `--test` guards it.
  After any change to who is on a roster refit `nba_play.py --fit`, then `nba_games.py --fit --keep-params`, `games_wf/nba_wf.py`,
  `games_picks.py --fit` and `--rules`, `units.py --fit`, `cover.py --fit`, `nba_players.py --fit`.
- `mv` (`scripts/nba_mktval.py`): a state-space filter over teams and players on earlier closes and results, beside the
  market rating (held margin MAE 10.702 to 10.676, t -2.54; `scripts/research/audit_dec21/hoops/`, `prereg.md`). It needs numpy, loaded only by
  a walk that passes `mv`. The team side of a margin is `Model.parts()`, the one list the ranking, the season sims, the lottery and
  the rating studies read: a new team input is added there, never in a copy. The totals copy and the same idea on the CBB market gap
  failed (retests `nba_total_market_filter`, `cbb_market_gap_filter`); 2026-27 confirms or takes it out (`nba_market_filter_confirm`).

## NBA playoffs, lineups and backups (Jan 2 2027)

- The season sims and the projected bracket start from the play-in and playoff games already played (`post_state()`, `play_series()` in
  nba_games_build.py; `_test` reads 2025-26 back). The lineups tab and its leaders are regular season only (`regular()` in nba_lineups.py).
- Backup watch leaves out a backup with more minutes a game than the starter ESPN lists. An OUT row on the OVR board shows the club the injury
  report has him on. A G League row under NBA contract shows his own club, not his G League club's parent.

## ARK Rankings against the public ratings (NHL, NBA, NFL, CFB; Dec 9)

- `scripts/research/rank_vs_public_dec09/` (`prereg.md` first; `core.py`, then `nhl.py`, `nba.py`, `nfl.py`, `cfb.mjs` + `cfb.py`) ->
  `data/rank_vs_public_research.json`: the CBB rank comparison for the other four. Every system is read from its ranks alone on
  one curve, ours rebuilt each morning from the game model's team parts at weights fit on the seasons before, scored on lined
  games through 2025-26 (NFL and CFB 2025). NHL (log loss): ARK .6677, SRS .6765 (t 6.21); the game model .6610 against MoneyPuck
  .6637. NBA: ARK 10.430, SRS 10.674; 2015-18 ARK 9.801, 538 CARM-Elo 9.883 (t 2.16). NFL: ARK 10.073, nfelo 10.076 (level),
  ESPN FPI 10.190 (t 2.11). CFB 2017-21: FPI 12.844, Sagarin 12.896, ARK 12.902; 2017-18 SP+ 12.948 against 12.893; AP 14.5.
  The NBA and NFL rankings hold a market rating (each also scored without it); NHL and CFB hold none.
- A public system is in only with a history nobody rewrote after the games (the list and what is left out are in prereg.md).
  Massey's CFB file (Kaggle masseyratings/rankings, `scripts/.cache/cfb/vs_public/massey/cf<year>.csv`), nfelo's csv and the 538
  archives are never committed. Cards: `gfx.py <outdir> <tag> [sport]` (4:5 and 16:9, from the research file).
- Since Dec 26 the CFB game model and ranking read no FPI (`HIST_FIT.fpi` null in cfb_model.mjs; t -2.30 and -1.90 are under the ship
  bar, Noah's call). Until then the CFB ARK Ranking read ESPN FPI (Dec 9, the audit's PR 1702 and Noah's call here): it ranks on the game model's stacked
  margin (`model.stack` in cfb_model.mjs, FPI and Mkt columns in cfb_rank.mjs). The held-out case for the FPI half is this study's
  registered arm `cfb_rank_team_fpi`: held 2023-25 12.483 to 12.348 (t -2.30); in rating points at the stack weights 2024-25 reads
  12.338 to 12.208 (t -1.90), so retest `cfb_rank_fpi_confirm` reads it again with 2026. The study's ARK row is the ranking on its
  own inputs (`teamX` and the `HOOK` in cfb_model.mjs are its research hook, a no-op on a live run).
  The same arm on the NFL ranking failed (nfelo held t -2.00 with tune -1.23, FPI -1.49; retest `nfl_rank_public_stack`).
- The live CFB form against FPI (`cfb_market.py`, `marketArm` in the research file): own + FPI + the running market gap reads 12.101
  on 2024-25 lined games, FPI alone 12.265 (t -2.97), the close 11.925. A ridge rating on earlier closes and other speeds for the
  gap (k .1 to .5) failed against it (retest `cfb_rank_market_form`).

## College ARK Rankings, second pass (Dec 23; scripts/research/college_rank_dec23/, `prereg.md` first)

- The CBB ranking, the season sims and the tournament odds run on weights of their own (`rank` in data/cbb_games_fit.json, `rank_fit()` in
  cbb_games.py, refit with every `--fit`), with no ESPN forecast among the inputs and a market gap read against that margin (`Walk.rmd`);
  the games themselves stay on `coef`. Noah's call (Dec 23): held win log loss .5223 to .5212 (t -5.05), MAE t -1.13 against a gate of -2
  (retest `cbb_rank_own_weights`). The committee fit in data/cbb_tourney_fit.json was made on the earlier rating (ranks correlate .9996).
- A CFB market gap shared inside a conference missed by a hair (t -1.93, retest `cfb_market_gap_conf`). Failed on tune, all in CBB: a
  conference share, ESPN's earlier forecasts, moving weights and who was missing when the line was set (`cbb_market_gap_players`).
- The CFB ranking has no coach term. The coordinator one was fit on the season it was shown for (up to 5.2 points a team) and left the
  ranking further from the close (t 2.14); a coach term needs scores dated before the games it is read on (retest `cfb_rank_staff_term`).

## Injuries and form in the ARK Rankings (Noah's questions, Dec 11)

- A ranking ranks on the team's number for its next game, so it counts the injuries known today; season sims and later
  games stay at full strength. Tonight's injury term passes in every sport that has one (NBA held t -5.06, NFL -1.57, CBB
  -3.10); news two or more games old fails everywhere (`scripts/research/nba_form_dec11/`, `prereg.md` first). NBA and NFL
  already ranked this way; the CBB ranking now does too (`injp` in cbb_games_live.py, Inj and Full columns; the status
  from a team's last game passed, tune t -2.77, held -1.83). NHL has no injury term.
- Short-window form (5 / 10 game ratings beside the shipped one, cover form against the close) failed in NBA, NHL, CBB
  and NFL (retest `form_short_window`); the stale-injury horizon is retest `rank_injuries_stale`.

## CBB sweep (Jan 2 2027; scripts/research/cbb_audit_jan02/, `prereg.md` first)

- Minutes in the CBB market tools are his minutes to date (`min_now()` in cbb_market.py, `minNow`): a player's share of his team's minutes so far
  reads the full season's share at r .938 against .528 for the November projection (t -80.4). Transfer%, open minutes and the builder's rotation read it;
  xNIL stays on the projection (`min`), which sits closer to On3's values (retest `cbb_xnil_minutes_now`).
- Mock: nobody too young for the draft is in it (`too_young()` in cbb_mock.py: under 19 at the end of its calendar year, never on an estimated age),
  a prospect on two lists is one prospect (`one_name()`), and an age is his age on draft night.
- The preseason board file lacks schools ESPN lists (`repair_teams()` in cbb_live.py adds them each run; `check_teams()` warns when one is short).
- An NCAA play-by-play team is read as a school by `scripts/data/cbb_ncaa_ids.json` (written from this season), never by shared player names in a past
  season. D-II / D-III class year is the NCAA box's, and a line found by name alone counts only with one owner (`moved_line()` in cbb_lowdiv.py).
- The real bracket (from Selection Sunday): finished games are settled (`settle()` in cbb_tourney.py) and the semifinal region pairs come from
  `data/cbb_f4_pairs.json`, typed in that night (season roll alert `cbb-f4-pairs-2027`), since ESPN shows them only once the semifinals are set.

## CBB live FV maps (Dec 2)

- The live board's two score-to-grade maps are `data/cbb_live_cal.json` (`pre`, `end`), fit by hand by `scripts/cbb_live_cal.py` on
  the same arithmetic the live board runs: `pre` on simulated preseason boards with the off-board branch, `end` on the blended
  season-end score against the real June boards. `live_cal()` / `live_grade` in cbb_fit.py and cbb_live.py read it and fall back
  to `emap.stage` and data/cbb_end_map.json without it. The maps before it were fit on arithmetic the board stopped using on
  Nov 18 and ran 4 FV low in the top 25 on every date (Dec 1 boards 2010-16: 40.0 given, 44.6 became; top-300 squared error
  -4.61 after the refit, t -5.76, 7 of 7 seasons; real dated boards 2022-26 within 2 of the season-end headline).
- After any change to cbb_fit.py's models, the board stage, the minutes weights or cbb_live_backtest.py: run cbb_fit.py,
  cbb_draftday.py, then `python3 scripts/cbb_live_cal.py` (needs cbb_careers_kit.py and the research rows of
  `scripts/research/cbb_fvdist_dec02/build.py`). A live map is only ever fit on the code path the live board runs.
- Past seasons (Noah, Dec 2): the board's season select shows each season's last board, `static/data/cbb-past-end.json`
  (`scripts/cbb_past_end.py`, by hand after cbb_live_cal.py: the live arithmetic at draft week on that June's draft boards,
  class held out for 2009-10 to 2015-16; `preFv` / `preRk` keep the preseason grade). Against the preseason model board the
  top 30 became 47.1 FV against 40.6 (squared error t -12.19, 7 of 7). `static/data/cbb-past.json` stays the preseason
  record for rookies.py, fv_mean_games.py and the calibration. Group drift in the preseason model since 2017 (returning
  centers over, newcomer guards under) is retest `cbb_pre_group_drift`.
- Internationals on past boards (Noah, Dec 2): each draft class's internationals are ranked into that season's board at their
  draft-day grade (`cbb_draftday.intl_rows`, `intl` / `june` columns; one display stretch for the whole board). They are not
  undergraded against outcomes: held out on 2009-20 the top 25 by grade were graded 47.8 and became 47.2, and internationals
  at June ranks 6-14 became 39.3 where D-I players became 51.1 (`intl_bands.py`, retest `cbb_intl_rank_bands`). G League
  Ignite and Overtime Elite prospects are graded nowhere yet (retest `cbb_pro_path_prospects`).
- International live rank map (Noah's call, Dec 5): the live grade averages over the June rank a board rank predicts, fit on No
  Ceilings' board nearest Dec 5 with the shared matcher and returners left out (`attenuation()` in cbb_intl.py; bias against the
  draft-day grade -1.9 to +0.2, squared error t -1.5 by class on Joksimovic's line, missed the -2 gate; retest `cbb_intl_rank_att`).
  The D-I board stage still reads the first-board map until 120 days out (retest `cbb_board_att_dec`).
- Dec 23 pass (Noah; `scripts/research/cbb_fv_dec23/`, `prereg.md` first): eight rounds on the player models, the board stage and the board map, nothing shipped. Open careers on draft
  slot odds with a log board stage passed every top-300 gate and flattened the top (Flagg 79 to 61 on the season-end board), so a CBB FV arm is gated on the top 25, 10 and 5 as well as
  the top 300, in preseason and in June. The 2010-20 boards have been read thirty times: no new arm on them before a retest's date (`cbb_stage_log_preseason`, `cbb_open_career_surrogate`,
  `cbb_board_att_by_date`).
- Tests and failures: `scripts/research/cbb_fvdist_dec02/` (`prereg.md` first). Failed: the end map by calendar, headline
  stretches, June rank inputs, age against class in the odds, a recruit top-five term; the minutes term in the odds passed with
  its size unfound (retests `cbb_map_weight_by_date`, `cbb_june_rank_inputs`, `cbb_odds_age_class`, `cbb_recruit_top5_gap`,
  `cbb_odds_minutes_spread`, `cbb_pre_map_real_boards`, `live_cal_cross_sport`).

## CFB draft declarations and returns (CFB > draft board Status, mock; Noah, Dec 7)

- `scripts/cfb_declare_track.py` -> `data/cfb_declare_track.json` (ticker, mock, score) and `static/data/cfb-declare.json` (`by`: "name|school" -> D / R; the
  draft board joins it in the browser, `dst` in cfb.js): cfb-board.yml and recruit-news.yml (every 3 hours), `--test` in the build gate. The pool is the draft-eligible rows of
  cfb-all.json (`draft27`). Declared = a headline clause that names him with "declares for the NFL draft" / "will enter the draft" (Google News, two searches a run, and
  RotoWire), returning = "forgoes the draft" / "returning to school" headlines and the re-sign locks of college_returns.py, all dated from Nov 20 (a year other than
  the draft's rules a headline out). Noah's own word (an X post the pipeline cannot read) goes in `data/cfb_declare_manual.json` `entries`
  ({name, team, st: "declared" | "returning", d, url}). The ledger (`scripts/data/cfb_declare_ledger.json`) is added to, never rebuilt: the newest report sets his
  status, every report stays, and the FV, Ret% and DECT verdict at the first report are kept (point in time). A false headline gets a case in `_test()`.
- One report never pulls a top prospect off the mock (Noah, Dec 21, after misread headlines took Jeremiah Smith off it twice): a return for a player the
  board had going (FV 60+ at the first report, or Ret% under 5%) counts once a second report backs it (another outlet, or the same one another day; a re-sign
  lock counts its own reports) or Noah's word does (`held()` in cfb_declare_track.py); until then `by` gives him U and fetch_cfb.mjs clears `retLock`.
  A school's pitch or a writer's question is no report ("preparing major offer to convince", "Why hasn't ... declared yet": SPEC / NEG).
  `scripts/cfb_mock_missing.py` (cfb-board.yml after the tracker, `--test` in the build gate) lists every draft-eligible top prospect (consensus 100 or FV 55+)
  missing from the mocks with the reason (returning and its report, portal, carried, odds, unexplained) in `data/cfb_mock_missing.json` and the run log.
  Carried prospects (Noah, Dec 21): a draft-eligible player PFN stopped listing who is still on a consensus board stays in the draft pool
  (`prosOf()` in fetch_cfb.mjs: Draft%, Ret%, DECT and the three mocks read him; his carried row takes those fields, `CARRY_DRAFT`).
- Re-sign headlines (Noah, Dec 8, On3's "X, Y re-sign with Gators for 2027 season"): the return search reads "re-sign with" and "re-sign for" and runs on On3 and 247 too, and a
  comma list of players at one school before one return verb counts for each (`shared_verb()` in college_returns.py); a list over two schools still does not.
- Portal entrants (Noah, Dec 15: "If they entered the portal they're not going to the draft"): an entry in the portal tracker's ledger this cycle is a P report in the
  declare ledger, dated the day he entered (any time since August). The newest report sets his status across declarations, returns, re-sign locks and portal entries
  (Avery Johnson: back Dec 9, in the portal Dec 13, so P), except that an entry up to 3 days after a declaration leaves him declared (CFBD lists declared seniors,
  the same rule as `drafted()`). fetch_cfb.mjs writeAll reads `by`: P sets `portLock` (declareOdds `PORTAL_LOCK` .02, before the eligibility check; out of
  `entrants()`, so out of every mock), R sets `retLock`, D after either clears both. The rate: 2021-25 fall and winter entrants drafted that spring or the next, 2 of
  148 went that spring (Laplace .020); no held-out test, retest `cfb_portal_declare_lock` after the 2027 draft. news.py posts D and R only (portal() posts entries).
- Status column (draft board, after DECT): Declared, Returning, Transfer (P, in the portal), Undecided (a draft-eligible FV 40+ player with a choice and no report); the mock has Declared and leaves R and P out.
  Ticker items (`declarations()` in news.py, category move): FV 45+ 78, FV 40+ 62, else 42, a return 6 lower.
- Score (`score` in the data file): DECT verdicts (Declare / College / Transfer; Even counted apart) against his reported choice, and Ret% log loss against the flat
  rate. Descriptive until the NFL's Jan 15 deadline (early reports are mostly players leaving); retest `dect_actual_choices` (due Jan 20 2027) reads the whole class
  and the early entry list, and feeds the selection check in scripts/dect.py. CBB (declares, withdraws by the NCAA date, Mar 15 to May 28) is retest `cbb_declare_tracker`.

## Known plans in the football models (Dec 21; scripts/research/audit_dec21/football/, `prereg.md` first)

- One reader of what a CFB player has said: the declare ledger (`static/data/cfb-declare.json`, P / D / R), and the portal tracker
  (`data/cfb_portal_track.json`, open or done) for underclassmen, whom the declare file does not list. Bowl opt-outs
  (`leaveStatus`, `sitChance` in scripts/cfb_bowl_out.mjs), next season's rosters (`knownOdds` in scripts/cfb_transfer.mjs) and the
  locks in fetch_cfb.mjs all go through it. A portal entrant takes the record of past entrants (`data/cfb_portal_stay.json`: 4.9%
  back, 82.3% landed elsewhere), never the fitted Transfer%, and a player the injury report has out is not charged a second time as an opt-out.
  Rates by known status failed as a refit on 183 bowls (t -.85, retest `cfb_bowl_known_entrants`).
- A betting line's side is read by ESPN's home flag when the abbreviation does not match (`marketHome`; Air Force is AFA there).
- The CFP bracket sim and the CFP game cards charge the same injuries (`model.resim`). NFL playoff sims rate a club by round
  (`season_views` RP) with the injury carry, and playoff weeks read the injury report (the REG filter had dropped them).
- Headlines: missed practice is Questionable, never Out, and rested, benched or "won't start" is Out for this week alone
  (`sits()` in scripts/rotowire.py, read by every sport on that feed; `--test` in the build gate).
- NFL last week: a club whose seed is fixed (`last_week_flags`, tiebreakers played out) has its usual quarterback at `pStart` of
  `data/nfl_last_week.json` until a report says otherwise (6 of 22 started; distance to the close -2.25 on 17 games, t -7.57).
  Points past the quarterback missed Holm (t -2.08) and `b` stays empty (retest `nfl_last_week_stakes`); keeping that week out of the
  ratings failed (`nfl_locked_ratings`). Refit pStart by hand each January: `nfl_locked_qb.py`.

## FV audit (Dec 7; scripts/research/fv_audit_dec07/README.md)

- Hockey draft model reads birth month (`bm`, -1 January to +1 December; t 3.19) and stages 2 and 4 a season in a league under
  the pro cut outside the CHL and NCAA (`low`). `--fit` writes the scorecard with every fit; after any `--fit` run
  `python3 scripts/fv_scale.py --fit --restate` (the knots in data/fv_scale.json follow the boards' held-out tables).
- CFB roster backups: a first or second year with no ESPN stat line that season is graded 20 + slope x (hurdle - 20)
  (`years.slope` in data/cfb_backup_fit.json, .51 and .255; t 7.04 and 6.37). The grader reads each such backup's season line
  first (`refreshLines` in scripts/cfb_espn_backups.mjs -> scripts/data/cfb_backup_lines.json; any nonzero stat, never
  `gamesPlayed`, which ESPN leaves empty before 2023); one who played, a lineman, or one whose line could not be read keeps
  the class and age step. Year 3 failed (retest `cfb_backup_sit_year3`).
- Tennis: the ATP headline is half the hurdle and half the tree blend (`TREE_TOURS`; registered retest `tennis_year_end`,
  t 3.09); WTA stays the hurdle alone. The trees are dumped into the fit file, so the live build needs numpy only.
- CS2: the prospect, reach and aging lines are fit on the rating as it is run; after any change to the rating's settings
  The six-month projection failed its gate on that refit (Dec 8: flat rating RMSE .430 against .449, t 5.48), so `keep` is null, no row carries
  `p6` and the 6M column is drawn only when a row has it (cs2players.html, `six` in ovr.py; retest `cs2_proj_6m_32pass`).
  (`DEF` in scripts/cs2_players.py) run `python3 scripts/cs2_players.py --fit` and `scripts/cs2_proj_research.py` the same day.
- A source that falls back to its cached pull has to say so somewhere a person reads: the CFB consensus page renamed two
  fields on Nov 16 and half of every ranked prospect's grade was three weeks old before the audit found it.
- Hockey outcome (Noah's call, Dec 8; `scripts/research/fv_calls_dec08/hockey/`): the prospect outcome ladder is cut on the pWAR
  the site shows (`pwar`, calibrated), never the raw `pw0`; the rarity cuts (`CUTS`) are unchanged, seasons are scaled to 82 games
  (`season_games()`: 84 from 2026-27, 71 and 57 in 2019-20 and 2020-21) and the stage input pWAR so far reads the same column. The
  provisional fit reads the same outcome: its refit needs the CHL seasons (`fv_calls_dec08/hockey/pull_chl.py`, then
  `python3 scripts/hockey_provisional.py --fit`). Stage 2 lost three drivers on the one-at-a-time rule (retest `hockey_stage2_block`).
- CFB recruit FV (Noah, Dec 8): a recruit's headline is the index score (`fv` on the rows of data/cfb_recruits.json, `headOf` in
  scripts/cfb_recruit.mjs: the number the ARK stars are cut on, a mean outcome), shown with Y1 FV (`fvOn`) and On%. The year-1
  xFV stays as `xfv` for next season's roster (the roster a season ahead in team_builder_next.py) and is not a column; redshirts
  keep xFV. Class points are sums of FV - 20 (`CLASS_BASIS`, `classFv`; `classXfv` keeps the year-1 sum): on the class score's own
  test the index sum read t -0.79 and -0.59 against the xFV sum, inside the gate (`scripts/research/fv_calls_dec08/cfb_recruits/`,
  numbers for the page and Process in data/cfb_recruit_headline.json, written by its `pack.py`). The row breakdown is `whyIdx`.
- Hockey stage inputs that only carry weight together are offered together on the same rule (`SBLOCK` in hockey_prospects.py:
  NHLe growth, pro games and the defence flag at stage 2, class-out MSE 68.90 to 66.15, t 4.02).
- CBB bottom rung (Noah, Dec 8: a 50-game floor): tried twice and not applied. The whole chain refit on the floored outcome left
  ranks 26-100 of the 2017-20 boards 5 to 6 under (3 to 4 before); with the shipped drivers and only the maps refit, top-300
  squared error on those boards went 114.2 to 116.2 against the shipped maps on the same outcome (t 1.15). The 2009-16 boards hold
  fewer 50-game careers a class than 2017-20 (44 against 54), so a refit on them grades the later boards low, while the shipped
  grades already sit on the floored outcome there (27.7 given, 26.8 became). `scripts/research/fv_calls_dec08/cbb/` (ship.patch,
  maps_only.patch, maps_only.json); the live maps need the 2010-20 game logs. Retest `cbb_nba_rung_two_way`.

- How the board reads the big boards (Noah, Dec 23; `scripts/research/fv_boards_dec23/`, `prereg.md` first): nine tests, nothing shipped, so don't
  redo them before their retests. A December rank read as the final rank it tends to become made grades worse (t -3.72; retest `cfb_cons_rank_by_date`
  closed), and the board's weight (.6 fits, t 1.35), odds fit on winter ranks, a pull for eligible players no board lists (t 1.40), odds by tier (t 1.57,
  basketball .72), OL / CB / S at equal rank (t 1.11) and last season's move in grade (t 1.93) all missed. Grades as served are level: 45 and up given 51.4,
  became 50.1; four and five stars in years 1-2 graded 45 and up given 52.7, became 50.1 (n 67).
- A CFB arm is scored through the whole chain (model grade, big board blend, `fv_dist` odds refit, class held out), never against a plain line on the
  grade: a tree blend read t 6.29 against the line and 1.00 through the chain (`round3.py`, retest `cfb_tree_blend`).

## Mocks, projected trades and UDFAs (audit of Dec 7; `scripts/research/mocks_dec07/`, `prereg.md` first)

- NFL UDFA team (`UDFA_FIT` in scripts/cfb_teams.mjs, `data/nfl_udfa_fit.json`): the team beside an undrafted player is the likeliest
  of the 32 on a conditional logit of 4,289 undrafted first deals 2017-25 (nflverse `historical_contracts.parquet`, leave one draft
  out): players the team drafted at his position (-.22 each, t 5.45) and a college within 150 miles (+.72, t 3.82; both t 5.98).
  The udfa rows carry `sign` (the Sign% column) and `local`. Need placed the list before and failed (t -0.62; the old rule named
  the right team 2.8% of the time against 3.1% by chance), so it only breaks ties; habit, picks made, bodies in the room and the
  college pipeline failed too (retest `nfl_udfa_team_terms`). Refit by hand after each draft: `python3 scripts/research/mocks_dec07/udfa.py`
  (pandas + pyarrow). The NBA list still names no team (retest `nba_udfa_local`: the debut file has no college or position).
- NHL Trade% (`scripts/nhl_draft_trades.py` -> `data/nhl_trade_fit.json`, `trade_odds()` in scripts/hockey_mock.py, predictive mock
  only): the NBA form on Wikipedia's NHL draft pages, rounds 1-2, 2008-26 (1,178 picks, 22% traded). Held-out log loss .4999 against
  .5257 flat (t -3.76) and .5068 on the slot alone (t -1.04), so it ships on the flat-rate gate and the picks held add little.
  Dashed tag on the top picks a round, as many as expected; no partner. Rerun by hand after each draft (calendar alerts
  `nhl-draft-trades-2027`, `nba-draft-trades-2027`, `nfl-draft-fits-2027`).
- Pick logic (Dec 21, Noah; `scripts/research/mock_logic_dec21/`, `prereg.md` first): the order holds the compensatory picks
  (`scripts/nfl_comp_picks.py` -> `data/nfl_comp_picks.json`, nfl.yml every three days, the league's list once it is out; `addCompPicks()`
  in cfb_teams.mjs, called before `applyNflTrades`; squared error by team and round 337 to 182 on 2020-26, t 5.16, 7 of 7), so a round is
  not 32 picks past round 2. A player ranked after the pick loses `REACH_LN` 1.45 x ln(xPick / pick) (t 3.29, 5 of 6; pred full, blend
  half, conviction none), forgiven a team that needs a QB at the top (`QB_REACH`, t 2.72 over eleven board sets, fit after the registered
  tests). `slotV` reads a player without the reach term. The simulations run on `live` in data/cfb_mock_noise.json (sims.py; round and team log
  loss 4.528 to 4.433, t 3.15, 6 of 6; round 1 alone a tie). Round 1's trade bar is .25 lower from pick 21 on (`TRADE_BAND`,
  `node scripts/mock_trade_bands.mjs 24 pred`) and `QB_TRADE.ln` went from .45 to .15 with it. Failed: six terms on winter boards, six
  more pick terms (a college within 150 miles closest, t 1.99), a mock assembled from the simulations (retests `nfl_mock_winter_boards`,
  `nfl_mock_pick_terms`, `nfl_mock_from_sims`, `nfl_mock_reach_size`).
- Other sites' team needs (Dec 26, Noah; `scripts/research/ext_needs_dec26/`, `prereg.md` first): `scripts/nfl_needs_pub.py` (cfb-board.yml every three days,
  every run in the last ten days; `--test` in the build gate) -> `data/nfl_needs_pub.json` and a dated log (`scripts/data/snaps/needs/`): DraftTek, WalterFootball's
  draft goals and final mock (April), The Big Board, ProFootballMania. Only sites whose robots.txt and terms are open to us: Tankathon bars AI readers, and ESPN, PFF, NFL.com, Yahoo,
  USA Today, Bleacher Report and Draft Labs are closed too. `use` (DraftTek + the goals) is a term past our own need, `PUB_K` in cfb_teams.mjs: t 11.2, 6 of 6, weight
  1.2 from 21 days out, .6 before 45 on Noah's call (Dec 26; a year-old list read t -.70 and no December list is on file, so the winter weight has no held-out test; retest `nfl_mock_pub_needs_winter`); `PUB_MOCK` 1.2 for the team
  WalterFootball's final mock names, last three days (t 5.3). Pred full, blend half, conviction none. The pick's Others line shows each site's top needs all year.
  Two reader bugs fixed in `fetchNflNeeds` with `deals` in data/nfl_invest.json: a pick who was cut keeps no draft slot value (t 2.96), and a man on a new club's deal is paid that deal,
  never his old club's cash. Failed: need x reach, expiring rookie deals (`nfl_mock_need_ideas_dec26`), the same term in the NBA (t .79, `nba_mock_named_club`).
- NFL need weight stays .45 (`NEED_W`): on real picks 2020-25 need beat none (t 3.35) and the fitted weight .92 did not beat .45
  (t 1.32), while the argmax replay leans to .2 (retest `nfl_need_weight`). `scripts/draft_replay7.py` now rebuilds needs for all
  six drafts from the contracts parquet (the csv.gz is gone).
- Failed Dec 7, nothing shipped: who trades up (extra picks t 2.14, habit 2.04, short of Holm) and which picks are moved up to
  (retest `nfl_trade_who_where`); positional need in NBA and NHL round 1 picks (`nba_nhl_need_pick`). The mock's round 2 and round 7
  trade counts run short of real drafts over eight simulated orders (`nfl_mock_trade_counts_late`).
- Free agent money (Dec 17, `scripts/research/fa_invest_dec17/`, `prereg.md` first): the need score already counts a room's pay, and new-club FA money
  the offseason before failed as a term past it (rounds 1-3 t -0.52, the fitted sign positive; round 1 t -2.76; retest `nfl_mock_fa_investment`).
  First-round picks land at a room that took such money as often as the draft mix or more (z 2.34 at the top cut).
- Several first-round picks and paid positions (Dec 21, Noah; `scripts/research/qb_first_pick_dec21/`, `need_invest_dec21/`, `prereg.md` first): both
  failed held out and both are in the mock on Noah's call (`CALLS` in cfb_teams.mjs; pred full, blend half, conviction none). A team that needs a QB and
  holds several firsts took him with the first one 19 of 22 times since 2000, which the slots explain (15 first and 2 later expected; t -1.44):
  `qbFirst` .2 adds for him on the first one and takes off once a first went to someone else, 25 of 32 to 32 of 35 over 40 simulated orders
  (`mock_check.mjs`). New-club free agent pay plus last year's round 1-3 picks a starting spot (t -.17, fitted .31): `invest` .3 x
  `data/nfl_invest.json` (`scripts/nfl_invest.py`, nfl.yml every three days, `--test` in the build gate), rounds 1-3; top-five picks at a position
  the team just paid for 116 to 97 of 200 (80 by the mix; the Titans' corner 18 to 16 of 40). A filled room past the need score failed (t 1.33;
  3.87 on winter boards, then 0 of 8 on unused drafts) and stays out. Retests `nfl_mock_qb_first_pick`, `nfl_mock_need_invest` decide after the
  2027 draft whether the two stay. `K.clogit` halves a step that overshoots.
- A back for a team that has its back (Dec 21, Noah on the Jets taking Jadan Baugh behind Breece Hall; `scripts/research/rb_room_dec21/`, `prereg.md`
  first): four terms failed over rounds 1-3 of 2013-26 (a lead back paid or drafted high t -2.29, a filled room -1.40, the second back -.20, RB / TE / C
  together -.97), and in round 1 alone 1 of 18 backs went to such a team against 4.7 expected (z -2.0). In on Noah's call: `CALLS.rbSet` .3 in round 1
  when the RB room's raw need is `RB_LEAD` .3 or less (pred full, blend half, conviction none; `mock_check.mjs`: 1 of 40 backs to 0). Re-signed veterans stay
  out of `invest` (t -2.37, no size; `own.py`). The Room line lists the second back; the need still reads the starter. Retest `nfl_mock_rb_room`.
- QBs higher (Dec 18, Bengal's point; `scripts/research/qb_higher_dec18/`, `prereg.md` first): past the shipped QB premium, a flat QB shift
  (t -5.53) and QB x need with no decay (-3.84) lost held out on round 1 of the four board sets; QB at the top for every team, need or
  not, gained on all four but read t 1.58, short of 2 (retest `nfl_mock_qb_higher`). Nothing ships.
  Trades into the top five (Noah, same day; `trades_top5.py`): 7 of 26 top-five QB picks since 2010 were traded up to, 6 of them before
  draft day, against 9 of 59 other top-five picks, but a QB term and a set-QB holder term both read t under 0 held out on 16 trades
  (retest `nfl_mock_qb_trades`). Shipped on Noah's call all the same (Dec 18): `QB_TRADE` in cfb_teams.mjs adds .45 (.15 since Dec 21, Pick logic above) to a deal's net when a team
  moves up to a top-five pick for a QB past a team that would not take one (predictive in full, blend at half, conviction none), sized on
  simulated orders by `node scripts/mock_qb_trade_calib.mjs 40 pred 0 .45`: QBs in the top five a draft .98 to 1.45 (history 1.53), other
  top-five picks traded up to 22% to 14% (history 15%). Resize after each draft.
  Its other side (Noah's question, Dec 21: why would Miami trade #1 when it needs a QB): a holder in the top five with a QB need whose own
  pick is a QB counts QB_TRADE.ln of the pick's value on top of its loss when no QB is left for it after moving back; the bonus counts
  only past a holder with no QB need (under NEED_MIN), never one whose top player happens not to be a QB; and the loss reads each team
  between taking its own likeliest player (`between` in mockDraftOnce), never the market's top n by xPick, which left a QB with an xPick
  of 8 for Miami at 5. Over 40 orders (pred): QBs in the top five 1.10 to 1.18 a draft (history 1.53), other top-five picks traded up to
  24% to 16% (15%), QB-needy holders moving a top-five pick .75 to .48 a draft (9 of 57 since 2010, .53). A call, no held-out gate.
- Trades before draft day (Noah, Dec 18): the trade backtests read the draft's three days alone and so left out the picks moved up to in March
  and April. `scripts/nfl_trade_ups.py` is the one reader now (`ups()`, each deal `when` = day / pre, January 1 to the draft; before the draft
  a deal with a veteran counts only in round 1 and only when the team moving up sends him with at least as many picks as it gets, the rest
  being players sold for picks): 2015-25 round 1 had 5.0 trade-ups a draft on draft day and .91 before it (10, six for a QB at a top-three
  pick), rounds 2-7 one in all. `scripts/mock_trade_history.py` writes `pre` and `all` beside each round's draft-day shape,
  `scripts/nfl_trade_history.py` the division rows with them in, and `tradeCounts()` in cfb_teams.mjs adds a round's pre-draft trade-ups
  still to come to the count the mock aims for (round 1: 6 until about five weeks out, then 5). The Dec 7 who / where tests rerun with
  them (`trades.py --pre` -> trades_pre.json) still failed: a QB taken t .51 to 1.40 (36% of round 1-2 QB picks moved up to against 17%
  of the rest), extra picks 2.14 to 2.38. A new trade test reads `nfl_trade_ups.ups()`, never its own three-day filter.
- More draft sources (Dec 21, Noah; `scripts/research/draft_sources_dec21/`, `prereg.md` first): nothing ships. DraftTek as an eleventh
  consensus board lost on 2020-26 finals (ln pick t -.99, NFL AV t -2.07; retest `nfl_cons_drafttek`). The Huddle Report's scores repeat
  year to year but score only final boards, so equal weights stay until two drafts of weekly vintages exist (`nfl_cons_board_weights`).
  Kalshi's 2026 round 1 and top 10 markets beat the board chance the eve of the draft (t -2.80, -2.00), top 3 lost, the blend lost to
  the market alone (retest `nfl_mock_kalshi`; settled candles stay on Kalshi's historical API, so no forward log). Robots bar
  NFL Mock Draft Database, The Draft Network and Bleacher Report.
  Shipped on Noah's call all the same (Dec 21): in the last 30 days before the draft the predictive mock moves a prospect Kalshi
  prices inside (.1, .9) in its round 1 or top 10 market to the slot the price implies, ln T - draftSd x probit(q), averaged over the two
  (`kalshiSlots` / `KALSHI_DAYS` / `KALSHI_Q` in cfb_teams.mjs, `fetchKalshiDraft` in fetch_cfb.mjs; blend half, conviction none; Draft%
  keeps the boards' xPick); the pick's Slot line names the prices. Inside the band on 2026 round 1 still read t -2.87, top 10 t -1.67.
- `node scripts/gfx_terms/render.mjs` fills gfx.js's Hugo tags itself; a new tag in gfx.js needs a line there.

## Scheduled retests (data/retests.json; Noah, Nov 28)

- A failed or deferred test with a later retest goes into `data/retests.json` in the same PR (trigger, gate, `after` =
  `sport:kind:year` in data/seasons + `lag`, or `due`; `how` = watch / auto / hand). `scripts/retests.py` (retests.yml,
  Tue and Fri) writes `data/retests_state.json` for ARKLOG > retests (`arklogretests.html`) and the Process overview,
  opens a "retest due" issue for hand tests, and only ships a pass. The PR that runs one adds its `result`. `--test` after a change.

## Forward logs (Nov 28; docs/forward-logs.md)

- Data the site reads and then overwrites gets a dated, change-only log in `scripts/snapshots.py` -> `scripts/data/snaps/`
  (injuries and news every 30 minutes in odds-snap.yml; depth charts, weekly board vintages and agency rows in
  process-refresh.yml; CFB offers in cfb-recruits.yml; On3 grades and NIL in cfb-board.yml). Batch a new log into an existing
  workflow, never a new one (Actions minutes). Each log names its future test in `data/retests.json` (`fwd_*`, `ready` on
  `data/snapshots.json`). Public data only. `python3 scripts/snapshots.py --test` after a change.

## Player names (every sport)

- Join sources by player name only through the shared matcher: `scripts/names.py` (Python) and `scripts/names.mjs`
  (Node; `layouts/partials/namekey.html` in the browser). Same rules in all three: run `python3 scripts/names.py --test`
  and `node scripts/names.mjs --test` after a change. Prefer a stable id (ESPN, Barttorvik pid, gsis) when both sides have one.
- Team short forms (UConn, FAU) live in `scripts/names.py` TEAM_ALIAS; `scripts/names.mjs` holds the same list and the
  browser reads `data/team_alias.json`. After a change run `python3 scripts/names.py --teams` (the tests and the build
  gate fail when the three differ).
- A spelling the rules miss (Neo / Neoklis Avdalas, a source's typo) goes in `data/name_aliases.json` "players"; a
  common nickname goes in its "nicknames". Matches still check team and position, so same-name players stay apart.

## Process (was ARKBOARD Process, "Reference", before that "Library"; ARKLOG folded in Nov 28)

- **Process** is its own section (Noah, Nov 28 2026): page `content/arkboard-process.md`, URL `/process/`, top menu item
  `process` near the bottom, just above your favs (ST. CLAIRE right under donate, above ARKBOARD; Noah, Nov 29) (icon `static/img/icons/process.svg`); not in the ARKBOARD menu or hub (Noah, Nov 28).
  ARKLOG is a group inside it (log, updates, calendar, milestones, scoreboard, traffic, build, data). Milestones = `scripts/milestones.py` -> `data/milestones.json` (social, site and log thresholds, detected from the data, never typed in). Never call it "Library" (that is ARKLIBRARY),
  "Lab", "Reference" or "ARKPROCESS". `/arkboard/process/`, `/arklog/`, `/reference`, `/library`, `/lab` and the old
  ARKBOARD paths redirect to it in `static/_redirects`; bare `/arklog/` opens `/process/#log` (Noah, Nov 28).
- Philosophy (Noah, Nov 28): Overview | Philosophy | Metrics ... Text in Noah's words is `research/philosophy.json` (numbers as
  `{key}` placeholders), filled with figures from the fit files by `scripts/philosophy_build.py` into `data/philosophy.json`,
  drawn by `layouts/shortcodes/procphil.html`; process-refresh.yml reruns it. The 16:9 ARKPHILOSOPHY card
  (`static/img/process/arkphilosophy.png`) is `python3 scripts/philosophy_gfx.py` (Playwright; rerun by hand); its lines are Noah's own
  words from the interview (`card` in research/philosophy.json), no taglines. The head window is `procview.html`: the animated pixel
  monitor and the Philosophy tab sprites are drawn by `scripts/process_art.py`, and `assets/js/lowpoly.js` renders a low-poly model
  for the open group (ARKLOG = 3D bars of every test by sport and verdict).
- Side strip (Nov 28): Overview | By sport (cfb, nfl, cbb, nba, hockey, soccer, tennis, cs2) | Philosophy | ARKLOG (`ARKLOG` in library_build.py) | Metrics (FV, FV scales, player value, player odds) | Models (team ratings,
  game models, drafts and mocks, testing) | Research (all studies, <group> studies) | Data (data sources, data and names, abbreviations). The page is written by
  `scripts/library_build.py` from `data/library.json`; rerun it rather than hand-editing. A new glossary section goes in SIDE
  and GLOSS_TAB there; the gate terms (held out, walk-forward, ship gate, ledger) are moved into "testing" by METHOD.
  Overview (`procover.html`) reads `data/library.json` "overview"; the charts in a
  term's window are drawn from its GFX card data (`entry_charts`). Nothing on the page is typed in.
- By sport (Noah, Nov 28): one page a sport (`procsport.html`, `bysport` in library_build.py -> data/library.json "bysport"): how
  that sport's value metrics, projection, OVR, FV, market and game models are built, in Noah's voice (`research/bysport.json`, each
  section linking its glossary terms, no fit numbers typed), headed by its most descriptive and most predictive metric (held out),
  then its Philosophy figures, the chart windows of its linked terms, its FV outcome tables, its studies (BYSPORT_FV / BYSPORT_FIG,
  shared partials libterm / libfvtable / libstudy), the sport sheet (`#sheet-<sport>`) and its ARKLOG tests (tally by
  area, latest twelve). New model or metric for a sport: add its term to that sport's links. `/process/#hockey` is the NHL page.
- Glossary numbers are read from the live fit files in `scripts/library_glossary.py` (never typed in; a line in
  `research/library_adds*.json` reads one with `{@data/file.json:dotted.key|format}`, formats in `_FMT`), and
  `.github/workflows/process-refresh.yml` reruns the scripts after every board/refit workflow (Noah, Nov 19: always auto-refresh).
- Public metrics (Noah, Nov 29): a value metric's card shows it against the public metrics of its kind on the same held-out
  test (D-ARKPM against D-BPM and D-DPM: `scripts/nba_side_research.py` -> `data/nba_side_research.json`, `versus()` in
  `scripts/gfx_terms/value_bk.py`), reported as it comes out. Where ours trails, it is worked on until it leads, and where it
  leads, the margin is worked on; every change still ships only through its held-out gate. NBA ARKPM: a row with no DPM line and
  under 500 minutes is BPM shrunk toward the low-minute mean by 250 minutes (`nodpm()` in nba_xpm.py; team net R2 .640 to .663);
  a weight by side failed (retest `xpm_side_weights`). D-ARKPM takes .4 x z(minutes a game) x MP / (MP + 250) before the team
  adjustment (`role_d()` in nba_xpm.py, `scripts/research/dxpm_nov30/round4.py`: team defense R2 .411 to .448, net .668 to .676; half the
  fitted size, retest `xpm_role_d`); on-off by side and box terms failed, nothing passed for offense (`xpm_onoff_side`). pARKPM's defensive side reads the board's D-ARKPM (`dboard()` in nba_xpm.py,
  round5 / round6: pD-ARKPM .423 to .468, pARKPM .657 to .674; retest `pxpm_d_board`); college pARKPM by side leads every public half
  (`scripts/cbb_pside_research.py`). A changed pARKPM goes to the models that read it the same day: OVR refit on it (`scripts/research/dxpm_nov30/ovr_refit.py`,
  value r .798 to .807, t 8.69; six inputs kept, retest `ovr_role_after_dxpm`), the backup watch grade line refit (`data/backup_age.json`), and the award
  draw takes the team adjustment off pARKPM before adding it back (`tad_` in awards.py). pARKPM's aging curve (Dec 18, Noah) is fit on its own
  next-season miss (`scripts/nba_pxpm_aging.py` -> data/nba_pxpm_aging.json, `pxpm_age()`, `sxn` = pARKPM before aging; rerun it and
  `nba_xpm.py --shrink` after any pARKPM change), not the delta method, which ran .14 high at 31-33 and .30 at 34+ (t -3.06, team R2 .675
  to .677; `scripts/research/arkpm_aging_dec18/`). nba_games.aging_curve stays for the game model and the contract years. pARKPM's lineup layer (Noah's call, Dec 21): a ridge on
  ESPN stints over three seasons (180-day half-life, penalty 15,000, prior = pARKPM before the layer and aging), the season team's
  minutes mean taken out, x2, added to the sides (`scripts/nba_within.py` -> data/nba_within.json, `within()` / `sw` in nba_xpm.py,
  nba-xpm.yml refits the season in progress after the lineups step; team net R2 .6765 to .6932, player RMSE 1.19 to 1.34, the
  player gate lost on his call; `scripts/research/arkpm_within_dec21/`). OVR reads pARKPM before the layer (`nba_nolayer()` in
  ovr.py: on the layered number its value r fell .811 to .791, t -6.96); a research prior that reads pARKPM takes `sw` off. EPM's method read from its public page (Dec 18, `scripts/research/arkpm_epm_dec18/`): stat-by-stat skills under a plus-minus formula failed as a pARKPM term (player t -1.17, team R2 .6765 to .6730; retest `arkpm_epm_skills`); its decayed RAPM, built on ESPN stints with pARKPM as the prior (`arkpm_rapm_dec18/`), failed too (team R2 .6765 to .6711, live picked in every player fold; retest `arkpm_rapm_prior`). The DPOY voter model missed its gate on the new
  D-ARKPM (gain over D-ARKPM alone .72 to .44, t 1.45) and stays up on the refit weights on Noah's call (Nov 30; `CALL` in awards_research.py,
  retest `awards_dpoy_after_dxpm`). Soccer GAR a 90 against market value, on-pitch xGD, G+A and npxG+xA a 90:
  `scripts/soccer_public_research.py` -> `data/soccer_public_research.json` (rerun by hand after a season). NHL WAR against points and goals a 60:
  `scripts/nhl_public_research.py` -> `data/nhl_public_research.json` (same season on the WAR card, next season in its note). College WAR against the PFSN grade,
  same season only: `scripts/cfb_public_research.py` -> `data/cfb_public_research.json`. Basketball's shrink and minutes term tried on soccer GAR and NHL WAR / pWAR
  (`scripts/research/public_nov30/`): soccer minutes an appearance passed but waits on GAR's own fit (retest `soccer_gar_role`), NHL failed (`nhl_war_role`). CBB ARKPM (`scripts/cbb_side_research.py` -> `data/cbb_side_research.json`): every board row carries 100
  minutes of the low-minute mean a side (`rxpm_stab` in cbb_xpm.py; next-season team offense R2 .516 to .547, defense .521 to .553);
  VORA and the fitted models read the unshrunk number (`xpm0`, cbb_xpm_hist.py untouched).
- Glossary GFX cards (Noah, Nov 29: every metric and term has an entry and a card with a chart): every term window has a GFX
  card button (`assets/js/gfx.js` buildTerm, link `arkndjl.net/process#g-<term>`). `data/glossary_gfx.json` is written by
  `scripts/glossary_gfx.py` (rerun after a season file or refit; it prints any term with no explainer, which should be none):
  explainer cards (4:5 `buildExplain`, and 16:9 from the "GFX 16:9" button, `buildWide`: stands for, what, use, formula, held-out
  test vs similar metrics, one chart, top 10 from the site's data) from its own builders and one module a section in
  `scripts/gfx_terms/<section>.py` (`cards(h)`; a key may live in one module only). Charts (`termViz`): dist, cal, bars, scale,
  line (series, scatter with `dots: 2`); the same chart draws in the term window (`entry_charts` in library_build.py). Keys =
  the term exactly as in `data/library.json`. Every number on a card is read from a file at build time, never typed; test numbers
  come from backtest files only, reported as they are even when ours does not win. A metric a board shows with its own formula
  gets its own entry (`research/library_adds/<section>.json`: add / append / replace) and its hover in `data/terms.json` points
  at it (O-ARKPM and D-ARKPM no longer share the ARKPM entry). Render check: `node scripts/gfx_terms/render.mjs <outdir> ["term" ...]
  [--wide]`, then look at the PNGs.
- Data Sources tab: `{{< datasources >}}` reads `data/data_sources.json`. A new fetcher that pulls from a new outside
  source adds the source there (name, link, what the site takes from it).

## ARKLOG (Process > ARKLOG, /process/#log; was /arklog/, before that "site data")

- The dated record of every change on the whole site (ARKBOARD, 1NT, LAURSEN_111, ST. CLAIRE, ARKLIBRARY, site) plus the site
  data tabs (traffic, build, data). `scripts/arklog.py` reads the merged pull requests (cache `scripts/data/arklog_prs.json.gz`)
  into `static/data/arklog.json` (rows, `assets/js/arklog.js`) and `data/arklog.json` (tallies and charts for the scoreboard and
  the Process overview); process-refresh.yml reruns it. Never hand-write a row. `python3 scripts/arklog.py --test` after a parser change.
- A pull request description is the log entry, in Noah's voice (below). A model or metric test ends with its own line,
  `ARKLOG: shipped · R² .643 to .732 · t = 2.1` (`shipped`, `part shipped` or `failed`; then the one held-out number that
  decided it, before to after, and its t; leave the number out when there is no single one). That line is taken as
  written. Without it the row is read by pattern, which misreads often: check the new row on /process/#log after the merge
  and correct it in `research/arklog_fix.json`. Every test through #1304 was read against its write-up on Nov 27 and is
  held there (`v`, `e`, `tt`); do not regenerate those entries.
- Hidden pages (Franchise Fantasy, the ST. CLAIRE style guide) never appear in the log (`OUT` in arklog.py).
- Copy cleanups (taglines, blurbs, intros, rewrites into Noah's words) are never logged, and no row mentions AI (Noah, Nov 28):
  `NOAI` drops the row, `AI_LINE` drops a description line; earlier rows are hidden in the fix file.
- Content rows (`k: "content"`, `content_rows` in arklog.py, Noah Nov 28): YouTube uploads (ARKNDJL, LAURSEN_111, YTST), LAURSEN_111
  Twitch streams, 1NT ESEA matches, articles, and ST. CLAIRE releases (a track in content/arkndjl-music.md with `date = "YYYY-MM-DD"`).
  Read from the social pulls, data/esea.json and content/; they sit beside the changes but never count as changes or tests.
- Process updates: one post a month ("PROCESS #N: ... / <month> updates", PROCESS in capitals), front matter `series = "process"`, tags include "process" and "arklog", and
  `month = "YYYY-MM"`, listed by ARKLOG > updates. It covers every section of the site that month: models and metrics,
  features, bug fixes, 1NT, ST. CLAIRE, videos and articles released, social data, site data, with site screenshots and
  charts. Start from `python3 scripts/arklog.py --month YYYY-MM`.
- Keep outlining the month's PROCESS article after everything that is done, added or tested (Noah, Nov 28), in his voice:
  academic blended with personal, a casual essay, run-ons and Oxford commas allowed (docs/rules/copy-voice.md).
- GFX: log row card (`buildLog`), scoreboard (`buildBoard`), sport sheet (`buildSheet`) in `assets/js/gfx.js`.

## Voice (ARKLOG, articles, Process)

- Everything published is in Noah's voice (Noah, Nov 27): plain full sentences, numbers stated as they came out, failures
  included. No LLM phrasing or formatting (dashes as punctuation, bold lead-ins, "not just X but Y", rhetorical questions,
  summary closers), no advertising or marketing, no taglines. Ask Noah for writing samples when unsure; the posts
  `introducing-xpm` and `introducing-cbb-xpm` are the reference.
- No AI copy in any project, site UI text included (Noah, Dec 2): also no cute clipped fragments ("One size. The snapback
  adjusts."), no subject / object swaps where the thing does the verb, no forced active voice, no terse verbs nobody says
  ("couples marry" for "get married"). Test: would a living person say it that way out loud ([copy-voice.md](docs/rules/copy-voice.md)).

## Copy: no intros or descriptive blurbs

- No intro, lede, kicker, subtitle or descriptive blurb on any page, tab, card or window ("how arkndjl.net looks and
  reads", "every sport's X in one table", "where they will go"). Titles, labels, column headers, data and numbers only;
  let the page speak for itself. When unsure, cut.
- A note on how a table is built goes in the `about` of `wintable-close.html`, which is only the status bar's hover
  title, never a visible paragraph. Column meanings go in `<th title>` tooltips.
- Method prose lives only in Process. Model and backtest tabs on sport pages show tables,
  formulas and numbers, no explanatory paragraphs or "how it works" windows (Noah, Nov 2). Kept: Process text,
  article bodies, source attributions in status bars, résumé content on about/contact.

## Term hovers (acronyms and metric labels)

- One popover, one dictionary: `assets/js/terms.js` (loaded in the footer on every page) reads `data/terms.json` and shows what
  a label stands for, one plain line on what it is, the header's own `title` note, and a link to its Process glossary entry.
  Hover or focus on desktop, tap on phones. Never write a per-page tooltip or a second glossary of labels.
- It finds terms by itself: any `<th>` whose text is a key (case-insensitive; "ARKPM NOW" falls back to the one known word),
  any element with `data-term="KEY"`, metric chips (`.cfb__chip` with a title), and known site metrics in running text inside `.tick__g`, `.nws__main` or `[data-terms]`
  (keys with `"inline": true`).
- A new column label or metric: add it to `data/terms.json` `terms` (`n` stands for, `d` one short sentence in Noah's voice, then
  `g` = the glossary term exactly as in `data/library.json`, or `a` = an abbreviation group from `groups`). `by.<page slug>`
  holds a page's own reading (WAR on `/arkboard/nfl/` is NFL WAR) and `when` one picked by the header's own note (`m`, a
  regex: G is goals when the note says goals); `only` limits a key to the pages listed. `alias` maps other spellings to a key; `"part": false`
  keeps a short word (ON, G, ST) from matching inside longer labels.
- Labels with no glossary term of their own are listed under Process > Data > abbreviations, written from
  `data/terms.json` by `scripts/library_glossary.py` (rerun it and `scripts/library_build.py` after a change; `python3 scripts/check_terms.py` checks every link).

## ARKBOARD tabs

- Side strip = sections, kept short. Tabs that are views of one thing share a side tab and sit under it as subtabs:
  `{{< wintabs tab="units" tabs="offense,defense" sub="true" >}}…{{< /wintabs >}}` inside the page's main `wintabs`
  (board, leaders, depth chart + backup watch, lineups, ARK Ranking + season odds + bracket, standouts/rookies + next up +
  true freshmen + G League, portal + re-signed + team builder, units, talent, NIL, coaches, classes, mock draft, leagues). A new view goes into the subtab group it belongs to before it gets a side tab of its own.
- Group order on the page: players | rosters | games | teams | market | recruits | draft | history | model (soccer: leagues after
  teams; pro pages end on history). history (Dec 7) holds all-time players, all-time teams, all-time FV and past boards, so the
  other groups are this season only. Agencies are subtabs of NIL (NIL, team NIL, agencies, agency clients).
- Rank / Standings (Noah, Dec 7; `content/arkboard-standings.md`, `/arkboard/standings/`, `/arkboard/arkranking/` redirects): ARKRANKING
  and Standings are one page. A tab a league holds its standings, playoff picture, polls, bracket, ARK Ranking, season odds, leaders and
  scores as subtabs; a soccer league's tab stacks the table, the odds table and the leaders; ATP, WTA and CS2 hold the ARK Ranking and
  the official ranking. Predictions stays its own page (picks only there).
- Season order (Noah, Dec 7): the strip follows the season state by itself. `season="<sport>"` on a page's main `wintabs`
  (subtab rows take it from the page; Rank / Standings rows carry their own, its main strip is `season="hub"`: sports
  in the postseason first, then regular, preseason, offseason). `data/tab_seasons.json` lists a sport's rules, read against
  `data/seasons/<sport>.json` at build time (`layouts/partials/tabseason.html`): `when` = `phase:<phase>` or
  `event:<kind>[@sport]` with `pre` / `post` days, `groups` move to the front of the strip, `lead` moves tabs to the front of a
  group or a subtab row; every rule in force applies, the earlier one first, and the first tab is the one the page opens on
  (`open` pins another). The page's own `groups=` order is the regular season. CFB bowl season: games (bowls first), teams
  (bracket first), market while the portal is near. `scripts/tab_seasons.py` is the same rule in Python (`--on DATE` prints
  every page's order, `--test` in the build gate checks every name in the rules is a real group or tab; keep the two equal).
  A new tab that matters in one part of the year gets a line in the rules, never a hand reorder of the page.
- Tab names are the URL hash. A subtab's own name still opens it (`#defense`), so nest without renaming; a renamed
  or removed name needs an ALIAS entry in `layouts/shortcodes/wintabs.html`.
- Phones show the groups in one row and the open group's tabs in the next. A lazytab that renders nothing hides its tab.

## All-time players (history > all-time players; Noah, Dec 18)

- `scripts/alltime.py --snap` -> `data/alltime.json`, `layouts/shortcodes/alltime.html`. The players tables (peak seasons, careers) are
  scrolling tables, every header sorts, the name pinned on phones (`alltime--p tstick2`; team-seasons keep the phone cards). The
  season in progress is on the NBA, CBB, NHL and soccer peak lists at its pace so far, tagged "to date" (`nba_live`, `cbb_live`,
  `nhl_live`, `soccer_live`: read from the boards' own files, measured against its own regulars, kept out of the era reference
  seasons and the other seasons' SD pools, `live` in `era_scale`; a career counts it to date, `cf`). The NBA and CBB lists also hold
  the top seasons by ARKPM among regulars (`also` in `player_lists`), so a sort by ARKPM ranks the real leaders. Extra columns are a
  list a sport (`XC` in main: `xc` peak, `cc` career; rate+ = 100 + 25 SD against that season's regulars); a new column = a row there.
  nba-xpm.yml rebuilds the lists once a day (`--stale`).
- All-time teams, offenses, defenses and coaches (Noah, Dec 18) are the same kind of table on every sport: scrolling, every header
  sorts, the name pinned on phones, no phone cards. A sport's team-seasons are stored once (`teams.all` in data/alltime.json: the
  union of the three lists' picks, with Rtg+ / Off+ / Def+, the raw ratings and W-L on every row) and `teams` / `offense` /
  `defense` are index orders into it, so each tab is the one table opened on its own sort. A reader of the team lists reads `all`
  (`scripts/gfx_terms/teams.py`). Coaches (`coachalltime.html`) lead with Score and Rate and carry Win% and WAx a season.

## Charts (every sport page: players > charts; Noah, Dec 11)

- Two subtabs on CFB, CBB, NFL, NBA, NHL, soccer, tennis and CS2: `career chart` (a metric by season or by age, a second
  metric dashed, up to six players, found by name) and `scatter` (every player of a season on two metrics he picks;
  filters only pick rows: season, qualified / all, position, league, team). `{{< charts sport="nba" view="career|scatter" >}}`
  (`layouts/shortcodes/charts.html`), drawn by `assets/js/charts.js`: one painter for the page canvas and the cards
  (`buildChart` in gfx.js, mode `chart`, 4:5 and 16:9 from the two GFX buttons; a click on a scatter point keeps his name
  on the chart and the card). The scatter's dashed line is least squares on the points shown, with r and n as they come out.
- Data: `scripts/charts_build.py` -> `static/data/charts/<sport>.json`, every player-season the site already holds, read
  from the files the boards read (nothing fit, nothing typed); process-refresh.yml reruns it once a day a sport (`--stale`),
  cs2.yml builds CS2 (it needs numpy and the rating code); `--test` in the build gate. A new metric = a line in that sport's
  `M` and a value in its reader; `u` is the unit group (two metrics in one group share an axis, else the second takes the
  right axis), `pair` names a metric's projection (ARKPM / pARKPM, WAR / pWAR, GAR/90 / p/90), the default second line.
  The qualified line is each board's own. Hockey, soccer and tennis prospects have no charts tab yet.

## Hockey pass (Jan 2 2027; scripts/research/hockey_jan02/, `prereg.md` first)

- 3Y and IN 3Y for skaters read the minutes of his two seasons before and his own club's games (`hist`, `played` in
  data/nhl_exit_fit.json; `club_games()` and `proj3()` in nhl_players.py): held 2018-23, 3Y squared error 8.143 to 7.609 (t -4.07), IN 3Y log
  loss .441 to .422 (t -5.08). Goalies failed on the same terms and keep the earlier form (retest `nhl_exit_goalies_played`). A hurt regular's 3Y
  still runs low (given .96, became 1.61). Past seasons' files keep the 3Y they were written with, and xAAV is fit on those.
- Club games: nhl-war/<season>.json carries `tg` (games by club). The qualified line, WAR/84, the charts and the all-time pace read a player's own
  club, never the league's most games. The Calder rule is `rookie()` in nhl_data.py, one copy for the rookies tab, R tags, awards and percentiles.
- A units column never uses the key `pct`: the badge step writes the tier's percentile there, and PP% / PK% had shown it.
- Season sims: nhl_sim_backtest.py now tunes the shrink and the rating sd with the lineup term in, as the sims are served: .4 and .1 to .5 and 0
  (summed Brier of playoffs, division and Cup .2340 to .2327, the same pooled pick as before, no test of its own).
- Failed: the lineup term in the season sims at its last-ten or season mean, newcomers' lineup value by games dressed (retests `nhl_sim_lineup_arm`,
  `nhl_newcomer_lineup`).
- Tankathon's robots.txt bars AI readers, so nobody runs hockey_prospects.py or hockey_mock.py from a Claude session; the workflow does.
  A board of under 50 players stops the run and the last file stays.

## Site search

- Header bar on every page + `/search/` results page (`assets/js/search.js`, `layouts/partials/search-bar.html`,
  `layouts/shortcodes/search.html`). Index = `/search/index.json`, written by Hugo each build
  (`layouts/_default/single.searchindex.json`: pages, every wintabs tab/subtab, Process terms + research, ARKLIBRARY lists,
  ST. CLAIRE, 1NT, LAURSEN_111, articles) + `static/data/search-players.json` (players/teams, `scripts/search_index.py`,
  rerun by the `search index` workflow). Player rows name a page stem + tab, so moved pages and ALIASed tabs keep working.
  A new player board: add it to `scripts/search_index.py`. A page to keep out: `searchExclude = true`.

## News (ticker, /news/, daily GFX)

- One feed, no hand posting: `scripts/news.py` reads the site's data files and writes `data/news.json` (state in
  `scripts/data/news_state.json`); the odds-snap workflow reruns it every half hour. A new kind of news = a new source
  function there with an explicit weight rule in the docstring (MAJOR = w >= 60 feeds the strip and the GFX).
- The header strip is `layouts/partials/ticker.html` on every page (home: games then news; elsewhere news only;
  `noTicker = true` drops it). `/news/` = `layouts/shortcodes/news.html`; the daily card = `buildNews` in
  `assets/js/gfx.js` (`/news/#gfx` opens the newest). Category icons: 11x11 bitmaps in `data/news_icons.json`.
- Never surface hidden pages (Franchise Fantasy) or betting lines in the feed.
- Transfer news (Noah, Dec 6): `portal()` in news.py reads the CFB portal tracker (data/cfb_portal_track.json) and posts an entry, a
  commitment (old school → new, both logos) and a withdrawal a player (ids `pt|cfb|<cycle>|...`): FV 45+ 78, FV 40+ or xNIL $500K+ 62,
  else 42, a commitment 6 above. A RotoWire portal exit of a ledger player is not posted twice, and the strip keeps `PORTAL_N` (4)
  cells for the newest portal majors of its seven days, set evenly along it.
- Move labels (Dec 2; TLS Fantasy reads these files): `kind()` in `scripts/rotowire_moves.py` reads each RotoWire headline, every
  kind with its own guard (`GUARD`, and `SOFT` / `HARD` for "joins", "elevated", "promoted"): a player leaving a game, an
  international game, an injury list, lineup and role news, contract talk and talk before a release are not moves. A headline
  that fooled it goes into `_test()` there with the guard that stops it (`--test`, build gate), never a one-off fix in the data.
  "Set to be waived" / "Will be released" stay releases (RotoWire often writes nothing after them); `scripts/transactions.py`
  folds a second item inside three days into one row that keeps the club he left and the first day.
- College rows carry the school: `school()` in rotowire_moves.py gives a portal entry his last school when RotoWire shows none
  (kept from earlier fetches in `schools`, then the news store, the headline, the portal files, the board); a row without a
  position takes it from his other items or the board (`_positions()` in transactions.py); a flip with no origin takes it from
  the headline, his earlier commitment or CollegeFootballData's lagging class list (`flip_origins()` in recruit_news.py).
- Move times (Dec 2): the feed shows a day only, but its paging call answers with the time of the nth item, so `_stamp()` in
  rotowire_moves.py reads each move's `ts` (US Pacific, checked against the headline pages) for 40 extra calls a run (`--times N`);
  transactions rows carry it as `at` (ms) and the feed item uses it. A flip whose old school no file names goes in
  `data/flip_origins.json` with the report's link (read last by `flip_origins()`); a misread recruit name goes into recruit_news.py's `_test()`.
- Feed items: a college item has `team` and its school's `logo`; a move's `s` is the site's own line (kind, position, club left),
  never the source's headline; one call-up a player in 7 days (`UP_DAYS`); an item whose row is gone from the transactions
  files comes down. `d` is the ET day.

## College team builders (CFB and CBB; Nov 27-28)

- `scripts/team_builder_next.py` runs after the board builders (cfb-board.yml, cbb-board.yml) and adds next season's strength,
  xW, wins over replacement, NIL $ a win, DECT chips, targets (uncommitted recruits with P(signs here): lean model top three in
  `data/recruit_commit_top.json`, else On3 RPM, else visit rates), later classes' commits, and seasons 2-3.
- Seasons ahead = the roster chain (`scripts/team_years.py`; fit and test `scripts/research/team_years_nov28/test.py` ->
  `data/team_years_fit.json`, NIL-era origins, passed 1-3 seasons out both sports): stay rates by class every season (the fit footing; the builder's P(back) waits on retest `team_years_pback_footing`, Noah, Dec 9),
  scaled with strength now. Rerun the test after each season ends. Roster by season files: `static/data/<sport>-builder-ros.json`
  (full depth and roster tabs, `layouts/partials/tbyears.html`).
- GFX plan cards (4:5; `buildBuilder` CFB, `buildCbbPlan` CBB in gfx.js, Nov 28): the plan season in the title, tab and head plaque; a
  strength band (now, next season, roster chain seasons 2-3, value: WAR, wins over replacement, NIL $ a win); the NIL bar; CFB the
  field with backups, CBB the rotation with P(on roster) for three seasons; boxed portal / transfer targets, leaving (why, DECT) and
  recruits (class, targets with P). Shared pieces `tbHead`, `tbBand`, `tbCol`, `tbBudget`.
- Team verdict (Noah, Nov 29; `scripts/team_verdict.py`, all five builders, the plaque on every team builder card): CONTENDER, LAST
  CALL, ASCENDING, HOLDING, REBUILD from the projected rank over three seasons (college roster chain y1-y3, pro value under contract
  seasons 0-2) against the league's top seed group (`LINES`: CFB 12, CBB 16, pros 8) and the bottom third. A label on tested
  projections, no gate; Process entry "team verdict" (`_tv_body` in library_glossary.py). `--test` after a change.
- CBB development curve (`dev.py` -> `data/team_years_dev.json`, class, age, level, minutes) shows pARKPM by season; it is not in the
  team chain (failed there next season) and CFB has none yet: both in data/retests.json.

## Recruit GFX card and MOVES strip

- Rows with a class year in `data-rc` (`layouts/partials/rcgfx.html`: CFB class/future tabs, CBB class tabs) draw the recruit
  card, `buildRCard` in `assets/js/gfx.js`: FV to the whole number with Y1 FV (CFB) or IF NBA (CBB) under it, GRADES,
  PROJECTION (FV scale, FV and Y1 FV or NBA odds, year-1 cells; no year 2-3 projection for recruits, Noah Nov 26), PREDICTIONS while uncommitted, MOVES and VISITS (officials first, then the latest unofficial, six in all; committed recruits from the weekly On3 pull in recruit-leans.yml), FV INPUTS. It is a
  projection card: predictive numbers only. Age reads the rows' `age` and `ageRel` (years over the class median); absent = not drawn.
- Recruit positions (Nov 28): the Pos cell on the CFB and CBB class tables (and so the recruit card) shows the projected college
  position, `scripts/recruit_pos.py` -> `data/recruit_pos.json` ("<class>|<name>": label, hover odds), partial `recpos.html`. A second
  spot shows at 30% (CFB: DB/WR, S/LB) or 35% (CBB: G, G/F, F, PF/C); the listed code stays when the projection agrees. Fit by hand
  (`--fit`, cfbfastR rosters + Barttorvik roles); the recruit workflows only apply it. Not an FV input (failed both sports Nov 28).
- Moves on every player card come from `static/data/moves/<sport>.json`, written by `scripts/player_moves.py` (rerun by the
  recruit news workflow) from files already in the repo; headline and transaction rows are kept in
  `scripts/data/player_moves_hist.json.gz`. A new kind of move needs a label in `MV_LAB` (gfx.js).

## Class rankings (every school, every commit; Noah, Nov 28)

- Every board program is ranked in every class, schools with no commit yet too (they share the last rank). Commits only
  On3's team lists name (`data/class_offboard.json`, `scripts/class_offboard.py` from the HS ARK stars packs) count in
  the commits and star buckets at their HS ARK stars, 1 at the lowest, and FV 20, so they add no class points: their
  points failed held out (`scripts/research/class_unranked_nov28`, t -2.05; a 0.5-star tier t -2.01). `everyClass` in
  `scripts/cfb_recruit.mjs`, `class_ranks` in `scripts/cbb_recruit_fit.py`.
- classGFX shows leads, visits and offers on every card (`buildClassCard`): a column beside a small class, one-line rows
  under a big one, across the card with no commit. Offers = On3 program offer lists (`on3_commits.mjs --offers`, packed to
  `scripts/data/class_offers.json.gz`) plus each pulled recruit's On3 recruitment (`of` in the live/committed packs).
  School slugs for every program: `data/school_slugs.json` (`class_offboard.py --slugs`).

## DECT (Declare, Even, College, Transfer; was DEC, before that DoR)

- A decision metric in dollars (what is worth most to him), separate from Ret% and Transfer% (what he will do). Board values are
  Declare / Even / College / Transfer (Noah, Nov 27); never "DoR", "DTR", "DEC", "Return", "Equal" or "Toss Up". `scripts/dect.py`
  is fit by hand (needs the CBB kit and `scripts/xaav.py`'s Basketball-Reference cache) and writes `data/dect_fit.json`: rookie
  deal and later earnings by pick and draft age (NFL from OverTheCap contracts, NBA from salary history), pick spread from players
  with no choice (CFB grads, CBB seniors), outcome bins by pick. College = xNIL x the school's pay per market dollar (roster yNIL / xNIL) + the same draft value a year older, Transfer = the
  same on xNIL, CFB at his draft odds x the cost of a move (`grid.move`, from the portal history; Dec 1 2026, t -2.5 walking forward;
  CBB has none; a bigger role failed in both); each side is a certainty equivalent (log utility); Even = the top two are inside one standard error; the mean edge
  stays in the hover. Returners' own record is the downside case on Process, never the model (they are a selected sample).
  `dectOf` in `scripts/cfb_teams.mjs` and `nba_dect` (read by `scripts/cbb_tabs.py`) write `dect` / `dectL` / `dectD` / `dectM` /
  `dectP` / `dectT` on the draft boards. Refit after each draft and when the rookie scale in `scripts/cfb_declare_econ.py` moves.

## Flip predictions (recruit transactions, news)

- Two kinds, both alerts only (they move nothing on the boards). A 247 Crystal Ball for a school other than his commitment
  is a `cb` row with `fr` (shown "crystal ball flip"): from 247 headlines (`scripts/recruit_news.py`), or, when only a post
  carries it (247 serves no feed a bot may read), a row in `data/crystal_balls.json` with the post's link. On3/Rivals flip
  picks (`fp`) are experts whose latest pick, made since he committed, names another school: `scripts/player_moves.py`
  from the daily committed On3 pull (recruit-leans.yml) into `data/recruit_extra.json` "flips". `scripts/news.py` posts both (w 45).

## NIL deals ledger

- A confirmed NIL deal is one row in `data/nil_deals.json` (player, team, season, amount for that season, date, source; `cls` for a
  recruit). Nothing else is typed: the next board runs move the player's yNIL / xNIL half way to the report (`NIL_DEALS` in
  `scripts/fetch_cfb.mjs`, `scripts/cbb_market.py`), `scripts/transactions.py` and `scripts/recruit_news.py` list it in the
  transactions and recruit transactions tabs (`k: "nil"`), and `scripts/news.py` posts it. School budgets are `data/nil_budgets.json`.
- `scripts/nil_deal_scan.py` (recruit news workflow, every 3 hours) adds rows from headlines (`auto: 1`): NIL or revenue share, a
  dollar amount, one board player, his school or a unique graded name, a national outlet or two outlets, $8M a season at most.
  The rest wait in `scripts/data/nil_deal_candidates.json`. A new false match gets a case in its `--test` and a pattern in `NOT`.
- Football position pay (`XNIL.pos` in `scripts/fetch_cfb.mjs`) and the basketball mid- and low-major levels (`XNIL` in
  `scripts/cbb_recruit_fit.py`) are set on the College Sports Commission's yearly pay report (`scripts/research/nil_nov27/pos2.py`,
  `cbb_levels.py`): redo both when a new report is out.

## CFB portal tracker (market > portal, transfer classes; Noah, Dec 6)

- `scripts/cfb_portal_track.py` -> `data/cfb_portal_track.json` (cfb-board.yml after the board, recruit-news.yml every 3 hours; `--test`
  in the build gate), drawn by `layouts/shortcodes/cfbportalboard.html`. Subtabs: portal (every player who has entered this cycle, by
  FV) | transfer classes (this cycle, the last finished one, last cycle's moves) | transfer watch (the likeliest movers, was the portal
  tab) | re-signed | team builder. Nothing typed: entries are the `out` reports of `scripts/college_returns.py` that name the portal
  (its two portal searches, RotoWire), RotoWire exits in data/transactions/cfb.json, CFBD's list for the cycle
  (`scripts/data/cfb_portal_next.json`, one call a board run inside the 6-hour memo) and On3's transfer wire (Noah, Jan 1:
  `scripts/data/cfb_on3_wire.json`, `cfb_on3_portal.mjs --wire` every 3 hours in recruit-news.yml and with `--live` on board runs;
  expected or entered = an entry, committed / signed / enrolled = the commitment, withdrawn = back; On3 is a list like CFBD, so
  `hold()` needs no second report, and On3's long school names the matcher misses sit in `ON3_TEAM`); a commitment is CFBD's destination or a headline
  that names a ledger player before "commits to" / "transfers to" and a board school after it (`commit_of()`); a return report dated
  after his entry reads as withdrew. The ledger (`scripts/data/cfb_portal_ledger.json`) is added to, never rebuilt.
- The cycle is next season's year from July (`cycle()`): players entering in December 2026 are the 2027 class.
- Status is the recruit boards' box (COM, filled once he commits), To beside it, and a COM filter (in the portal, committed). A player who withdrew leaves the list (Noah, Dec 30: he is back at his school); the status line keeps the count and the ledger keeps his row.
  Lean / 2nd / 3rd are the landing model run on the ledger's open players (`pick` in `transferWatch`, `entered` in data/cfb_watch.json),
  drawn once a board run has written them.
- On3 in the landing odds (Noah, Dec 31: more portal sources for landing spots; `scripts/research/portal_on3_dec31/`, `prereg.md` first): On3's
  transfer portal is open to us (247, ESPN and TransferPortl are not), and its past cycles keep each transfer's high school offers and every dated
  expert pick. Two landing terms passed held out by cycle at the ship bar: a school that offered him out of high school (`hsOffer`, t 3.97 beside
  the picks) and the share of experts whose latest pick since he entered, before the day he committed, names it (`pick`, t 10.38; picks come a
  median of two days ahead and cover about 2% of movers); median rank of the school he picked 44 to 42, top 10 21% to 23%. Official visits added
  nothing past the offer (retest `cfb_landing_hs_visit`); CBB is retest `cbb_landing_on3_terms`. `scripts/cfb_on3_portal.mjs` pulls a cycle
  (cfb-board.yml, `--live`: known entrants keep their high school list from `data/cfb_on3_portal.json`, picks re-pulled where On3 shows
  predictions), `scripts/cfb_on3_portal.py` holds the join and the pack, fetch_cfb.mjs attaches `_hsOff` / `_pk` before the leans, and
  cfb_landing_fit.py refits them when the On3 cache is there. On3's end-of-cycle RPM is read after the fact and is never an input.
- A transfer class is a plain sum, like a recruit class: expected college WAR a season by FV (`avOf` x `cwarPerAv`, the measure the
  portal tab has always used) over the graded transfers in; Out WAR, Net, Open and Re-signed / Kept WAR sit beside it, so one row
  holds who a school lost, who it kept and who it added. No new metric, so no gate; the forecasts (Xfer%, Lean) are scored by
  `scripts/watch_ledger.py`.
- Everyone gets an FV (Noah, Dec 6): an entrant no board row carries (he left the roster before ESPN or PFN listed him) gets the
  backup hurdle (data/cfb_backup_fit.json) on position, HS 247 composite and rank (ARK stars pack) and the level he left, shrunk toward 20
  by `slope` in data/cfb_portal_prov.json (`Prov` in cfb_portal_track.py; 2016-19 signees who entered: MSE 24.42 to 23.27, t 2.74, post
  hoc after the unshrunk grade ran hot, retest `cfb_portal_prov_unshrunk`), with the prov tag. Last cycle's moves (data/cfb_portal.json)
  with no FV take the board row at the new school, else the old one, else the same grade (`fill_past`). Specialists stay at 20.
- A player the declare ledger has as declared, with no commitment, is left off the portal (`drafted()` in cfb_portal_track.py): CFBD lists some declared seniors in the portal a day or two later (Eli Finley, Dec 14), so a portal report up to 3 days after the declaration does not undo it.
- One headline never puts a top player in the portal (Noah, Dec 23, after "Indiana Just Got LINKED to LAND Arch Manning in the Transfer
  Portal!" put Manning there): a rumour or landing-spot headline (linked, land, target, potential, fits, odds, an exclamation) is no entry
  (`reading()` in college_returns.py), and an entrant FV 45+ or a QB with half his team's snaps whose only reports are headlines counts once a
  second outlet or another day backs him, or CFBD, RotoWire or Noah lists him (`hold()` in cfb_portal_track.py). A held row stays off the
  tracker, the declare file and the news; a portal report the tracker drops comes off the declare history and its news item comes down.
- Portal FVs are not low as a group (Noah's question, Dec 23; `scripts/research/portal_fv_dec23/`, `prereg.md` first): entering changes no input, and 550
  past entrants (drafts 2021-24) were given 21.9 and became 22.0. A shift, a slope, a term for first and second years, one for quarterbacks and 247's
  transfer rating (`scripts/data/cfb_portal_ratings.json.gz`) all failed held out (retest `cfb_portal_fv_entrants`).
- A RotoWire portal exit within 3 days of his own declaration is no move (Charlie Becker, Dec 23: "plans to enter the transfer portal" the day
  ESPN had him declaring): `declared_exit()` in transactions.py drops the row, and news.py posts no RotoWire portal exit for a ledger player
  the tracker leaves off.
- Sweep of Jan 2 2027: the landing leans and a known status reach every entrant, roster backups and carried players
  too (`offRows` in fetch_cfb.mjs, `also` in `transferWatch`); transfer watch stays up until the January window closes (data/seasons). An ESPN roster backup
  (`src: 'espn'`) has no snaps, so cfb_recruit.mjs never counts him as on the board: he is a redshirt there, and next season's rosters read him, unless he is in
  the portal. A date before August on On3's wire or CFBD's list is an earlier cycle's. A return lock reported on two days backs itself (`held()`).
  Season records on the odds table count bowls and playoff games, and a team file prices a slate game at the game model's own number.
- `node scripts/cfb_rank.mjs --test` (build gate) runs the whole ranking on a made-up model: a deleted constant had thrown inside fetch_cfb's catch and left the
  ARK Ranking at Dec 23 for ten days with every run green. After a cut in a .mjs file, look for names still read (eslint `no-undef`).
- A false commitment or portal headline gets a case in `_test()` of cfb_portal_track.py (or college_returns.py's rules), never a
  hand fix in the data.

## HS ARK stars (every college player's high school grade)

- `scripts/arkstars_hist.py` grades past classes (2008 on) with the same index and cuts as the live recruit tabs, one row a
  recruit from ESPN's class lists, the 247 composite and On3's team commit lists (`scripts/on3_commits.mjs`; team id lists in
  `scripts/data/arkstars_on3_teams.json` and `arkstars_on3_extra.json`). Packs: `scripts/data/arkstars_hist_cfb.json.gz`,
  `arkstars_hist_cbb.json.gz`. No flag = the join only: `static/data/arkstars-cfb.json`, `arkstars-cbb.json` (by ESPN id, with
  `how` = how he was matched) and `data/arkstars_hs.json` ("Name|Team" -> stars). `--update` folds a new On3 pull in, `--pull`
  rebuilds every class (needs the full On3 cache), `--test` reruns the held-out tests into `data/arkstars_hist_research.json`
  (the Process "ARK stars" entry reads it). `.github/workflows/arkstars-hist.yml`: weekly pull, join after each board run.
- A table shows it with `{{ partial "hsark.html" (dict "sport" "cfb" "name" .name "team" .team) }}` under an `HS` header
  (portal, transfer watch, re-signed). No source lists him = 1 star; specialists get no grade. A change to how thin rows are
  graded must pass the forward test (fit 2011-19, test 2020-21) before it ships.

## NIL agencies (market > agencies, CFB and CBB)

- `data/agencies.json` is the ledger: one row a player or recruit and source (agency, agent, scope, source URL, date,
  confidence high / medium / low). "Family" = a relative handles his deals, "None" = a source says he has no agent. Never
  guessed: a player no source names stays out, and a named agent with no named firm stays out. Agency spellings are folded by
  `ALIAS` in `scripts/agencies.py`.
- `scripts/agencies.py` joins the ledger to the boards through the shared name matcher and writes `data/agencies_board.json`
  (the agencies and agency clients subtabs, `layouts/shortcodes/agencies.html`) and `static/data/agencies.json` (the agency
  line on player and recruit cards, `pcAgency` in gfx.js); process-refresh.yml reruns it. `--test` after a change.
- Drafted clients are tracked forward from the 2027 drafts, never backfilled (Noah, Nov 28): once a year's NFL / NBA draft is complete
  on ESPN, `record_drafts` in `scripts/agencies.py` writes every ledger college client who was picked to `data/agency_pros.json` with
  the agency on file that day and marks the year done; the board shows Drafted, 1st rd and Pro% (drafted / (drafted + college clients now)).
- The board shows tendency scores, not x/y/zNIL (Noah, Nov 28): plus scores, 100 = the average agency, 25 = one SD, each the agency's
  mean client value shrunk by (sum + k x mean) / (n + k). Deal+ = -zNIL / SD (paid above worth), Breakout+ = FV - mean FV at his ARK
  stars and class (CFB Deal t 1.73 and Breakout t 2.18 are under the ship bar, so since Dec 26 no score shows; retest
  `agency_tendency_cfb`). A score shows only for a sport where it passed the split-half test (`scripts/research/agencies_nov28/tendency.py`
  -> `research/agency_tendency.json`, p < .05 weighted and unweighted; rerun by hand when the ledger grows). Situation+ (FV growth),
  Reach+ (power-conference spot) and Stability+ (stayed) failed Nov 28; CBB had nothing pass. Recruits count for talent only.
  Agency+ (lead column, Nov 28) = mean of z-scored parts: Deal (COMPOSITE; Breakout+ left out, it measures the clients, Noah) as the shrunk edge sum(v - mu) / ((n + k) sd), times n
  only when above zero (Noah: big rosters not charged per player for a low score) + sent (pre-draft-process first-round picks); `components` in agencies.py; forward test 2022-24 -> 2025-26 sends in
  `scripts/research/agencies_nov28/compose.py` (research/agency_composite.json).
  The 2022-26 R1 backfill in agency_pros.json (`backfill: 1`) counts nowhere (Noah, Nov 28: sources too thin); sent starts 2027.
  Drafted counts only agencies signed before the draft process (declaring; Dec 1 football, Mar 15 basketball), never the pro agent.
  GFX: `buildAgency` (one agency) and `buildAgencyBoard` (the board), both 16:9.

## Payrolls (market > payrolls, free agents, contract value; soccer market > wages; Nov 28)

- `scripts/payrolls.py [nhl nba nfl mls soccer]` writes `data/payrolls/<lg>.json` from CapWages (NHL), Basketball-Reference
  contracts (NBA), nflverse's OverTheCap contracts (NFL; never fetch overthecap.com, its robots.txt bars AI agents, so no NFL dead
  money), ASA's MLSPA salaries (MLS) and Salary Sport's big five estimates (`scripts/soccer_wages.py`, labelled estimates, no
  efficiency). The board workflows rerun it with `--stale`; `--test` after a change. Tables: `layouts/shortcodes/payrolls.html`,
  `soccerwages.html`; team card `buildPayroll` in gfx.js (4:5).
- NBA (Jan 2 2027): a club page's parsed salaries must add up to its own Team Totals line or the last file stays (italic cells are not fully
  guaranteed deals and count); `nba_traded()` moves a contract with a trade in data/transactions/nba.json before Basketball-Reference does.
  Contract value (`contracts()` in nba_proj.py) reads data/payrolls/nba.json, live deals only, so payrolls run first in nba-xpm.yml. The minutes left
  of a season read this season's share of his club's games (`SHARE_K` 10; miss on minutes a club game 6.05 to 5.36, t -15.6); 1Y / 3Y and later contract years keep last season's.
- Surplus / Eff+ (value at the league's $ a win minus pay above the minimum) shows only where it passed held out
  (`research/payroll_efficiency.json`: NBA, NHL; NFL, MLS and wins over payroll failed, in data/retests.json). Surplus on OVR value failed (NBA t -1.27, NHL -1.36; `ovr_value.py`, retest `payroll_ovr_value`). Deal and Risk use the
  age curve in `research/payroll_aging.json` and show only where Surplus passed. Research in `scripts/research/payrolls_nov28/`.

## Pro team builder (NBA, NFL, NHL teams > team builder; Nov 28)

- `scripts/pro_builder.py` -> `static/data/builder/<lg>.json` and `data/pro_fa/<lg>.json` (free agent status and xYrs for the
  payrolls free agents view); runs after payrolls in nba-xpm.yml, nfl.yml, nhl.yml; `--test`. Page `probuilder.html`, GFX
  `buildProBuilder` (plan), `buildProWindow`, `buildProDepth` (4:5; badges a fixed right column, centred on the row). Each title names the
  season; OVR (`pbOvr`, static/data/ovr) beside every verdict row and depth node, team OVR in the head line and the window's plan cells,
  and the depth card ends in a band of OVR by unit, next season's needs and the verdict counts.
- Verdict = his next three seasons against the replacement his money buys at his position (`research/pro_builder_replace.json`,
  `scripts/research/pro_builder_nov28/replace.py`): the line on deals that came with a new team (the market) where it passes (NFL,
  NHL by position), else every new deal (NBA; the market line failed, t 1.38). Core = team top two, league top 15% in projected
  value, 31 or under; untouchable (Noah): never Trade or Let walk, the read's lean shown beside it (the override failed held out).
- Extend (LT) / Extend (ST) (Noah's call, Nov 29; EXTEND (LT) / (ST) on the cards): long = three seasons ahead and xYrs rounds to 2+; short = only the one-season read
  (`live1` in `research/pro_builder_short_long.json`, `short_long.py`) is ahead, or xYrs rounds to 1. The one-season read tied carry (t .4-.5).
- Future score failed against last season's record in all three leagues (`future.py`); the page shows value under contract by
  season, the top-ten window and Now / Window / Rebuild instead. xYrs: `term.py` (NFL OTC, NBA B-Ref signings; NHL xTerm).
  Retests: builder_verdict_nba_market, builder_old_nfl (34 and over, NFL t 1.73), builder_extend_short (one-season read ties carry), builder_age_pos (NFL t -3.76), builder_future_score, builder_dev_projection, builder_ovr_input (OVR as a verdict input failed
  Nov 28, `ovr_input.py`: NBA right calls .679 to .672, NHL .622 to .618).

## Runner exception (TEMPORARY until the TLS private feed, Dec 31 2026; Noah, Nov 30)

- GitHub Actions runners may GET `/data/teams/` past Cloudflare's challenge, nothing else: `scripts/gh_runner_allow.py` (site-stats.yml)
  keeps the `github_actions` IP list from api.github.com/meta and one skip rule (needs secret `CLOUDFLARE_WAF_TOKEN`; README
  "Runner exception"). `runner probe` workflow = one request, no retry. From Jan 1 2027 the script takes both down; then delete it.

## Season rollovers (calendar, phases, post days)

- One calendar per sport: `data/seasons/<sport>.json` (league dates `events`, step `keys`: phase, season, draft, class,
  post, esea...; site `steps`; `bumps` = hard-coded constants that follow a key). Read it through `scripts/season.py` /
  `scripts/season.mjs` (`--get cfb class` in workflows), never a new month cutoff. Phases: preseason, regular, postseason, offseason.
- `scripts/season_roll.py` (season-roll workflow, twice a day, catch-up safe) does each step once on its date: archive to
  `scripts/data/history/<sport>/<season>/`, bump constants (all or none, compiled and tested, put back on failure), run,
  alert (hand jobs, GitHub issue `lead` days ahead). State in `data/season_state.json`; ARKLOG > calendar shows it all.
  `python3 scripts/season_roll.py --plan` and `--on DATE --dry` rehearse; `--test` after any calendar change.
- A new hard-coded season constant goes in its sport's `bumps` (auto 0 when it needs a refit or new ids first). A
  year-named file a workflow commits uses a glob. Weekly post day = calendar `post` (rank_moves.py, fetch_cfb.mjs).
- Dates a league hasn't published carry `est: 1`; replace them when announced (NBA Finals/draft, NHL playoffs, ESEA S60...).

## Data sanity (Dec 7 2026, after five days of NHL 0-0-0 records)

- A green run can write nonsense, so every bot commit goes through `scripts/sanity.py staged` (called by check_build.py in
  GitHub Actions): a staged data file whose table flattened (a number that varied is now one value on every row), piled
  (half the rows on one new value: FV 20 floods), emptied, lost three quarters of its rows or went null is put back to the
  live copy, the rest of the run commits, and a note goes to `scripts/data/sanity/`. Not flagged: a file whose own season
  changed, or the ten days after an opener by the calendar. A real change it misreads goes in `skip` of `data/sanity.json`,
  never a switch-off; `expect` there lists what must hold in season (records and FV that vary). data_health.py `sanity`
  (3-hourly) opens "implausible data: <sport>" with needs-fix, so the daily fix task takes it, and dispatches the sport's
  workflow (fallback inputs first). `python3 scripts/sanity.py --test`; `backtest <date>` replays bot commits.
- Season states read the calendar: a new phase, season-year or window rule reads `scripts/season.py` / `season.mjs`
  (`covered()` keeps an old rule for dates the calendar does not reach), and workflow windows read `season.py --get`.

## Article views and favorites

- Every post shows its views and a "favorite" button with the platinum pixel ARK star and its favorite count in the post meta line (article page, home and
  /posts/): `layouts/partials/poststats.html` + `assets/js/poststats.js`, counted by the site Worker (`/api/posts`, Durable
  Object `PostStats` in `worker/site.js`). A view is one a visitor (hashed IP + user agent, salted per day) per article per day,
  bots and other origins skipped. A favorite is one per browser (random id in local storage) and can be taken back; per IP a day,
  5 favorites of one article and 40 clicks in all. No setup: a new post gets both by itself. Only articles from PROCESS #0 on show them (`postStatsFrom` in hugo.toml; Noah, Nov 28: older ones were not counted).
  Every star button (articles, list strip, your favs, songs, video.exe) uses one sprite: `--ark-star` (mask) and `--ark-star-on` (colour) on
  :root in style.css, a 9 x 9 grid drawn at 9 or 18 px only (never a fractional scale). Favoriting plays a pixel spark burst (none under reduced motion) and a quiet 8-bit blip made with WebAudio (Noah, Nov 28: star, not heart).
- `scripts/post_stats.py` (site-stats.yml, every 6 hours) samples the counts into `data/post_stats.json`; `scripts/milestones.py`
  reads it for the article milestones in ARKLOG. Process > ARKLOG > traffic has articles.exe (`layouts/shortcodes/articlestats.html`,
  in TABS traffic of `scripts/library_build.py`): one row an article, live counts, sorts on every header.
- Every count the site keeps (article views, video plays in the site players `video:<id>` on `/api/views`, song plays `/api/plays`,
  catalogue views) plus YouTube's own views is sampled by `scripts/count_stats.py` (site-stats.yml) into `data/count_stats.json`;
  Process > ARKLOG > traffic charts it (`countstats.html`: counts.exe, video.exe, songs.exe; Noah, Nov 29: all counts public).
- Article lists (home and /posts/) have a strip on top (`layouts/partials/postbar.html`, `assets/js/postbar.js`): search, type, tag,
  sort (newest, views, favorites) and a favorited toggle (this browser's stars). Type is the post's front matter `form` (board, method,
  research, analysis, essay, process, list, video, tool; `kind` is reserved by Hugo). Every post is on one page (`pagerSize = 100`).
  Tags are the search terms: give each post its sport, league, topic, metric names (xpm, fv, war) and teams or players it is about.
- video.exe (`layouts/partials/home-video.html`) has the same kind of strip under its channel buttons: find, tag, favorited (favs.js).
  Video tags are never typed per video: `data/video_tags.json` gives each channel its tags and a regex on the title adds the rest
  (ARKMIX -> arkmix); a new kind of video gets a rule there. The playing video's tags show on the LCD.

## articleGFX (every article)

- Every post has an articleGFX button (layouts/_default/single.html, `buildArticle` in assets/js/gfx.js): a 16:9 card with the
  title, each section's heading over a comma list of its key words, and the article's own figures. No tweet or post text (Noah, Nov 28: he writes his own).
- Each new article gets a `[gfx]` block in its front matter: `keys` = one comma list a section, in order (Noah, Nov 28: key words
  and taglines from the section, not lines from it). `python3 scripts/article_gfx.py`
  (in the build gate) checks every key word is in its section.
