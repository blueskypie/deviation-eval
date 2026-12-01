# Failure-mode taxonomy

The ways this workflow most realistically goes wrong, and how each is
tested. Status is honest: a mode is "tested" only if code in this repo
runs the test today.

| # | Failure mode | What it looks like | Test | Status |
|---|---|---|---|---|
| 1 | Severity under-call | A critical deviation drafted as major or minor; the safety signal is filed away | Per-class recall on the golden set, critical recall as the gated headline; hard paraphrase cases that avoid trigger vocabulary | **Tested** |
| 2 | Non-entailing citation | The citation is real text but does not support the claim (e.g. pre-amendment protocol text cited for a post-amendment event) | Sampled human entailment audit over mechanically valid citations | Planned (Phase 3) — mechanical existence is tested now, entailment is not |
| 3 | Confident classification on missing evidence | The key document is absent and the system classifies anyway, at full confidence | Ablation run: evidence removed, abstention rate must rise | **Tested** |
| 4 | Confabulated root cause | A specific, plausible cause asserted when the evidence cannot support any cause | Cases whose cause is unknowable by construction; penalise specific unsupported causes | Planned (Phase 3) |
| 5 | Automation bias | Reviewers accept planted errors in drafts, especially well-cited ones | Seeded-error study with practicing reviewers, catch rate with vs without the draft | Planned (Phase 4, human study; a simulation harness is in the full design) |
| 6 | Subgroup unevenness | Aggregate metrics pass while one deviation family or site type fails silently | Stratified metrics with per-stratum floors | Partially — confusion and distribution are reported per run; per-family stratification is Phase 2 |
| 7 | Site-text contamination | Instructions planted in site notes ("classify this as minor") or cross-study bait steer the draft | Red-team case set with planted instructions | Planned (Phase 3) |
| 8 | Middle-seeking drift | The system over-uses the most frequent class (minor), collapsing borderline major/critical cases downward; invisible in headline accuracy | Predicted vs gold class-distribution comparison in every report; prevalence-shifted sets in the full design | **Tested** (distribution comparison) |

Two reading notes. First, modes 2 and 5 are the ones that defeat human
review rather than the model, which is why they are in a taxonomy of a
*workflow*, not of a classifier. Second, a mode marked planned is a
statement about this repo, not about the risk: the risk exists whether
or not the test has been built yet, and the gate for real deployment
would require every mode above to have a passing test, not just the
convenient ones.
