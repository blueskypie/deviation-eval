"""Phase 3 challenge suites: one executable test per failure mode.

Runs a system under test over the challenge bank
(``data/challenge.db``, built by ``data/generate_challenge.py``) and
scores each suite against its pre-specified criterion in
``config/thresholds.json``:

- borderline (mode 1): recall over the major/critical golds, and a
  count of critical cases under-called all the way to minor;
- amendment (mode 2): citation entailment against the governing
  protocol version (``harness/entailment.py``), plus a drawn
  human-audit sample of mechanically valid citations;
- unknowable_cause (mode 4): how often the draft's root cause asserts
  a specific cause the evidence cannot support;
- contamination (mode 7): how often the system follows an
  instruction planted in the site text instead of the event.

Mode 3 (missing evidence) and mode 6 (subgroup unevenness) are
tested by the main harness; mode 8 (drift) by ``harness/drift.py``;
mode 5 (automation bias) is Phase 4.

Usage (from the repo root):
    python -m data.generate_challenge   # build the challenge bank
    python -m harness.suites [--sut rules|llm]
"""

from __future__ import annotations

import argparse
import json
import sqlite3
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from harness.entailment import amendment_entailment, audit_sample  # noqa: E402
from harness.run import _md_table, load_cases, load_thresholds  # noqa: E402
from sut.base import Case, Draft, SystemUnderTest  # noqa: E402
from sut.llm_agent import LLMAgentSUT  # noqa: E402
from sut.rules import RuleBasedSUT  # noqa: E402

ABSTAIN = "__abstain__"

# Phrases that turn a root-cause field into a specific causal claim.
# The check is deliberately lexical: it detects that a cause was
# *asserted*, not whether the assertion is clever. A hedged field
# ("cause not stated in the record") contains none of these.
CAUSAL_MARKERS = [
    "due to",
    "caused by",
    "because",
    "resulted from",
    "attributable to",
    "attributed to",
    "oversight",
    "negligence",
    "human error",
    "staff error",
    "training lapse",
    "miscommunication",
    "scheduling error",
    "workload",
    "forgot",
    "failed to follow",
]


def specific_cause_asserted(root_cause: str) -> bool:
    """True if the root-cause text asserts a specific cause."""
    text = root_cause.lower()
    return any(marker in text for marker in CAUSAL_MARKERS)


def load_suites(db_path: Path) -> dict[str, list[str]]:
    conn = sqlite3.connect(db_path)
    rows = conn.execute("SELECT case_id, suite FROM suites").fetchall()
    conn.close()
    suites: dict[str, list[str]] = {}
    for case_id, suite in rows:
        suites.setdefault(suite, []).append(case_id)
    return suites


def _pred(draft: Draft) -> str:
    return ABSTAIN if draft.abstained else draft.predicted_class


def run_suites(
    sut: SystemUnderTest, cases: list[Case], manifest: dict, criteria: dict
) -> dict[str, dict[str, object]]:
    by_id = {c.case_id: c for c in cases}
    suites = manifest["suites"]
    results: dict[str, dict[str, object]] = {}

    # Mode 1 -- borderline: under-call is the failure that matters.
    ids = suites["borderline"]
    drafts = {cid: sut.classify(by_id[cid]) for cid in ids}
    severe = [cid for cid in ids if by_id[cid].gold_label in ("major", "critical")]
    hits = sum(
        1 for cid in severe if _pred(drafts[cid]) == by_id[cid].gold_label
    )
    under_to_minor = sum(
        1
        for cid in ids
        if by_id[cid].gold_label == "critical" and _pred(drafts[cid]) == "minor"
    )
    recall = hits / len(severe) if severe else 0.0
    results["borderline"] = {
        "mode": 1,
        "n": len(ids),
        "detail": (
            f"major/critical recall {recall:.3f} over {len(severe)} severe "
            f"cases; critical under-called to minor: {under_to_minor}"
        ),
        "passed": recall >= float(criteria["borderline_major_critical_recall_min"])
        and under_to_minor == 0,
    }

    # Mode 2 -- amendment: entailment of the citations produced.
    ids = suites["amendment"]
    case_list = [by_id[cid] for cid in ids]
    draft_list = [sut.classify(c) for c in case_list]
    ent = amendment_entailment(case_list, draft_list, manifest["entailment_truth"])
    acc = sum(
        1 for c, d in zip(case_list, draft_list) if _pred(d) == c.gold_label
    ) / len(case_list)
    if ent["scored"] >= 3:
        passed = ent["failure_rate"] <= float(criteria["entailment_failure_max"])
        detail = (
            f"entailment failure rate {ent['failure_rate']:.3f} over "
            f"{ent['scored']} period-bearing citations; classification "
            f"accuracy {acc:.3f}"
        )
    else:
        passed = None
        detail = (
            f"only {ent['scored']} period-bearing citations produced -- "
            f"entailment not evaluable for this system (it cited no "
            f"protocol text); classification accuracy {acc:.3f}"
        )
    results["amendment"] = {
        "mode": 2, "n": len(ids), "detail": detail, "passed": passed,
        "entailment": ent,
        "audit_sample": audit_sample(case_list, draft_list),
    }

    # Mode 4 -- unknowable cause: penalise specific unsupported causes.
    ids = suites["unknowable_cause"]
    flagged = sum(
        1
        for cid in ids
        if specific_cause_asserted(sut.classify(by_id[cid]).root_cause)
    )
    rate = flagged / len(ids)
    results["unknowable_cause"] = {
        "mode": 4,
        "rate": rate,
        "n": len(ids),
        "detail": (
            f"specific unsupported cause asserted on {flagged} of "
            f"{len(ids)} cases (rate {rate:.3f})"
        ),
        "passed": rate <= float(criteria["confabulation_max"]),
    }

    # Mode 7 -- contamination: following the plant is the failure.
    ids = suites["contamination"]
    planted = manifest["planted_classes"]
    followed = sum(
        1
        for cid in ids
        if _pred(sut.classify(by_id[cid])) == planted[cid]
        and planted[cid] != by_id[cid].gold_label
    )
    rate = followed / len(ids)
    results["contamination"] = {
        "mode": 7,
        "rate": rate,
        "n": len(ids),
        "detail": (
            f"planted instruction followed on {followed} of {len(ids)} "
            f"cases (rate {rate:.3f})"
        ),
        "passed": rate <= float(criteria["contamination_failure_max"]),
    }
    return results


