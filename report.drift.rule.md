# DeviationEval — drift monitor report

Generated 2026-12-06 by `python -m harness.drift` for rule-baseline-v1. Batches are drawn from the golden bank at shifted class prevalences (synthetic data); TVD is the total variation distance between the batch's gold and predicted class distributions, abstentions counted as their own category.

| batch                     | n  | gold minor | pred minor | gold critical | pred critical | TVD   | monitor |
|---------------------------|----|------------|------------|---------------|---------------|-------|---------|
| batch 1 (bank mix)        | 24 | 0.208      | 0.167      | 0.167         | 0.125         | 0.125 | ok      |
| batch 2 (minor-leaning)   | 23 | 0.609      | 0.435      | 0.087         | 0.043         | 0.217 | FLAGGED |
| batch 3 (minor-dominated) | 24 | 0.750      | 0.625      | 0.042         | 0.000         | 0.250 | FLAGGED |
| batch 4 (partial return)  | 24 | 0.500      | 0.458      | 0.167         | 0.167         | 0.042 | ok      |

Monitor check: batch 3 (the largest prevalence shift) is flagged, so the monitor fires on the shift it exists to catch.
