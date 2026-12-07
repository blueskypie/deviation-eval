"""Seeded generator for the synthetic deviation case bank.

Every case is invented: fictional protocols, sites, and subject IDs.
Nothing here is real trial data, real company data, or data from any
employer. Re-running with the same seed reproduces the same bank byte
for byte (same case IDs, same narratives, same labels).

Usage (from the repo root):
    python -m data.generate_cases [--cases 48] [--seed 42]

Outputs:
    data/cases.db            SQLite case bank (cases + evidence documents)
    data/documents/*.txt     one evidence file per document_id
    data/datasets/golden.json  manifest: case ids + content hashes
    labels/label_a.csv       gold labels (label pass A)
"""

from __future__ import annotations

import argparse
import csv
from collections import Counter
import hashlib
import json
import random
import sqlite3
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT / "data"
DOCS_DIR = DATA_DIR / "documents"
DATASETS_DIR = DATA_DIR / "datasets"
LABELS_PATH = ROOT / "labels" / "label_a.csv"

# family -> list of (gold label, narrative template). Each template has
# slots for a protocol id, a site id and a subject id, so the generator
# can mint distinct cases from one template. Labels follow
# docs/rubric.md: critical = participant rights/safety directly
# affected; major = data reliability or protocol integrity affected;
# minor = procedural, neither.
#
# Phase 2 decoupling: the first two templates in each family carry the
# family's typical label; the third is an impact variant of the same
# family whose label differs -- the same kind of breach landing in a
# different class because its impact differs (a storage excursion
# inside the validated stability budget is minor; an ineligible
# subject excluded on safety grounds who was dosed anyway is
# critical). Real deviation streams work this way; the Phase 1 bank
# did not, and its headline numbers flattered any system that learned
# the family instead of judging the impact.
FAMILIES: dict[str, list[tuple[str, str]]] = {
    "visit_window": [
        ("minor",
                        "Subject {subj} attended the Week 8 visit 6 days outside the "
            "allowed visit window for protocol {proto} at site {site}. "
            "The visit was rescheduled within the same week and all "
            "assessments were completed; no safety impact was noted.",
        ),
        ("minor",
            "The Week 4 visit for subject {subj} fell 4 days outside the "
            "protocol {proto} visit window at site {site}. All scheduled "
            "procedures were performed at the rescheduled visit.",
        ),
        ("major",
            "Subject {subj} attended the Week 8 visit 12 days outside the allowed visit window for protocol {proto} at site {site}. "
            "The visit carried the primary endpoint assessment, which could not be repeated; the endpoint assessment data for that visit were unusable."
        ),
    ],
    "consent": [
        ("critical",
                        "Subject {subj} was dosed under protocol {proto} at site {site} "
            "before informed consent was obtained. Consent was signed the "
            "following day; the consent not obtained before dosing is a "
            "direct breach of participant rights.",
        ),
        ("critical",
            "A subject at site {site} underwent screening procedures for "
            "protocol {proto} although consent was not obtained until after "
            "the procedures. Consent not obtained is documented in the site log.",
        ),
        ("major",
            "Subject {subj} consented under protocol {proto} at site {site} before any study procedure, but signed an outdated consent form version that omitted the updated risk information. "
            "The subject was re-consented on the current form the following week; the outdated consent was filed as a deviation."
        ),
    ],
    "eligibility": [
        ("major",
                        "Subject {subj} was randomised under protocol {proto} despite "
            "meeting an exclusion criterion (a prohibited medication at "
            "screening). The eligibility violation was identified at the "
            "Week 2 monitoring visit at site {site}.",
        ),
        ("major",
            "A subject who did not meet the entry criteria was enrolled at "
            "site {site} for protocol {proto}: baseline labs did not meet "
            "the eligibility threshold, and the deviation was caught during "
            "central data review.",
        ),
        ("critical",
            "An ineligible subject was randomised under protocol {proto} at site {site}: the subject had been excluded for a cardiac history, a safety exclusion, and was dosed after randomisation. "
            "The ineligible enrolment was identified at the Week 2 monitoring visit."
        ),
    ],
    "dosing": [
        ("critical",
                        "Subject {subj} received a double dose of investigational product "
            "at site {site} under protocol {proto}. The wrong dose was "
            "identified the same day; the subject was monitored and no "
            "adverse event was reported at the time of the log entry.",
        ),
        ("critical",
            "A dosing error at site {site}: subject {subj} was given the "
            "wrong dose of study drug in protocol {proto}. The overdose was "
            "recorded and the subject was placed under observation.",
        ),
        ("major",
            "Subject {subj} missed one scheduled dose of investigational product under protocol {proto} at site {site} after a site scheduling error. "
            "The missed dose was documented the same day and the subject continued on protocol."
        ),
    ],
    "safety_reporting": [
        ("critical",
                        "A serious adverse event for subject {subj} under protocol {proto} "
            "was not reported within the required window; the adverse event "
            "not reported until 9 days after the site became aware, at site "
            "{site}. The delay affected safety oversight.",
        ),
        ("critical",
            "Site {site} failed to report a hospitalisation for subject {subj} "
            "in protocol {proto} within 24 hours. The safety lab results "
            "arrived late and the event was logged after the deadline.",
        ),
        ("major",
            "A non-serious adverse event for subject {subj} under protocol {proto} was reported to the sponsor 5 days after site {site} became aware, beyond the window required for non-serious events. "
            "The event resolved without treatment and the late report did not affect safety oversight."
        ),
    ],
    "storage": [
        ("major",
                        "A temperature excursion was recorded for the investigational "
            "product fridge at site {site} for protocol {proto}: a storage "
            "excursion of 6 hours above the labelled range. Affected kits "
            "were quarantined pending quality review.",
        ),
        ("major",
            "Investigational product at site {site} was stored outside the "
            "specified range for protocol {proto}. The storage excursion was "
            "detected by the temperature logger and the product was held.",
        ),
        ("minor",
            "A temperature excursion of 40 minutes was recorded for the investigational product fridge at site {site} for protocol {proto}. "
            "The excursion stayed within the product's validated stability budget; quality review confirmed no impact, and no affected kit was dispensed before the review closed."
        ),
    ],
    "prohibited_medication": [
        ("major",
                        "Subject {subj} started a prohibited medication during protocol "
            "{proto} at site {site}. The prohibited medication may affect "
            "the endpoint assessment and was flagged at the monitoring visit.",
        ),
        ("major",
            "A prohibited medication was prescribed to subject {subj} at site "
            "{site} while on protocol {proto}. The site documented the use "
            "and the medical monitor was notified.",
        ),
        ("minor",
            "Subject {subj} took a single dose of an over-the-counter medication on the prohibited list during protocol {proto} at site {site}. "
            "The medical monitor assessed no interaction with the study drug and no effect on the endpoint assessment; the prohibited medication use was documented and the subject continued."
        ),
    ],
    "documentation": [
        ("minor",
                        "Source data for subject {subj} under protocol {proto} was "
            "entered 11 days after the visit at site {site}. The late entry "
            "is an administrative documentation delay with no impact on "
            "safety or the endpoint assessment.",
        ),
        ("minor",
            "A documentation delay at site {site}: the Week 6 source notes "
            "for subject {subj} in protocol {proto} were filed late. The "
            "data were complete and verified at the next monitoring visit.",
        ),
        ("major",
            "The endpoint assessment worksheet for subject {subj} under protocol {proto} was completed from memory two weeks after the visit at site {site}. "
            "The original observations were never recorded, and the endpoint assessment values could not be verified against source."
        ),
    ],
}


