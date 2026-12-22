#!/usr/bin/env python3
# Copyright (c) 2025-2026 Noah Dengler. All rights reserved. See LICENSE.
"""A small gradient boosted residual in numpy (no sklearn here): depth-2 trees on quantile bins, squared loss on the
clipped residual, shrinkage `lr`, at least `leaf` games a leaf."""
import numpy as np


def _best(Xb, g, idx, leaf, nb):
    """best single split of rows idx on binned features: (gain, feature, bin)"""
    best = (0.0, None, None); G = g[idx].sum(); n = len(idx)
    if n < 2 * leaf:
        return best
    base = G * G / n
    for j in range(Xb.shape[1]):
        b = Xb[idx, j]
        cs = np.bincount(b, weights=g[idx], minlength=nb).cumsum(); cn = np.bincount(b, minlength=nb).cumsum()
        ok = (cn >= leaf) & (n - cn >= leaf); ok[-1] = False
        if not ok.any():
            continue
        gain = np.where(ok, cs ** 2 / np.maximum(cn, 1) + (G - cs) ** 2 / np.maximum(n - cn, 1) - base, 0.0)
        k = int(gain.argmax())
        if gain[k] > best[0]:
            best = (float(gain[k]), j, k)
    return best


def fit(X, r, rounds=100, lr=0.05, leaf=200, nb=16, shrink=50.0):
    """returns (edges, trees). A leaf's value is its mean residual shrunk by n / (n + shrink)."""
    edges = [np.unique(np.quantile(X[:, j], np.linspace(0, 1, nb + 1)[1:-1])) for j in range(X.shape[1])]
    Xb = np.column_stack([np.searchsorted(e, X[:, j], side='right') for j, e in enumerate(edges)])
    f = np.zeros(len(r)); trees = []; all_ = np.arange(len(r))
    val = lambda idx, g: g[idx].sum() / (len(idx) + shrink)
    for _ in range(rounds):
        g = r - f
        _, j, k = _best(Xb, g, all_, leaf, nb)
        if j is None:
            break
        L = all_[Xb[:, j] <= k]; Rr = all_[Xb[:, j] > k]; node = {'j': j, 'k': k, 'kids': []}
        for part in (L, Rr):
            _, j2, k2 = _best(Xb, g, part, leaf, nb)
            if j2 is None:
                node['kids'].append({'v': lr * val(part, g)})
            else:
                a = part[Xb[part, j2] <= k2]; b = part[Xb[part, j2] > k2]
                node['kids'].append({'j': j2, 'k': k2, 'v': [lr * val(a, g), lr * val(b, g)]})
        trees.append(node); f += _tree(node, Xb)
    return edges, trees


def _tree(node, Xb):
    out = np.zeros(len(Xb)); left = Xb[:, node['j']] <= node['k']
    for side, kid in zip((left, ~left), node['kids']):
        if 'j' in kid:
            l2 = Xb[:, kid['j']] <= kid['k']; out[side & l2] = kid['v'][0]; out[side & ~l2] = kid['v'][1]
        else:
            out[side] = kid['v']
    return out


def predict(model, X):
    edges, trees = model
    Xb = np.column_stack([np.searchsorted(e, X[:, j], side='right') for j, e in enumerate(edges)])
    return sum((_tree(t, Xb) for t in trees), np.zeros(len(X)))
