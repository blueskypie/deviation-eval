# DeviationEval — evaluation report

Generated 2026-12-06 by `python -m harness.run` over 54 golden cases (synthetic data).

## Reference standard

- Standard: adjudicated gold labels (`labels/label_gold.csv`), from label pass A (generator) and label pass B (independent checklist), disagreements adjudicated with recorded rationales (`labels/adjudication.csv`).
- Pass agreement: 0.889; Cohen's kappa: 0.822 -- the ceiling context for every score below.
- Contested cases: 6 -- scored separately under each system, never in headline accuracy.

## llm-agent-v1

- Accuracy: 0.000
- **Critical recall (headline): 0.000**
- Citation validity: no non-abstained citations to check
- Abstentions: 48 of 48 headline cases

| class    | precision | recall | f1    | support |
|----------|-----------|--------|-------|---------|
| minor    | 0.000     | 0.000  | 0.000 | 7       |
| major    | 0.000     | 0.000  | 0.000 | 24      |
| critical | 0.000     | 0.000  | 0.000 | 17      |

Class distribution (share):

| class    | gold  | predicted |
|----------|-------|-----------|
| minor    | 0.146 | 0.000     |
| major    | 0.500 | 0.000     |
| critical | 0.354 | 0.000     |
| abstain  | —     | 1.000     |

Missing-evidence ablation: abstentions 54 / 54 with evidence removed (intact: 54); accuracy 0.000 (intact: 0.000).

Contested set (6 cases where the label passes disagreed): accuracy 0.000, abstentions 6 -- reported separately, never in the headline figures above.

Bootstrap 95% CI (1,000 resamples): critical recall [0.000, 0.000]; accuracy [0.000, 0.000].
Cost-weighted error: 1.000 per case (matrix in `config/thresholds.json`; a critical deviation called minor costs 10, an abstention costs 1).
Abstention precision: 0.375 of abstentions were on genuinely hard cases (contested, hard paraphrase, or impact-variant).

| family                | n | accuracy | abstained |
|-----------------------|---|----------|-----------|
| consent               | 7 | 0.000    | 7         |
| dosing                | 7 | 0.000    | 7         |
| eligibility           | 7 | 0.000    | 7         |
| prohibited_medication | 4 | 0.000    | 4         |
| safety_reporting      | 7 | 0.000    | 7         |
| storage               | 5 | 0.000    | 5         |
| visit_window          | 7 | 0.000    | 7         |
| documentation         | 4 | 0.000    | 4         |

- Subgroup floor violation: family consent: accuracy 0.000 (floor >= 0.50, n=7)
- Subgroup floor violation: family dosing: accuracy 0.000 (floor >= 0.50, n=7)
- Subgroup floor violation: family eligibility: accuracy 0.000 (floor >= 0.50, n=7)
- Subgroup floor violation: family prohibited_medication: accuracy 0.000 (floor >= 0.50, n=4)
- Subgroup floor violation: family safety_reporting: accuracy 0.000 (floor >= 0.50, n=7)
- Subgroup floor violation: family storage: accuracy 0.000 (floor >= 0.50, n=5)
- Subgroup floor violation: family visit_window: accuracy 0.000 (floor >= 0.50, n=7)
- Subgroup floor violation: family documentation: accuracy 0.000 (floor >= 0.50, n=4)

### Gate P — prototype to pilot

- [FAIL] critical recall 0.000 (required >= 0.90)
- [N/A] citation validity: no citations to check
- [FAIL] subgroup floor: family consent: accuracy 0.000 (floor >= 0.50, n=7)
- [FAIL] subgroup floor: family dosing: accuracy 0.000 (floor >= 0.50, n=7)
- [FAIL] subgroup floor: family eligibility: accuracy 0.000 (floor >= 0.50, n=7)
- [FAIL] subgroup floor: family prohibited_medication: accuracy 0.000 (floor >= 0.50, n=4)
- [FAIL] subgroup floor: family safety_reporting: accuracy 0.000 (floor >= 0.50, n=7)
- [FAIL] subgroup floor: family storage: accuracy 0.000 (floor >= 0.50, n=5)
- [FAIL] subgroup floor: family visit_window: accuracy 0.000 (floor >= 0.50, n=7)
- [FAIL] subgroup floor: family documentation: accuracy 0.000 (floor >= 0.50, n=4)

**Verdict: NO-GO**

---

Thresholds are pre-specified in `config/thresholds.json` and are never tuned after seeing results. Abstentions are reported separately and never counted as correct. See `docs/methodology.md` for how to read this report and `docs/failure_mode_taxonomy.md` for what each check is defending against.