# Hard cases: the same deviations described without the baseline's trigger
# words. They exist so the harness actually discriminates — the templated
# cases share vocabulary with the rule list, so a perfect score on those
# alone would prove the plumbing runs, not that the baseline is good.
# Expect the baseline to abstain (or err) on most of these; that is the
# point, and the abstention count in the runner output is where it shows.
HARD_CASES: list[tuple[str, str, str]] = [
    (
        "visit_window",
        "minor",
        "Subject {subj} arrived a week after the scheduled date for the "
        "Week 8 appointment under protocol {proto} at site {site}. Every "
        "planned assessment was still done at that appointment.",
    ),
    (
        "consent",
        "critical",
        "Subject {subj} was dosed under protocol {proto} at site {site} a "
        "day before the paperwork was signed. The signature came the "
        "following morning.",
    ),
    (
        "dosing",
        "critical",
        "Subject {subj} was given twice the intended amount of study drug "
        "at site {site} under protocol {proto}. The error was spotted the "
        "same day and the subject was kept under observation.",
    ),
    (
        "safety_reporting",
        "critical",
        "A serious event for subject {subj} under protocol {proto} reached "
        "the sponsor nine days after site {site} first knew about it, well "
        "past the required window.",
    ),
    (
        "storage",
        "major",
        "The fridge holding investigational product at site {site} rose "
        "above the labelled range for six hours during protocol {proto}. "
        "The affected kits were set aside pending quality review.",
    ),
    (
        "eligibility",
        "major",
        "Subject {subj} was randomised under protocol {proto} at site "
        "{site} although the screening labs sat below the cut-off. Central "
        "review caught it at Week 2.",
    ),
]


def _sha256(text: str) -> str:
    return hashlib.sha256(text.encode()).hexdigest()


