"""Send a daily sales summary email from a sales CSV.

Standard library only. Credentials are read from a .env file next to this script.
"""

import argparse
import csv
import html
import os
import smtplib
import ssl
import sys
from collections import defaultdict
from datetime import date, datetime
from email.message import EmailMessage
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
REQUIRED_COLUMNS = {"date", "item", "quantity", "price", "stock_on_hand", "restock_level"}


def load_env(path):
    """Read KEY=VALUE lines into os.environ without overriding existing variables."""
    path = Path(path)
    if not path.exists():
        return
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        value = value.strip().strip('"').strip("'")
        os.environ.setdefault(key.strip(), value)


def load_sales(csv_path):
    """Return all rows as dicts with typed values. Raises ValueError on a bad header."""
    with open(csv_path, newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        missing = REQUIRED_COLUMNS - set(reader.fieldnames or [])
        if missing:
            raise ValueError(f"CSV is missing columns: {', '.join(sorted(missing))}")
        rows = []
        for raw in reader:
            if not raw["item"].strip():
                continue
            rows.append({
                "date": raw["date"].strip(),
                "item": raw["item"].strip(),
                "quantity": int(raw["quantity"]),
                "price": float(raw["price"]),
                "stock_on_hand": int(raw["stock_on_hand"]),
                "restock_level": int(raw["restock_level"]),
            })
    return rows


def compute_metrics(rows, day):
    """Compute the four daily metrics for the given day (YYYY-MM-DD string)."""
    todays = [r for r in rows if r["date"] == day]

    revenue = sum(r["quantity"] * r["price"] for r in todays)
    transactions = len(todays)

    qty_by_item = defaultdict(int)
    for r in todays:
        qty_by_item[r["item"]] += r["quantity"]
    if qty_by_item:
        # max() keeps the first item encountered when quantities tie.
        top_item = max(qty_by_item, key=qty_by_item.get)
        top_qty = qty_by_item[top_item]
    else:
        top_item, top_qty = None, 0

    # Stock is tracked per item, so the most recent row per item gives current stock.
    latest = {}
    for r in sorted(rows, key=lambda r: r["date"]):
        latest[r["item"]] = r
    restock = sorted(
        (r for r in latest.values() if r["stock_on_hand"] <= r["restock_level"]),
        key=lambda r: r["item"],
    )

    return {
        "day": day,
        "revenue": revenue,
        "transactions": transactions,
        "top_item": top_item,
        "top_qty": top_qty,
        "restock": restock,
    }


def render_html(m):
    """Build the HTML email body from a metrics dict."""
    if m["restock"]:
        restock_rows = "".join(
            f"<li><strong>{html.escape(r['item'])}</strong>: "
            f"{r['stock_on_hand']} left (restock level {r['restock_level']})</li>"
            for r in m["restock"]
        )
        restock_html = f"<ul>{restock_rows}</ul>"
    else:
        restock_html = "<p>All items are above restock level.</p>"

    top_item = html.escape(m["top_item"]) if m["top_item"] else "No sales today"
    top_detail = f" ({m['top_qty']} sold)" if m["top_item"] else ""

    return f"""<!DOCTYPE html>
<html>
<body style="font-family: Arial, sans-serif; color: #222;">
  <h2 style="margin-bottom: 4px;">Daily Sales Summary</h2>
  <p style="color: #666; margin-top: 0;">{html.escape(m['day'])}</p>
  <table cellpadding="8" cellspacing="0" style="border-collapse: collapse; width: 100%; max-width: 520px;">
    <tr style="background: #f4f4f4;">
      <td style="border: 1px solid #ddd;"><strong>Total revenue</strong></td>
      <td style="border: 1px solid #ddd;">KES {m['revenue']:,.0f}</td>
    </tr>
    <tr>
      <td style="border: 1px solid #ddd;"><strong>Transactions</strong></td>
      <td style="border: 1px solid #ddd;">{m['transactions']}</td>
    </tr>
    <tr style="background: #f4f4f4;">
      <td style="border: 1px solid #ddd;"><strong>Top-selling item</strong></td>
      <td style="border: 1px solid #ddd;">{top_item}{top_detail}</td>
    </tr>
  </table>
  <h3>Restock alerts</h3>
  {restock_html}
</body>
</html>"""


def render_text(m):
    """Plain-text fallback for email clients that do not render HTML."""
    lines = [
        f"Daily Sales Summary - {m['day']}",
        f"Total revenue: KES {m['revenue']:,.0f}",
        f"Transactions: {m['transactions']}",
    ]
    if m["top_item"]:
        lines.append(f"Top-selling item: {m['top_item']} ({m['top_qty']} sold)")
    else:
        lines.append("Top-selling item: No sales today")
    if m["restock"]:
        lines.append("Restock alerts:")
        lines += [
            f"  - {r['item']}: {r['stock_on_hand']} left (restock level {r['restock_level']})"
            for r in m["restock"]
        ]
    else:
        lines.append("Restock alerts: none")
    return "\n".join(lines)


def send_email(subject, text_body, html_body, sender, password, recipient):
    msg = EmailMessage()
    msg["Subject"] = subject
    msg["From"] = sender
    msg["To"] = recipient
    msg.set_content(text_body)
    msg.add_alternative(html_body, subtype="html")

    context = ssl.create_default_context()
    with smtplib.SMTP_SSL("smtp.gmail.com", 465, context=context, timeout=30) as server:
        server.login(sender, password)
        server.send_message(msg)


def log_run(status, rows_processed):
    timestamp = datetime.now().astimezone().strftime("%Y-%m-%d %H:%M:%S %z")
    log_path = SCRIPT_DIR / "run_log.txt"
    with open(log_path, "a", encoding="utf-8") as log_file:
        log_file.write(
            f"{timestamp} | status={status} | rows_processed={rows_processed}\n"
        )


def main(argv=None):
    status = "error"
    rows_processed = 0
    try:
        parser = argparse.ArgumentParser(description="Send a daily sales summary email.")
        parser.add_argument("--csv", default=str(SCRIPT_DIR / "sales.csv"), help="Path to the sales CSV")
        parser.add_argument("--env", default=str(SCRIPT_DIR / ".env"), help="Path to the .env file")
        parser.add_argument("--date", default=date.today().isoformat(), help="Day to summarise (YYYY-MM-DD)")
        parser.add_argument("--dry-run", action="store_true", help="Write the HTML to a file instead of sending")
        args = parser.parse_args(argv)

        load_env(args.env)

        rows = load_sales(args.csv)
        rows_processed = len(rows)
        metrics = compute_metrics(rows, args.date)
        html_body = render_html(metrics)
        text_body = render_text(metrics)
        subject = f"Daily Sales Summary - {args.date}"

        if args.dry_run:
            out = SCRIPT_DIR / f"summary_{args.date}.html"
            out.write_text(html_body, encoding="utf-8")
            print(text_body)
            print(f"\nHTML written to {out}")
        else:
            sender = os.environ.get("GMAIL_ADDRESS")
            password = os.environ.get("GMAIL_APP_PASSWORD")
            recipient = os.environ.get("SALES_RECIPIENT") or sender
            if not sender or not password:
                raise ValueError("Set GMAIL_ADDRESS and GMAIL_APP_PASSWORD in .env")

            send_email(subject, text_body, html_body, sender, password, recipient)
            print(f"Sent '{subject}' to {recipient}")

        status = "success"
        return 0
    except Exception as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1
    finally:
        log_run(status, rows_processed)


if __name__ == "__main__":
    sys.exit(main())
