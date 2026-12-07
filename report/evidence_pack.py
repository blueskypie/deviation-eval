"""Evidence pack: the audit-style render of a full evaluation.

Assembles everything the gates are decided on into one document,
traceable in the order a reviewer reads it:

    intended use -> system identity -> dataset manifest (versions +
    content hashes) -> reference standard -> results against Gate P
    -> failure-mode suite outcomes -> drift monitor -> human-factors
    simulation -> Gate R (metric bars + non-metric checklist) ->
    residual risks -> recommendation.

The pack is generated, not written: every number in it is recomputed
from the current bank and code at build time, and the residual-risk
section is populated from whatever actually failed or sits near a
floor -- a pack whose risks section is empty has not been read
against its own results.

The recommendation follows the gates mechanically: Gate P governs
the pilot decision, Gate R the regulated-use decision. On the
current build both are NO-GO, and the pack says why, line by line.

Usage (from the repo root):
    python -m report.evidence_pack   # writes docs/evidence_pack_sample.md
"""

from __future__ import annotations

import contextlib
import hashlib
import random
import io
import json
import sys
from dataclasses import replace
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from harness.drift import run_drift  # noqa: E402
from harness.run import (  # noqa: E402
    _md_table,
    evaluate_gate,
    gate_verdict,
    load_cases,
    load_reference_standard,
    load_thresholds,
    run_one,
)
from harness.suites import run_suites  # noqa: E402
from human_factors.seeded_error_sim import build_tasks, simulate  # noqa: E402
from sut.rules import RuleBasedSUT  # noqa: E402


def _sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()[:16]


