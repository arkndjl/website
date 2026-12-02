# Futures blend weights and the venue consensus (Dec 1 2026)

Registered before any row was built or scored. Nothing here reads a 2026-27 outcome.

## Question

1. For each sport and futures market with a closed season of market history, the weight w on the ARK season sim in
   p = sigmoid(w x logit(ARK) + (1 - w) x logit(market)), and whether that blend beats the market alone.
2. Whether a consensus of venues (Polymarket and Kalshi, equal weight in log-odds) is a better market number than
   Polymarket alone.

## Rows

One row a team and checkpoint: the sim's chance from walk-forward ratings (the harnesses of
`scripts/research/sweep_nov19/markets/s1_*.py` and the frozen preseason sims of `scripts/futures_backtest.py`), the
market's price on the checkpoint day (Polymarket global closed events, `scripts/poly_hist.py`; Kalshi daily candles,
bid / ask close of the day before), and what happened.

- NFL playoffs: 2024 and 2025, before weeks 1, 5, 9, 13, 15, 17.
- NBA playoffs: 2024-25 and 2025-26, opening night (the frozen preseason sim; top eight a conference by wins, the
  play-in not modelled).
- NHL playoffs and Stanley Cup: 2024-25 and 2025-26, the sim backtest's checkpoints.
- CFB playoff field: 2024 and 2025 where the harness has the season, weeks 6, 9, 12.
- CBB: no walk-forward tournament sim harness with dated checkpoints; not run here (retest `fwd_futures_blend_cbb`).

Market rules as the earlier S1 tests: a checkpoint counts only when the Yes prices sum to within 25% of the slots;
a market price is used raw for qualifier markets and scaled to 1 for a title. All chances clipped to .001 / .999.

## Fit and gate

- w on a grid 0 to 1 by .01, by sport and market, minimising log loss on the earlier season (tune); scored on the
  later season (held). One season only: w is reported as in-sample and nothing is tested.
- Blend gate: held log loss of the blend below the market's, paired by row, t clustered by team, t <= -2. A pass
  means the fitted w is published as tested; anything else is published as fitted, not proven.
- Consensus gate: on rows with both venues, log loss of the consensus below Polymarket's, t clustered by team-season,
  t <= -2 pooled over sports, and not worse in any sport at t >= 2. The board's consensus is a data rule and does not
  wait on this; the result decides whether the consensus is called tested.
- Reported as it comes out: w tune, w on all rows, log loss of sim / market / blend, t, n rows, n teams.
- TLS Fantasy's frozen 2026-27 weights (NFL .212, NBA .257, from the win-total backtest) are not changed by this.

## Deviations and notes (written after the run)

- Polymarket's NBA playoff market opened two days after opening night in 2025-26 and in February in 2024-25, so the
  NBA rows are Kalshi only, one season. Polymarket's 2024 NFL market opened in November (week 13 only), and its
  college football playoff prices never met the sum rule, so CFB is Kalshi 2025 only. Kalshi lists no NHL playoff
  qualifier history.
- Status words in data/futures_blend.json: tested, not proven, one season.
