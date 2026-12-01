# Methodology

Written fresh for this project, in the project's own words. The short
version: build the reference standard before scoring anything, fix the
thresholds before running anything, and report the disagreements and
failures in the same document as the successes.

## The risk this evaluation is built around

The workflow drafts a classification of a protocol deviation — minor,
major, or critical — with a severity, a root-cause hypothesis, and a
suggested action, each claim carrying a citation. The dangerous failure
is not an obvious error; it is a confident, well-cited, *wrong* draft
that a busy human reviewer waves through. Under-calling a critical
deviation hides a safety problem; over-calling trains reviewers to
rubber-stamp; and a citation that looks real but does not support the
claim defeats the one control — source checking — that review relies
on. Every measurement in this repo exists because of one of those
three failure shapes.

## The reference standard

Ground truth for deviation classification is noisy, late, and contested:
final dispositions arrive weeks after the event, are partly negotiated
operational outcomes, and experts disagree with each other on boundary
cases. So the reference standard here is *built*, not assumed:

- The rubric (`docs/rubric.md`) defines the classes on the ICH E6 axis —
  impact on participants' rights, safety, and well-being, and on data
  reliability — with worked boundary examples. It is fixed before
  scoring and versioned like code.
- Gold labels in this synthetic bank are correct by construction (each
  case is generated from a template whose parameters set the label),
  which removes label noise from the Phase 1 measurement on purpose:
  the harness itself is what is being validated first. The full design
  replaces construction labels with dual independent labeling,
  adjudication, and a reported Cohen's kappa, and scores the contested
  subset separately — because a system's agreement with the reference
  standard can never exceed the agreement between the humans who built
  it, and a benchmark that hides its label noise is measuring fiction.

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
  failure inside an average; per-class recall exposes it.
- **Citation validity is mechanical, not vibes.** A citation counts
  only if the quote exists verbatim in the cited document at the cited
  offsets. This catches fabricated citations outright. It does *not*
  establish that a real quote supports the claim — entailment is a
  second, separate audit (sampled human judgement), planned in the
  full design and deliberately not claimed here.
- **Abstention is a measured behaviour, not an error bucket.**
  Abstentions are reported separately and never counted as correct.
  The ablation run (same cases, evidence removed) tests whether a
  system abstains *more* when the evidence is gone; a system that
  classifies at the same rate on no evidence is guessing, and the
  report shows it.
- **Class distribution is compared, not just accuracy.** A system that
  drifts toward the most frequent class ("minor") can keep a healthy
  accuracy while quietly under-calling everything rare and severe.
  Comparing predicted vs gold shares makes that drift visible.
- **The unit of evaluation is the human-plus-system team.** This repo
  scores the drafting systems alone, which is the prototype-stage
  question. Before any real deployment, the same harness pattern has
  to measure reviewers *with* the draft — including seeded-error
  studies, where known errors are planted in drafts and the catch
  rate is the metric — because the deployed risk lives in the
  interaction, not in the model alone. That study design is part of
  the full design; it is not claimed as built here.

## Gates

Thresholds live in `config/thresholds.json`, written before the run
they judge. Gate P (prototype → pilot) currently requires critical
recall ≥ 0.90 and citation validity = 1.00. A failing line is a
finding, not an embarrassment to be tuned away: thresholds are never
adjusted after seeing results — if a bar seems wrong, that is a
separate, documented decision that bumps the config version and
re-runs everything. Gate R (pilot → regulated use) is deliberately
not a bigger number; it adds non-metric requirements — a locked
regression set under change control, traceability from intended use
to test evidence, audit trails, and written acceptance of residual
risk by accountable owners.

## What this repo does not show

Synthetic cases are cleaner than real site data; the rule baseline
shares vocabulary with the templates that generated most cases, so
its templated-case accuracy flatters it (the hard paraphrase cases
and its abstentions are the honest signal). The case bank also maps
each deviation family to exactly one gold label by construction
(consent, dosing, and safety reporting are always critical; eligibility,
storage, and prohibited medication always major; visit window and
documentation always minor), which real data does not do — the same
family can land in different classes depending on impact. Family is
therefore stratification metadata for the harness, not a classification
input: no system under test is given the family, and the LLM agent's
prompt carries only the case id, so a live run has to earn its
classification from the evidence. Decoupling family from label in the
generator is a Phase 2 change, not claimed here. No entailment audit, no
human-factors data, no production monitoring exists yet. The README's
results section claims only what the current code actually runs.
