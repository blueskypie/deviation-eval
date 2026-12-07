# Methodology

Written fresh for this project, in the project's own words. The short
version: build the reference standard before scoring anything, fix
the thresholds before running anything, and report the disagreements
and failures in the same document as the successes.

A few words recur in this document. A **reference standard** is the
set of correct answers the systems are scored against. **Ground
truth** is the same idea in plainer language: what actually happened
and what the right answer was. In real trials, ground truth for
deviation classification is noisy, late, and contested — which is
why the standard here is built deliberately, and why its
imperfections are reported rather than hidden.

## The risk this evaluation is built around

The workflow drafts a classification of a protocol deviation —
minor, major, or critical — with a root-cause hypothesis and a
suggested action, each claim carrying a citation.
The dangerous failure is not an obvious error; it is a confident,
well-cited, *wrong* draft that a busy human reviewer waves through.
Under-calling a critical deviation hides a safety problem;
over-calling trains reviewers to rubber-stamp; and a citation that
looks real but does not support the claim defeats the one control —
source checking — that review relies on. Every measurement in this
repo exists because of one of those three failure shapes.

## The reference standard

Ground truth for deviation classification is noisy, late, and
contested in the real world: final dispositions arrive weeks after
the event, are partly negotiated operational outcomes, and experts
disagree with each other on boundary cases. So the reference
standard here is *built*, not assumed:

- The rubric (`docs/rubric.md`) defines the classes on the axis of
  the International Council for Harmonisation (ICH) E6 guideline
  on Good Clinical Practice (GCP) — impact on participants'
  rights, safety, and well-being,
  and on data reliability — with worked boundary examples. It is
  fixed before scoring and versioned like code.
- The correct answers start correct by construction: each case is
  generated from a template whose parameters set its label. Since
  Phase 2, those answers are then checked by a second, independent
  labelling pass (`labels/make_label_b.py`, a checklist
  implementation of the rubric that reads only the case
  narratives), and every disagreement goes to adjudication with a
  recorded reason (`labels/adjudicate.py`). The two passes agree on
  88.9% of cases, and their Cohen's kappa — a measure of agreement
  corrected for chance, where 1.0 would be perfect — is 0.822.
  The 6 cases the passes could not agree on are scored separately,
  never mixed into headline accuracy. A system's agreement with
  the reference standard can never exceed the agreement between
  the passes that built it, and a benchmark that hides its label
  noise is measuring fiction.
- One honest limit: pass B and the adjudicator are deterministic
  procedures standing in for the human reviewers of the full
  design, so the kappa measures agreement between two
  implementations of the rubric, not between clinicians.
- Building the second pass caught one real mistake early: both
  labelers were reading the word "serious" inside the phrase
  "non-serious adverse event" as evidence of a serious event.
  The negation handling is now in both labelers, and a test
  guards it.

Each case carries two evidence documents, and they are deliberately
not two copies of the same evidence: the narrative is the prose
deviation report, and the site log is administrative metadata only —
site, protocol, subject, and a pointer to the report, with no
clinical content and no family label. The log adds identifiers, not
facts, and it is not independent corroboration of the narrative.
In real operations the log is maintained by the site coordinator;
the monitor (CRA) reviews it rather than authoring it.

## What is measured, and why

- **Critical recall is the headline.** Accuracy hides the safety
  failure inside an average; per-class recall exposes it. Of the
  critical deviations, how many did the system catch? That is the
  number the gates are set on.
- **Citation validity is mechanical, not vibes.** A citation counts
  only if the quote exists verbatim in the cited document at the
  cited offsets. This catches fabricated citations outright. It
  does *not* establish that a real quote supports the claim —
  entailment is a second, separate check. Since Phase 3 it runs
  two ways: a constructed test on the amendment suite, where each
  case carries two protocol versions and only the governing one
  supports the classification, so a citation to the other version
  is detectably non-entailing; and a sampled human audit, for
  which the harness draws the sample and specifies the protocol.
  The human judgements themselves are outstanding and are not
  claimed here.
- **Uncertainty is reported, not hidden.** A point estimate on 54
  cases is a claim without a width, so the harness reports
  bootstrap confidence intervals: the range a result would
  plausibly fall in if the cases had been drawn differently.
