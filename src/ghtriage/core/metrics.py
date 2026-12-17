"""Metrics. Pure functions over (prediction, truth, confidence) triples.

Accuracy alone is a bad summary of a classifier you intend to gate on:

  macro-F1  treats a rare class as seriously as a common one, so a model that
            quietly never predicts "docs" cannot hide behind the bug majority.
  ECE       expected calibration error -- the gap between stated confidence and
            observed accuracy, weighted by bucket size. This is the number that
            says whether a confidence gate means anything at all.
  Brier     squared error on a probability. 0.25 is what you get by always
            saying 0.5, so anything above that is worse than shrugging.
  coverage  what fraction you answered at all, once abstention is allowed.
"""

from __future__ import annotations

from dataclasses import dataclass

BUCKETS = [(0.0, 0.2), (0.2, 0.4), (0.4, 0.6), (0.6, 0.8), (0.8, 1.01)]


def accuracy(pairs) -> float:
    """pairs: iterable of (predicted, truth)."""
    pairs = list(pairs)
    if not pairs:
        return 0.0
    return sum(1 for p, t in pairs if p == t) / len(pairs)


def per_class(pairs) -> dict:
    """Precision, recall and F1 for every class that appears in either column."""
    pairs = list(pairs)
    classes = sorted({t for _, t in pairs} | {p for p, _ in pairs})
    out = {}
    for cls in classes:
        tp = sum(1 for p, t in pairs if p == cls and t == cls)
        fp = sum(1 for p, t in pairs if p == cls and t != cls)
        fn = sum(1 for p, t in pairs if p != cls and t == cls)
        precision = tp / (tp + fp) if tp + fp else 0.0
        recall = tp / (tp + fn) if tp + fn else 0.0
        f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
        out[cls] = {"precision": precision, "recall": recall, "f1": f1,
                    "support": sum(1 for _, t in pairs if t == cls)}
    return out


def macro_f1(pairs) -> float:
    stats = per_class(pairs)
    supported = [s for s in stats.values() if s["support"]]
    if not supported:
        return 0.0
    return sum(s["f1"] for s in supported) / len(supported)


def confusion(pairs) -> dict:
    table: dict = {}
    for predicted, truth in pairs:
        table.setdefault(truth, {}).setdefault(predicted, 0)
        table[truth][predicted] += 1
    return table


def calibration(triples) -> list:
    """triples: (predicted, truth, confidence). One row per confidence bucket."""
    rows = []
    for low, high in BUCKETS:
        bucket = [(p, t, c) for p, t, c in triples if low <= c < high]
        if not bucket:
            rows.append({"range": (low, min(high, 1.0)), "n": 0,
                         "mean_confidence": None, "accuracy": None, "gap": None})
            continue
        mean_conf = sum(c for _, _, c in bucket) / len(bucket)
        acc = sum(1 for p, t, _ in bucket if p == t) / len(bucket)
        rows.append({"range": (low, min(high, 1.0)), "n": len(bucket),
                     "mean_confidence": mean_conf, "accuracy": acc,
                     "gap": mean_conf - acc})
    return rows


def ece(triples) -> float:
    """Expected calibration error: bucket size-weighted |confidence - accuracy|."""
    triples = list(triples)
    if not triples:
        return 1.0
    total = 0.0
    for row in calibration(triples):
        if row["n"]:
            total += (row["n"] / len(triples)) * abs(row["gap"])
    return total


def brier(pairs) -> float:
    """pairs: (probability, actual_bool). Lower is better; 0.25 = always 0.5."""
    pairs = list(pairs)
    if not pairs:
        return 1.0
    return sum((p - (1.0 if a else 0.0)) ** 2 for p, a in pairs) / len(pairs)


def selective(triples, gates=(0.0, 0.3, 0.5, 0.55, 0.7, 0.9)) -> list:
    """Coverage vs accuracy as the abstention gate rises."""
    triples = list(triples)
    rows = []
    for gate in gates:
        kept = [(p, t) for p, t, c in triples if c >= gate]
        rows.append({
            "gate": gate,
            "coverage": len(kept) / len(triples) if triples else 0.0,
            "accuracy": accuracy(kept) if kept else None,
        })
    return rows


@dataclass
class Latency:
    p50: float
    p95: float
    max: float

    @classmethod
    def of(cls, values) -> Latency:
        values = sorted(values)
        if not values:
            return cls(0.0, 0.0, 0.0)
        return cls(
            values[len(values) // 2],
            values[min(len(values) - 1, int(len(values) * 0.95))],
            values[-1],
        )

    def as_dict(self) -> dict:
        return {"p50": self.p50, "p95": self.p95, "max": self.max}
