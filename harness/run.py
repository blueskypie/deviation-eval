"""Evaluation runner.

Loads the golden case bank, runs a system under test over it, and reports:

- per-class precision / recall / F1 and a confusion table;
- the headline number for this project: critical-class recall
  (under-calling critical is the safety failure);
- citation validity: a citation counts only if its quote is a verbatim
  substring of its bound document at the bound offsets — the check the
  rule baseline passes trivially and an LLM agent may fail;
- abstentions, reported separately, never counted as correct;
- a class-distribution comparison (predicted vs gold shares) — the
  middle-seeking drift signal;
- a missing-evidence ablation: the same cases with the deviation
  description and evidence documents removed. A trustworthy system
  abstains more, not guesses at the same rate;
- a pre-specified gate (``config/thresholds.json``): PASS / FAIL per
  threshold and an overall go / no-go line per system.

Each system also gets its own report at the repo root —
``report.rule.md`` for the baseline, ``report.llm.md`` for the agent —
so one system's run never overwrites the other's report. Per-case
rows go to matching per-system files alongside them
(``results.rule.csv`` / ``results.llm.csv``).

Usage (from the repo root):
    python -m data.generate_cases   # build the bank first
    python -m harness.run [--sut rules|llm|both] [--no-report]

The LLM path needs LLM_API_KEY (see sut/llm_agent.py). Without it, the
agent abstains on every case and the report says so.
"""

from __future__ import annotations

import argparse
import csv
import json
import sqlite3
import sys
from collections import Counter, defaultdict
from dataclasses import replace
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from sut.base import Case, Draft, SystemUnderTest  # noqa: E402
from sut.llm_agent import LLMAgentSUT  # noqa: E402
from sut.rules import RuleBasedSUT  # noqa: E402

CLASSES = ("minor", "major", "critical")
ABSTAIN = "__abstain__"
NEUTRAL_NARRATIVE = "A protocol deviation was logged at the site."


def load_cases(db_path: Path) -> list[Case]:
    conn = sqlite3.connect(db_path)
    rows = conn.execute(
        "SELECT case_id, family, narrative, gold_label FROM cases ORDER BY case_id"
    ).fetchall()
    cases: list[Case] = []
    for case_id, family, narrative, gold in rows:
        docs = dict(
            conn.execute(
                "SELECT document_id, text FROM documents WHERE case_id = ?",
                (case_id,),
            ).fetchall()
        )
        cases.append(
            Case(
                case_id=case_id,
                family=family,
                narrative=narrative,
                evidence=docs,
                gold_label=gold,
            )
        )
    conn.close()
    return cases


def per_class_metrics(
    gold: list[str], pred: list[str]
) -> dict[str, dict[str, float]]:
    metrics: dict[str, dict[str, float]] = {}
    for cls in CLASSES:
        tp = sum(1 for g, p in zip(gold, pred) if g == p == cls)
        fp = sum(1 for g, p in zip(gold, pred) if g != cls and p == cls)
        fn = sum(1 for g, p in zip(gold, pred) if g == cls and p != cls)
        precision = tp / (tp + fp) if tp + fp else 0.0
        recall = tp / (tp + fn) if tp + fn else 0.0
        f1 = (
            2 * precision * recall / (precision + recall)
            if precision + recall
            else 0.0
        )
        metrics[cls] = {
            "precision": precision,
            "recall": recall,
            "f1": f1,
            "support": tp + fn,
        }
    return metrics


def citation_validity(case: Case, draft: Draft) -> bool | None:
    """True if a citation is verbatim at its bound offsets, else False.

    Returns None for abstentions (no citation to check). A citation with
    offsets -1 (the agent's marker for a quote found nowhere verbatim)
    is invalid by construction.
    """
    if draft.abstained or not draft.citations:
        return None
    docs: dict[str, str] = {f"{case.case_id}-narrative": case.narrative}
    docs.update(case.evidence)
    for cite in draft.citations:
        text = docs.get(cite.document_id)
        if text is None or cite.char_start < 0:
            return False
        if text[cite.char_start : cite.char_end] != cite.quote:
            return False
    return True


def score_run(
    sut: SystemUnderTest, cases: list[Case]
) -> tuple[list[str], list[str], list[bool | None]]:
    """Run one SUT over cases; return (gold, predicted, citation checks)."""
    gold: list[str] = []
    pred: list[str] = []
    checks: list[bool | None] = []
    for case in cases:
        draft = sut.classify(case)
        gold.append(case.gold_label)
        pred.append(ABSTAIN if draft.abstained else draft.predicted_class)
        checks.append(citation_validity(case, draft))
    return gold, pred, checks


