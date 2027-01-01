# CFB FV: accolades as drivers (Jan 1 2027, registered before any run)

Noah asked whether all-conference teams (PFN's All-SEC, the conference's own), and then every accolade and superlative we can read,
can drive FV.

Sources, all public and read from Wikipedia with `scripts/cfb_fv_honors.py` and `scripts/cfb_fv_extras.py`, seasons 2017-22:
the postseason all-conference teams of every FBS conference with a page (level 3 / 2 / 1), the All-America page (selectors), and
each conference season article (players of the week, preseason all-conference, preseason All-America lists and award watch lists,
conference season awards, All-Americans), plus the national season article (Heisman voting points, national award winners).
PFN's own all-conference teams have no history before this season, so they cannot be tested.

Arms (candidate stage of scripts/cfb_fv_refit.mjs, `--eval --stage=cand --gates`, PFN classes 2019-23, one class held out, the
weight per SD picked on the training classes): potw, potwB, pre, preB, awd, aam, hon, honB, honY, heis, natl, and the earlier
all-conference keys on these classes (acf, acfB, acfMax, acfY, aaB); each pooled and at each position group.

Gate: fold t at the ship bar (|t| >= 2.45, data/gate_bar_research.json), with the within-position Spearman, top-32 and forward
checks not worse. Nothing else is tried after the runs are read; a near miss goes to data/retests.json.
