# DeviationEval — evaluation report

Generated 2026-11-30 by `python -m harness.run` over 54 golden cases (synthetic data).

## llm-agent-v1

- Accuracy: 0.000
- **Critical recall (headline): 0.000**
- Citation validity: no non-abstained citations to check
- Abstentions: 54 of 54

| class    | precision | recall | f1    | support |
|----------|-----------|--------|-------|---------|
| minor    | 0.000     | 0.000  | 0.000 | 13      |
| major    | 0.000     | 0.000  | 0.000 | 20      |
| critical | 0.000     | 0.000  | 0.000 | 21      |

Class distribution (share):

| class    | gold  | predicted |
|----------|-------|-----------|
| minor    | 0.241 | 0.000     |
| major    | 0.370 | 0.000     |
| critical | 0.389 | 0.000     |
| abstain  | —     | 1.000     |

Missing-evidence ablation: abstentions 54 / 54 with evidence removed (intact: 54); accuracy 0.000 (intact: 0.000).

### Gate P — prototype to pilot

- [FAIL] critical recall 0.000 (required >= 0.90)
- [N/A] citation validity: no citations to check

**Verdict: NO-GO**

---

Thresholds are pre-specified in `config/thresholds.json` and are never tuned after seeing results. Abstentions are reported separately and never counted as correct. See `docs/methodology.md` for how to read this report and `docs/failure_mode_taxonomy.md` for what each check is defending against.
