#!/usr/bin/env python3
# Copyright (c) 2025-2026 Noah Dengler. All rights reserved. See LICENSE.
"""prereg.md, the ARK order's head to head: the series chance as it is now served (five terms) with the order's own head to head
weight on top (data/arkrank_factors.json, fit on the three-term model), and refit beside the five -> results_h2h.json."""
import json
import pickle

import numpy as np

import family_a as FA
import esea_rate


def main():
    C = FA.ROOT / "scripts" / ".cache" / "cs2"
    S = FA.T(pickle.load(open(C / "audit_rows.pkl", "rb")))
    F = pickle.load(open(C / "audit_feats.pkl", "rb"))
    X = np.column_stack([S.X, F["ridge"]])
    q0, _ = S.pred(X)
    w = esea_rate.factors()["h2h"] or json.loads((FA.HERE / "results_h2h.json").read_text())["served weight"]
    add = np.where(S.top, w["top"], w["rest"]) * F["h2h"]
    q1 = 1 / (1 + np.exp(-(np.log(q0 / (1 - q0)) + add)))
    q2, wr = S.pred(np.column_stack([X, F["h2h"]]))
    res = {"served weight": w, "as served": S.cmp(q1, q0), "refit beside the five": dict(S.cmp(q2, q0), w=wr)}
    (FA.HERE / "results_h2h.json").write_text(json.dumps(res, indent=1))
    print(json.dumps(res, indent=1))


if __name__ == "__main__":
    main()
