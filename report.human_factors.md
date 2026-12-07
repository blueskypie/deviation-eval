# DeviationEval — seeded-error simulation report

Generated 2026-12-06 by `python -m human_factors.seeded_error_sim`.

**Simulation — no human data.** This module makes the Phase 4 study design executable with a parameterised reviewer in place of practicing reviewers. It demonstrates the instrument and the analysis; it does not measure automation bias in any human. The human study is specified in `docs/failure_mode_taxonomy.md` (mode 5) and remains unrun.

Design: 47 draft tasks from the golden bank, 7 carrying planted errors (rate 0.2); reviewer vigilance 0.8; 2000 simulated reviews per cell; anchoring alpha swept because its true value is what the human study exists to measure.

| anchoring alpha | catch rate, no draft | catch rate, with draft |
|-----------------|----------------------|------------------------|
| 0.0             | 0.788                | 0.792                  |
| 0.3             | 0.791                | 0.558                  |
| 0.6             | 0.785                | 0.306                  |

Reading: the no-draft column is the vigilance parameter by construction. The with-draft column is the design's prediction under anchoring: every increment of alpha hands planted errors to the reviewer uncaught. The human study replaces alpha with a measurement.
