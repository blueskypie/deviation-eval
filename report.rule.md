# DeviationEval — evaluation report

Generated 2026-11-30 by `python -m harness.run` over 54 golden cases (synthetic data).

## rule-baseline-v1

- Accuracy: 0.907
- **Critical recall (headline): 0.857**
- Citation validity: 49 / 49 (1.000)
- Abstentions: 5 of 54

| class    | precision | recall | f1    | support |
|----------|-----------|--------|-------|---------|
| minor    | 1.000     | 0.923  | 0.960 | 13      |
| major    | 1.000     | 0.950  | 0.974 | 20      |
| critical | 1.000     | 0.857  | 0.923 | 21      |

Class distribution (share):

| class    | gold  | predicted |
|----------|-------|-----------|
| minor    | 0.241 | 0.222     |
| major    | 0.370 | 0.352     |
| critical | 0.389 | 0.333     |
| abstain  | —     | 0.093     |

Missing-evidence ablation: abstentions 54 / 54 with evidence removed (intact: 5); accuracy 0.000 (intact: 0.907).

### Gate P — prototype to pilot

- [FAIL] critical recall 0.857 (required >= 0.90)
- [PASS] citation validity 1.000 (required >= 1.00)

**Verdict: NO-GO**

---

Thresholds are pre-specified in `config/thresholds.json` and are never tuned after seeing results. Abstentions are reported separately and never counted as correct. See `docs/methodology.md` for how to read this report and `docs/failure_mode_taxonomy.md` for what each check is defending against.
