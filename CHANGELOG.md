# Change log and change control

This repo borrows one ritual from regulated development, on purpose:
**the locked regression set (`data/datasets/regression.json`) and the
golden bank's label standard change only through an entry here** —
what changed, why, and what it does to comparability with earlier
results. A change without an entry is not a change, it is drift.

## 2026-12-07 — Taxonomy mapped onto the draft

- `docs/failure_mode_taxonomy.md` gains a third reading note
  (modes 2 and 4 overlap but neither contains the other, with
  the three cases spelled out) and a new section mapping each
  failure mode onto the component of the `Draft` it corrupts.
  The mapping is written against the post-severity `Draft` and
  names the two uncovered components plainly: `action` has no
  dedicated failure mode, and `confidence` has no mode of its
  own. Docs only; no results change.

## 2026-12-07 — `severity` dropped from the Draft

- The `Draft` carried a separate `severity` field ("low" /
  "moderate" / "high") derived from the predicted class. It was
  removed: in real ClinOps the class *is* the severity — one
  scale (minor / major / critical), called by different names at
  different sponsors, not two fields. The field was write-only
  (nothing in the harness read it), and a severity that merely
  restates the class cannot fail independently of it. No results
  change: no metric read the field. The taxonomy's mode 1 keeps
  its name ("Severity under-call") — it refers to the class.
- **Execution-structure diagram v2.0** (`docs/execution-structure.svg`
  / `.png`): "severity" removed from the Draft box (the Draft now
  reads class · root cause · action · confidence · citations), and
  the diagram carries a v2.0 label.

## 2026-12-07 — Package version 2.0

- `pyproject.toml` bumped from 0.1.0 to 2.0, to match the
  execution-structure diagram's v2.0 label. The component
  versions are unchanged (golden-v2, challenge-v1,
  regression-v1, rule-baseline-v1, llm-agent-v1); 2.0 is the
  version of the build as a whole.

## 2026-12-06 — Phases 2–4 built

- **Golden bank v2** (`golden-v2`): the generator's families are
  decoupled from their labels — each family gains an impact-variant
  template whose label differs from the family's typical class
  (16 of 48 templated cases). Headline numbers from golden-v1 are
  **not comparable** to v2 numbers; the v1 results are preserved in
  the README as the Phase 1 record.
- **Reference standard v2**: label pass B and adjudication added
  (`labels/label_gold.csv`); headline scoring now uses adjudicated
  gold with 6 contested cases split out. Kappa 0.822.
- **Challenge bank v1** (`challenge-v1`): 26 constructed cases in
  four suites (borderline, amendment, unknowable_cause,
  contamination), plus the drift monitor over prevalence-shifted
  batches.
- **Regression set locked** (`regression-v1`): 18 cases — the first
  two non-contested cases per family by case id, plus two hard
  paraphrase cases (DEV-0050, DEV-0051). CI gates on this set.
- **Gate R encoded** in `config/thresholds.json`, including its
  non-metric checklist; two checklist items are recorded `not_met`
  (human-factors study, human entailment audit) because code cannot
  satisfy them.

## 2026-11-30 — Phase 1 (golden-v1)

- Initial bank: 54 cases (48 templated + 6 hard paraphrases), each
  family mapped to exactly one label by construction; rule baseline
  and LLM agent behind one interface; Gate P encoded. Phase 1
  headline (rule baseline): accuracy 0.907, critical recall 0.857,
  citation validity 1.000 — Gate P NO-GO.