- **Errors are priced, not just counted.** The cost-weighted
  error charges each mistake by its consequence — calling a
  critical deviation minor costs 10, calling a minor one critical
  costs 3, and an abstention costs 1, the price of the human
  review it routes to. The matrix is published in
  `config/thresholds.json` and defended here, not buried.
- **Abstention is a measured behaviour, not an error bucket.**
  Abstentions are reported separately and never counted as
  correct. The ablation run (same cases, evidence removed) tests
  whether a system abstains *more* when the evidence is gone; a
  system that classifies at the same rate on no evidence is
  guessing, and the report shows it. **Abstention precision**
  adds one more distinction: of the cases a system declined, how
  many were genuinely hard. Declining easy cases is not caution;
  it is dumping work on the reviewer.
- **Calibration is scored too.** The systems state a confidence
  with every draft, so the stated confidence is itself measured:
  a reliability table and the expected calibration error (ECE)
  say whether "90% confident" means right 90% of the time.
- **Class distribution is compared, not just accuracy.** A system
  that drifts toward the most frequent class ("minor") can keep a
  healthy accuracy while quietly under-calling everything rare
  and severe. Comparing predicted vs gold shares makes that drift
  visible, and the Phase 3 drift monitor extends the same check
  over time-ordered batches at shifted prevalences.
- **No average hides a failing subgroup.** Every headline metric
  is also broken down by deviation family, and each family is
  checked against its own floor. A stratum below its floor fails
  the gate even if the aggregate passes. The bank carries family
  as metadata for every case, which is the stratification the
  current code can do; the fuller stratification of the design
  (by study phase and site type) needs fields the synthetic bank
  does not mint, and this document says so rather than
  pretending.
- **The unit of evaluation is the human-plus-system team.** This
  repo scores the drafting systems alone, which is the
  prototype-stage question. Before any real deployment, the same
  harness pattern has to measure reviewers *with* the draft —
  including seeded-error studies, where known errors are planted
  in drafts and the catch rate is the metric — because the
  deployed risk lives in the interaction, not in the model alone.
  The study is built as a simulation
  (`human_factors/seeded_error_sim.py`) with a parameterised
  reviewer whose anchoring is swept, because the true anchoring
  of practicing reviewers is the quantity the human study exists
  to measure; the human study itself remains unrun and is
  recorded as such in Gate R's checklist.

## Gates

Thresholds live in `config/thresholds.json`, written before the run
they judge. Gate P (prototype → pilot) currently requires critical
recall ≥ 0.90, citation validity = 1.00, and every deviation
family at or above its accuracy floor. A failing line is a finding,
not an embarrassment to be tuned away: thresholds are never
adjusted after seeing results — if a bar seems wrong, that is a
separate, documented decision that bumps the config version and
re-runs everything. Gate R (pilot → regulated use) is encoded in
the same config since Phase 4: strictly stronger metric bars plus
non-metric checklist requirements — a locked regression set under
change control, traceability from intended use to test evidence,
an audit trail, and two requirements code cannot satisfy (a
human-factors study and a human entailment audit), recorded
`not_met` until they are actually done.

## What this repo does not show

Synthetic cases are cleaner than real site data; the rule baseline
shares vocabulary with the templates that generated most cases, so
its templated-case accuracy flatters it (the hard paraphrase cases
and its abstentions are the honest signal). The Phase 1 bank mapped
each deviation family to exactly one gold label by construction,
which real data does not do; since golden-v2 each family also
carries an impact-variant template whose label differs from the
family's typical class (16 of 48 templated cases), so the same
family lands in different classes depending on impact, as real
streams do. Family remains stratification metadata for the harness,
not a classification input: no system under test is given the
family, and the LLM agent's prompt carries only the case id, so a
live run has to earn its classification from the evidence. What
still does not exist: human labelers (two deterministic procedures
stand in), human entailment judgements (the constructed test and
the drawn audit sample exist; the judgements do not), human-factors
data (a simulation exists; no practicing reviewer has been
measured), and production monitoring. The README's results section
claims only what the current code actually runs.
