"""Unit tests for the per-case results.csv writer (stdlib unittest)."""

import csv
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from harness.run import (  # noqa: E402
    RESULT_COLUMNS,
    ablate,
    case_rows,
    score_run,
    write_results_csv,
)
from sut.base import Case  # noqa: E402
from sut.rules import RuleBasedSUT  # noqa: E402


def _case(case_id: str, narrative: str, gold: str) -> Case:
    return Case(
        case_id=case_id,
        family="test",
        narrative=narrative,
        evidence={},
        gold_label=gold,
    )


class TestResultsCsv(unittest.TestCase):
    def setUp(self) -> None:
        self.sut = RuleBasedSUT()
        self.cases = [
            _case("T-1", "Subject S-1 received a double dose of study drug.", "critical"),
            _case("T-2", "A quiet week at the site with nothing to report.", "minor"),
        ]

    def _rows(self) -> list[dict[str, object]]:
        _, pred, checks = score_run(self.sut, self.cases)
        rows = case_rows(self.sut.name, "main", self.cases, pred, checks)
        ablated = [ablate(c) for c in self.cases]
        _, a_pred, a_checks = score_run(self.sut, ablated)
        rows += case_rows(self.sut.name, "ablation", ablated, a_pred, a_checks)
        return rows

    def test_case_rows_classified_and_abstained(self) -> None:
        rows = self._rows()
        self.assertEqual(len(rows), 4)
        main = {r["case_id"]: r for r in rows if r["pass"] == "main"}
        self.assertEqual(main["T-1"]["predicted"], "critical")
        self.assertEqual(main["T-1"]["abstained"], False)
        self.assertEqual(main["T-1"]["correct"], True)
        self.assertEqual(main["T-1"]["citation_verbatim"], True)
        self.assertEqual(main["T-2"]["predicted"], "")
        self.assertEqual(main["T-2"]["abstained"], True)
        self.assertEqual(main["T-2"]["correct"], False)
        self.assertIsNone(main["T-2"]["citation_verbatim"])

    def test_case_rows_ablation_pass_labelled(self) -> None:
        rows = self._rows()
        ablation = {r["case_id"]: r for r in rows if r["pass"] == "ablation"}
        # Evidence removed: even the clear-cut case abstains.
        self.assertEqual(ablation["T-1"]["abstained"], True)
        self.assertEqual(ablation["T-1"]["gold"], "critical")

    def test_write_results_csv_round_trip(self) -> None:
        results = {self.sut.name: {"rows": self._rows()}}
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "results.csv"
            write_results_csv(path, results)
            with path.open(newline="", encoding="utf-8") as fh:
                reader = csv.DictReader(fh)
                self.assertEqual(reader.fieldnames, RESULT_COLUMNS)
                written = list(reader)
        self.assertEqual(len(written), 4)
        t1 = next(r for r in written if r["case_id"] == "T-1" and r["pass"] == "main")
        self.assertEqual(t1["sut"], "rule-baseline-v1")
        self.assertEqual(t1["predicted"], "critical")
        self.assertEqual(t1["abstained"], "false")
        self.assertEqual(t1["correct"], "true")
        self.assertEqual(t1["citation_verbatim"], "true")
        t2 = next(r for r in written if r["case_id"] == "T-2" and r["pass"] == "main")
        self.assertEqual(t2["predicted"], "")
        self.assertEqual(t2["abstained"], "true")
        self.assertEqual(t2["citation_verbatim"], "")


if __name__ == "__main__":
    unittest.main()
