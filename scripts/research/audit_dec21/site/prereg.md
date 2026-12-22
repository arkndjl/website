# Site area, Dec 21 2026: tests registered before any of them is scored

Two registered retests from data/retests.json come due here. No season after 2025-26 (NFL and CFB 2025, MLS 2026) is read.

## 1. awards_market_consensus

Question: does the award blend (scripts/awards.py, MKT_W .95 on the market) forecast the winner better when the market is
the Polymarket and Kalshi consensus than when it is Polymarket alone?

What exists: Kalshi's public history was listed (event names, counts and dates only) before this was written. It holds
award events for 2025-26 alone. No 2024-25 award event is served, so the retest's second season is missing and nothing
can be tuned; nothing is. Races with both venues and with saved model rows that carry names (the Nov 19 rows, `box`):
NBA MVP, DPOY and ROY 2026, NFL MVP and offensive rookie 2025, Heisman 2025. Six races, three checkpoints each.

- Polymarket: scripts/data/poly_hist, price on the checkpoint day (`asof` of the day after, as in a1_award_market.py),
  made to sum to one. A race where Polymarket was not liquid at a checkpoint loses that checkpoint for both arms.
- Kalshi: daily bid and ask close, `asof()` of futures_blend_dec01/kalshi_hist.py (the same day rule).
- Consensus: the rules of scripts/futures_markets.py. Polymarket counts at weight 1, Kalshi at its quote weight, a
  player's number is the weighted mean of his log-odds over the venues that list him, then one log-odds shift sets the
  sum to one. A player only one venue lists keeps that venue's number.
- Both arms use `blend()` of a1_award_market.py at w = .95, floor .001.
- Measure: log loss of the winner, averaged over a race's checkpoints, consensus minus Polymarket, paired by race.
- Gate: t <= -2 over the six races, and the mean is worse in no sport. NHL has saved rows with no names, so it cannot
  run through the blend. Its guard is the market's own price on the winner for Hart, Norris, Vezina and Calder 2026.
- One test. If it passes, `attach_market()` moves to the consensus. If it fails, the retest gets a new date after the
  2026-27 awards, since the venue rows are logged from now on.

## 2. payroll_surplus_mls

The test in scripts/research/payrolls_nov28/test.py exactly as written there, on the panel mls_panel.py builds with the
2026 table added. Gate as registered: Surplus on g+ beats record plus payroll on held-out next-season points a game at
t <= -2 and is better in most seasons. One test.

Holm over the two.

## Results, Dec 21 2026

1. Failed. Six races, 14 checkpoints (Polymarket had no liquid price at the others): winner log loss 1.1674 on Polymarket
   alone and 1.2292 on the consensus, t 2.20 by race with the consensus worse in five of six. The NHL guard, on three
   trophies, read -.037 for the consensus. `attach_market()` stays on Polymarket (award_consensus.json).
2. Not run here. The soccer and tennis area of the same audit ran it first (t -.23, retest payroll_surplus_mls_2027),
   so Holm is over one test.
