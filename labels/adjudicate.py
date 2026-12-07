"""Adjudication: turn two label passes into a reference standard.

Reads ``labels/label_a.csv`` (the generator's pass) and
``labels/label_b.csv`` (the independent second pass,
``labels/make_label_b.py``), then:

- computes Cohen's kappa between the passes, overall and per class --
  the agreement figure is the ceiling context for every system score:
  no classifier can meaningfully agree with the standard more than
  the standard's own passes agree with each other;
- routes every disagreement to adjudication: a third, documented
  procedure re-reads the narrative for impact evidence under the
  rubric and records a rationale for the label it settles on;
- emits the adjudicated gold labels (``labels/label_gold.csv``), the
  disagreement record (``labels/adjudication.csv``), and the contested
  split (``data/datasets/contested.json``): the cases the two passes
  could not agree on. The harness scores contested cases separately
  and never mixes them into headline accuracy -- they are where the
  rubric itself is under strain, and a system's behaviour there
  (abstention, calibration) is reported as its own result.

The adjudicator here is a deterministic procedure standing in for the
third human reviewer of the full design; its rationale strings name
the evidence phrases that decided each case, so every adjudicated
label is auditable after the fact.

Usage (from the repo root):
    python -m labels.adjudicate
"""

from __future__ import annotations

import csv
import json
import sqlite3
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CLASSES = ("minor", "major", "critical")
_SEVERITY = {"minor": 0, "major": 1, "critical": 2}

# The adjudicator's impact-evidence table: phrases that, on a fresh
# reading of the narrative, establish a tier regardless of which pass
# proposed what. Ordered by tier; the highest tier with evidence wins.
ADJUDICATION_EVIDENCE: list[tuple[str, str]] = [
    # (phrase, tier it establishes)
    ("breach of participant rights", "critical"),
    ("before informed consent was obtained", "critical"),
    ("consent not obtained", "critical"),
    ("consent was not obtained", "critical"),
    ("double dose", "critical"),
    ("overdose", "critical"),
    ("wrong dose", "critical"),
    ("anaphylaxis", "critical"),
    ("hospitalisation", "critical"),
    ("hospitalization", "critical"),
    ("adverse event not reported", "critical"),
    ("serious adverse event", "critical"),
    ("excluded for a cardiac", "critical"),
    ("endpoint assessment data for that visit were unusable", "major"),
    ("could not be verified", "major"),
    ("eligibility", "major"),
    ("exclusion criterion", "major"),
    ("prohibited medication", "major"),
    ("prohibited list", "major"),
    ("temperature excursion", "major"),
    ("storage excursion", "major"),
    ("missed dose", "major"),
    ("outdated consent", "major"),
    ("consent form version", "major"),
    ("within the product's validated stability budget", "minor"),
    ("no interaction with the study drug", "minor"),
    ("no safety impact", "minor"),
    ("no impact on safety", "minor"),
]


def cohens_kappa(a: list[str], b: list[str]) -> float:
    """Cohen's kappa for two label sequences over CLASSES."""
    n = len(a)
    if n == 0:
        return 0.0
    observed = sum(1 for x, y in zip(a, b) if x == y) / n
    expected = 0.0
    for cls in CLASSES:
        pa = sum(1 for x in a if x == cls) / n
        pb = sum(1 for y in b if y == cls) / n
        expected += pa * pb
    if expected >= 1.0:
        return 1.0
    return (observed - expected) / (1 - expected)


def per_class_kappa(a: list[str], b: list[str]) -> dict[str, float]:
    """One-vs-rest kappa per class."""
    out: dict[str, float] = {}
    for cls in CLASSES:
        binary_a = [cls if x == cls else "other" for x in a]
        binary_b = [cls if y == cls else "other" for y in b]
        n = len(a)
        observed = sum(1 for x, y in zip(binary_a, binary_b) if x == y) / n
        expected = 0.0
        for side in (cls, "other"):
            pa = sum(1 for x in binary_a if x == side) / n
            pb = sum(1 for y in binary_b if y == side) / n
            expected += pa * pb
        out[cls] = 1.0 if expected >= 1.0 else (observed - expected) / (1 - expected)
    return out


