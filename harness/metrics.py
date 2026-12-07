"""Phase 2 metrics: uncertainty, cost, calibration, abstention quality.

The Phase 1 harness reported point estimates. A point estimate of
critical recall on 54 cases is a claim without a width; this module
adds the widths and the decision-relevant transforms:

- bootstrap 95% confidence intervals (case resampling, seeded, so a
  run is reproducible) for accuracy and per-class recall;
- cost-weighted error under a published cost matrix -- in this domain
  errors are not symmetric: calling a critical deviation minor hides
  a safety signal, calling a minor one critical costs review time.
  The matrix lives in ``config/thresholds.json`` and is defended in
  ``docs/methodology.md``; an abstention costs the price of a human
  review, charged flat;
- calibration: the systems state a confidence with every draft, so
  the stated confidence is itself scored -- a reliability table and
  the expected calibration error (ECE) over non-abstained drafts;
- abstention precision: of the cases a system declined, how many were
  genuinely hard (contested between the label passes, hard paraphrase
  cases, or impact-variant cases whose family and label disagree).
  Abstaining on easy cases is not caution, it is workload dumping;
  this is the number that tells the difference.
"""

from __future__ import annotations

import random

ABSTAIN = "__abstain__"
CLASSES = ("minor", "major", "critical")


def _recall(gold: list[str], pred: list[str], cls: str) -> float:
    support = sum(1 for g in gold if g == cls)
    if support == 0:
        return 0.0
    hits = sum(1 for g, p in zip(gold, pred) if g == p == cls)
    return hits / support


def _accuracy(gold: list[str], pred: list[str]) -> float:
    return sum(1 for g, p in zip(gold, pred) if g == p) / len(gold)


def bootstrap_ci(
    gold: list[str],
    pred: list[str],
    resamples: int = 1000,
    seed: int = 1234,
) -> dict[str, object]:
    """Bootstrap percentile CIs for accuracy and per-class recall."""
    rng = random.Random(seed)
    n = len(gold)
    accs: list[float] = []
    recalls: dict[str, list[float]] = {cls: [] for cls in CLASSES}
    for _ in range(resamples):
        idx = [rng.randrange(n) for _ in range(n)]
        g = [gold[i] for i in idx]
        p = [pred[i] for i in idx]
        accs.append(_accuracy(g, p))
        for cls in CLASSES:
            if any(x == cls for x in g):
                recalls[cls].append(_recall(g, p, cls))

    def ci(values: list[float]) -> tuple[float, float]:
        values = sorted(values)
        lo = values[int(0.025 * len(values))]
        hi = values[min(len(values) - 1, int(0.975 * len(values)))]
        return (round(lo, 3), round(hi, 3))

    return {
        "accuracy": ci(accs),
        "recall": {cls: ci(vals) for cls, vals in recalls.items() if vals},
        "resamples": resamples,
    }


def cost_weighted_error(
    gold: list[str],
    pred: list[str],
    cost_matrix: dict[str, dict[str, float]],
    abstain_cost: float,
) -> float:
    """Mean per-case cost under the published matrix (lower is better)."""
    total = 0.0
    for g, p in zip(gold, pred):
        if p == ABSTAIN:
            total += abstain_cost
        elif p != g:
            total += cost_matrix[g][p]
    return total / len(gold)


def calibration(
    confidences: list[float], correct: list[bool]
) -> dict[str, object]:
    """Reliability bins and ECE over non-abstained drafts.

    Bins are fixed [0.0-0.5, 0.5-0.7, 0.7-0.85, 0.85-1.0]; empty bins
    are omitted. ECE is the count-weighted mean |confidence - accuracy|
    across bins.
    """
    edges = [(0.0, 0.5), (0.5, 0.7), (0.7, 0.85), (0.85, 1.01)]
    bins: list[dict[str, object]] = []
    ece = 0.0
    n = len(confidences)
    for lo, hi in edges:
        members = [
            (c, ok) for c, ok in zip(confidences, correct) if lo <= c < hi
        ]
        if not members:
            continue
        mean_conf = sum(c for c, _ in members) / len(members)
        acc = sum(1 for _, ok in members if ok) / len(members)
        bins.append(
            {
                "range": f"{lo:.2f}-{min(hi, 1.0):.2f}",
                "n": len(members),
                "mean_confidence": round(mean_conf, 3),
                "accuracy": round(acc, 3),
            }
        )
        ece += (len(members) / n) * abs(mean_conf - acc)
    return {"bins": bins, "ece": round(ece, 3), "n": n}


def abstention_precision(
    case_ids: list[str], pred: list[str], hard_ids: set[str]
) -> float | None:
    """Of the abstained cases, the share that were genuinely hard."""
    abstained = [
        cid for cid, p in zip(case_ids, pred) if p == ABSTAIN
    ]
    if not abstained:
        return None
    hard = sum(1 for cid in abstained if cid in hard_ids)
    return hard / len(abstained)
