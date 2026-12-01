"""Unit tests for report formatting: aligned tables, unambiguous gate lines."""

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from harness.run import _md_table, evaluate_gate  # noqa: E402


class TestMdTable(unittest.TestCase):
    def test_all_lines_same_length(self) -> None:
        lines = _md_table(
            ["class", "precision", "support"],
            [["minor", "1.000", "13"], ["critical", "0.857", "21"]],
        )
        self.assertEqual(len({len(line) for line in lines}), 1)
        self.assertTrue(lines[0].startswith("| class"))
        self.assertIn("critical", lines[3])

    def test_pipes_align_vertically(self) -> None:
        lines = _md_table(["a", "bb"], [["ccc", "d"], ["e", "ff"]])
        pipe_cols = [{i for i, ch in enumerate(line) if ch == "|"} for line in lines]
        self.assertTrue(all(cols == pipe_cols[0] for cols in pipe_cols))


class TestGateLines(unittest.TestCase):
    def _result(self, recall: float, validity: float | None) -> dict:
        return {
            "metrics": {"critical": {"recall": recall}},
            "citation_validity": validity,
        }

    def test_gate_line_states_requirement_not_outcome(self) -> None:
        thresholds = {"critical_recall_min": 0.90, "citation_validity_min": 1.00}
        lines = evaluate_gate(self._result(0.857, 1.0), thresholds)
        self.assertEqual(lines[0][0], "critical recall 0.857 (required >= 0.90)")
        self.assertIs(lines[0][1], False)
        self.assertEqual(lines[1][0], "citation validity 1.000 (required >= 1.00)")
        self.assertIs(lines[1][1], True)


if __name__ == "__main__":
    unittest.main()
