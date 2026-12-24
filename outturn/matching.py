"""Identifier-blind blocking and scoring. No reference or source ordinal enters X."""

from time import perf_counter

import numpy as np
from sklearn.metrics import average_precision_score

K = 8
SEED = 73
NAMES = [
    "log gap",
    "relative gap",
    "exact",
    "log multiplicity",
    "log order",
    "log payment",
    "nearest tie",
]
GRID = [0, 0.1, 0.25, 0.5, 0.7, 0.8, 0.9, 0.95, 0.98, 0.99, 0.995, 0.999, 1]


def block(expected, paid, k=K):
    """Stable input order breaks equidistant ties. Shuffle the payment pool first."""
    if len(paid) < k:
        raise ValueError("Candidate pool too small")
    order = np.argsort(paid, kind="stable")
    sorted_values = paid[order]
    pivots = np.searchsorted(sorted_values, expected)
    positions = pivots[:, None] + np.arange(-k, k)
    valid = (positions >= 0) & (positions < len(paid))
    indices = order[positions.clip(0, len(paid) - 1)]
    gaps = np.abs(paid[indices] - expected[:, None])
    gaps[~valid] = np.iinfo(np.int64).max
    best = np.argsort(gaps, axis=1, kind="stable")[:, :k]
    return np.take_along_axis(indices, best, axis=1)


def features(expected, amounts, multiplicity):
    x = expected[:, None]
    gap = np.abs(amounts - x)
    tie = (gap == gap.min(axis=1, keepdims=True)).sum(axis=1, keepdims=True)
    return np.stack(
        np.broadcast_arrays(
            np.log1p(gap),
            gap / np.maximum(np.maximum(x, amounts), 1),
            gap == 0,
            np.log1p(multiplicity),
            np.log1p(x),
            np.log1p(amounts),
            tie,
        ),
        axis=-1,
    ).reshape(-1, len(NAMES))


def pairs(frame):
    t = perf_counter()
    expected = frame.expected.to_numpy(dtype=np.int64)
    shuffle = np.random.default_rng(SEED).permutation(len(frame))
    paid = frame.paid.to_numpy(dtype=np.int64)[shuffle]
    indices = block(expected, paid)
    _, inv, counts = np.unique(paid, return_inverse=True, return_counts=True)
    X = features(expected, paid[indices], counts[inv[indices]])
    # Ground truth enters only here, after retrieval and feature construction.
    y = shuffle[indices] == np.arange(len(expected))[:, None]
    return X, y, paid[indices], perf_counter() - t


def rank(scores, y):
    idx = np.argsort(-scores, axis=1, kind="stable")
    top = np.take_along_axis(scores, idx, axis=1)
    correct = np.take_along_axis(y, idx, axis=1)
    return idx, correct, top[:, 0], top[:, 0] > top[:, 1]


def decision(correct, accepted):
    tp = int((correct & accepted).sum())
    fp = int(accepted.sum()) - tp
    n = len(accepted)
    precision = tp / max(1, tp + fp)
    recall = tp / n
    return dict(
        precision=precision,
        recall=recall,
        f1=2 * tp / (n + tp),
        coverage=(tp + fp) / n,
        false_rate=fp / n,
        correct=tp,
        wrong=fp,
        abstained=n - tp - fp,
    )


def sweep(scores, y):
    _, hits, confidence, unique = rank(scores, y)
    return [dict(threshold=t, **decision(hits[:, 0], unique & (confidence >= t))) for t in GRID]


def select(curve):
    eligible = [r for r in curve if r["precision"] >= 0.99]
    return (
        max(eligible, key=lambda r: (r["coverage"], r["precision"], r["threshold"]))["threshold"]
        if eligible
        else None
    )


def report(scores, y, threshold):
    idx, hits, confidence, unique = rank(scores, y)
    accepted = (
        unique & (confidence >= threshold) if threshold is not None else np.zeros(len(y), bool)
    )
    pair_accept = np.zeros_like(y)
    pair_accept[np.arange(len(y)), idx[:, 0]] = accepted
    return dict(
        threshold=threshold,
        **decision(hits[:, 0], accepted),
        top1=float(hits[:, 0].mean()),
        top3=float(hits[:, :3].any(axis=1).mean()),
        ap=float(average_precision_score(y.ravel(), scores.ravel())),
        matrix=[
            [int((~y & ~pair_accept).sum()), int((~y & pair_accept).sum())],
            [int((y & ~pair_accept).sum()), int((y & pair_accept).sum())],
        ],
    )
