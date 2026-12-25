"""Detector metrics. Results are reported per source, never only combined."""

from collections import defaultdict
from dataclasses import dataclass
from typing import Any

import numpy as np
from sklearn.metrics import average_precision_score, precision_recall_curve, roc_auc_score


@dataclass(frozen=True)
class Row:
    label: int
    score: float
    source: str
    pair_id: str | None
    realistic: bool


def best_threshold(labels: list[int], scores: list[float]) -> float:
    """The score cut-off with the highest F1. Use validation data only."""
    precision, recall, thresholds = precision_recall_curve(labels, scores)
    f1 = 2 * precision * recall / np.maximum(precision + recall, 1e-12)
    return float(thresholds[int(np.argmax(f1[:-1]))])


def calibration_error(labels: list[int], scores: list[float], bins: int) -> float:
    """Expected calibration error: gap between mean score and bug rate, weighted by bin size."""
    values, truth = np.asarray(scores, float), np.asarray(labels, float)
    index = np.minimum((values * bins).astype(int), bins - 1)
    total = 0.0
    for b in range(bins):
        inside = index == b
        if inside.any():
            total += inside.mean() * abs(values[inside].mean() - truth[inside].mean())
    return float(total)


def pair_accuracy(rows: list[Row]) -> float | None:
    """How often the buggy version scores above its fix. A tie counts as half."""
    pairs: dict[str, dict[int, float]] = defaultdict(dict)
    for row in rows:
        if row.pair_id:
            pairs[row.pair_id][row.label] = row.score
    outcomes = [
        1.0 if p[1] > p[0] else 0.5 if p[1] == p[0] else 0.0 for p in pairs.values() if len(p) == 2
    ]
    return float(np.mean(outcomes)) if outcomes else None


def measure(rows: list[Row], threshold: float, fixed_precision: float, bins: int) -> dict[str, Any]:
    labels, scores = [r.label for r in rows], [r.score for r in rows]
    result: dict[str, Any] = {
        "n": len(rows),
        "positives": sum(labels),
        "prevalence": sum(labels) / len(rows),
    }
    if len(set(labels)) < 2:  # ranking metrics are undefined with one class
        return result
    precision, recall, _ = precision_recall_curve(labels, scores)
    allowed = recall[:-1][precision[:-1] >= fixed_precision]
    flagged = [s >= threshold for s in scores]
    true_positives = sum(f and bool(y) for f, y in zip(flagged, labels, strict=True))
    result |= {
        "pr_auc": float(average_precision_score(labels, scores)),
        "roc_auc": float(roc_auc_score(labels, scores)),
        "f1": 2 * true_positives / max(1, sum(flagged) + sum(labels)),
        f"recall_at_precision_{fixed_precision}": float(allowed.max()) if len(allowed) else 0.0,
        "calibration_error": calibration_error(labels, scores, bins),
        "pair_accuracy": pair_accuracy(rows),
    }
    return result


def report(rows: list[Row], threshold: float, fixed_precision: float, bins: int) -> dict[str, Any]:
    """Metrics for each source and for the realistic-prevalence subset."""
    subsets = {
        source: [r for r in rows if r.source == source]
        for source in ("mined", "synthetic", "bugsinpy")
    }
    subsets["realistic"] = [r for r in rows if r.realistic]
    return {
        name: measure(subset, threshold, fixed_precision, bins)
        for name, subset in subsets.items()
        if subset
    }
