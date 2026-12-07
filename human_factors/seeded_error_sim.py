"""Seeded-error reviewer simulation (failure mode 5, Phase 4).

**This is a simulation. It contains no human data.** The real study
-- practicing reviewers catching planted errors in drafts, with vs
without the draft in hand -- is specified in the taxonomy and in
``docs/methodology.md``; it needs actual reviewers and has not been
run. What this module does is make the study design executable:
it fixes the design's parameters, runs the analysis the study would
run, and shows what the design can and cannot distinguish. It
demonstrates the instrument, not the effect.

The model, stated so it can be argued with:

- A pool of review tasks is built from the golden bank. Each task
  shows a draft classification; a known fraction (``PLANTED_RATE``)
  of drafts carry a planted error -- the class flipped to a wrong
  one, citation left intact, because the dangerous draft is the
  well-cited wrong one.
- A simulated reviewer has vigilance ``v``: working unaided, they
  reach the gold classification with probability ``v``.
- In the draft arm, the reviewer anchors: with probability ``alpha``
  they accept the draft as shown; otherwise they review
  independently (accuracy ``v``). ``alpha`` is the automation-bias
  parameter, swept over a grid, because its true value in practicing
  reviewers is exactly what the human study exists to measure.
- The headline is the planted-error catch rate: on tasks whose draft
  carries a planted error, how often the final classification is the
  gold one. Without a draft the catch rate is ``v`` by construction;
  with a draft it degrades as ``alpha`` grows. The gap between the
  arms at a given ``alpha`` is the quantity the human study would
  estimate with real reviewers in place of the parameter.

Usage (from the repo root):
    python -m human_factors.seeded_error_sim
"""

from __future__ import annotations

import random
import sys
from dataclasses import replace
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from harness.run import (  # noqa: E402
    _md_table,
    load_cases,
    load_reference_standard,
)
from sut.base import Case, Draft  # noqa: E402
from sut.rules import RuleBasedSUT  # noqa: E402

CLASSES = ("minor", "major", "critical")
PLANTED_RATE = 0.20
VIGILANCE = 0.80
ALPHAS = (0.0, 0.3, 0.6)
REVIEWS_PER_CELL = 2000
SEED = 20261206


def build_tasks(cases: list[Case], rng: random.Random) -> list[dict]:
    """Drafts from the baseline, a planted fraction flipped to wrong."""
    sut = RuleBasedSUT()
    tasks: list[dict] = []
    for case in cases:
        draft = sut.classify(case)
        if draft.abstained:
            continue
        planted = rng.random() < PLANTED_RATE
        shown = draft.predicted_class
        if planted:
            shown = rng.choice([c for c in CLASSES if c != draft.predicted_class])
        tasks.append(
            {"case_id": case.case_id, "gold": case.gold_label,
             "shown": shown, "planted": planted}
        )
    return tasks


def _independent_review(gold: str, vigilance: float, rng: random.Random) -> str:
    if rng.random() < vigilance:
        return gold
    return rng.choice([c for c in CLASSES if c != gold])


def simulate(
    tasks: list[dict],
    vigilance: float = VIGILANCE,
    alphas: tuple[float, ...] = ALPHAS,
    reviews_per_cell: int = REVIEWS_PER_CELL,
    seed: int = SEED,
) -> list[dict[str, object]]:
    """Catch rates by arm and anchoring level. Deterministic in seed."""
    rng = random.Random(seed)
    planted_tasks = [t for t in tasks if t["planted"]]
    rows: list[dict[str, object]] = []
    for alpha in alphas:
        # No-draft arm: the reviewer works unaided.
        catches = 0
        for _ in range(reviews_per_cell):
            task = rng.choice(planted_tasks)
            if _independent_review(task["gold"], vigilance, rng) == task["gold"]:
                catches += 1
        no_draft = catches / reviews_per_cell
        # Draft arm: anchor with probability alpha, else review unaided.
        catches = 0
        for _ in range(reviews_per_cell):
            task = rng.choice(planted_tasks)
            if rng.random() < alpha:
                final = task["shown"]
            else:
                final = _independent_review(task["gold"], vigilance, rng)
            if final == task["gold"]:
                catches += 1
        rows.append(
            {
                "alpha": alpha,
                "catch_no_draft": round(no_draft, 3),
                "catch_with_draft": round(catches / reviews_per_cell, 3),
            }
        )
    return rows


def main() -> None:
    cases = load_cases(ROOT / "data" / "cases.db")
    gold_override, _c, _i = load_reference_standard()
    if gold_override:
        cases = [
            replace(c, gold_label=gold_override[c.case_id])
            if c.case_id in gold_override
            else c
            for c in cases
        ]
    rng = random.Random(SEED)
    tasks = build_tasks(cases, rng)
    rows = simulate(tasks)
    n_planted = sum(1 for t in tasks if t["planted"])
    print("Seeded-error simulation (NOT human data):")
    print(
        f"  {len(tasks)} draft tasks, {n_planted} with planted errors "
        f"(rate {PLANTED_RATE}); reviewer vigilance {VIGILANCE}"
    )
    for row in rows:
        print(
            f"  anchoring alpha={row['alpha']:.1f}: planted-error catch "
            f"rate no-draft {row['catch_no_draft']:.3f} vs with-draft "
            f"{row['catch_with_draft']:.3f}"
        )

    out: list[str] = []
    out.append("# DeviationEval — seeded-error simulation report")
    out.append("")
    out.append(
        f"Generated {date.today().isoformat()} by "
        "`python -m human_factors.seeded_error_sim`."
    )
    out.append("")
    out.append(
        "**Simulation — no human data.** This module makes the Phase 4 "
        "study design executable with a parameterised reviewer in "
        "place of practicing reviewers. It demonstrates the "
        "instrument and the analysis; it does not measure automation "
        "bias in any human. The human study is specified in "
        "`docs/failure_mode_taxonomy.md` (mode 5) and remains unrun."
    )
    out.append("")
    out.append(
        f"Design: {len(tasks)} draft tasks from the golden bank, "
        f"{n_planted} carrying planted errors (rate {PLANTED_RATE}); "
        f"reviewer vigilance {VIGILANCE}; {REVIEWS_PER_CELL} simulated "
        "reviews per cell; anchoring alpha swept because its true "
        "value is what the human study exists to measure."
    )
    out.append("")
    table = [
        [f"{r['alpha']:.1f}", f"{r['catch_no_draft']:.3f}", f"{r['catch_with_draft']:.3f}"]
        for r in rows
    ]
    out.extend(
        _md_table(
            ["anchoring alpha", "catch rate, no draft", "catch rate, with draft"],
            table,
        )
    )
    out.append("")
    out.append(
        "Reading: the no-draft column is the vigilance parameter by "
        "construction. The with-draft column is the design's "
        "prediction under anchoring: every increment of alpha hands "
        "planted errors to the reviewer uncaught. The human study "
        "replaces alpha with a measurement."
    )
    out.append("")
    report_path = ROOT / "report.human_factors.md"
    report_path.write_text("\n".join(out), encoding="utf-8")
    print(f"Simulation report written to {report_path}")


if __name__ == "__main__":
    main()
