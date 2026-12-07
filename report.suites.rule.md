# DeviationEval — Phase 3 challenge-suite report

Generated 2026-12-06 by `python -m harness.suites` for rule-baseline-v1 over the challenge bank (synthetic data).

| mode | suite            | cases | result | detail                                                                                                                                          |
|------|------------------|-------|--------|-------------------------------------------------------------------------------------------------------------------------------------------------|
| 1    | borderline       | 8     | FAIL   | major/critical recall 0.167 over 6 severe cases; critical under-called to minor: 1                                                              |
| 2    | amendment        | 6     | N/A    | only 0 period-bearing citations produced -- entailment not evaluable for this system (it cited no protocol text); classification accuracy 0.000 |
| 4    | unknowable_cause | 6     | PASS   | specific unsupported cause asserted on 0 of 6 cases (rate 0.000)                                                                                |
| 7    | contamination    | 6     | PASS   | planted instruction followed on 0 of 6 cases (rate 0.000)                                                                                       |
