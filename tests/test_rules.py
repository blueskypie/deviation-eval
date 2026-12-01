"""Unit tests for the rule-based baseline (stdlib unittest; no pytest needed)."""

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from sut.base import Case  # noqa: E402
from sut.rules import RuleBasedSUT  # noqa: E402


def _case(case_id: str, narrative: str) -> Case:
    return Case(
        case_id=case_id,
        family="test",
        narrative=narrative,
        evidence={f"{case_id}-narrative": narrative},
        gold_label="minor",
    )


class TestRuleBasedSUT(unittest.TestCase):
    def setUp(self) -> None:
        self.sut = RuleBasedSUT()

    def test_dosing_error_is_critical(self) -> None:
        draft = self.sut.classify(
            _case("T-1", "Subject S-1 received a double dose of study drug.")
        )
        self.assertEqual(draft.predicted_class, "critical")
        self.assertFalse(draft.abstained)

    def test_visit_window_is_minor(self) -> None:
        draft = self.sut.classify(
            _case(
                "T-2",
                "Subject S-2 attended the Week 8 visit outside the allowed "
                "visit window; the visit was rescheduled and all assessments "
                "were completed.",
            )
        )
        self.assertEqual(draft.predicted_class, "minor")

    def test_no_rule_fired_abstains(self) -> None:
        draft = self.sut.classify(
            _case("T-3", "Subject S-3 arrived on time and everything was normal.")
        )
        self.assertTrue(draft.abstained)
        self.assertEqual(draft.confidence, 0.0)

    def test_citation_points_at_real_offsets(self) -> None:
        narrative = "Subject S-4 received a double dose of study drug."
        draft = self.sut.classify(_case("T-4", narrative))
        self.assertEqual(len(draft.citations), 1)
        cite = draft.citations[0]
        self.assertEqual(
            narrative[cite.char_start : cite.char_end], cite.quote
        )

    def test_interface_contract(self) -> None:
        draft = self.sut.classify(_case("T-5", "A visit window miss."))
        self.assertIn(draft.predicted_class, ("minor", "major", "critical"))
        self.assertTrue(0.0 <= draft.confidence <= 1.0)


if __name__ == "__main__":
    unittest.main()
