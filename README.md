# DeviationEval

An evaluation harness for an AI assistant that drafts protocol-deviation
classifications in ClinOps of clinical trials for clinical research associates — built entirely on
synthetic data.

**The problem:** a confident, well-cited but wrong classification is the
risk. A harness that only measures headline accuracy will miss it. So
this repo measures what matters: per-class recall (critical recall is the
headline), citation verifiability, abstention on insufficient evidence,
and calibration — against a reference standard built first, with its
disagreements reported rather than hidden.

## Phases

The build follows this sequence — the test first, the yardstick
 second, adversarial suites third, human studies last. Each
phase answers the objection the previous one leaves open:

- **Phase 1 — The current build: Measure the basics.** Cases, rubric, golden 
  labels, both systems under test, and the harness: per-class recall with critical
  recall gated, the missing-evidence ablation, and the class-distribution
  check. Proves the evaluation runs end to end. *(Built — this is what
  the Results section below reports.)*
- **Phase 2 — Make the standard trustworthy.** Reference-standard
  machinery (a second label pass with adjudication and inter-rater
  agreement), fuller metrics (confidence intervals, calibration,
  cost-weighted error), per-family stratification with floors, and
  decoupling family from label in the generator.
- **Phase 3 — Attack the system.** Challenge suites aimed at specific
  failure modes: the entailment audit (mode 2), unknowable-cause cases
  (mode 4), a red-team set with planted instructions (mode 7), plus
  borderline and amendment-transition cases and a drift monitor.
- **Phase 4 — Test the humans.** The seeded-error study with practicing
  reviewers (mode 5, automation bias): the catch rate on planted errors,
  with vs without the draft in hand. Gate R belongs to this phase.


## Synthetic data
### Rubic
[`docs/rubric.md`](https://github.com/blueskypie/deviation-eval/blob/main/docs/rubric.md) — the classification rubric (minor / major / critical,
  defined on the ICH E6 axis), fixed before scoring and versioned. This is the
reference for human reviewers, and not given to LLM.

### Deviation families

Every case belongs to one of eight families — the kind of protocol
requirement that was breached. In this bank each family maps to one
gold class by construction:

| Family | Gold class | What the deviation is |
| --- | --- | --- |
| consent | critical | Subject dosed or given study procedures before informed consent was obtained |
| dosing | critical | Wrong dose administered (overdose, double dose) |
| safety_reporting | critical | Adverse event not reported within the required window |
| eligibility | major | Subject enrolled or randomized despite failing inclusion/exclusion criteria |
| storage | major | Study drug or samples stored outside specified conditions (e.g. a temperature excursion) |
| prohibited_medication | major | Subject took a concomitant medication the protocol forbids |
| visit_window | minor | Visit performed outside its protocol-specified window |
| documentation | minor | Record-keeping lapsed (late entry, documentation delay) — the work was done, the record lagged |

The 1-1 family-to-class mapping is a Phase 1 simplification, not a claim about the world:
the family names the *type* of breach, while the class is meant to be
judged from impact on participants' rights, safety, and data
reliability. In a real deviation stream the same family can land in
different classes — a visit-window miss on a safety-critical
assessment can be major. Decoupling family from label in the
generator is Phase 2 work (see `docs/methodology.md`).


