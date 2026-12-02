# College basketball FV distribution: registered tests (Dec 2 2026, written before any of them ran)

Noah's question: the board's grades sit in a narrow band (the top three at 50 to 52 on Dec 2) while the all-time list's
draft-day grades run to 80. Can the distribution change in a way that is more accurate against what players became?

## Rows and scoring

- In-season boards 2009-10 to 2015-16 (every player whose college ended by 2020, six NBA seasons or more), rebuilt on
  Dec 1, Jan 1, Feb 1 and Mar 1 from Barttorvik's game logs as `scripts/cbb_live_backtest.py` rebuilds them. Every grade
  holds out the player's college class (five class folds, shipped drivers and penalties), the board stage too.
- Draft boards on each date are simulated the way `cbb_fit.preseason_sim` does it, from the 2022-26 No Ceilings version
  nearest the date against ESPN's final board, five draws a season, seed 7.
- Outcome: realized FV (`cbb_fit.xpm_fv`, whole career). Forward look: the 2016-17 to 2019-20 boards on the six-season
  outcome (`horizon_fv`), shipped model.
- The headline under test is the unstretched mean (`fvx`). The display stretch above the knot is Noah's rule and is not
  under test.
- Gate for any change to the headline: squared error against the outcome on each board's top 300 by the shipped headline,
  per-season mean difference, t <= -2 across the seven seasons, better in 5 of 7, the top 25 of each board not worse
  (mean squared error), and the forward seasons not worse. Calibration layers are fit with the scored season held out.
- Gate for any change to the outcome odds (`fvd`): ranked probability score over the five tiers, same rows, same rule.
- One family: Holm over the candidates below (k = 9).

## Candidates

A. Calibration by date. Measure first: the top 10 and top 25 headline against what they became on each date, and the
   slope of outcome on headline over the top 300.
   - A1 one calibration map a date (the `emap_cal` form, fit on that date's simulated boards) in place of the blend of the
     preseason map and the season-end map by minutes weight.
   - A2 the season-end map's weight by season share elapsed instead of each player's minutes weight.
   - A3 a uniform stretch of the headline about the board's top-300 mean (1.1, 1.25) and a top-only stretch above 40
     (reference: the Dec 2 audit found 1.25 on draft-day grades worse in 11 of 11 classes).
B. June rank forecast. The stage forecasts a listed player's June rank from today's rank alone. On the dated No Ceilings
   boards 2022-26 (target: `cbb_fit.june_ranks`), leave one draft out:
   - B1 add the model's in-season score against the score typical for his rank (production the boards have not priced).
   - B2 add age and class.
   - B3 the spread by date before the 120-day cut (now one first-board map until late February).
   Gate: log score a row, t <= -2 clustered by draft, 4 of 5 drafts. A pass then has to hold on the headline gate above
   through the simulated boards, or, where the simulation cannot carry it, on the 2022-26 draft slot.
C. Outcome odds. Reliability of P(60+), P(50+), P(under 30) on each date's top 25 and top 100, then spread terms the fit
   has not had on in-season rows: C1 minutes weight (how much of the grade is this season), C2 age against class.
D. Recruit boards. The top-five gap found on the 2009-16 classes (51.0 became against about 45 graded): forward on the
   2017-21 classes with the shipped fit. D1 a top-five term in the value part ships only if the forward classes show the
   same gap (mean residual of the top five t >= 2 on the forward classes alone) and the class-held-out error is not worse.

## What is not under test

The mean as the headline, the 20-80 outcome scale, the stretch, the driver sets of the two models (the Nov 26 refit),
the minutes weights k (tested Nov 23).
