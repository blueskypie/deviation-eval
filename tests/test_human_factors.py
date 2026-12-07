"""Unit tests for the Phase 4 seeded-error simulation and evidence pack."""

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from human_factors.seeded_error_sim import simulate  # noqa: E402

TASKS = [
    {"case_id": f"T-{i}", "gold": "critical", "shown": "minor",
     "planted": i % 5 == 0}
    for i in range(50)
]


class TestSeededErrorSim(unittest.TestCase):
    def test_deterministic_in_seed(self) -> None:
        rows1 = simulate(TASKS, reviews_per_cell=200, seed=42)
        rows2 = simulate(TASKS, reviews_per_cell=200, seed=42)
        self.assertEqual(rows1, rows2)

    def test_anchoring_degrades_catch_rate(self) -> None:
        rows = simulate(TASKS, reviews_per_cell=500, seed=42)
        by_alpha = {row["alpha"]: row for row in rows}
        self.assertLess(
            by_alpha[0.6]["catch_with_draft"],
            by_alpha[0.0]["catch_with_draft"],
        )

    def test_no_anchoring_arms_agree(self) -> None:
        rows = simulate(TASKS, reviews_per_cell=2000, seed=42)
        row0 = next(r for r in rows if r["alpha"] == 0.0)
        self.assertAlmostEqual(
            row0["catch_no_draft"], row0["catch_with_draft"], delta=0.05
        )


class TestEvidencePack(unittest.TestCase):
    def test_pack_renders_with_both_gates(self) -> None:
        from report.evidence_pack import build_pack

        pack = build_pack()
        self.assertIn("## Gate R (pilot → regulated use)", pack)
        self.assertIn("## Residual risks", pack)
        self.assertIn("**Gate P verdict:", pack)
        self.assertIn("**Gate R verdict:", pack)
        self.assertIn("golden-v2", pack)


if __name__ == "__main__":
    unittest.main()
