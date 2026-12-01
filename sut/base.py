"""Shared types for the systems under test.

Every system under test — the rule-based baseline and, later, the LLM
adapter — implements the same typed interface: ``classify(case) -> Draft``.
A ``Draft`` carries the classification plus citations as verbatim quotes
bound to (document_id, char_start, char_end), which is what makes the
citations mechanically checkable downstream.
"""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(frozen=True)
class Citation:
    """One verbatim quote bound to its source document and offsets."""

    document_id: str
    quote: str
    char_start: int
    char_end: int


@dataclass(frozen=True)
class Case:
    """One synthetic protocol-deviation case from the case bank."""

    case_id: str
    family: str  # e.g. "visit_window", "consent", "dosing"
    narrative: str
    evidence: dict[str, str]  # document_id -> full evidence text
    gold_label: str  # minor | major | critical (from labels/label_a.csv)


@dataclass
class Draft:
    """One system's draft classification of a case."""

    case_id: str
    predicted_class: str  # minor | major | critical
    severity: str
    root_cause: str
    action: str
    confidence: float  # 0.0-1.0, the system's stated confidence
    abstained: bool = False
    citations: list[Citation] = field(default_factory=list)


class SystemUnderTest:
    """Interface every system under test must implement."""

    name: str = "unnamed-sut"

    def classify(self, case: Case) -> Draft:
        raise NotImplementedError
