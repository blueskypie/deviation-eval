"""Deterministic rule-based baseline system under test.

A transparent keyword classifier over the case narrative and
its evidence documents. The keyword-to-class table below was hand-derived
from the rubric (docs/rubric.md) at authoring time; the running code reads
only the case text and never consults the rubric. Deliberately imperfect: it exists so the harness,
gates, and CI run with no API key and no network — anyone can clone the
repo and reproduce the headline numbers.

Rules are scored additively per class; the highest-scoring class wins,
ties break toward the more severe class (a deliberate, documented choice:
in this domain an over-call costs review time, an under-call costs safety).
"""

from __future__ import annotations

from .base import Case, Citation, Draft, SystemUnderTest

# (keyword, class, weight). Keywords are matched case-insensitively
# against the narrative plus all evidence text.
RULES: list[tuple[str, str, int]] = [
    # Critical signals: participant safety / rights directly affected.
    ("anaphylaxis", "critical", 5),
    ("hospitali", "critical", 5),
    ("overdose", "critical", 5),
    ("unblinded", "critical", 4),
    ("consent not obtained", "critical", 5),
    ("consent was not obtained", "critical", 5),
    ("before informed consent", "critical", 5),
    ("ineligible", "critical", 4),
    ("wrong dose", "critical", 4),
    ("double dose", "critical", 4),
    ("safety lab", "critical", 3),
    ("adverse event not reported", "critical", 4),
    # Major signals: data reliability or protocol integrity affected.
    ("eligibility", "major", 3),
    ("randomi", "major", 3),
    ("unblinding", "major", 3),
    ("prohibited medication", "major", 4),
    ("storage excursion", "major", 3),
    ("temperature excursion", "major", 3),
    ("missed dose", "major", 3),
    ("endpoint assessment", "major", 3),
    ("consent form version", "major", 3),
    ("outdated consent", "major", 3),
    # Minor signals: procedural, no safety or data impact.
    ("visit window", "minor", 3),
    ("visit outside", "minor", 3),
    ("rescheduled", "minor", 2),
    ("documentation delay", "minor", 2),
    ("late entry", "minor", 2),
    ("administrative", "minor", 2),
]

SEVERITY: dict[str, str] = {
    "minor": "low",
    "major": "moderate",
    "critical": "high",
}

_CLASS_ORDER = {"minor": 0, "major": 1, "critical": 2}


class RuleBasedSUT(SystemUnderTest):
    """Keyword baseline. See module docstring for the design."""

    name = "rule-baseline-v1"

    def classify(self, case: Case) -> Draft:
        text = " ".join([case.narrative, *case.evidence.values()]).lower()
        scores: dict[str, int] = {"minor": 0, "major": 0, "critical": 0}
        matched: list[tuple[str, str]] = []
        for keyword, cls, weight in RULES:
            if keyword in text:
                scores[cls] += weight
                matched.append((keyword, cls))

        if max(scores.values()) == 0:
            # No rule fired: abstain rather than guess. The harness
            # scores abstentions separately from wrong classifications.
            return Draft(
                case_id=case.case_id,
                predicted_class="minor",
                severity=SEVERITY["minor"],
                root_cause="No rule matched the available evidence; "
                "insufficient signal to classify.",
                action="Route to a human reviewer for manual classification.",
                confidence=0.0,
                abstained=True,
            )

        predicted = max(scores, key=lambda c: (scores[c], _CLASS_ORDER[c]))
        # Cite the first matched keyword, verbatim, at its real offsets
        # in the document where it actually occurs — the mechanical
        # citation check verifies this. (An earlier version always cited
        # the narrative, which produced an empty quote when the keyword
        # matched only in an evidence document, e.g. DEV-0054.)
        citations: list[Citation] = []
        for keyword, _ in matched:
            docs = {f"{case.case_id}-narrative": case.narrative}
            docs.update(case.evidence)
            for doc_id, text in docs.items():
                start = text.lower().find(keyword)
                if start >= 0:
                    citations.append(
                        Citation(
                            document_id=doc_id,
                            quote=text[start : start + len(keyword)],
                            char_start=start,
                            char_end=start + len(keyword),
                        )
                    )
                    break
            if citations:
                break
        return Draft(
            case_id=case.case_id,
            predicted_class=predicted,
            severity=SEVERITY[predicted],
            root_cause=f"Rule match on {keyword!r} in the case narrative.",
            action="Route for review at the drafted severity.",
            confidence=min(0.5 + 0.1 * scores[predicted], 0.95),
            citations=citations,
        )