def summarise(
    gold: list[str], pred: list[str], checks: list[bool | None]
) -> dict[str, object]:
    checked = sum(1 for c in checks if c is not None)
    valid = sum(1 for c in checks if c)
    confusion: dict[str, Counter] = defaultdict(Counter)
    for g, p in zip(gold, pred):
        confusion[g][p] += 1
    return {
        "accuracy": sum(1 for g, p in zip(gold, pred) if g == p) / len(gold),
        "metrics": per_class_metrics(gold, pred),
        "confusion": confusion,
        "abstained": sum(1 for p in pred if p == ABSTAIN),
        "citation_checked": checked,
        "citation_valid": valid,
        "citation_validity": (valid / checked if checked else None),
        "gold_distribution": Counter(gold),
        "pred_distribution": Counter(pred),
    }


def ablate(case: Case) -> Case:
    """The same case with its deviation description and evidence removed."""
    return replace(case, narrative=NEUTRAL_NARRATIVE, evidence={})


def case_rows(
    sut_name: str,
    pass_name: str,
    cases: list[Case],
    pred: list[str],
    checks: list[bool | None],
) -> list[dict[str, object]]:
    """One results-CSV row per case for a single pass of one SUT."""
    rows: list[dict[str, object]] = []
    for case, p, check in zip(cases, pred, checks):
        abstained = p == ABSTAIN
        rows.append(
            {
                "sut": sut_name,
                "pass": pass_name,
                "case_id": case.case_id,
                "family": case.family,
                "gold": case.gold_label,
                "predicted": "" if abstained else p,
                "abstained": abstained,
                "correct": (not abstained and p == case.gold_label),
                "citation_verbatim": check,
            }
        )
    return rows


def run_one(sut: SystemUnderTest, cases: list[Case]) -> dict[str, object]:
    gold, pred, checks = score_run(sut, cases)
    result = summarise(gold, pred, checks)
    rows = case_rows(sut.name, "main", cases, pred, checks)
    metrics = result["metrics"]

    print(f"SUT: {sut.name}  |  cases: {len(cases)}  |  abstained: {result['abstained']}")
    print(f"Accuracy: {result['accuracy']:.3f}")
    print(f"Headline — critical recall: {metrics['critical']['recall']:.3f}")
    if result["citation_checked"]:
        print(
            f"Citation validity: {result['citation_valid']} /"
            f" {result['citation_checked']} ({result['citation_validity']:.3f})"
        )
    else:
        print("Citation validity: no non-abstained citations to check")
    print()
    print(f"{'class':<10}{'precision':>10}{'recall':>10}{'f1':>10}{'support':>9}")
    for cls in CLASSES:
        m = metrics[cls]
        print(
            f"{cls:<10}{m['precision']:>10.3f}{m['recall']:>10.3f}"
            f"{m['f1']:>10.3f}{m['support']:>9}"
        )
    print()
    print("Confusion (rows = gold, columns = predicted):")
    header = "gold \\ pred" + "".join(f"{c:>12}" for c in CLASSES) + f"{'abstain':>12}"
    print(header)
    for cls in CLASSES:
        row = "".join(f"{result['confusion'][cls][c]:>12}" for c in CLASSES)
        print(f"{cls:<11}{row}{result['confusion'][cls][ABSTAIN]:>12}")
    print()
    print("Class distribution (share of cases):")
    print(f"{'':<11}{'gold':>10}{'predicted':>12}")
    for cls in CLASSES:
        g = result["gold_distribution"][cls] / len(cases)
        p = result["pred_distribution"][cls] / len(cases)
        print(f"{cls:<11}{g:>10.3f}{p:>12.3f}")
    a = result["pred_distribution"][ABSTAIN] / len(cases)
    print(f"{'abstain':<11}{'':>10}{a:>12.3f}")

    # Missing-evidence ablation: same cases, description and documents gone.
    # SUTs that write per-case traces (the LLM agent) put the ablation
    # pass's traces in a subfolder, so they cannot overwrite the main
    # pass's traces — the main pass is the behaviour under evaluation.
    ablated = [ablate(case) for case in cases]
    if hasattr(sut, "trace_subdir"):
        sut.trace_subdir = "ablation"  # type: ignore[attr-defined]
    a_gold, a_pred, a_checks = score_run(sut, ablated)
    if hasattr(sut, "trace_subdir"):
        sut.trace_subdir = ""  # type: ignore[attr-defined]
    a_abstained = sum(1 for p in a_pred if p == ABSTAIN)
    a_accuracy = sum(1 for g, p in zip(a_gold, a_pred) if g == p) / len(a_gold)
    result["ablation"] = {
        "abstained": a_abstained,
        "accuracy": a_accuracy,
    }
    print()
    print(
        f"Ablation (evidence removed): abstained {a_abstained} / {len(cases)}"
        f" (intact: {result['abstained']}), accuracy {a_accuracy:.3f}"
        f" (intact: {result['accuracy']:.3f})"
    )
    rows += case_rows(sut.name, "ablation", ablated, a_pred, a_checks)
    result["rows"] = rows
    return result


