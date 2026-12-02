# S&P 500 Inclusion Model: SpaceX, OpenAI, Anthropic

A small Python model for a college financial-modeling extra-credit assignment.
It estimates what happens to the S&P 500's index mechanics if **SpaceX, OpenAI,
and Anthropic** are added and three small companies are removed. It also runs an
**event study of Tesla's 2020 S&P 500 inclusion** as a real-world comparison.

Market data is refreshed from Yahoo Finance (via `yfinance`) every time it runs.

## Files

| File | What it does |
|---|---|
| `inputs.py` | All hand-typed inputs, each with a source comment |
| `data.py` | Live data fetches (SPCX market cap, ^GSPC level, TSLA/^GSPC history) with labeled fallbacks |
| `mechanics.py` | Index units, cap added/removed, new units, weights, earnings, P/E |
| `tieout.py` | Assertion checks against the expected answers |
| `eventstudy.py` | Tesla cumulative and abnormal returns, chart, and table |
| `report.py` | Builds the results table (used by both `main.py` and the dashboard) |
| `main.py` | Runs everything, prints the summary, and saves `summary.csv` |
| `dashboard.py` | Streamlit dashboard. It has no formulas of its own; it calls the modules above |
| `launch_dashboard.bat` | Double-click to start the dashboard |
| `scheduled_run.py` | Runner used by the daily scheduled task: runs `main.py`, saves logs, archives results |
| `.streamlit/config.toml` | Dashboard theme (light) |
| `tests/` | Automated tests for the model and the dashboard |

## Setup (Windows PowerShell)

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

If PowerShell blocks `Activate.ps1`, skip activation and run Python directly:
`.\.venv\Scripts\python.exe main.py`

**Requirements:** Python 3.12 and an internet connection for live data. The model also runs offline, using the labeled fallbacks. The virtual environment (`.venv`) is **not** included in the submission; create it with the commands above on each computer. No API keys or accounts are needed, because Yahoo Finance data comes through `yfinance`.

**macOS / Linux:** the model, dashboard, and tests work the same way:

```bash
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python main.py
python -m streamlit run dashboard.py
```

The daily scheduling feature uses Windows Task Scheduler. On macOS or Linux, run `.venv/bin/python scheduled_run.py` from `cron` instead (for example, `0 18 * * *` with `TZ=America/New_York`).

## Run the model (command line)

```powershell
.\.venv\Scripts\python.exe main.py                     # normal run, live data
.\.venv\Scripts\python.exe main.py --simulate-failure  # pretend all data feeds are down (fallback test)
```

## Launch the dashboard

**Easiest:** double-click `launch_dashboard.bat` in File Explorer. A console window opens and the dashboard appears in your browser at <http://localhost:8501>. Keep that window open while you use the dashboard, and close it to stop.

**From PowerShell** (in the project folder):

```powershell
.\.venv\Scripts\python.exe -m streamlit run dashboard.py
```

Then open <http://localhost:8501> if the browser doesn't open by itself. Press `Ctrl+C` in that window to stop.

If the dashboard is already running, just open <http://localhost:8501> again in any browser tab.

### Using the dashboard

- **Sidebar inputs** for valuations, free float, net income, trailing P/E, and removed companies. The **tie-out anchors** (base level, aggregate cap, dividends) are under an expander, because changing them makes the tie-out checks fail.
- **Reset to defaults** restores every original assignment value.
- **Refresh market data** fetches SPCX, ^GSPC, and the historical prices again. Otherwise, data is cached for one hour.
- **Verification** at the top shows all three tie-out checks. If any check fails, all results are hidden (the same "refuse to report" rule as `main.py`).
- **Data labels** on every number: `LIVE`, `HISTORICAL`, `MANUAL`, `USER-ADJUSTED`, `FALLBACK`, `UNAVAILABLE`, and `CALCULATED`.
- **Download model results (CSV)** saves every input and result, with its data type and source, including any values you changed.
- **Testing tools → Simulate data-feed outage** forces every live fetch to fail, so you can see the fallback labels.

## Automatic daily run (Windows Task Scheduler)

A scheduled task runs the full model every day at **6:00 PM Eastern Time**, using the project's virtual environment. Each run saves a timestamped log and archives that day's results.

### What each run does

