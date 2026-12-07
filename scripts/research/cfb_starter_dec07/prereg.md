# Starters against pedigree backups in CFB FV (pre-registered Dec 7 2026, before any outcome is read)

Question (Noah, Dec 7): Deuce Bailey, a Coastal Carolina quarterback with 669 snaps and an FV of 21, grades below many
backups. Should a full starting season count for more against recruiting pedigree than it does now?

Already on file, read before writing this: the draft-day grade is calibrated across its range (drafts 2015-23, 7,041 rows,
20 to 30 given 20.6 became 20.8, se .1; data/fv_alltime.json check.bands), and the backup hurdle is calibrated by
recruiting rank band (2011-19 signees, scripts/research/backups_nov18: QB ranks 42-143 became 26.4, ranks 144-400 became 24.6,
unranked 20.8). Each side matches what it became, so the two orderings agree with outcomes on their own samples.

What neither sample can say is whether a quarterback with a starting season and no pedigree out-realizes a backup of the
same grade. That needs one sample holding both: every 2014-22 signee with his snaps and board grade the season before the
outcome window, undrafted included (the stored all-time rows are drafted players only).

Test: per player, outcome rfv on the shipped grade plus a starter term (snap share .5 or more, age and class held at the
shipped step), class held out, paired squared error t over players, 9 classes. QB first, then every position group (cross-sport
rule). Ships if QB t >= 2 and 6 of 9 classes win; any other position ships on its own gate with Holm over the groups.
Lockbox: no 2026-27 outcome is read.

Not run Dec 7: the rows need the full rebuild (scripts/cfb_fv_refit.mjs --wide plus scripts/cfb_espn_backups.mjs history), which
is not cached in the cloud runner. Registered in data/retests.json as a hand test.
