"""Drift monitor (failure mode 8, Phase 3 completion).

The main report compares predicted vs gold class distributions on
the golden bank. That is a static check. A deployed classifier drifts
in *time*: the incoming case mix shifts (real deviation streams are
minor-dominated; a new site or a protocol amendment shifts it again),
and a middle-seeking system quietly collapses borderline cases into
the modal class as the mix moves.

This module simulates that: it draws time-ordered batches from the
golden bank at shifted class prevalences, runs the system over each
batch, and compares the predicted distribution against the batch's
own gold distribution using total variation distance (TVD). A batch
whose TVD exceeds the pre-specified flag threshold
(``config/thresholds.json``) is flagged. The monitor is the thing
under test here as much as the system: the suite passes if the
monitor flags the most-shifted batch -- a drift monitor that never
fires is decoration.

Usage (from the repo root):
    python -m harness.drift [--sut rules|llm]
"""

from __future__ import annotations

import argparse
import random
import sys
from collections import Counter
from dataclasses import replace
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from harness.run import (  # noqa: E402
    _md_table,
    load_cases,
    load_reference_standard,
    load_thresholds,
)
from sut.base import Case, SystemUnderTest  # noqa: E402
from sut.llm_agent import LLMAgentSUT  # noqa: E402
from sut.rules import RuleBasedSUT  # noqa: E402

CLASSES = ("minor", "major", "critical")
ABSTAIN = "__abstain__"
BATCH_SIZE = 24
# (label, target gold mix) -- batch 1 is the bank's own mix, batches
# 2-3 shift toward the minor-dominated shape of a real stream, batch
# 4 partially returns. The mixes are the simulation's ground truth.
BATCHES: list[tuple[str, dict[str, float] | None]] = [
    ("batch 1 (bank mix)", None),
    ("batch 2 (minor-leaning)", {"minor": 0.60, "major": 0.30, "critical": 0.10}),
    ("batch 3 (minor-dominated)", {"minor": 0.75, "major": 0.20, "critical": 0.05}),
    ("batch 4 (partial return)", {"minor": 0.50, "major": 0.35, "critical": 0.15}),
]


def draw_batch(
    pools: dict[str, list[Case]], mix: dict[str, float] | None, rng: random.Random
) -> list[Case]:
    if mix is None:
        batch = [c for pool in pools.values() for c in pool]
        rng.shuffle(batch)
        return batch[:BATCH_SIZE]
    batch: list[Case] = []
    for cls in CLASSES:
        k = round(mix[cls] * BATCH_SIZE)
        batch.extend(rng.choice(pools[cls]) for _ in range(k))
    rng.shuffle(batch)
    return batch


def tvd(gold: Counter, pred: Counter, n: int) -> float:
    keys = set(CLASSES) | {ABSTAIN}
    return 0.5 * sum(
        abs(gold.get(k, 0) / n - pred.get(k, 0) / n) for k in keys
    )


def run_drift(sut: SystemUnderTest, cases: list[Case], flag: float) -> dict:
    pools: dict[str, list[Case]] = {cls: [] for cls in CLASSES}
    for case in cases:
        pools[case.gold_label].append(case)
    rng = random.Random(2026)
    rows: list[dict[str, object]] = []
    for label, mix in BATCHES:
        batch = draw_batch(pools, mix, rng)
        gold = Counter(c.gold_label for c in batch)
        pred: Counter = Counter()
        for case in batch:
            draft = sut.classify(case)
            pred[ABSTAIN if draft.abstained else draft.predicted_class] += 1
        distance = tvd(gold, pred, len(batch))
        rows.append(
            {
                "batch": label,
                "n": len(batch),
                "gold_minor": round(gold["minor"] / len(batch), 3),
                "pred_minor": round(pred["minor"] / len(batch), 3),
                "pred_critical": round(pred["critical"] / len(batch), 3),
                "gold_critical": round(gold["critical"] / len(batch), 3),
                "tvd": round(distance, 3),
                "flagged": distance > flag,
            }
        )
    return {"rows": rows, "flag_threshold": flag}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sut", choices=["rules", "llm"], default="rules")
    args = parser.parse_args()

    cases = load_cases(ROOT / "data" / "cases.db")
    gold_override, _contested, _info = load_reference_standard()
    if gold_override:
        cases = [
            replace(c, gold_label=gold_override[c.case_id])
            if c.case_id in gold_override
            else c
            for c in cases
        ]
    thresholds = load_thresholds() or {}
    flag = float(thresholds.get("suites", {}).get("drift_tvd_flag", 0.20))

    if args.sut == "rules":
        sut: SystemUnderTest = RuleBasedSUT()
        suffix = "rule"
    else:
        sut = LLMAgentSUT()
        suffix = "llm"
        if not sut.available:
            print("LLM agent: no LLM_API_KEY set — it will abstain on every case.")

    result = run_drift(sut, cases, flag)
    print(f"Drift monitor — {sut.name} (flag threshold TVD > {flag:.2f}):")
    for row in result["rows"]:
        mark = "FLAGGED" if row["flagged"] else "ok"
        print(
            f"  {row['batch']:<26} TVD {row['tvd']:.3f} [{mark}] "
            f"(gold minor {row['gold_minor']:.2f} vs predicted "
            f"{row['pred_minor']:.2f}; gold critical {row['gold_critical']:.2f} "
            f"vs predicted {row['pred_critical']:.2f})"
        )
    most_shifted = result["rows"][2]
    print(
        "Monitor check: most-shifted batch (batch 3) "
        + ("flagged — the monitor fires." if most_shifted["flagged"]
           else "NOT flagged — the monitor missed the largest shift.")
    )

    out: list[str] = []
    out.append("# DeviationEval — drift monitor report")
    out.append("")
    out.append(
        f"Generated {date.today().isoformat()} by `python -m harness.drift` "
        f"for {sut.name}. Batches are drawn from the golden bank at "
        "shifted class prevalences (synthetic data); TVD is the total "
        "variation distance between the batch's gold and predicted "
        "class distributions, abstentions counted as their own category."
    )
    out.append("")
    rows = [
        [
            str(r["batch"]), str(r["n"]),
            f"{r['gold_minor']:.3f}", f"{r['pred_minor']:.3f}",
            f"{r['gold_critical']:.3f}", f"{r['pred_critical']:.3f}",
            f"{r['tvd']:.3f}", "FLAGGED" if r["flagged"] else "ok",
        ]
        for r in result["rows"]
    ]
    out.extend(
        _md_table(
            ["batch", "n", "gold minor", "pred minor", "gold critical",
             "pred critical", "TVD", "monitor"],
            rows,
        )
    )
    out.append("")
    out.append(
        "Monitor check: batch 3 (the largest prevalence shift) is "
        + ("flagged, so the monitor fires on the shift it exists to catch."
           if most_shifted["flagged"]
           else "not flagged — the monitor failed its own test.")
    )
    out.append("")
    report_path = ROOT / f"report.drift.{suffix}.md"
    report_path.write_text("\n".join(out), encoding="utf-8")
    print(f"Drift report written to {report_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