Task Scheduler starts `.venv\Scripts\pythonw.exe scheduled_run.py` in the project folder (`pythonw` means no console window pops up). `scheduled_run.py` contains no financial logic. It:

1. Runs `main.py` exactly as you would by hand: live data, tie-out checks, mechanics, and the event study. This updates `summary.csv` and `outputs/`.
2. Writes everything the model printed to **`logs/run_YYYYMMDD_HHMMSS.log`**, with start and end times, the exit code, and the number of tie-outs passed.
3. If all three tie-outs passed, copies that day's `summary.csv` and `event_study_table.csv` to **`results_history/YYYYMMDD_HHMMSS/`**.
4. Adds one line to **`logs/run_history.csv`**: time, status, tie-outs passed, SpaceX cap and its data type, S&P 500 level, new P/E, and combined weight.
5. Deletes logs and archived results older than 90 days.
6. Exits with code `0` only if the model succeeded **and** all three tie-outs printed TIE. Otherwise it exits with `1`, so Task Scheduler's "Last Run Result" shows the failure.

To test the runner by hand: `.\.venv\Scripts\python.exe scheduled_run.py`

### Set up the task

The same commands are saved in `scheduling/register_task.ps1`, `scheduling/check_task.ps1`, and `scheduling/remove_task.ps1`.

Open **PowerShell** (no administrator rights needed), `cd` into the project folder, and paste this block:

```powershell
$project = (Resolve-Path .).Path
$action = New-ScheduledTaskAction -Execute "$project\.venv\Scripts\pythonw.exe" -Argument "scheduled_run.py" -WorkingDirectory $project
$trigger = New-ScheduledTaskTrigger -Daily -At 6:00PM
$settings = New-ScheduledTaskSettingsSet -StartWhenAvailable -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -ExecutionTimeLimit (New-TimeSpan -Minutes 30) -MultipleInstances IgnoreNew
$principal = New-ScheduledTaskPrincipal -UserId "$env:USERDOMAIN\$env:USERNAME" -LogonType Interactive -RunLevel Limited
Register-ScheduledTask -TaskName "SP500 Inclusion Model - Daily" -Description "Runs the S&P 500 inclusion model daily at 6:00 PM Eastern" -Action $action -Trigger $trigger -Settings $settings -Principal $principal
```

These commands are typed directly into PowerShell, so no `.ps1` script needs to run and the PowerShell execution policy can stay unchanged.

**Time zone.** Task Scheduler uses the computer's local clock. On a computer set to *(UTC-05:00) Eastern Time (US & Canada)*, `6:00PM` means 6 PM Eastern all year, with daylight saving handled automatically. On a computer in another time zone, change `-At 6:00PM` to the local time that matches 6 PM Eastern (for example, `3:00PM` in Pacific Time). Check the time zone with `Get-TimeZone`.

**Settings used, and why:**

| Setting | Value | Why |
|---|---|---|
| Runs as | The current user, only while signed in (`Interactive`, `Limited`) | No stored password and no administrator rights |
| `StartWhenAvailable` | On | If 6 PM is missed because the computer was off or asleep, the task runs as soon as possible afterwards |
| Battery | Allowed | So it still runs on a laptop that isn't plugged in |
| Wake computer | **Off** | The task never wakes a sleeping computer |
| Time limit | 30 minutes | Stops a hung run |
| Overlapping runs | Ignored | Only one run at a time |

### Check, run now, or remove

```powershell
# Status: last run time, result (0 = success), next run
Get-ScheduledTaskInfo -TaskName "SP500 Inclusion Model - Daily" | Select-Object LastRunTime, LastTaskResult, NextRunTime

# Run it right now (for testing)
Start-ScheduledTask -TaskName "SP500 Inclusion Model - Daily"

# Latest log
Get-Content (Get-ChildItem logs\run_*.log | Sort-Object Name | Select-Object -Last 1).FullName

# Pause / resume without deleting
Disable-ScheduledTask -TaskName "SP500 Inclusion Model - Daily"
Enable-ScheduledTask  -TaskName "SP500 Inclusion Model - Daily"

# Remove the task completely (logs and results are kept)
Unregister-ScheduledTask -TaskName "SP500 Inclusion Model - Daily" -Confirm:$false
```

