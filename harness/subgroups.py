"""Per-family stratification with floors (failure mode 6).

Aggregate metrics can pass while one deviation family fails silently
-- the aggregate is an average, and averages hide strata. This module
breaks a run down by deviation family and checks each family against
a pre-specified accuracy floor (``config/thresholds.json``). A family
below its floor fails the gate even when the headline passes.

Stratification is by family only because family is the metadata the
bank carries for every case; the design's fuller stratification (by
study phase and site type) needs fields the synthetic bank does not
mint, and the methodology doc says so rather than pretending.
"""

from __future__ import annotations

ABSTAIN = "__abstain__"


def per_family(
    families: list[str], gold: list[str], pred: list[str]
) -> dict[str, dict[str, object]]:
    """Accuracy and counts per family, in first-appearance order."""
    out: dict[str, dict[str, object]] = {}
    for fam, g, p in zip(families, gold, pred):
        row = out.setdefault(
            fam, {"n": 0, "correct": 0, "abstained": 0, "accuracy": 0.0}
        )
        row["n"] = int(row["n"]) + 1
        if p == ABSTAIN:
            row["abstained"] = int(row["abstained"]) + 1
        elif p == g:
            row["correct"] = int(row["correct"]) + 1
    for row in out.values():
        row["accuracy"] = round(int(row["correct"]) / int(row["n"]), 3)
    return out


def floor_violations(
    families_table: dict[str, dict[str, object]],
    min_accuracy: float,
    min_support: int,
) -> list[str]:
    """Families with enough cases whose accuracy is below the floor."""
    violations: list[str] = []
    for fam, row in families_table.items():
        if int(row["n"]) >= min_support and float(row["accuracy"]) < min_accuracy:
            violations.append(
                f"family {fam}: accuracy {row['accuracy']:.3f} "
                f"(floor >= {min_accuracy:.2f}, n={row['n']})"
            )
    return violations