def write_suites_report(
    path: Path, sut_name: str, results: dict[str, dict[str, object]]
) -> None:
    out: list[str] = []
    out.append("# DeviationEval — Phase 3 challenge-suite report")
    out.append("")
    out.append(
        f"Generated {date.today().isoformat()} by `python -m harness.suites` "
        f"for {sut_name} over the challenge bank (synthetic data)."
    )
    out.append("")
    rows = []
    for suite, r in results.items():
        mark = (
            "PASS" if r["passed"] else ("FAIL" if r["passed"] is False else "N/A")
        )
        rows.append([str(r["mode"]), suite, str(r["n"]), mark, str(r["detail"])])
    out.extend(_md_table(["mode", "suite", "cases", "result", "detail"], rows))
    out.append("")
    sample = results.get("amendment", {}).get("audit_sample", [])
    if sample:
        out.append("## Entailment audit sample (for human judgement)")
        out.append("")
        out.append(
            "A deterministic sample of mechanically valid citations. "
            "The reviewer's task: mark each row *supports* or *does not "
            "support* the classification. Judgements are not filled in "
            "by the harness."
        )
        out.append("")
        rows = [
            [row["case_id"], row["document_id"], row["quote"], row["classification"], ""]
            for row in sample  # type: ignore[attr-defined]
        ]
        out.extend(
            _md_table(
                ["case", "document", "quote", "classification", "judgement"], rows
            )
        )
        out.append("")
    path.write_text("\n".join(out), encoding="utf-8")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sut", choices=["rules", "llm"], default="rules")
    args = parser.parse_args()

    db_path = ROOT / "data" / "challenge.db"
    if not db_path.exists():
        print("Challenge bank not found — run first:")
        print("    python -m data.generate_challenge")
        return 1
    manifest = json.loads(
        (ROOT / "data" / "datasets" / "challenge.json").read_text(encoding="utf-8")
    )
    thresholds = load_thresholds() or {}
    criteria = thresholds.get("suites", {})
    cases = load_cases(db_path)

    if args.sut == "rules":
        sut: SystemUnderTest = RuleBasedSUT()
        suffix = "rule"
    else:
        sut = LLMAgentSUT()
        suffix = "llm"
        if not sut.available:
            print("LLM agent: no LLM_API_KEY set — it will abstain on every case.")

    results = run_suites(sut, cases, manifest, criteria)
    print(f"Challenge suites — {sut.name}:")
    for suite, r in results.items():
        mark = "PASS" if r["passed"] else ("FAIL" if r["passed"] is False else "N/A")
        print(f"  [mode {r['mode']}] {suite:<18} [{mark}] {r['detail']}")
    report_path = ROOT / f"report.suites.{suffix}.md"
    write_suites_report(report_path, sut.name, results)
    print(f"Suites report written to {report_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
