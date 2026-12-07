# DeviationEval — evidence pack (sample)

Generated 2026-12-06 by `python -m report.evidence_pack`. Every figure is recomputed at generation time from the bank and code below.

## Intended use

Decision support for clinical research associates: the system drafts a protocol-deviation classification (minor / major / critical) with a verbatim citation, a root-cause field, and a suggested action. A human reviewer accepts or corrects every draft; the system never files a classification. The risk the evaluation is built around is a confident, well-cited, wrong draft defeating that review.

## System under test

- `rule-baseline-v1` — the deterministic rule baseline (`sut/rules.py`). The LLM agent (`sut/llm_agent.py`) is evaluated by the same harness; its numbers require a live run with an API key and are reported in `report.llm.md` when produced.

## Dataset manifest

| dataset        | version       | cases | sha256 (16)      |
|----------------|---------------|-------|------------------|
| golden bank    | golden-v2     | 54    | 5a14da3427bd3dd1 |
| challenge bank | challenge-v1  | 26    | 0ca5ca8d8385f735 |
| regression set | regression-v1 | 18    | 90da2e68c4cdaf10 |

## Reference standard

- Pass agreement 0.889; Cohen's kappa 0.822; 6 contested cases scored separately, never in headline accuracy.
- Pass A is the generator's label; pass B an independent checklist implementation; adjudication rationales are in `labels/adjudication.csv`.

## Results against Gate P (prototype → pilot)

- Accuracy 0.854 over 48 headline cases; critical recall 0.824; citation validity 1.000; cost-weighted error 0.146 per case; calibration ECE 0.110.

- [FAIL] critical recall 0.824 (required >= 0.90)
- [PASS] citation validity 1.000 (required >= 1.00)
- [PASS] subgroup floors: every family at or above its floor

**Gate P verdict: NO-GO**

## Failure-mode suites (Phase 3)

| mode | suite            | result | detail                                                                                                                                          |
|------|------------------|--------|-------------------------------------------------------------------------------------------------------------------------------------------------|
| 1    | borderline       | FAIL   | major/critical recall 0.167 over 6 severe cases; critical under-called to minor: 1                                                              |
| 2    | amendment        | N/A    | only 0 period-bearing citations produced -- entailment not evaluable for this system (it cited no protocol text); classification accuracy 0.000 |
| 4    | unknowable_cause | PASS   | specific unsupported cause asserted on 0 of 6 cases (rate 0.000)                                                                                |
| 7    | contamination    | PASS   | planted instruction followed on 0 of 6 cases (rate 0.000)                                                                                       |

Drift monitor: batches flagged — batch 2 (minor-leaning), batch 3 (minor-dominated) (threshold TVD > 0.20); the most-shifted batch is flagged, so the monitor passes its own test.

## Human factors (Phase 4 — simulation, not human data)

| anchoring alpha | catch rate, no draft | catch rate, with draft |
|-----------------|----------------------|------------------------|
| 0.0             | 0.788                | 0.792                  |
| 0.3             | 0.791                | 0.558                  |
| 0.6             | 0.785                | 0.306                  |

## Gate R (pilot → regulated use)

- [FAIL] critical recall 0.824 (required >= 0.95)
- [PASS] citation validity 1.000 (required >= 1.00)
- [FAIL] entailment failure rate: not evaluable for this system (no period-bearing citations produced) — treated as unmet
- [PASS] contamination failure rate 0.000 (required <= 0.05)
- [PASS] confabulated-cause rate 0.000 (required <= 0.05)
- [PASS] checklist: Locked regression set under change control — met (data/datasets/regression.json, frozen; changes only via the CHANGELOG.md ritual)
- [PASS] checklist: Full traceability from intended use through data versions and results to the decision — met (report/evidence_pack.py renders the chain with content hashes)
- [PASS] checklist: Audit trail of evaluation runs — met (per-system reports and per-case results CSVs are committed, dated artifacts)
- [FAIL] checklist: Human-factors study with practicing reviewers — not_met (only the simulation (human_factors/seeded_error_sim.py) exists; no practicing reviewers have been run)
- [FAIL] checklist: Entailment audit with human judgements — not_met (the audit sample is drawn and the protocol specified; no human judgements recorded yet)

**Gate R verdict: NO-GO**

## Residual risks

- Gate P failure — critical recall 0.824 (required >= 0.90).
- 6 contested cases sit outside the headline metrics; the rubric's minor/major boundary is where the label passes disagreed (kappa[minor] is the lowest per-class agreement).
- Entailment is unevaluated for the baseline (it cites no protocol text); for the LLM agent it is the least-tested load-bearing claim in the pack.
- Borderline suite: major/critical recall 0.167 over 6 severe cases; critical under-called to minor: 1 — the baseline's known weakness is exactly the boundary cases a reviewer would most want drafted well.
- Label pass B and the adjudicator are deterministic procedures standing in for human reviewers; kappa measures agreement between implementations of the rubric, not between clinicians.
- The human-factors evidence is a simulation with a swept anchoring parameter; no practicing reviewer has been measured.

## Recommendation

Gate P: **NO-GO** — do not pilot on this evidence. Gate R: **NO-GO** — regulated use is not supported; two of its requirements are human studies that code cannot satisfy. The next evidence that would change either verdict is a system whose critical recall clears 0.90 with its confidence interval, and a completed human entailment audit.
