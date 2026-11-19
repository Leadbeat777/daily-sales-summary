# Daily Sales Summary

Automatically email a shop owner a clear daily sales and stock report at 6pm. The report includes revenue, transaction count, the top-selling item, and items that need restocking. It reads a simple CSV, sends email through Gmail, and records each run in `run_log.txt`.

**About:** A lightweight daily reporting tool for small shops. Windows Task Scheduler runs the Python script at 6pm; the owner receives a Gmail summary and can check `run_log.txt` for each run's date, status, and processed-row count.

## What the client needs

- Windows 10 or 11, Python 3, and an internet connection when the report runs.
- A Gmail address with 2-Step Verification and a Gmail app password.
- A sales CSV with one row per sale. No third-party Python packages are needed.

## Set it up in 3 steps

### 1. Install Python and get the project

Install Python 3 from [python.org](https://www.python.org/downloads/) and select **Add python.exe to PATH** during setup. Download this repository from GitHub and unzip it, or clone it with Git. Keep the project folder on the computer that will run the report.

### 2. Add the email settings and sales data

In the project folder, copy `.env.example` to `.env`. Create a Gmail app password under Google Account **Security → 2-Step Verification → App passwords**, then enter:

```text
GMAIL_ADDRESS=yourshop@gmail.com
GMAIL_APP_PASSWORD=your 16-character app password
SALES_RECIPIENT=owner@example.com
```

Replace the sample rows in `sales.csv` with the shop's data. Keep the header row and use `YYYY-MM-DD` dates. The columns are `date`, `item`, `quantity`, `price`, `stock_on_hand`, and `restock_level`. Only rows dated for the day the script runs count toward that day's sales. Revenue is quantity multiplied by unit price; the latest row for each item determines its current stock. `.env` is local and must never be shared or committed.

### 3. Test once and schedule the daily email

Open PowerShell in the project folder. Preview today's report without sending an email:

```powershell
python .\sales_summary.py --dry-run
```

Then register the daily 6pm task:

```powershell
$project = (Get-Location).Path
$python = (python -c "import sys; print(sys.executable)").Trim()
$script = (Resolve-Path .\sales_summary.py).Path
$action = New-ScheduledTaskAction -Execute $python -Argument ('"' + $script + '"') -WorkingDirectory $project
$trigger = New-ScheduledTaskTrigger -Daily -At '6:00PM'
Register-ScheduledTask -TaskName 'DailySalesSummary' -Action $action -Trigger $trigger -Description 'Email the daily sales summary at 6pm.' -Force
```

Leave the computer on (and a laptop plugged in) and connected to the internet at 6pm. Each run appends a timestamp, `success` or `error`, and the number of CSV rows processed to `run_log.txt`, next to the script. Check this file if an email does not arrive.

## CSV example

```csv
date,item,quantity,price,stock_on_hand,restock_level
2026-11-19,Milk 500ml,8,70,41,25
2026-11-19,Bread 400g,5,65,22,12
```

## Files

| File | Purpose |
|---|---|
| `sales_summary.py` | Reads the CSV, builds the report, sends the email, and logs each run |
| `sales.csv` | Sample sales data; replace it with the shop's data |
| `.env.example` | Safe template for local Gmail settings |
| `run_log.txt` | Appended run history created automatically |
| `test_sales_summary.py` | Unit tests for report metrics and run logging |

## Run manually or remove the schedule

Run `python .\sales_summary.py` from PowerShell to send today's email immediately. To remove the daily task, run:

```powershell
Unregister-ScheduledTask -TaskName 'DailySalesSummary' -Confirm:$false
```

## Tests

```powershell
python -m unittest test_sales_summary -v
```
