# Daily Sales Summary

A small Python script that reads a shop's sales CSV and emails the owner a summary every evening. It shows:

- **Total revenue** for the day
- **Number of transactions**
- **Top-selling item** (by quantity)
- **Restock alerts** for any item at or below its restock level

It uses only the Python standard library, so there is nothing to install. Email goes through Gmail SMTP with an app password.

**About:** Daily 6pm email summary for a shop: revenue, transactions, top seller and restock alerts from a sales CSV (Python, Gmail SMTP). Topics: `python`, `gmail`, `smtp`, `sales-report`, `small-business`.

## Files

| File | Purpose |
|---|---|
| `sales_summary.py` | Reads the CSV, computes the metrics, sends the email |
| `sales.csv` | Sample sales data (13 rows, 3 items below restock level) |
| `.env.example` | Template for credentials. Copy it to `.env` |
| `test_sales_summary.py` | Unit tests for the metrics |

## Sales CSV format

The cashier adds one row per sale. Columns:

| Column | Example | Notes |
|---|---|---|
| `date` | `2026-11-19` | `YYYY-MM-DD`. Only rows matching the run date are counted |
| `item` | `Sugar 1kg` | Item name. Keep names consistent between rows |
| `quantity` | `3` | Units sold in this row |
| `price` | `180` | Unit price in KES |
| `stock_on_hand` | `12` | Units left after this sale |
| `restock_level` | `15` | Reorder threshold for this item |

Revenue is `quantity × price`. Stock is tracked per item, so the restock check uses the most recent row for each item.

## Setup

1. **Create a Gmail app password.** Turn on 2-Step Verification in the Google Account, then go to *Security → App passwords* and create one. Google requires an app password here; the normal account password will not work.
2. **Create `.env`.** Copy `.env.example` to `.env` and fill in:
   ```
   GMAIL_ADDRESS=yourshop@gmail.com
   GMAIL_APP_PASSWORD=abcd efgh ijkl mnop
   SALES_RECIPIENT=owner@example.com
   ```
   `.env` is listed in `.gitignore` and must never be committed.
3. **Check the output without sending.** This writes an HTML preview next to the script:
   ```powershell
   python sales_summary.py --dry-run --date 2026-11-19
   ```

## Usage

```powershell
# Send today's summary
python sales_summary.py

# Summarise a specific day
python sales_summary.py --date 2026-11-19

# Use a different CSV
python sales_summary.py --csv "D:\shop\sales.csv"
```

## Scheduling for 6pm (Windows)

Run this once in PowerShell from the project folder. It registers a daily task at 18:00 using the Python interpreter that ran the setup command:

```powershell
$py = (python -c "import sys; print(sys.executable)").Trim()
$script = (Resolve-Path .\sales_summary.py).Path
$action = New-ScheduledTaskAction -Execute $py -Argument ('"' + $script + '"') -WorkingDirectory (Get-Location).Path
$trigger = New-ScheduledTaskTrigger -Daily -At '6:00PM'
Register-ScheduledTask -TaskName "DailySalesSummary" -Action $action -Trigger $trigger -Description "Send the daily sales summary email at 6pm." -Force
```

To run it immediately (this sends another email): `Start-ScheduledTask -TaskName "DailySalesSummary"`. To remove it: `Unregister-ScheduledTask -TaskName "DailySalesSummary" -Confirm:$false`.

The task runs only when the machine is on at 18:00. If the shop PC is switched off in the evening, the summary will not send that day.

## Testing

```powershell
python -m unittest test_sales_summary -v
```

## Pricing for a shop owner

This is what I would charge to build and run this for a shop owner like this one. The figures are estimates for the Kenyan market and can be adjusted.

- **One-off build fee: about KES 15,000 to 25,000.** Covers the script, the CSV template, Gmail setup, the 6pm scheduling, a short walkthrough with the cashier, and handover of the code.
- **Monthly retainer: about KES 2,500 to 4,000 per month.** Covers keeping the schedule running, fixing email or CSV problems, and small changes such as a new restock item or an extra metric.

**I would charge both, not one or the other.** The one-off fee pays for the build, which is a fixed amount of work. The retainer pays for the things that come up after handover: the owner may change the Gmail password, the cashier may change the CSV layout, and the owner will likely ask for more reports (weekly totals, per-cashier sales). A retainer alone would make the owner pay for a one-time build over many months, and a one-off fee alone leaves nobody responsible when the emails stop arriving.
