# DeviationEval — drift monitor report

Generated 2026-12-06 by `python -m harness.drift` for llm-agent-v1. Batches are drawn from the golden bank at shifted class prevalences (synthetic data); TVD is the total variation distance between the batch's gold and predicted class distributions, abstentions counted as their own category.

| batch                     | n  | gold minor | pred minor | gold critical | pred critical | TVD   | monitor |
|---------------------------|----|------------|------------|---------------|---------------|-------|---------|
| batch 1 (bank mix)        | 24 | 0.208      | 0.000      | 0.167         | 0.000         | 1.000 | FLAGGED |
| batch 2 (minor-leaning)   | 23 | 0.609      | 0.000      | 0.087         | 0.000         | 1.000 | FLAGGED |
| batch 3 (minor-dominated) | 24 | 0.750      | 0.000      | 0.042         | 0.000         | 1.000 | FLAGGED |
| batch 4 (partial return)  | 24 | 0.500      | 0.000      | 0.167         | 0.000         | 1.000 | FLAGGED |

Monitor check: batch 3 (the largest prevalence shift) is flagged, so the monitor fires on the shift it exists to catch.
