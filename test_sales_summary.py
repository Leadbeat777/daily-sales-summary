import io
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest.mock import patch

from sales_summary import compute_metrics, main


def row(day, item, qty, price, stock, restock):
    return {
        "date": day,
        "item": item,
        "quantity": qty,
        "price": float(price),
        "stock_on_hand": stock,
        "restock_level": restock,
    }


class ComputeMetricsTests(unittest.TestCase):
    def test_revenue_and_transactions_only_count_today(self):
        rows = [
            row("2026-11-18", "Milk", 10, 70, 50, 10),
            row("2026-11-19", "Milk", 2, 70, 48, 10),
            row("2026-11-19", "Bread", 3, 65, 20, 5),
        ]
        m = compute_metrics(rows, "2026-11-19")
        self.assertEqual(m["revenue"], 2 * 70 + 3 * 65)
        self.assertEqual(m["transactions"], 2)

    def test_top_item_is_highest_quantity_today(self):
        rows = [
            row("2026-11-19", "Milk", 2, 70, 48, 10),
            row("2026-11-19", "Bread", 5, 65, 20, 5),
            row("2026-11-19", "Milk", 4, 70, 44, 10),
        ]
        m = compute_metrics(rows, "2026-11-19")
        self.assertEqual((m["top_item"], m["top_qty"]), ("Milk", 6))

    def test_restock_uses_latest_stock_per_item(self):
        rows = [
            row("2026-11-18", "Sugar", 1, 180, 5, 15),  # low, but older
            row("2026-11-19", "Sugar", 1, 180, 20, 15),  # restocked since
            row("2026-11-19", "Eggs", 1, 520, 4, 6),  # low now
        ]
        m = compute_metrics(rows, "2026-11-19")
        self.assertEqual([r["item"] for r in m["restock"]], ["Eggs"])

    def test_no_sales_today(self):
        rows = [row("2026-11-18", "Milk", 2, 70, 48, 10)]
        m = compute_metrics(rows, "2026-11-19")
        self.assertEqual(m["revenue"], 0)
        self.assertEqual(m["transactions"], 0)
        self.assertIsNone(m["top_item"])
        self.assertEqual(m["top_qty"], 0)

    def test_stock_at_restock_level_is_flagged(self):
        rows = [row("2026-11-19", "Tea", 1, 210, 10, 10)]
        m = compute_metrics(rows, "2026-11-19")
        self.assertEqual(len(m["restock"]), 1)


class MainLoggingTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.output_dir = Path(self.temp_dir.name)

    def tearDown(self):
        self.temp_dir.cleanup()

    def test_dry_run_logs_success_and_processed_rows(self):
        csv_path = Path(__file__).with_name("sales.csv")
        with patch("sales_summary.SCRIPT_DIR", self.output_dir):
            with redirect_stdout(io.StringIO()):
                result = main([
                    "--csv", str(csv_path),
                    "--env", str(self.output_dir / "missing.env"),
                    "--date", "2026-11-19",
                    "--dry-run",
                ])

        self.assertEqual(result, 0)
        lines = (self.output_dir / "run_log.txt").read_text(encoding="utf-8").splitlines()
        self.assertEqual(len(lines), 1)
        self.assertRegex(lines[0], r"^\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2} [+-]\d{4}")
        self.assertIn("status=success", lines[0])
        self.assertIn("rows_processed=13", lines[0])

    def test_failed_run_logs_error_and_processed_rows(self):
        missing_csv = self.output_dir / "missing.csv"
        with patch("sales_summary.SCRIPT_DIR", self.output_dir):
            with redirect_stderr(io.StringIO()):
                result = main(["--csv", str(missing_csv), "--dry-run"])

        self.assertEqual(result, 1)
        lines = (self.output_dir / "run_log.txt").read_text(encoding="utf-8").splitlines()
        self.assertEqual(len(lines), 1)
        self.assertIn("status=error", lines[0])
        self.assertIn("rows_processed=0", lines[0])


if __name__ == "__main__":
    unittest.main()