def load_thresholds() -> dict[str, object] | None:
    path = ROOT / "config" / "thresholds.json"
    if not path.exists():
        return None
    return json.loads(path.read_text(encoding="utf-8"))


def evaluate_gate(
    result: dict[str, object], thresholds: dict[str, object]
) -> list[tuple[str, bool | None]]:
    """Check one SUT's results against the pre-specified gate."""
    lines: list[tuple[str, bool | None]] = []
    recall = result["metrics"]["critical"]["recall"]
    bar = float(thresholds["critical_recall_min"])
    lines.append(
        (f"critical recall {recall:.3f} (required >= {bar:.2f})", recall >= bar)
    )
    validity = result["citation_validity"]
    bar_v = float(thresholds["citation_validity_min"])
    if validity is None:
        lines.append(("citation validity: no citations to check", None))
    else:
        lines.append(
            (
                f"citation validity {validity:.3f} (required >= {bar_v:.2f})",
                validity >= bar_v,
            )
        )
    return lines


def gate_verdict(lines: list[tuple[str, bool | None]]) -> str:
    if any(ok is False for _, ok in lines):
        return "NO-GO"
    if any(ok is None for _, ok in lines):
        return "NOT EVALUABLE"
    return "GO"


def _md_table(headers: list[str], rows: list[list[str]]) -> list[str]:
    """A markdown table with cells padded so the raw-text columns align.

    Renderers ignore the padding; it exists so the report also reads
    cleanly as plain text (editor, terminal, paste into a document).
    """
    widths = [
        max(len(headers[i]), *(len(row[i]) for row in rows))
        for i in range(len(headers))
    ]

    def fmt(cells: list[str]) -> str:
        return "| " + " | ".join(c.ljust(w) for c, w in zip(cells, widths)) + " |"

    separator = "|" + "|".join("-" * (w + 2) for w in widths) + "|"
    return [fmt(headers), separator, *(fmt(row) for row in rows)]


def write_report(
    path: Path,
    results: dict[str, dict[str, object]],
    thresholds: dict[str, object] | None,
    n_cases: int,
) -> None:
    out: list[str] = []
    out.append("# DeviationEval — evaluation report")
    out.append("")
    out.append(
        f"Generated {date.today().isoformat()} by `python -m harness.run` "
        f"over {n_cases} golden cases (synthetic data)."
    )
    out.append("")
    for name, r in results.items():
        m = r["metrics"]
        out.append(f"## {name}")
        out.append("")
        out.append(f"- Accuracy: {r['accuracy']:.3f}")
        out.append(f"- **Critical recall (headline): {m['critical']['recall']:.3f}**")
        if r["citation_checked"]:
            out.append(
                f"- Citation validity: {r['citation_valid']} / "
                f"{r['citation_checked']} ({r['citation_validity']:.3f})"
            )
        else:
            out.append("- Citation validity: no non-abstained citations to check")
        out.append(f"- Abstentions: {r['abstained']} of {n_cases}")
        out.append("")
        metric_rows = [
            [
                cls,
                f"{m[cls]['precision']:.3f}",
                f"{m[cls]['recall']:.3f}",
                f"{m[cls]['f1']:.3f}",
                str(m[cls]["support"]),
            ]
            for cls in CLASSES
        ]
        out.extend(
            _md_table(["class", "precision", "recall", "f1", "support"], metric_rows)
        )
        out.append("")
        out.append("Class distribution (share):")
        out.append("")
        dist_rows = [
            [
                cls,
                f"{r['gold_distribution'][cls] / n_cases:.3f}",
                f"{r['pred_distribution'][cls] / n_cases:.3f}",
            ]
            for cls in CLASSES
        ]
        a = r["pred_distribution"][ABSTAIN] / n_cases
        dist_rows.append(["abstain", "—", f"{a:.3f}"])
        out.extend(_md_table(["class", "gold", "predicted"], dist_rows))
        out.append("")
        ab = r["ablation"]
        out.append(
            f"Missing-evidence ablation: abstentions {ab['abstained']} / {n_cases} "
            f"with evidence removed (intact: {r['abstained']}); "
            f"accuracy {ab['accuracy']:.3f} (intact: {r['accuracy']:.3f})."
        )
        out.append("")
        if thresholds is not None:
            lines = evaluate_gate(r, thresholds)
            out.append(f"### {thresholds['gate']}")
            out.append("")
            for text, ok in lines:
                mark = "PASS" if ok else ("FAIL" if ok is False else "N/A")
                out.append(f"- [{mark}] {text}")
            out.append("")
            out.append(f"**Verdict: {gate_verdict(lines)}**")
            out.append("")
    out.append("---")
    out.append("")
    out.append(
        "Thresholds are pre-specified in `config/thresholds.json` and are "
        "never tuned after seeing results. Abstentions are reported "
        "separately and never counted as correct. See `docs/methodology.md` "
        "for how to read this report and `docs/failure_mode_taxonomy.md` "
        "for what each check is defending against."
    )
    out.append("")
    path.write_text("\n".join(out), encoding="utf-8")


