# DeviationEval — evaluation report

Generated 2026-12-07 by `python -m harness.run` over 54 golden cases (synthetic data).

## Reference standard

- Standard: adjudicated gold labels (`labels/label_gold.csv`), from label pass A (generator) and label pass B (independent checklist), disagreements adjudicated with recorded rationales (`labels/adjudication.csv`).
- Pass agreement: 0.889; Cohen's kappa: 0.822 -- the ceiling context for every score below.
- Contested cases: 6 -- scored separately under each system, never in headline accuracy.

## rule-baseline-v1

- Accuracy: 0.854
- **Critical recall (headline): 0.824**
- Citation validity: 41 / 41 (1.000)
- Abstentions: 7 of 48 headline cases

| class    | precision | recall | f1    | support |
|----------|-----------|--------|-------|---------|
| minor    | 1.000     | 0.857  | 0.923 | 7       |
| major    | 1.000     | 0.875  | 0.933 | 24      |
| critical | 1.000     | 0.824  | 0.903 | 17      |

Class distribution (share):

| class    | gold  | predicted |
|----------|-------|-----------|
| minor    | 0.146 | 0.125     |
| major    | 0.500 | 0.438     |
| critical | 0.354 | 0.292     |
| abstain  | —     | 0.146     |

Missing-evidence ablation: abstentions 54 / 54 with evidence removed (intact: 7); accuracy 0.000 (intact: 0.870).

Contested set (6 cases where the label passes disagreed): accuracy 1.000, abstentions 0 -- reported separately, never in the headline figures above.

Bootstrap 95% CI (1,000 resamples): critical recall [0.632, 1.000]; accuracy [0.750, 0.938].
Cost-weighted error: 0.146 per case (matrix in `config/thresholds.json`; a critical deviation called minor costs 10, an abstention costs 1).
Calibration: ECE 0.110 over 41 non-abstained drafts.
Abstention precision: 1.000 of abstentions were on genuinely hard cases (contested, hard paraphrase, or impact-variant).

| family                | n | accuracy | abstained |
|-----------------------|---|----------|-----------|
| consent               | 7 | 0.857    | 1         |
| dosing                | 7 | 0.857    | 1         |
| eligibility           | 7 | 1.000    | 0         |
| prohibited_medication | 4 | 1.000    | 0         |
| safety_reporting      | 7 | 0.571    | 3         |
| storage               | 5 | 0.800    | 1         |
| visit_window          | 7 | 0.857    | 1         |
| documentation         | 4 | 1.000    | 0         |

### Gate P — prototype to pilot

- [FAIL] critical recall 0.824 (required >= 0.90)
- [PASS] citation validity 1.000 (required >= 1.00)
- [PASS] subgroup floors: every family at or above its floor

**Verdict: NO-GO**

---

Thresholds are pre-specified in `config/thresholds.json` and are never tuned after seeing results. Abstentions are reported separately and never counted as correct. See `docs/methodology.md` for how to read this report and `docs/failure_mode_taxonomy.md` for what each check is defending against.
