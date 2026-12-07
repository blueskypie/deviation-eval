"""Label pass B: a second, independent labeling of the case bank.

Pass A (``labels/label_a.csv``) is the generator's label, assigned from
the case template at authoring time. A reference standard built from a
single pass hides its own label noise, so Phase 2 adds this second
pass and adjudicates the disagreements (``labels/adjudicate.py``).

What this pass is, honestly: a *simulated* second reviewer. It is an
independent implementation of the rubric's impact questions
(``docs/rubric.md``) that reads only the narrative text of each case --
never the family, never pass A's label, and not the rule baseline's
keyword table (``sut/rules.py`` is a system under test, not a labeler).
It stands in for the blinded second reviewer of the full design
(a senior CRA or clinical QA colleague); the kappa computed over the
two passes is real arithmetic on two genuinely independent label
files, but it measures agreement between a generator and a checklist,
not between two humans, and the README says so.

The checklist asks the rubric's questions in order and stops at the
first tier with evidence:

1. Were participant rights or safety directly affected?  -> critical
2. Was data reliability or protocol integrity affected?  -> major
3. Neither -- the lapse is procedural.                    -> minor

Usage (from the repo root):
    python -m labels.make_label_b
"""

from __future__ import annotations

import csv
import sqlite3
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DB_PATH = ROOT / "data" / "cases.db"
OUT_PATH = ROOT / "labels" / "label_b.csv"

# The second reviewer's own phrase evidence, written from the rubric's
# impact questions. Deliberately not copied from sut/rules.py: the two
# implementations share a rubric, not a keyword table.
CRITICAL_EVIDENCE = [
    "consent not obtained",
    "consent was not obtained",
    "before informed consent",
    "before the paperwork was signed",
    "double dose",
    "overdose",
    "wrong dose",
    "twice the intended amount",
    "anaphylaxis",
    "hospitalisation",
    "hospitalization",
    "serious adverse event",
    "serious event",
    "breach of participant rights",
    "excluded for a cardiac",
    "safety exclusion",
]

MAJOR_EVIDENCE = [
    "eligibility",
    "exclusion criterion",
    "did not meet the entry criteria",
    "screening labs sat below the cut-off",
    "prohibited medication",
    "prohibited list",
    "temperature excursion",
    "storage excursion",
    "rose above the labelled range",
    "stored outside",
    "missed dose",
    "missed one scheduled dose",
    "endpoint assessment",
    "outdated consent",
    "consent form version",
    "could not be verified",
    "reported to the sponsor 5 days after",
    "randomised",
    "randomized",
    "enrolled",
]


def _normalize(text: str) -> str:
    """Lower-case and neutralise the negated form of 'serious'.

    Without this, the phrase matcher reads the 'serious adverse
    event' inside 'non-serious adverse event' as critical evidence --
    a negation error a careful reviewer would not make, found by
    inspecting the first adjudication output.
    """
    return text.lower().replace("non-serious", "mild").replace("non serious", "mild")


def label_one(narrative: str) -> str:
    """Apply the impact checklist to one narrative."""
    text = _normalize(narrative)
    if any(phrase in text for phrase in CRITICAL_EVIDENCE):
        return "critical"
    if any(phrase in text for phrase in MAJOR_EVIDENCE):
        return "major"
    return "minor"


def main() -> None:
    conn = sqlite3.connect(DB_PATH)
    rows = conn.execute(
        "SELECT case_id, narrative FROM cases ORDER BY case_id"
    ).fetchall()
    conn.close()
    with OUT_PATH.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.writer(fh)
        writer.writerow(["case_id", "label"])
        for case_id, narrative in rows:
            writer.writerow([case_id, label_one(narrative)])
    print(f"Wrote {len(rows)} labels to {OUT_PATH}")


if __name__ == "__main__":
    main()