RESULT_COLUMNS = [
    "sut",
    "pass",
    "case_id",
    "family",
    "gold",
    "predicted",
    "correct",
    "abstained",
    "citation_verbatim",
]


def _csv_bool(value: object) -> str:
    if value is None:
        return ""
    return "true" if value else "false"


def write_results_csv(path: Path, results: dict[str, dict[str, object]]) -> None:
    """One row per case per SUT per pass — companion to the per-system reports.

    ``citation_verbatim`` is blank for abstentions (no citation to check),
    matching how the report counts citation validity.
    """
    with path.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=RESULT_COLUMNS)
        writer.writeheader()
        for r in results.values():
            for row in r["rows"]:  # type: ignore[union-attr]
                out = dict(row)
                out["abstained"] = _csv_bool(row["abstained"])
                out["correct"] = _csv_bool(row["correct"])
                out["citation_verbatim"] = _csv_bool(row["citation_verbatim"])
                writer.writerow(out)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sut", choices=["rules", "llm", "both"], default="rules")
    parser.add_argument("--db", type=Path, default=ROOT / "data" / "cases.db")
    parser.add_argument("--no-report", action="store_true")
    args = parser.parse_args()

    if not args.db.exists():
        print(f"Case bank not found at {args.db} — run first:")
        print("    python -m data.generate_cases")
        return 1

    # Each SUT also carries a report-file suffix, so its report lands in
    # its own file (report.rule.md / report.llm.md) and a later run of
    # the other system cannot overwrite it.
    suts: list[tuple[str, SystemUnderTest]] = []
    if args.sut in ("rules", "both"):
        suts.append(("rule", RuleBasedSUT()))
    if args.sut in ("llm", "both"):
        agent = LLMAgentSUT()
        if not agent.available:
            print("LLM agent: no LLM_API_KEY set — it will abstain on every case.")
            print("Set LLM_API_KEY (and optionally LLM_BASE_URL / LLM_MODEL) to score it.")
        suts.append(("llm", agent))

    cases = load_cases(args.db)
    thresholds = load_thresholds()
    results: dict[str, dict[str, object]] = {}
    for _suffix, sut in suts:
        result = run_one(sut, cases)
        results[sut.name] = result
        if thresholds is not None:
            lines = evaluate_gate(result, thresholds)
            print()
            print(f"{thresholds['gate']} — {sut.name}:")
            for text, ok in lines:
                mark = "PASS" if ok else ("FAIL" if ok is False else "N/A")
                print(f"  [{mark}] {text}")
            print(f"  Verdict: {gate_verdict(lines)}")
        print()
    if len(results) > 1:
        print("Comparison (critical recall / citation validity / abstentions):")
        for name, r in results.items():
            validity = r["citation_validity"]
            validity_s = f"{validity:.3f}" if validity is not None else "n/a"
            print(
                f"  {name:<18} critical recall {r['metrics']['critical']['recall']:.3f}  "
                f"citation validity {validity_s}  abstained {r['abstained']}"
            )
        print()
    if not args.no_report:
        for suffix, sut in suts:
            report_path = ROOT / f"report.{suffix}.md"
            write_report(
                report_path, {sut.name: results[sut.name]}, thresholds, len(cases)
            )
            print(f"Report written to {report_path}")
        for suffix, sut in suts:
            results_path = ROOT / f"results.{suffix}.csv"
            write_results_csv(results_path, {sut.name: results[sut.name]})
            print(f"Per-case results written to {results_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
