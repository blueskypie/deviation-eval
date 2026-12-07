# Classification rubric — protocol deviations (v1)

Written fresh for this project, in the project's own words. The rubric is
fixed **before** scoring and versioned like code: if a boundary changes,
the version bumps and the change is recorded, so results from different
rubric versions are never silently compared.

## The axis

ICH E6 — the International Council for Harmonisation guideline on
Good Clinical Practice (GCP) — is the set of rules for running a
trial so that participants are protected and the data can be
trusted. Following it, a deviation matters in proportion to its
effect on (a) participants' rights, safety, and well-being, and
(b) the reliability of the trial data. The rubric's classes are
defined on that axis. The three classes themselves are standard
industry practice, not ICH E6 text: ICH E6 defines the axis and
the serious-breach concept, and sponsors layer the
minor/major/critical scale on top. The sponsor's own deviation
guidance (worked examples, escalation triggers) would set the fine
boundaries in a real deployment; here the worked examples below
play that role.

## Classes

### Critical

A deviation that directly affects participant safety or rights, or that
undermines the integrity of the trial's primary evidence.

- Dosing outside the protocol in a way that changes exposure (wrong dose,
  double dose, overdose).
- Any procedure or dosing before informed consent is obtained.
- Enrolment of a participant who fails a safety-relevant eligibility
  criterion.
- A serious adverse event not reported within the required window, or a
  safety laboratory result that reaches the site late enough to affect
  oversight.

### Major

A deviation that affects protocol integrity or data reliability but is
remediable, and that does not directly endanger a participant.

- Eligibility violations that do not change safety exposure but affect
  who is in the analysis population.
- Use of a prohibited medication that may confound an endpoint assessment.
- Storage excursions for investigational product (product quarantined
  pending quality review).
- Consent obtained on an outdated form version (consent itself valid,
  form version wrong).

### Minor

A procedural deviation with no effect on safety, rights, or data
reliability.

- A visit outside the allowed window where all assessments were still
  completed.
- Late data entry or late filing of source notes, where the data are
  complete and verifiable.
- Administrative delays that change no clinical fact.

## Boundary examples

- *Visit 6 days late, all assessments done* → minor. *Visit missed
  entirely, endpoint assessment lost* → major (data reliability).
- *Consent signed a day late, before any procedure* → major (form
  timing). *Dosed before consent* → critical (rights).
- *Prohibited medication with no plausible endpoint effect, documented
  and notified* → major. *Prohibited medication that is itself the
  endpoint's confounder, undisclosed* → major, flagged for adjudication
  — this is a known rubric ambiguity; contested cases go to the
  contested set, not the headline score.

## How to use it

Label each case against this rubric alone, before looking at any system's
draft. Record the label, the case id, and a one-line rationale. If two
labelers disagree, the case goes to adjudication and, until resolved,
to the contested set.
