# More sources for the NFL draft board (Dec 21 2026)

Noah asked for more mock drafts and boards to feed the NFL draft board. Three are tried in this order, each on its own
gate, written here before any result was read.

## 1. DraftTek as an eleventh consensus board (`drafttek.py`)

DraftTek keeps every past draft's final pre-draft board (top 600). Its in-season boards are overwritten, so only finals
can be scored; the other boards with a final on file are PFF's big board (the last version dated before the draft) and
ESPN's prospect file (overall rank). Drafts 2020-26 (PFF's 2018-19 boards are stamped after the draft and are left out).

- Consensus: the live rule in fetch_cfb.mjs, the median of the boards with a board's depth + 10 for a player it leaves off.
- Base = PFF + ESPN; test = PFF + ESPN + DraftTek. Scored on every player on PFF or ESPN (the rows both versions rank).
- Outcome 1 (the mock): within-draft Spearman of the consensus with ln pick (undrafted 290), drafts 2020-26.
- Outcome 2 (FV): within-draft Spearman with NFL weighted AV a season through 2025, drafts 2020-23.
- Gate: paired t over drafts of the Spearman gain >= 2 on ln pick, and t > -1 on AV. Bootstrap share by draft beside it.
- Reported beside it, not gated: each board alone against both outcomes, and how many drafted players only DraftTek ranks.

## 2. The Huddle Report's scores as board weights (`huddle.py`)

Their 5-year tables (datawrapper datasets behind /big-board-5-year and /mock-5-year): each board's final score
against the draft, 2022-26. Read first whether a board's score repeats (each year against its mean of the years before,
boards with all five years). If it repeats, the weights still need a held-out test on our own boards, which needs each
board's ranks on past drafts: we hold those only for PFF, ESPN and DraftTek finals, and four of our ten boards (PFN,
Foster, Yahoo, Tankathon) are not scored there. No weight ships from this study alone.

## 3. Kalshi's draft markets in the mock (`kalshi.py`)

The settled 2026 markets on players drafted in the top 3, top 5, top 10 and round 1 (historical API, daily candles).
- Board chance: a logistic of 1{pick <= T} on ln consensus rank (PFF + ESPN finals, the live median rule), fit per
  threshold T on drafts 2020-25, applied to the 2026 boards.
- Market chance: the mid of the last daily candle before the draft (yes bid / ask), clipped to [.01, .99]; and a week out.
- Scored on the listed players of each market: log loss of board, market, and an equal log-odds blend; paired t over
  players (one draft, so players in it are not independent: read as one draft's evidence, like Kiper's final board).
- Gate: the market beats the board at t <= -2 on round 1 and top 10, and the blend does no worse than the market.
