import unittest

from sales_summary import compute_metrics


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


if __name__ == "__main__":
    unittest.main()
