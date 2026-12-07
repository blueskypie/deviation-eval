"""Unit tests for the Phase 2 metrics and reference-standard machinery."""

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from harness.metrics import (  # noqa: E402
    abstention_precision,
    bootstrap_ci,
    calibration,
    cost_weighted_error,
)
from harness.subgroups import floor_violations, per_family  # noqa: E402
from labels.adjudicate import adjudicate_one, cohens_kappa  # noqa: E402
from labels.make_label_b import label_one  # noqa: E402

COST = {
    "minor": {"minor": 0.0, "major": 2.0, "critical": 3.0},
    "major": {"minor": 3.0, "major": 0.0, "critical": 2.0},
    "critical": {"minor": 10.0, "major": 5.0, "critical": 0.0},
}


class TestKappa(unittest.TestCase):
    def test_perfect_agreement_is_one(self) -> None:
        labels = ["minor", "major", "critical", "major"]
        self.assertEqual(cohens_kappa(labels, labels), 1.0)

    def test_known_value(self) -> None:
        # 3 of 4 agree (observed 0.75); marginals give chance
        # agreement 0.5*0.25 + 0.25*0.5 + 0.25*0.25 = 0.3125,
        # so kappa = (0.75 - 0.3125) / (1 - 0.3125) = 0.6364.
        a = ["minor", "minor", "major", "critical"]
        b = ["minor", "major", "major", "critical"]
        self.assertAlmostEqual(cohens_kappa(a, b), 0.636364, places=6)


class TestLabelB(unittest.TestCase):
    def test_negated_serious_is_not_critical(self) -> None:
        narrative = (
            "A non-serious adverse event was reported to the sponsor "
            "5 days after the site became aware."
        )
        self.assertEqual(label_one(narrative), "major")

    def test_dosed_before_consent_is_critical(self) -> None:
        narrative = (
            "Subject was dosed before informed consent was obtained."
        )
        self.assertEqual(label_one(narrative), "critical")


class TestAdjudication(unittest.TestCase):
    def test_impact_evidence_decides(self) -> None:
        label, rationale = adjudicate_one(
            "The subject was dosed before informed consent was obtained.",
            "major",
            "critical",
        )
        self.assertEqual(label, "critical")
        self.assertIn("before informed consent", rationale)

    def test_severity_tiebreak_without_evidence(self) -> None:
        label, rationale = adjudicate_one(
            "Something happened at the site.", "minor", "major"
        )
        self.assertEqual(label, "major")
        self.assertIn("severity precedence", rationale)


class TestMetrics(unittest.TestCase):
    def test_cost_weighted_error(self) -> None:
        gold = ["critical", "minor", "major"]
        pred = ["minor", "minor", "__abstain__"]
        # costs: 10 (critical->minor) + 0 + 1 (abstain) = 11 / 3 cases
        self.assertAlmostEqual(
            cost_weighted_error(gold, pred, COST, 1.0), 11 / 3, places=6
        )

    def test_bootstrap_ci_brackets_point_estimate(self) -> None:
        gold = ["critical"] * 20 + ["minor"] * 20
        pred = ["critical"] * 18 + ["major"] * 2 + ["minor"] * 20
        cis = bootstrap_ci(gold, pred, resamples=200, seed=1)
        lo, hi = cis["recall"]["critical"]
        self.assertLessEqual(lo, 0.9)
        self.assertGreaterEqual(hi, 0.9)
        self.assertLessEqual(lo, hi)

    def test_calibration_perfect_is_zero_ece(self) -> None:
        # One bin, mean confidence equals accuracy.
        result = calibration([0.8, 0.8, 0.8, 0.8, 0.8],
                             [True, True, True, True, False])
        self.assertEqual(result["ece"], 0.0)

    def test_abstention_precision(self) -> None:
        case_ids = ["A", "B", "C"]
        pred = ["__abstain__", "__abstain__", "minor"]
        self.assertEqual(abstention_precision(case_ids, pred, {"A"}), 0.5)
        self.assertIsNone(abstention_precision(case_ids, ["minor"] * 3, {"A"}))


class TestSubgroups(unittest.TestCase):
    def test_floor_violations(self) -> None:
        table = per_family(
            ["consent", "consent", "dosing", "dosing"],
            ["critical", "critical", "critical", "critical"],
            ["critical", "major", "critical", "critical"],
        )
        self.assertEqual(table["consent"]["accuracy"], 0.5)
        violations = floor_violations(table, 0.75, 2)
        self.assertEqual(len(violations), 1)
        self.assertIn("consent", violations[0])


if __name__ == "__main__":
    unittest.main()