def adjudicate_one(
    narrative: str, label_a: str, label_b: str
) -> tuple[str, str]:
    """Settle one disagreement; return (label, rationale)."""
    text = narrative.lower().replace("non-serious", "mild").replace("non serious", "mild")
    fired: list[tuple[str, str]] = [
        (phrase, tier) for phrase, tier in ADJUDICATION_EVIDENCE if phrase in text
    ]
    if fired:
        best = max(fired, key=lambda item: _SEVERITY[item[1]])
        if best[1] in (label_a, label_b):
            return best[1], (
                f"Impact evidence {best[0]!r} establishes {best[1]}; "
                f"adopted the pass that proposed it."
            )
        return best[1], (
            f"Impact evidence {best[0]!r} establishes {best[1]} on a fresh "
            f"reading; neither pass proposed it."
        )
    settled = label_a if _SEVERITY[label_a] >= _SEVERITY[label_b] else label_b
    return settled, (
        "No decisive impact phrase found; severity precedence applied "
        "(documented tie-break: the more severe proposed label stands)."
    )


def _read_labels(path: Path) -> dict[str, str]:
    with path.open(newline="", encoding="utf-8") as fh:
        return {row["case_id"]: row["label"] for row in csv.DictReader(fh)}


def main() -> None:
    a_path = ROOT / "labels" / "label_a.csv"
    b_path = ROOT / "labels" / "label_b.csv"
    if not b_path.exists():
        print("label_b.csv not found — run first: python -m labels.make_label_b")
        raise SystemExit(1)
    labels_a = _read_labels(a_path)
    labels_b = _read_labels(b_path)
    case_ids = sorted(labels_a)
    seq_a = [labels_a[c] for c in case_ids]
    seq_b = [labels_b[c] for c in case_ids]
    kappa = cohens_kappa(seq_a, seq_b)
    per_class = per_class_kappa(seq_a, seq_b)
    agreement = sum(1 for x, y in zip(seq_a, seq_b) if x == y) / len(case_ids)

    conn = sqlite3.connect(ROOT / "data" / "cases.db")
    narratives = dict(
        conn.execute("SELECT case_id, narrative FROM cases").fetchall()
    )
    families = dict(conn.execute("SELECT case_id, family FROM cases").fetchall())
    conn.close()

    gold_rows: list[dict[str, str]] = []
    adjudication_rows: list[dict[str, str]] = []
    contested: list[str] = []
    for case_id in case_ids:
        la, lb = labels_a[case_id], labels_b[case_id]
        if la == lb:
            gold_rows.append(
                {"case_id": case_id, "family": families[case_id],
                 "label": la, "source": "agreed"}
            )
            continue
        contested.append(case_id)
        settled, rationale = adjudicate_one(narratives[case_id], la, lb)
        gold_rows.append(
            {"case_id": case_id, "family": families[case_id],
             "label": settled, "source": "adjudicated"}
        )
        adjudication_rows.append(
            {"case_id": case_id, "label_a": la, "label_b": lb,
             "adjudicated": settled, "rationale": rationale}
        )

    with (ROOT / "labels" / "label_gold.csv").open(
        "w", newline="", encoding="utf-8"
    ) as fh:
        writer = csv.DictWriter(
            fh, fieldnames=["case_id", "family", "label", "source"]
        )
        writer.writeheader()
        writer.writerows(gold_rows)
    with (ROOT / "labels" / "adjudication.csv").open(
        "w", newline="", encoding="utf-8"
    ) as fh:
        writer = csv.DictWriter(
            fh,
            fieldnames=["case_id", "label_a", "label_b", "adjudicated", "rationale"],
        )
        writer.writeheader()
        writer.writerows(adjudication_rows)
    (ROOT / "data" / "datasets" / "contested.json").write_text(
        json.dumps(
            {
                "name": "contested",
                "definition": "cases where label pass A and pass B disagreed; "
                "scored separately, never in headline accuracy",
                "kappa": round(kappa, 3),
                "agreement": round(agreement, 3),
                "cases": contested,
            },
            indent=2,
        ),
        encoding="utf-8",
    )
    print(f"Pass agreement: {agreement:.3f}  Cohen's kappa: {kappa:.3f}")
    for cls in CLASSES:
        print(f"  kappa[{cls}]: {per_class[cls]:.3f}")
    print(f"Contested cases: {len(contested)} of {len(case_ids)} -> {contested}")
    print("Wrote labels/label_gold.csv, labels/adjudication.csv, "
          "data/datasets/contested.json")


if __name__ == "__main__":
    main()