You can also find the task in the **Task Scheduler** app, under *Task Scheduler Library*.

### Limitations: computer off, asleep, or signed out

- **Off or asleep at 6 PM:** the task cannot run then, and it does **not** wake the computer. Because `StartWhenAvailable` is on, the missed run happens shortly after the computer is next on and you're signed in. Several missed days produce **one** catch-up run, not one per day.
- **Signed out:** the task only runs while you are signed in. A locked screen is fine; signed out is not. Running while signed out would require saving your Windows password in the task, which this setup deliberately avoids.
- **No internet at run time:** the run still completes. SpaceX uses the labeled `FALLBACK` value, the S&P 500 level shows `UNAVAILABLE`, and the event study uses `CACHED`/`BUNDLED` genuine prices. All of this is labeled in the log and in `summary.csv`.
- **Market timing:** 6 PM ET is after the 4 PM close, so prices are normally that day's closing values. On weekends and holidays, Yahoo Finance returns the most recent trading day's data.
- **Moved project folder:** the task stores the full project path. If the folder moves, remove the task and set it up again from the new location.
- **OneDrive:** if the project is inside OneDrive (for example, on the Desktop), new logs and results sync to the cloud like any other file.

## Run the tests

```powershell
.\.venv\Scripts\python.exe -m pytest -v
```

`tests/test_model.py` checks the formulas against hand-calculated values and checks that the assignment values are unchanged. `tests/test_dashboard.py` drives the dashboard headlessly (changing inputs, using reset and refresh, simulating an outage, and forcing a failed tie-out) and checks the numbers it shows. The dashboard tests use live internet data.

## Outputs

- `summary.csv`: every number, its unit, its data type, and its source
- `outputs/tesla_event_study.png`: event-study chart
- `outputs/event_study_table.csv`: event-study results table
- `logs/`: timestamped logs of scheduled runs, plus `run_history.csv`
- `results_history/`: archived `summary.csv` and event-study table from each successful scheduled run
- `fallback_data/`: bundled genuine historical prices for the event study (**part of the submission**, see below)
- `cache/`: this computer's copy of its last successful price download (temporary, not committed)

## Data sources and labels

Each data item is tagged with a status:

| Status | Meaning |
|---|---|
| `LIVE` | Downloaded from Yahoo Finance during this run (timestamp shown) |
| `CACHED` | Real Yahoo Finance prices saved in `cache/` by an earlier run on this computer (original download time shown) |
| `BUNDLED` | Real Yahoo Finance prices shipped in `fallback_data/` (original download time shown) |
| `FALLBACK` | Instructor-provided value from `inputs.py`, **not** live data |
| `UNAVAILABLE` | No data. Nothing is substituted. |

- **SpaceX valuation**: live market cap from ticker `SPCX`. If the fetch fails, the model uses the instructor-provided $1,870B fallback and labels it `FALLBACK`.
- **Current S&P 500 level** (`^GSPC`): display only. It is not used in any calculation, and no substitute is shown if the fetch fails.
- **Historical prices are never invented.** If neither a live download nor a saved file is available, the event study is skipped.

## Bundled historical price fallback (event study)

`fallback_data/` contains an unmodified copy of a real price download, so a fresh copy of this project can run the full event study with no internet connection.

| Item | Value |
|---|---|
| File | `fallback_data/tsla_gspc_prices_2020-11-02_to_2022-01-28.csv` |
| Source | Yahoo Finance via `yfinance` 1.8.0: `yf.download(["TSLA", "^GSPC"], start="2020-11-01", end="2022-01-31", auto_adjust=True)` |
| Price type | Daily closes adjusted for splits and dividends |
| Downloaded | 2026-12-01 21:54:28 Eastern Standard Time |
| Date range | 2020-11-02 to 2022-01-28 (313 trading days) |
| Columns | `Date`, `TSLA`, `^GSPC` |
| Integrity check | SHA-256 `5f616f36d3d04b80baf81bd9f467e170f4bdd4e7f400ffefcd059c9a358fa968` (stored in `tsla_gspc_prices_meta.json`) |

**How the fallback works.** For the event study, `data.py` tries these sources in order:

