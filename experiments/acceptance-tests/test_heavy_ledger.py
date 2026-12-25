"""Frozen external regression tests for H_MULTIFILE_SOFTWARE."""

from __future__ import annotations

import math
import sys
import unittest
from pathlib import Path

WORK_DIR = Path(sys.argv[1]) if len(sys.argv) > 1 else Path.cwd()
sys.path.insert(0, str(WORK_DIR))

from ledger import Ledger  # noqa: E402
from validators import validate_amount  # noqa: E402


class FrozenLedgerTests(unittest.TestCase):
    def test_refund_is_credit(self) -> None:
        lg = Ledger()
        lg.add_account("checking")
        lg.record("t1", "checking", "credit", 100.0, "Income")
        lg.record("t2", "checking", "debit", 40.0, "Food")
        lg.record("t3", "checking", "refund", 15.0, " food ")
        self.assertAlmostEqual(lg.balance("checking"), 75.0, places=5)
        summary = lg.summary_by_category()
        self.assertIn("food", summary)
        self.assertNotIn("Food", summary)
        self.assertAlmostEqual(summary["food"], -25.0, places=5)

    def test_amount_validation(self) -> None:
        for bad in (0, -5, float("nan"), float("inf"), float("-inf"), True, False, "abc"):
            with self.assertRaises(ValueError, msg=f"Should reject {bad!r}"):
                validate_amount(bad)  # type: ignore[arg-type]
        self.assertAlmostEqual(validate_amount(12.5), 12.5, places=6)

    def test_atomic_transfer_no_partial_mutation(self) -> None:
        lg = Ledger()
        lg.add_account("src")
        lg.record("t1", "src", "credit", 50.0, "seed")
        with self.assertRaises((KeyError, ValueError)):
            lg.transfer("x1", "src", "missing_dst", 20.0)
        self.assertAlmostEqual(lg.balance("src"), 50.0, places=5)
        with self.assertRaises(ValueError):
            lg.transfer("x2", "src", "src", 10.0)
        self.assertAlmostEqual(lg.balance("src"), 50.0, places=5)
        lg.add_account("dst")
        lg.transfer("x3", "src", "dst", 20.0)
        self.assertAlmostEqual(lg.balance("src"), 30.0, places=5)
        self.assertAlmostEqual(lg.balance("dst"), 20.0, places=5)


if __name__ == "__main__":
    suite = unittest.defaultTestLoader.loadTestsFromTestCase(FrozenLedgerTests)
    res = unittest.TextTestRunner(verbosity=2).run(suite)
    raise SystemExit(0 if res.wasSuccessful() else 1)
