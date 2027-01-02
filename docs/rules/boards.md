# Board rules

## Columns

- Only columns every player on the board has. Ranks are within the open tab and filters.
- Lead with the key stat for the context, then what it takes to read it:
  `RK | Player | ± | KEY | Pos | Team | Class/Age | Ht/Wt | sample | key's companions | other metrics | market/draft`.
  Boards: FV + Δ is the key. Team tables: `RK | ± | Team | Conf | KEY | G | rest`.
  Mock drafts lead with PICK, transactions with DATE.
- No name suffixes that duplicate a column.
- No stat-toggle tables (Noah, Nov 28 2026): never buttons, chips or selects that swap which stats a table shows or
  ranks by (VORA / ARKPM / offense, this week / rest of season, per 17 / per 60, a percentile span). Every stat is a
  sortable column in one fixed order; a header click ranks the board by that column (RK, ± and the position rank
  follow, a second click flips it). Phones scroll sideways with the name column pinned. Filters are only for row
  subsets (position, team, age, minutes, qualified, season). A stat some rows lack shows only when a filter leaves
  rows that all have it (a position chip). New boards follow this. Kept as choices: league scoring (PPR / half /
  standard) and switches between different sets of rows (5-man units / pairs, returners / kickers, awards).
- Injured starters stay atop the depth chart with a fill-in tag.
- A dash (no value) sorts last on every table, whichever way the column is sorted.
- OVR sits on every pro player board that reads forward (NBA matchups, on/off, backup watch with the starter's OVR, the
  predictive awards in every pro sport); never on the conviction awards, which rank this season's value alone (Dec 15 2026).
- True freshmen tabs (CFB, CBB) lead with FV, the prospect read, never the season stat (Noah, Dec 18 2026).
- All-time tables (Noah, Dec 18 2026): players, teams, offenses, defenses and coaches are scrolling tables in every sport,
  every header sorts, the name pinned on phones, no phone cards. The season in progress sits on the peak lists at its pace
  so far, tagged "to date", measured against its own regulars.
- Projected brackets mark a played game (Noah, Dec 20 2026): teal box edge, a pixel check by the winner, the final score in
  place of the chance, and the loser dimmed, on the page and the bracket GFX.

## Recruits

- Recruits show only current FV (whole number) and Y1 FV (CBB: IF NBA). No year 2-3 path on recruit cards or tables.
- Class tables, both sports, in this order: Recruit, ARK, Pos, Team, FV (the CBB header reads xFV), Y1 FV, xNIL, On% (CFB) or D-I% (CBB).
- A CFB recruit's FV is the recruit index score, the mean NFL outcome of recruits with his profile and the number the ARK
  stars are cut on (Noah, Dec 8 2026). xFV, the year-1 expectation (a recruit not on the board counts at 20), stays in
  the data for next season's roster and is not a column.
- Class tabs show uncommitted recruits with FV and the ARK lean in every sport.
- Class score = plain sum (top-end vs depth reweighting failed held out). A school's top three commits are ordered
  by ARK stars then FV, so a 5-star+ never drops out. CFB class points are sums of FV - 20 on the index score.
- Recruit boards: one team filter entry per team; Δ★ and Δ IND (ARK vs industry) columns.
- Signed and committed (Noah, Dec 5 2026): recruit tables carry sortable COM and SGN columns, a box each that fills
  solid teal with a check when it happens and stays an empty outline until then (`recbox.html`). Cards mark signed as a
  solid teal box with the check knocked out and committed as a lilac outline box with a check, with a small key on the
  table GFX and classGFX (`stMark` / `stKey` in gfx.js). The meaning is spelled out in hovers; no pen, pencil or bare checks.

## Tab names and groups

- "Standouts" tabs for season standouts. "Next up" = young players only (underclassmen; pro age cutoffs from
  `data/next_up_young.json`), leading with the breakout edge (CFB/NHL BO%), plus position, class, age and FV.
- ARKSV = season-only value; ARKSVAR boards.
- Group order and subtab rules are in CLAUDE.md ("ARKBOARD tabs").
- ARKRANKING and Standings are one page, Rank / Standings (Noah, Dec 7 2026); Predictions stays apart.
- Tab order follows the season state (Noah, Dec 7 2026): `data/tab_seasons.json` against the season calendars, so the
  bracket and bowls lead in the postseason, the portal and recruits in the offseason, the draft before the draft. The
  page order is the regular season. All-time tabs and past boards sit in a history group.

- Charts (Noah, Dec 11 2026): every sport page has players > charts, with a career chart and a scatter. Choosing a
  chart's metric or axis is the chart itself, so the no stat-toggle rule does not bar it; its filters still only pick rows.
  A career is drawn over the middle half of that season's qualified players (his own position where a position sets the
  metric's scale: NFL, CFB, NHL, soccer); two metrics on one scale share the plot, two scales take a panel each, never a
  second axis. The scatter carries each metric's spread along its edges. Player colours (`SER` in charts.js) are set to
  read apart for colour-blind readers, so a new one is checked against all the others.

## Odds and picks

- Free price sources only. Predictions is the only place for picks; sport pages keep xWins, season odds and
  power rankings. Never betting lines in the news feed.
- Market odds are a consensus, not one venue (Noah, Dec 1 2026): awards, futures and every other market number may
  read Polymarket US, Kalshi, Novig and sportsbook or public prices together wherever that makes the market number
  more accurate or improves a prediction model. This is a data-source rule only. Picks stay paper, free and with no
  real money, and a market input still enters a model only through its held-out gate (2026-27 stays a lockbox).
  Futures serve DraftKings alone since Dec 26 (the consensus missed the ship bar; every venue is still logged):
  `scripts/futures_markets.py` (`SERVED`, and the rule set for the consensus) and `scripts/futures_board.py`.
- Weekly board deltas use the 10 AM ET posting-day snapshot as the baseline.
- Class rankings list every board program in every class, schools with no commit too, and every commit On3's team
  lists name; commits the board does not grade count at their HS ARK stars (1 at the lowest) and FV 20, adding no
  class points (their points failed held out, Nov 28). classGFX shows leads, visits and offers on every card.
