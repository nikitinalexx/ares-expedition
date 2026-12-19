"""Rank metrics shared by the value trainers and evaluators.

The outcome label is ordinal: win=1, draw=0.5, loss=0. A draw is not a loss and not a win. The old ROC AUC helpers
treat `label > 0.5` as positive (so draws counted as negatives) and `train_value.auc` used an unstable sort without
averaging tied scores (audit L903/L911). This implementation uses a weighted rank formulation: a draw carries half the
positive mass and half the negative mass, same-row (self) pairs are excluded, and tied scores contribute 0.5.
"""
import numpy as np


def auc(scores, labels):
    scores = np.asarray(scores, dtype=np.float64).reshape(-1)
    labels = np.asarray(labels, dtype=np.float64).reshape(-1)
    if scores.shape != labels.shape:
        raise ValueError("scores and labels must have the same length")
    if len(scores) == 0:
        return float("nan")
    if not np.all(np.isfinite(labels)):
        raise ValueError("labels must be finite")
    if np.any(labels < 0.0) or np.any(labels > 1.0):
        # Callers of fit_value metrics sometimes pass arbitrary regression labels: preserve the historical binary
        # threshold at 0.5 (tie-averaged) instead of rejecting the diagnostic.
        positive = (labels > 0.5).astype(np.float64)
        negative = 1.0 - positive
    else:
        positive = labels.copy()
        negative = 1.0 - labels
    total_pos = float(positive.sum())
    total_neg = float(negative.sum())
    if total_pos <= 0.0 or total_neg <= 0.0:
        return float("nan")
    order = np.argsort(scores, kind="mergesort")
    sorted_scores = scores[order]
    sorted_pos = positive[order]
    sorted_neg = negative[order]
    numerator = 0.0
    cumulative_negative = 0.0
    index = 0
    n = len(scores)
    while index < n:
        end = index + 1
        while end < n and sorted_scores[end] == sorted_scores[index]:
            end += 1
        group_pos = float(sorted_pos[index:end].sum())
        group_neg = float(sorted_neg[index:end].sum())
        numerator += group_pos * (cumulative_negative + 0.5 * group_neg)
        cumulative_negative += group_neg
        index = end
    # Remove the same-row pseudo-pairs (a draw's half-positive and half-negative copies share one score: 0.5 tie).
    self_pairs = float(np.sum(positive * negative))
    numerator -= 0.5 * self_pairs
    denominator = total_pos * total_neg - self_pairs
    if denominator <= 0.0:
        return float("nan")
    return float(numerator / denominator)
