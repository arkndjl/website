# The ship bar, fit on the site's own record of tests (Dec 26 2026)

Written before any number below was computed.

Question (Noah, Dec 26): is there a less arbitrary bar than t = 2 (or -2 on a loss)?

Record: every held-out test the site has written down with a before, an after and a t, in the merged pull
request bodies (scripts/data/arklog_prs.json.gz) and in data/retests.json. A clause counts when it reads
"<metric> <a> to <b> ... t <x>" inside one sentence. It is signed by the metric: a loss (log loss, error,
MSE, RMSE, MAE, squared error, deviance, Brier, pinball, miss) improved when b < a, a score (R2, r, accuracy,
right calls, Spearman, AUC) when b > a, and the signed value is +|t| when it improved and -|t| when it did not.
A clause whose metric is neither is dropped. The same (a, b, |t|) counted twice is one test.

Model: two groups, the way Efron's local false discovery rate is built. f(z) is the density of every signed t,
fit by a Poisson regression on a histogram (bins of .2, a cubic polynomial in z and exp tails, i.e. Lindsey's
method). The null is N(d0, s0^2), fit by central matching on |z| < 1.5, which lets the null be wider than
N(0, 1) when few folds, forms picked from a grid and correlated folds make chance t's larger than nominal.
pi0 comes from the same match. lfdr(z) = pi0 phi0(z) / f(z).

Bar: the smallest z > 0 at which lfdr(z) <= .5, the point past which an idea that read z is more likely real
than chance, which is the Bayes rule when shipping noise and missing a real gain cost the same. Also reported:
lfdr <= .2 (Efron's convention) and the tail Fdr at each, and the bar under the theoretical null N(0, 1).
Uncertainty: 1,000 bootstrap draws of the record, resampled by pull request.

Replication check: tests the record ran twice (a held test and a later confirm or retest) are listed with the
posterior mean of the first read under the fit, to see whether the fit's shrinkage matches what happened.

What changes: the bar replaces t = 2 for single tests. Because pi0 is fit on every test the site has run,
lfdr already prices how many ideas are tried, so it also replaces Holm inside a family (Efron 2007, 2010).
Gates other than t (team guards, sign on tune and held, top-50 not worse, most seasons) stay as written.
Ideas whose only miss was t, inside the new bar, are listed and rechecked on the current code before any ships.
