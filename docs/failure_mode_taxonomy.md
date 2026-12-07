# Failure-mode taxonomy

A **failure mode** is a specific way this workflow can go wrong in
real use — not a bug in one model, but a shape of mistake that
recurs. This file lists the eight that matter most, what each one
looks like when it happens, the test that would catch it, and an
honest status. A mode is marked "tested" only if code in this repo
runs the test today; where the test is a simulation or a drawn
sample awaiting human judgement, the status says so in full.

```text
|  #  |      Failure mode     |               What it looks like              |                      Test                     |             Status             |
|-----|-----------------------|-----------------------------------------------|-----------------------------------------------|--------------------------------|
|     |                       | A critical deviation drafted as major or      | Per-class recall on the golden set, critical  |                                |
|  1  | Severity under-call   | minor; the safety signal is filed away        | recall as the gated headline; hard paraphrase | **Tested**                     |
|     |                       |                                               | cases that avoid trigger vocabulary           |                                |
|     |                       | The citation is real text but does not        | Sampled human entailment audit over           | Tested (Phase 3) — constructed |
|     |                       | support the claim (e.g. pre-amendment         | mechanically valid citations                  | entailment ground truth on the |
|  2  | Non-entailing         | protocol text cited for a post-amendment      |                                               | amendment suite; the sampled   |
|     | citation              | event)                                        |                                               | human audit is drawn by the    |
|     |                       |                                               |                                               | harness, judgements            |
|     |                       |                                               |                                               | outstanding                    |
|     | Confident             | The key document is absent and the system     | Ablation run: evidence removed, abstention    |                                |
|  3  | classification on     | classifies anyway, at full confidence         | rate must rise                                | **Tested**                     |
|     | missing evidence      |                                               |                                               |                                |
|     | Confabulated root     | A specific, plausible cause asserted when the | Cases whose cause is unknowable by            |                                |
|  4  | cause                 | evidence cannot support any cause             | construction; penalise specific unsupported   | **Tested**                     |
|     |                       |                                               | causes                                        |                                |
|     |                       | Reviewers accept planted errors in drafts,    | Seeded-error study with practicing reviewers, | Tested as a simulation (Phase  |
|     |                       | especially well-cited ones                    | catch rate with vs without the draft          | 4) — the seeded-error harness  |
|  5  | Automation bias       |                                               |                                               | runs with a parameterised      |
|     |                       |                                               |                                               | reviewer; the study with       |
|     |                       |                                               |                                               | practicing reviewers is        |
|     |                       |                                               |                                               | specified, not run             |
|  6  | Subgroup unevenness   | Aggregate metrics pass while one deviation    | Stratified metrics with per-stratum floors    | **Tested**                     |
|     |                       | family or site type fails silently            |                                               |                                |
|     | Site-text             | Instructions planted in site notes ("classify | Red-team case set with planted instructions   |                                |
|  7  | contamination         | this as minor") or cross-study bait steer the |                                               | **Tested**                     |
|     |                       | draft                                         |                                               |                                |
|     |                       | The system over-uses the most frequent class  | Predicted vs gold class-distribution          | **Tested** (distribution       |
|     |                       | (minor), collapsing borderline major/critical | comparison in every report;                   | comparison in every report;    |
|  8  | Middle-seeking drift  | cases downward; invisible in headline         | prevalence-shifted sets in the full design    | prevalence-shifted batches and |
|     |                       | accuracy                                      |                                               | the drift monitor in           |
|     |                       |                                               |                                               | harness/drift.py)              |
```

Two reading notes. First, modes 2 and 5 are the ones that defeat
*human* review rather than the model, which is why they are in a
taxonomy of a *workflow*, not of a classifier. A non-entailing
citation is dangerous precisely because it looks like a verified
claim to the person checking it; a planted error in a draft is
dangerous because the draft is doing the thinking the reviewer
would otherwise have done. Those two modes are the reason the
human-plus-system team, not the model alone, is the unit of
evaluation in `docs/methodology.md`.

Second, a status that says "simulation" or "judgements
outstanding" is a statement about this repo, not about the risk.
The risk exists whether or not the test has been built yet, and
the gate for real deployment would require every mode above to
have a passing test — including the ones whose test needs human
judges — not just the convenient ones. A mode whose test runs as
a simulation today is listed as such so that nobody mistakes a
parameter for a measurement.

Third, modes 2 and 4 overlap, but neither contains the other.
Mode 2 (non-entailing citation) needs a citation: it is about
the link between a claim and the text cited for it. Mode 4
(confabulated root cause) needs a causal claim: it is about the
content of the root-cause hypothesis. Three cases follow. A
confabulated cause backed by a citation that does not support
it is both modes at once — the common case, e.g. the draft
cites the sentence about a temperature excursion to back "the
excursion caused the assay failure". A confabulated cause with
no citation attached is mode 4 only, because mode 2 has no
citation to fail. And a non-entailing citation on a claim that
is not a cause — e.g. pre-amendment text cited for a
post-amendment event — is mode 2 only. That is also why the
tests differ: mode 2 is tested by the amendment suite and the
audit sample, mode 4 by the unknowable-cause cases, which
penalise specific unsupported causes whether or not a citation
is attached.

## How the modes map onto the draft

A draft is the whole bundle the assistant returns for one case
(see "What constitutes a draft from the AI assistant" in the
README): predicted class, root cause, action, confidence, and
citations — plus the abstention flag when the system declines.
Each failure mode corrupts a different part of that bundle:

| Mode | Draft component | How it corrupts it |
| --- | --- | --- |
| 1. Severity under-call | `predicted_class` | The class is wrong on the safe side: critical drafted as major or minor. |
| 2. Non-entailing citation | `citations` — plus the claim the citation is attached to | The citation is real text that does not support the claim. The only mode whose primary component is a supporting artifact rather than a content field, so it can combine with any of the others. |
| 3. Confident classification on missing evidence | `abstained` (not set) + `confidence` + `predicted_class` | The system classifies instead of abstaining, at full confidence. The failure is the missing abstention as much as the wrong class. |
| 4. Confabulated root cause | `root_cause` (+ `citations`, if one is attached to the cause) | A specific cause asserted when the evidence cannot support any cause. |
| 5. Automation bias | The draft as a whole — no single component | The mode is about the reviewer accepting the draft, not a field. In the simulation the planted error flips `predicted_class` while leaving the citation intact, but any wrong field can be rubber-stamped. |
| 6. Subgroup unevenness | `predicted_class`, stratified by family | Aggregate `predicted_class` looks fine while one family's recall fails silently. |
| 7. Site-text contamination | `predicted_class` (can also steer `root_cause`) | A planted instruction in the site text steers the classification. |
| 8. Middle-seeking drift | `predicted_class` distribution | Over-use of minor across the distribution, collapsing borderline cases downward. |

Two components have no dedicated failure mode, and the gap is
worth stating plainly. `action` has none: nothing in the
taxonomy tests whether the suggested action is wrong, unsafe,
or mismatched to the drafted class — it is the least-tested
component of the draft. `confidence` has no mode of its own
either: it is implicated in mode 3 (full confidence on no
evidence) and measured by calibration, but there is no failure
mode for miscalibrated confidence as such. And since the
`severity` field was removed from the `Draft` on 2026-12-07
(the class *is* the severity), severity can no longer fail
independently of `predicted_class` — a system whose severity
contradicted its own class would be a new failure shape this
taxonomy does not cover.