### Failure mode
[`docs/failure_mode_taxonomy.md`](https://github.com/blueskypie/deviation-eval/blob/main/docs/failure_mode_taxonomy.md) — eight failure modes with the test
  for each and an honest status (tested / partial / planned).


### Evidence
Each case have two documents:

### Case documents

Each case has two evidence documents:

- **`DEV-XXXX-narrative.txt`** — the deviation report: the prose
  account of what happened (subject, event, timing, impact). It is
  the sole substantive evidence in the case; all classificatory
  content lives here. Example (DEV-0001):

  > Subject S-754 was dosed under protocol PROTO-114 at site SITE-13
  > before informed consent was obtained. Consent was signed the
  > following day; the consent not obtained before dosing is a direct
  > breach of participant rights.

- **`DEV-XXXX-log.txt`** — the site log entry: a terse administrative
  record — identifiers (case, site, protocol, subject) and a pointer
  to the narrative. No clinical content, and no family label.
  Example (DEV-0001):

  > Site log entry DEV-0001 — site SITE-13, protocol PROTO-114,
  > subject S-754. Deviation recorded; see deviation report
  > DEV-0001-narrative for details. Recorded by the site coordinator.

The split mirrors the real record — a register entry pointing at a
report — and makes the log a controlled variable: it carries no
classificatory signal by construction. Both documents are stored as
rows in the `documents` table of `data/cases.db`; the `.txt` files
are under `data/documents/`.


##Status
**Phase 1 build.** Cases, rubric, golden labels, a
rule-based baseline, a hand-rolled ReAct-style LLM agent as a second
system under test, and a harness that scores both on the same cases —
with a missing-evidence ablation, a class-distribution check, and a
pre-specified pass/fail gate, all written into a per-system report on
every run (`report.rule.md` / `report.llm.md`, so neither overwrites
the other), with per-case rows in the matching `results.rule.csv` /
`results.llm.csv`.
The wider roadmap (reference-standard machinery with dual labeling,
the remaining failure-mode suites, an evidence pack) is described in
`docs/methodology.md` and `docs/failure_mode_taxonomy.md`, which are
careful to mark what is built and what is planned. This README's
results section only claims what the current code actually runs.

## Execution structure

![DeviationEval execution structure](docs/execution-structure.png)

The diagram is also in `docs/` as a vector file
(`execution-structure.svg`) for slides.

## Quick start

```bash
python -m data.generate_cases   # build the synthetic case bank (54 cases)
python -m harness.run            # run the rule-based baseline over golden
python -m harness.run --sut both # also score the LLM agent (needs a key)
python -m unittest discover -s tests -v
```

No API key, no network, no dependencies beyond the Python 3.10+
standard library — except the LLM agent, which needs an API key:

```bash
export LLM_API_KEY=...            # required for --sut llm / both (a Gemini key by default)
export LLM_BASE_URL=...           # optional; default is Gemini's OpenAI-compatible endpoint
export LLM_MODELS=...             # optional; comma-separated model list override

# to test the key works on gemini-3.8-flash
curl https://generativelanguage.googleapis.com/v1beta/openai/chat/completions -H "Authorization: Bearer $LLM_API_KEY" -H "Content-Type: application/json" -d '{"model": "gemini-3.8-flash", "messages": [{"role": "user", "content": "Say hello"}]}'
```
The key is never committed (`.env` is git-ignored).

If `LLM_MODELS` is not specified, the agent tries its models **in order** — `gemini-3.8-flash`, then
`gemini-3.6-flash`, then `gemini-3.5-flash-lite`. If a model is busy
(HTTP 429 or 503, or a read timeout) it is retried up to 4 total tries, waiting 2s, then
4s, then 8s between tries, before the next model is tried; a model the
endpoint doesn't know (404) falls through immediately. The model that
actually answered is recorded in each trace. Point `LLM_BASE_URL` at
any other OpenAI-compatible endpoint (and `LLM_MODELS` at its models)
to evaluate a different provider with the same harness.

Without a key the agent abstains on every case.

## How it works

- [`data/generate_cases.py`](https://github.com/blueskypie/deviation-eval/blob/main/data/generate_cases.py) — seeded generator: 54 synthetic cases across
  8 deviation families (visit window, consent, eligibility, dosing,
  safety reporting, storage, prohibited medication, documentation),
  written to a SQLite case bank `data/cases.db` with evidence documents
  and a content-hashed golden manifest. 48 are templated; 6 are "hard"
  paraphrase cases that describe the same deviations without the
  baseline's trigger words, so the harness actually discriminates.
- [`docs/rubric.md`](https://github.com/blueskypie/deviation-eval/blob/main/docs/rubric.md) — the classification rubric (minor / major / critical,
  defined on the ICH E6 axis), fixed before scoring and versioned.
- [`labels/label_a.csv`](https://github.com/blueskypie/deviation-eval/blob/main/labels/label_a.csv) — gold labels (label pass A).
- [`sut/rules.py`](https://github.com/blueskypie/deviation-eval/blob/main/sut/rules.py) — deterministic rule-based baseline behind the typed
  `classify(case) -> Draft` interface ([`sut/base.py`](https://github.com/blueskypie/deviation-eval/blob/main/sut/base.py)). Citations are
  verbatim quotes bound to (document_id, char_start, char_end).
- [`sut/llm_agent.py`](https://github.com/blueskypie/deviation-eval/blob/main/sut/llm_agent.py) — the second system under test: a hand-rolled
  ReAct-style agent loop (~120 lines, no framework, standard library
  only). It does not get the evidence up front; its one tool is
  `search_evidence(keyword)`, it replies `SEARCH: <keyword>` or
  `FINAL: <json>`, caps at 5 steps (then abstains), and logs every step
  to `traces/<case_id>.jsonl` (the ablation pass writes to
  `traces/ablation/`, so it cannot overwrite the main pass's traces). 
  Calls go through a model fallback chain with busy-retries
   (see Quick start). It emits the same `Draft` schema as the
  rule baseline, so the harness scores it identically. A citation quote
  that is not a verbatim substring of the evidence is kept with offsets
  `-1`, which the citation-validity check counts as invalid.
- [`harness/run.py`](https://github.com/blueskypie/deviation-eval/blob/main/harness/run.py) — runner: per-class precision / recall / F1, a
  confusion table, abstention count, and citation validity (is each
  cited quote verbatim at its bound offsets?). Headline: **critical recall**.
  It also runs a missing-evidence ablation (same cases, description and
  documents removed — abstentions should rise, not guesses), compares
  predicted vs gold class distributions (the middle-seeking drift
  signal), checks the pre-specified gate in [`config/thresholds.json`](https://github.com/blueskypie/deviation-eval/blob/main/config/thresholds.json),
  and writes the full results to the per-system reports
  [`report.rule.md`](https://github.com/blueskypie/deviation-eval/blob/main/report.rule.md) / [`report.llm.md`](https://github.com/blueskypie/deviation-eval/blob/main/report.llm.md) (per-case rows in
  [`results.rule.csv`](https://github.com/blueskypie/deviation-eval/blob/main/results.rule.csv) / [`results.llm.csv`](https://github.com/blueskypie/deviation-eval/blob/main/results.llm.csv)). `--sut both` prints a
  comparison table for the two systems.
- [`config/thresholds.json`](https://github.com/blueskypie/deviation-eval/blob/main/config/thresholds.json) — the pre-specified Gate P bars (critical
  recall >= 0.90, citation validity = 1.00), fixed before any run and
  never tuned after seeing results; the harness checks every system's
  report against them. Gate R (pilot to regulated use) is deliberately
  not encoded — its requirements are non-metric and belong to Phase 4.
- [`docs/methodology.md`](https://github.com/blueskypie/deviation-eval/blob/main/docs/methodology.md) — why the evaluation is built this way:
  reference standard first, noisy ground truth, what each metric is
  defending against, and what this repo does not show.
- [`docs/failure_mode_taxonomy.md`](https://github.com/blueskypie/deviation-eval/blob/main/docs/failure_mode_taxonomy.md) — eight failure modes with the test
  for each and an honest status (tested / partial / planned).



## Repository structure

```
deviation-eval/
├── README.md                        — this file
├── LICENSE                          — Apache-2.0
├── .github/workflows/eval.yml       — CI: harness run + test suite
├── config/
│   └── thresholds.json              — pre-specified Gate P bars
├── data/
│   ├── generate_cases.py            — seeded generator for the case bank
│   ├── cases.db                     — SQLite bank: cases + documents (generated)
│   ├── datasets/golden.json         — content-hashed golden manifest (generated)
│   └── documents/                   — 108 evidence files: narrative + log per case (generated)
├── docs/
│   ├── rubric.md                    — minor / major / critical, on the ICH E6 axis
│   ├── methodology.md               — why the evaluation is built this way
│   ├── failure_mode_taxonomy.md     — eight failure modes and their test status
│   └── execution-structure.png/.svg — the execution diagram above
├── labels/
│   └── label_a.csv                  — gold labels (label pass A)
├── sut/
│   ├── base.py                      — shared Case / Citation / Draft interface
│   ├── rules.py                     — rule-based baseline (rule-baseline-v1)
│   └── llm_agent.py                 — ReAct-style LLM agent (llm-agent-v1)
├── harness/
│   └── run.py                       — runner: metrics, ablation, gate, reports
├── tests/                           — unittest suite (25 tests, stdlib only)
├── report.rule.md                   — baseline report (generated by a run)
├── report.llm.md                    — agent report (generated by a run)
├── results.rule.csv                 — per-case baseline rows (generated)
├── results.llm.csv                  — per-case agent rows (generated)
└── traces/                          — per-case agent step logs (generated by a run)
```


## Results (Phase 1, rule baseline, 54 golden cases)

| metric                                   | value                                                              |
|------------------------------------------|--------------------------------------------------------------------|
| Accuracy                                 | 0.907                                                              |
| Critical recall (headline)               | 0.857                                                              |
| Critical precision / F1                  | 1.000 / 0.923                                                      |
| Major recall                             | 0.950                                                              |
| Minor recall                             | 0.923                                                              |
| Citation validity                        | 49/49 (1.000)                                                      |
| Abstentions                              | 5 of 54                                                            |
| Abstentions, evidence removed (ablation) | 54 of 54                                                           |
| Predicted critical share vs gold         | 0.333 vs 0.389                                                     |
| **Gate P (prototype → pilot)**           | **NO-GO** — critical recall 0.857 < 0.90; citation validity passes |

The gate failing is the harness working as intended, not a defect to
be tuned away: the thresholds in `config/thresholds.json` were fixed
before the run, and the baseline's three missed critical cases — all
hard paraphrase cases with no trigger vocabulary — are exactly what
the bar exists to catch. The honest status of this system is
"promising prototype, not yet a pilot," and the report says so.

No LLM-agent results are claimed yet: the agent has not been run against
a live endpoint (no key was used in this checkout), so `--sut llm`
without a key reports 54 abstentions by design. The key, endpoint, and
first model (`gemini-3.8-flash`) were verified live on 2026-11-28 with a
direct curl POST that returned a normal reply — that verifies
connectivity, not classification. When it is run, expect
better classification than the rules on the hard paraphrase cases and
imperfect citation validity — paraphrased or misattributed quotes are
the norm for LLMs asked to cite, and the harness will show the count
rather than hide it.

Run `python -m harness.run` to reproduce these from a clean checkout
with no API key. Honest reading: the baseline gets every templated case
right because the templates share vocabulary with the rule list — the
informative signal is the 5 abstentions, all on the hard paraphrase
cases, where no rule fired and the system declined rather than guessed.
The Phase 3 challenge sets (borderline, amendment-transition, and
red-team cases) are what will genuinely stress the classifier; this
phase proves the harness, the abstention path, and the reporting end
to end.

## Disclaimer

An independent portfolio project built on synthetic data. No real trial
data, no real company data, and no affiliation with any employer or
sponsor. Not a production system and not a validated medical tool.

## License

Apache-2.0
