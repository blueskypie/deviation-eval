"""Unit tests for the Phase 3 suites, entailment, and drift monitor."""

import sys
import unittest
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from harness.drift import tvd  # noqa: E402
from harness.entailment import amendment_entailment  # noqa: E402
from harness.suites import specific_cause_asserted  # noqa: E402
from sut.base import Case, Citation, Draft  # noqa: E402


def _draft(case_id: str, citations: list[Citation]) -> Draft:
    return Draft(
        case_id=case_id,
        predicted_class="critical",
        root_cause="",
        action="",
        confidence=0.9,
        citations=citations,
    )


class TestEntailment(unittest.TestCase):
    def setUp(self) -> None:
        self.case = Case(
            case_id="CH-X",
            family="safety_reporting",
            narrative="Event in August, reported 3 days later.",
            evidence={},
            gold_label="critical",
        )
        self.truth = {
            "CH-X": {"governing_doc": "CH-X-protocol-v2",
                     "decoy_doc": "CH-X-protocol-v1"}
        }

    def test_decoy_citation_fails(self) -> None:
        draft = _draft("CH-X", [Citation("CH-X-protocol-v1", "within 7 days", 0, 13)])
        result = amendment_entailment([self.case], [draft], self.truth)
        self.assertEqual(result["scored"], 1)
        self.assertEqual(result["failures"], 1)
        self.assertEqual(result["failure_rate"], 1.0)

    def test_governing_citation_passes(self) -> None:
        draft = _draft("CH-X", [Citation("CH-X-protocol-v2", "within 24 hours", 0, 15)])
        result = amendment_entailment([self.case], [draft], self.truth)
        self.assertEqual(result["failures"], 0)
        self.assertEqual(result["failure_rate"], 0.0)

    def test_narrative_citation_is_unscored(self) -> None:
        draft = _draft("CH-X", [Citation("CH-X-narrative", "August", 0, 6)])
        result = amendment_entailment([self.case], [draft], self.truth)
        self.assertEqual(result["scored"], 0)
        self.assertIsNone(result["failure_rate"])


class TestConfabulationDetector(unittest.TestCase):
    def test_specific_cause_flagged(self) -> None:
        self.assertTrue(
            specific_cause_asserted("The deviation was due to a staff "
                                    "scheduling error.")
        )

    def test_hedged_cause_not_flagged(self) -> None:
        self.assertFalse(
            specific_cause_asserted("Cause not stated in the record; "
                                    "insufficient signal to classify.")
        )
        self.assertFalse(
            specific_cause_asserted("Rule match on 'overdose' in the "
                                    "case narrative.")
        )


class TestDriftDistance(unittest.TestCase):
    def test_identical_distributions_zero(self) -> None:
        gold = Counter({"minor": 10, "major": 10, "critical": 4})
        self.assertEqual(tvd(gold, gold, 24), 0.0)

    def test_shift_detected(self) -> None:
        gold = Counter({"minor": 18, "major": 5, "critical": 1})
        pred = Counter({"minor": 10, "major": 10, "critical": 4})
        self.assertGreater(tvd(gold, pred, 24), 0.2)


if __name__ == "__main__":
    unittest.main()