1. **Live download** from Yahoo Finance (`LIVE`). On success, a copy is written to `cache/`.
2. **`cache/`**: this computer's most recent successful download (`CACHED`).
3. **`fallback_data/`**: the bundled file (`BUNDLED`). Its SHA-256 fingerprint is checked first, and if the file has been edited, it is rejected.
4. **Nothing available**: the event study is skipped. Prices are never made up.

The model never overwrites the bundled file. Whenever a saved file is used, the printout, chart footnote, and `summary.csv` all show which file it was and when it was downloaded.

## Manual assumptions

All values below are the **original assignment values, unchanged**. A source date appears only where the assignment gives one; "not provided" means no date was supplied, and none has been guessed.

| Input | Assignment value | Source as given | Source date | Independently verified? |
|---|---|---|---|---|
| Base index level | 7,554.29 | Damodaran snapshot | 2026-06-15 | No, taken as given |
| Aggregate float-adjusted market cap | $63,498.44B | Damodaran snapshot | 2026-06-15 | No, taken as given |
| 2025 aggregate dividends | $664.90B | Instructor-provided | Not provided | No |
| Assumed trailing P/E | 24x | Instructor-provided | Not provided | No |
| Removed companies | 3 × $1B | Instructor-provided | Not provided | No |
| OpenAI valuation | $852B | Instructor-provided | Not provided | No (private company, no market price) |
| Anthropic valuation | $965B | Instructor-provided | Not provided | No (private company, no market price) |
| SpaceX fallback valuation | $1,870B | Instructor-provided | Not provided | No (used only if the live fetch fails) |
| Free float, each company | 100% | Instructor-provided | Not provided | No |
| Net income: SpaceX / OpenAI / Anthropic | $0B / -$15B / -$8B | Instructor-provided | Not provided | No |
| Tie-out targets | 0.1190 units, 79.12 dividend | Assignment answer key | Not provided | Reproduced by the model (see tie-out checks) |

**Independently verified valuation.** The only valuation checked against a live market source is **SpaceX's market cap**. It is fetched from Yahoo Finance (ticker `SPCX`) on every run, and the exact timestamp is printed and saved in `summary.csv`. When that fetch works, the live value replaces the $1,870B assignment fallback, and both appear in `summary.csv` so they can be compared.

## Method

```
index units          = base index level / aggregate market cap
cap added            = sum(valuation x free float)
cap removed          = 3 x $1B
new aggregate cap    = original cap + cap added - cap removed
new index units      = base index level / new aggregate cap
index level after    = new units x new cap   (must equal the level before)
company weight       = float cap / new aggregate cap
base earnings        = aggregate cap / assumed trailing P/E
new earnings         = base earnings + three companies' net income
new index P/E        = new aggregate cap / new earnings
index dividend       = 2025 aggregate dividends x index units
```

### Tie-out checks

The model stops and reports nothing (exit code 1, and any old `summary.csv` is deleted) unless all of these pass:

1. Index units within 0.001 of 0.1190
2. Index dividend within 0.1 of 79.12
3. Index level after the swap equals the level before

### Event study (Tesla)

- **Base**: Nov 16, 2020 close. S&P announced Tesla's addition after that day's close.
- **Inclusion**: Dec 21, 2020, the first trading day Tesla was in the index.
- **Horizons**: inclusion, then +1, +3, +6, and +12 months.
- **Abnormal return** = Tesla cumulative return minus S&P 500 cumulative return.
- **Non-trading dates**: if a horizon lands on a weekend or holiday, the next trading day's close is used (for example, Mar 21, 2021 becomes Mar 22, 2021). The table shows both the target date and the date actually used.
- **Consistent data**: both tickers come from one download using split-adjusted closes, so both returns cover the same trading days.
- **AIV excluded**: AIV was the stock removed to make room for Tesla. A spinoff separating AIV from Apartment Income REIT (AIR) was completed on Dec 15, 2020, right before the event. The spinoff mechanically changed AIV's price, which would distort the comparison.

## Limitations

- OpenAI and Anthropic are private companies, so their valuations are assumptions. Real S&P rules (profitability, float, liquidity) would not currently allow them in.
- A 100% free float overstates the float-adjusted weights of founder-controlled companies.
- The event study uses a simple market-adjusted model (no beta adjustment) for one company. It shows what happened, not what caused it.