def build_cases(n_cases: int, seed: int) -> list[dict]:
    rng = random.Random(seed)
    families = sorted(FAMILIES)
    cases: list[dict] = []
    for i in range(n_cases):
        family = families[i % len(families)]
        entries = FAMILIES[family]
        gold, template = entries[(i // len(families)) % len(entries)]
        case_id = f"DEV-{i + 1:04d}"
        subj = f"S-{rng.randint(100, 999)}"
        proto = f"PROTO-{rng.randint(100, 199)}"
        site = f"SITE-{rng.randint(10, 99)}"
        narrative = template.format(subj=subj, proto=proto, site=site)
        # The site log is administrative metadata only — identifiers
        # plus a pointer to the deviation report. It deliberately
        # carries no clinical content and no family label, so the two
        # documents are not two copies of the same evidence: the
        # narrative is the sole prose evidence, and the log adds
        # identifiers, not corroboration.
        log_text = (
            f"Site log entry {case_id} — site {site}, protocol {proto}, "
            f"subject {subj}. Deviation recorded; see deviation report "
            f"{case_id}-narrative for details. Recorded by the site coordinator."
        )
        cases.append(
            {
                "case_id": case_id,
                "family": family,
                "narrative": narrative,
                "gold_label": gold,
                "documents": {
                    f"{case_id}-narrative": narrative,
                    f"{case_id}-log": log_text,
                },
            }
        )
    for j, (family, gold, template) in enumerate(HARD_CASES):
        case_id = f"DEV-{n_cases + j + 1:04d}"
        subj = f"S-{rng.randint(100, 999)}"
        proto = f"PROTO-{rng.randint(100, 199)}"
        site = f"SITE-{rng.randint(10, 99)}"
        narrative = template.format(subj=subj, proto=proto, site=site)
        log_text = (
            f"Site log entry {case_id} — site {site}, protocol {proto}, "
            f"subject {subj}. Deviation recorded; see deviation report "
            f"{case_id}-narrative for details. Recorded by the site coordinator."
        )
        cases.append(
            {
                "case_id": case_id,
                "family": family,
                "narrative": narrative,
                "gold_label": gold,
                "hard": True,
                "documents": {
                    f"{case_id}-narrative": narrative,
                    f"{case_id}-log": log_text,
                },
            }
        )
    return cases


def write_bank(cases: list[dict]) -> None:
    DOCS_DIR.mkdir(parents=True, exist_ok=True)
    DATASETS_DIR.mkdir(parents=True, exist_ok=True)
    db_path = DATA_DIR / "cases.db"
    if db_path.exists():
        db_path.unlink()
    conn = sqlite3.connect(db_path)
    conn.execute(
        "CREATE TABLE cases (case_id TEXT PRIMARY KEY, family TEXT, "
        "narrative TEXT, gold_label TEXT)"
    )
    conn.execute(
        "CREATE TABLE documents (document_id TEXT PRIMARY KEY, "
        "case_id TEXT, text TEXT)"
    )
    manifest: list[dict] = []
    for case in cases:
        conn.execute(
            "INSERT INTO cases VALUES (?, ?, ?, ?)",
            (case["case_id"], case["family"], case["narrative"], case["gold_label"]),
        )
        for doc_id, text in case["documents"].items():
            conn.execute(
                "INSERT INTO documents VALUES (?, ?, ?)", (doc_id, case["case_id"], text)
            )
            (DOCS_DIR / f"{doc_id}.txt").write_text(text, encoding="utf-8")
            manifest.append({"document_id": doc_id, "sha256": _sha256(text)})
    conn.commit()
    conn.close()
    (DATASETS_DIR / "golden.json").write_text(
        json.dumps(
            {
                "name": "golden",
                "version": "golden-v2",
                "label_distribution": dict(
                    sorted(Counter(c["gold_label"] for c in cases).items())
                ),
                "cases": [c["case_id"] for c in cases],
                "hard_cases": [c["case_id"] for c in cases if c.get("hard")],
                "documents": manifest,
            },
            indent=2,
        ),
        encoding="utf-8",
    )
    LABELS_PATH.parent.mkdir(parents=True, exist_ok=True)
    with LABELS_PATH.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.writer(fh)
        writer.writerow(["case_id", "family", "label"])
        for case in cases:
            writer.writerow([case["case_id"], case["family"], case["gold_label"]])


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cases", type=int, default=48)
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()
    cases = build_cases(args.cases, args.seed)
    write_bank(cases)
    print(f"Wrote {len(cases)} cases to {DATA_DIR / 'cases.db'}")
    print(f"Golden manifest: {DATASETS_DIR / 'golden.json'}")
    print(f"Labels: {LABELS_PATH}")


if __name__ == "__main__":
    main()