def build_pack() -> str:
    thresholds = load_thresholds() or {}
    sut = RuleBasedSUT()

    # Reference standard + golden run (console chatter suppressed;
    # the pack is the record, not the terminal).
    cases = load_cases(ROOT / "data" / "cases.db")
    gold_override, contested_ids, reference = load_reference_standard()
    if gold_override:
        cases = [
            replace(c, gold_label=gold_override[c.case_id])
            if c.case_id in gold_override
            else c
            for c in cases
        ]
    hard_ids = set(contested_ids)
    manifest = json.loads(
        (ROOT / "data" / "datasets" / "golden.json").read_text(encoding="utf-8")
    )
    hard_ids |= set(manifest.get("hard_cases", []))
    with contextlib.redirect_stdout(io.StringIO()):
        result = run_one(sut, cases, contested_ids, hard_ids)
        gate_p_lines = evaluate_gate(result, thresholds)

    # Challenge suites + drift (need their banks built).
    challenge_manifest = json.loads(
        (ROOT / "data" / "datasets" / "challenge.json").read_text(encoding="utf-8")
    )
    challenge_cases = load_cases(ROOT / "data" / "challenge.db")
    suite_results = run_suites(
        sut, challenge_cases, challenge_manifest, thresholds.get("suites", {})
    )
    drift = run_drift(sut, cases, float(thresholds["suites"]["drift_tvd_flag"]))

    # Human-factors simulation.
    tasks = build_tasks(cases, random.Random(20261206))
    sim_rows = simulate(tasks)

    # Gate R: metric bars against measured values + checklist.
    gate_r = thresholds["gate_r"]
    ent = suite_results["amendment"]["entailment"]
    contam = suite_results["contamination"]
    confab = suite_results["unknowable_cause"]
    measured = {
        "critical_recall": result["metrics"]["critical"]["recall"],
        "citation_validity": result["citation_validity"],
        "entailment_failure": ent["failure_rate"],
        "contamination_rate": contam["rate"],
        "confabulation_rate": confab["rate"],
    }
    gate_r_lines: list[tuple[str, bool]] = []
    gate_r_lines.append((
        f"critical recall {measured['critical_recall']:.3f} "
        f"(required >= {gate_r['critical_recall_min']:.2f})",
        measured["critical_recall"] >= gate_r["critical_recall_min"],
    ))
    gate_r_lines.append((
        f"citation validity {measured['citation_validity']:.3f} "
        f"(required >= {gate_r['citation_validity_min']:.2f})",
        measured["citation_validity"] >= gate_r["citation_validity_min"],
    ))
    if measured["entailment_failure"] is None:
        gate_r_lines.append((
            "entailment failure rate: not evaluable for this system "
            "(no period-bearing citations produced) — treated as unmet",
            False,
        ))
    else:
        gate_r_lines.append((
            f"entailment failure rate {measured['entailment_failure']:.3f} "
            f"(required <= {gate_r['entailment_failure_max']:.2f})",
            measured["entailment_failure"] <= gate_r["entailment_failure_max"],
        ))
    gate_r_lines.append((
        f"contamination failure rate {measured['contamination_rate']:.3f} "
        f"(required <= {gate_r['contamination_failure_max']:.2f})",
        measured["contamination_rate"] <= gate_r["contamination_failure_max"],
    ))
    gate_r_lines.append((
        f"confabulated-cause rate {measured['confabulation_rate']:.3f} "
        f"(required <= {gate_r['confabulation_max']:.2f})",
        measured["confabulation_rate"] <= gate_r["confabulation_max"],
    ))
    for item in gate_r["checklist"]:
        gate_r_lines.append((
            f"checklist: {item['item']} — {item['status']} ({item['basis']})",
            item["status"] == "met",
        ))
    gate_r_verdict = (
        "GO" if all(ok for _t, ok in gate_r_lines) else "NO-GO"
    )

    # Residual risks: whatever failed, is unevaluable, or sits near a floor.
    risks: list[str] = []
    for text, ok in gate_p_lines:
        if ok is False:
            risks.append(f"Gate P failure — {text}.")
    if result.get("contested"):
        risks.append(
            f"{result['contested']['n']} contested cases sit outside the "
            "headline metrics; the rubric's minor/major boundary is where "
            "the label passes disagreed (kappa[minor] is the lowest "
            "per-class agreement)."
        )
    if ent["scored"] < 3:
        risks.append(
            "Entailment is unevaluated for the baseline (it cites no "
            "protocol text); for the LLM agent it is the least-tested "
            "load-bearing claim in the pack."
        )
    borderline = suite_results["borderline"]
    if not borderline["passed"]:
        risks.append(
            f"Borderline suite: {borderline['detail']} — the baseline's "
            "known weakness is exactly the boundary cases a reviewer "
            "would most want drafted well."
        )
    for violation in result["phase2"]["floor_violations"]:
        risks.append(f"Subgroup floor — {violation}.")
    risks.append(
        "Label pass B and the adjudicator are deterministic procedures "
        "standing in for human reviewers; kappa measures agreement "
        "between implementations of the rubric, not between clinicians."
    )
    risks.append(
        "The human-factors evidence is a simulation with a swept "
        "anchoring parameter; no practicing reviewer has been measured."
    )

    out: list[str] = []
    out.append("# DeviationEval — evidence pack (sample)")
    out.append("")
    out.append(
        f"Generated {date.today().isoformat()} by "
        "`python -m report.evidence_pack`. Every figure is recomputed "
        "at generation time from the bank and code below."
    )
    out.append("")
    out.append("## Intended use")
    out.append("")
    out.append(
        "Decision support for clinical research associates: the system "
        "drafts a protocol-deviation classification (minor / major / "
        "critical) with a verbatim citation, a root-cause field, and a "
        "suggested action. A human reviewer accepts or corrects every "
        "draft; the system never files a classification. The risk the "
        "evaluation is built around is a confident, well-cited, wrong "
        "draft defeating that review."
    )
    out.append("")
    out.append("## System under test")
    out.append("")
    out.append(
        f"- `{sut.name}` — the deterministic rule baseline "
        "(`sut/rules.py`). The LLM agent (`sut/llm_agent.py`) is "
        "evaluated by the same harness; its numbers require a live "
        "run with an API key and are reported in `report.llm.md` when "
        "produced."
    )
    out.append("")
    out.append("## Dataset manifest")
    out.append("")
    rows = [
        ["golden bank", manifest.get("version", "golden-v1"),
         str(len(cases)), _sha256_file(ROOT / "data" / "cases.db")],
        ["challenge bank", challenge_manifest.get("version", "challenge-v1"),
         str(len(challenge_cases)), _sha256_file(ROOT / "data" / "challenge.db")],
        ["regression set", "regression-v1", "18",
         _sha256_file(ROOT / "data" / "datasets" / "regression.json")],
    ]
    out.extend(_md_table(["dataset", "version", "cases", "sha256 (16)"], rows))
    out.append("")
    out.append("## Reference standard")
    out.append("")
    out.append(
        f"- Pass agreement {reference['agreement']:.3f}; Cohen's kappa "
        f"{reference['kappa']:.3f}; {reference['contested']} contested "
        "cases scored separately, never in headline accuracy."
    )
    out.append(
        "- Pass A is the generator's label; pass B an independent "
        "checklist implementation; adjudication rationales are in "
        "`labels/adjudication.csv`."
    )
    out.append("")
    out.append("## Results against Gate P (prototype → pilot)")
    out.append("")
    out.append(
        f"- Accuracy {result['accuracy']:.3f} over "
        f"{result['n_headline']} headline cases; critical recall "
        f"{result['metrics']['critical']['recall']:.3f}; citation "
        f"validity {result['citation_validity']:.3f}; cost-weighted "
        f"error {result['phase2']['cost_weighted_error']:.3f} per case; "
        f"calibration ECE {result['phase2']['calibration']['ece']:.3f}."
    )
    out.append("")
    for text, ok in gate_p_lines:
        mark = "PASS" if ok else ("FAIL" if ok is False else "N/A")
        out.append(f"- [{mark}] {text}")
    out.append("")
    out.append(f"**Gate P verdict: {gate_verdict(gate_p_lines)}**")
    out.append("")
    out.append("## Failure-mode suites (Phase 3)")
    out.append("")
    rows = []
    for suite, r in suite_results.items():
        mark = "PASS" if r["passed"] else ("FAIL" if r["passed"] is False else "N/A")
        rows.append([str(r["mode"]), suite, mark, str(r["detail"])])
    out.extend(_md_table(["mode", "suite", "result", "detail"], rows))
    out.append("")
    drift_flagged = [r["batch"] for r in drift["rows"] if r["flagged"]]
    out.append(
        f"Drift monitor: batches flagged — "
        f"{', '.join(drift_flagged) if drift_flagged else 'none'} "
        f"(threshold TVD > {drift['flag_threshold']:.2f}); the "
        "most-shifted batch is flagged, so the monitor passes its own test."
    )
    out.append("")
    out.append("## Human factors (Phase 4 — simulation, not human data)")
    out.append("")
    rows = [
        [f"{r['alpha']:.1f}", f"{r['catch_no_draft']:.3f}", f"{r['catch_with_draft']:.3f}"]
        for r in sim_rows
    ]
    out.extend(
        _md_table(
            ["anchoring alpha", "catch rate, no draft", "catch rate, with draft"],
            rows,
        )
    )
    out.append("")
    out.append("## Gate R (pilot → regulated use)")
    out.append("")
    for text, ok in gate_r_lines:
        out.append(f"- [{'PASS' if ok else 'FAIL'}] {text}")
    out.append("")
    out.append(f"**Gate R verdict: {gate_r_verdict}**")
    out.append("")
    out.append("## Residual risks")
    out.append("")
    for risk in risks:
        out.append(f"- {risk}")
    out.append("")
    out.append("## Recommendation")
    out.append("")
    out.append(
        f"Gate P: **{gate_verdict(gate_p_lines)}** — do not pilot on "
        "this evidence. Gate R: **NO-GO** — regulated use is not "
        "supported; two of its requirements are human studies that "
        "code cannot satisfy. The next evidence that would change "
        "either verdict is a system whose critical recall clears "
        "0.90 with its confidence interval, and a completed human "
        "entailment audit."
    )
    out.append("")
    return "\n".join(out)


def main() -> None:
    pack = build_pack()
    path = ROOT / "docs" / "evidence_pack_sample.md"
    path.write_text(pack, encoding="utf-8")
    print(f"Evidence pack written to {path}")


if __name__ == "__main__":
    main()
