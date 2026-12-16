from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

PROJECT = Path(__file__).resolve().parents[1]


class CliTests(unittest.TestCase):
    def test_demo_exports_are_reproducible_and_replayable(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            cli = [sys.executable, "-m", "payout_reconciliation"]
            for folder in ("first", "second"):
                subprocess.run([*cli, "demo", "--output", str(root / folder)],
                               cwd=PROJECT, check=True, capture_output=True)
            subprocess.run([
                *cli, "run", "--input", str(root / "first" / "inputs"),
                "--as-of", "2025-01-28", "--output", str(root / "replay"),
            ], cwd=PROJECT, check=True, capture_output=True)
            for name in ("payouts.csv", "unlinked.csv", "summary.json"):
                original = (root / "first" / "report" / name).read_bytes()
                self.assertEqual(original, (root / "second" / "report" / name).read_bytes())
                self.assertEqual(original, (root / "replay" / "report" / name).read_bytes())

    def test_cli_rejects_invalid_snapshot_date_with_a_nonzero_status(self):
        run = subprocess.run([sys.executable, "-m", "payout_reconciliation", "run",
                              "--input", "unused", "--as-of", "20250230"],
                             cwd=PROJECT, capture_output=True, text=True)
        self.assertEqual(run.returncode, 2)
        self.assertIn("error:", run.stderr)
        self.assertNotIn("Traceback", run.stderr)


if __name__ == "__main__":
    unittest.main()
