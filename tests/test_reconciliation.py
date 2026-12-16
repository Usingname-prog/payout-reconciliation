import csv
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from payout_reconciliation.demo import DEMO_AS_OF, generate
from payout_reconciliation.report import reconcile


def read_rows(path):
    with path.open(encoding="utf-8", newline="") as stream:
        return list(csv.DictReader(stream))


class ReconciliationTests(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.source = Path(temp.name) / "inputs"
        self.output = Path(temp.name) / "report"
        generate(self.source, 42)

    def demo(self, as_of=DEMO_AS_OF):
        summary = reconcile(self.source, self.output, as_of)
        rows = read_rows(self.output / "payouts.csv")
        return summary, {row["payout_id"]: row for row in rows}

    def test_totals_are_at_payout_grain_and_separate_by_currency(self):
        summary, rows = self.demo()
        self.assertEqual(summary["statuses"], {"matched": 14, "pending": 2, "review": 8})
        self.assertEqual(len(rows), 24)
        self.assertEqual(summary["by_currency"]["EUR"]["payouts"], 16)
        self.assertEqual(summary["by_currency"]["USD"]["payouts"], 8)
        payout = rows["SYN-P-010"]
        ledger = read_rows(self.source / "ledger.csv")
        net = sum(int(row["amount_minor"]) for row in ledger if row["payout_id"] == "SYN-P-010")
        self.assertEqual(payout["ledger_event_count"], "4")
        self.assertEqual(int(payout["ledger_net_minor"]), net)
        self.assertEqual(payout["ledger_minus_reported_minor"], "0")

    def test_simultaneous_amount_differences_preserve_signed_values(self):
        summary, rows = self.demo()
        payout = rows["SYN-P-009"]
        self.assertEqual(payout["status"], "review")
        self.assertEqual(payout["ledger_issue"], "ledger_amount_mismatch")
        self.assertEqual(payout["bank_issue"], "bank_amount_mismatch")
        self.assertEqual(payout["ledger_minus_reported_minor"], "-200")
        self.assertEqual(payout["bank_minus_reported_minor"], "-300")
        self.assertEqual(summary["issues"]["bank_amount_mismatch"], 2)

    def test_currency_mismatches_do_not_produce_amount_differences(self):
        _, rows = self.demo()
        self.assertEqual(rows["SYN-P-004"]["bank_issue"], "bank_currency_mismatch")
        self.assertEqual(rows["SYN-P-004"]["bank_minus_reported_minor"], "")
        self.assertEqual(rows["SYN-P-006"]["ledger_issue"], "ledger_currency_mismatch")
        self.assertEqual(rows["SYN-P-006"]["ledger_minus_reported_minor"], "")
        self.assertEqual(rows["SYN-P-005"]["ledger_issue"], "missing_ledger")

    def test_bank_snapshot_cutoff_deadline_and_late_matches(self):
        _, before = self.demo()
        self.assertEqual(before["SYN-P-007"]["bank_issue"], "late_bank")
        self.assertEqual(before["SYN-P-010"]["status"], "matched")
        self.assertEqual(before["SYN-P-003"]["bank_issue"], "missing_bank")
        self.assertEqual(before["SYN-P-008"]["bank_posted_on"], "")
        self.assertEqual(before["SYN-P-011"]["status"], "pending")
        _, after = self.demo("2025-01-29")
        self.assertEqual(after["SYN-P-008"]["status"], "matched")
        self.assertEqual(after["SYN-P-011"]["bank_issue"], "missing_bank")

    def test_unlinked_records_exclude_bank_entries_after_cutoff(self):
        summary, _ = self.demo()
        rows = read_rows(self.output / "unlinked.csv")
        self.assertEqual(summary["unlinked_records"], 3)
        self.assertEqual([(row["source"], row["record_count"], row["net_minor"]) for row in rows],
                         [("bank", "1", "4500"), ("ledger", "2", "1160")])

    def test_duplicate_bank_reference_fails_instead_of_multiplying_payouts(self):
        path = self.source / "bank.csv"
        lines = path.read_text().splitlines()
        path.write_text("\n".join([*lines, lines[1]]) + "\n")
        with self.assertRaisesRegex(ValueError, "duplicate identifier"):
            self.demo()
        self.assertFalse(self.output.exists())

    def test_invalid_amounts_and_event_signs_are_rejected(self):
        path = self.source / "ledger.csv"
        original = path.read_text()
        for amount, message in (("1.50", "integer amount"), ("-1", "sales must be positive")):
            with self.subTest(amount=amount):
                lines = original.splitlines()
                lines[1] = lines[1].rsplit(",", 1)[0] + "," + amount
                path.write_text("\n".join(lines) + "\n")
                with self.assertRaisesRegex(ValueError, message):
                    self.demo()

    def test_copying_reports_over_inputs_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "differ from the input"):
            reconcile(self.source, self.source, DEMO_AS_OF)


if __name__ == "__main__":
    unittest.main()
