"""
main.py - Run the whole model:

  1. Fetch live market data (with labeled fallbacks)
  2. Calculate the index mechanics
  3. Run the tie-out checks  -> if ANY fail, stop and report nothing
  4. Run the Tesla event study
  5. Print a financial summary (every number shows its source)
  6. Save the summary to summary.csv

Usage (from the project folder, with the virtual environment active):
    python main.py                     # normal run with live data
    python main.py --simulate-failure  # pretend every data feed is down
"""

import os
import sys

import inputs

# The flag must be applied BEFORE data.py runs any fetch.
if "--simulate-failure" in sys.argv:
    os.environ["SIMULATE_FEED_FAILURE"] = "1"

import data  # noqa: E402
import report  # noqa: E402
import eventstudy  # noqa: E402
from mechanics import calculate_mechanics  # noqa: E402
from tieout import run_tieout_checks  # noqa: E402

PROJECT_DIR = os.path.dirname(os.path.abspath(__file__))
SUMMARY_PATH = os.path.join(PROJECT_DIR, "summary.csv")


def line(width=78):
    print("=" * width)


def main():
    line()
    print("S&P 500 INCLUSION MODEL: SpaceX, OpenAI, Anthropic")
    line()

    # ------------------------------------------------------------------
    # 1. Fetch data
    # ------------------------------------------------------------------
    print("\nDATA FEEDS")
    print("-" * 70)
    spacex = data.fetch_spacex_market_cap()
    sp500_now = data.fetch_current_sp500_level()
    history = data.fetch_event_study_prices()
    for name, feed in [("SpaceX market cap", spacex),
                       ("S&P 500 level", sp500_now),
                       ("Event-study prices", history)]:
        print(f"  [{feed['status']:<11}] {name}")
        print(f"                source: {feed['source']}")
        print(f"                time:   {feed['timestamp']}")
        print(f"                note:   {feed['note']}")
    print()

    # ------------------------------------------------------------------
    # 2. Index mechanics
    # ------------------------------------------------------------------
    results = calculate_mechanics(spacex["value"])

    # ------------------------------------------------------------------
    # 3. Tie-out checks - refuse to report anything if one fails
    # ------------------------------------------------------------------
    try:
        run_tieout_checks(results)
    except AssertionError as error:
        print(f"  FAIL  {error}")
        print("\nTIE-OUT FAILED: model results will NOT be reported.")
        # Remove an old summary so nobody mistakes it for this run's output.
        if os.path.exists(SUMMARY_PATH):
            os.remove(SUMMARY_PATH)
            print("Removed stale summary.csv from a previous run.")
        sys.exit(1)

    # ------------------------------------------------------------------
    # 4. Event study
    # ------------------------------------------------------------------
    event_table = None
    if history["value"] is not None:
        event_table, cumulative = eventstudy.run_event_study(history["value"])
        label = "Yahoo Finance via yfinance"
        if history["status"] in ("CACHED", "BUNDLED"):
            label += f" ({history['status']} copy downloaded {history['timestamp']})"
        else:
            label += f" (retrieved {history['timestamp']})"
        table_path, chart_path = eventstudy.save_event_study_outputs(
            event_table, cumulative, label)
    else:
        # Delete old event-study files so they aren't mistaken for this run's results.
        for old_file in ["event_study_table.csv", "tesla_event_study.png"]:
            old_path = os.path.join(eventstudy.OUTPUT_DIR, old_file)
            if os.path.exists(old_path):
                os.remove(old_path)
                print(f"Removed stale {old_file} from a previous run.")

    # ------------------------------------------------------------------
    # 5. Build the summary (shared with the dashboard - see report.py)
    # ------------------------------------------------------------------
    summary = report.build_summary_table(results, inputs.default_assumptions(),
                                         spacex, sp500_now, history, event_table)
    summary.to_csv(SUMMARY_PATH, index=False)

    # ------------------------------------------------------------------
    # 6. Print a readable summary
    # ------------------------------------------------------------------
    def fmt(value, unit):
        if isinstance(value, str):
            return value
        if unit == "fraction":
            return f"{value * 100:,.2f}%"
        if unit == "$B":
            return f"${value:,.2f}B"
        if value != value:  # NaN (e.g. P/E when earnings are not positive)
            return "n/m"
        if unit == "points per $B":
            return f"{value:.6f}"
        if unit == "x":
            return f"{value:,.2f}x"
        return f"{value:,.2f}"

    line()
    print("FINANCIAL SUMMARY")
    line()
    for section in summary["Section"].unique():
        print(f"\n{section.upper()}")
        print("-" * 70)
        last_source = None
        for _, r in summary[summary["Section"] == section].iterrows():
            print(f"  {r['Metric']:<52} {fmt(r['Value'], r['Unit']):>16}")
            # Print the source, but don't repeat it when the next row is identical
            # (the full source is still saved on every row of summary.csv).
            source = f"[{r['Data type']}] {r['Source']}"
            if source != last_source:
                print(f"      source: {source}")
            last_source = source

    if event_table is not None:
        print("\nEVENT STUDY TABLE (returns measured from Nov 16, 2020 close)")
        print("-" * 70)
        shown = event_table[["Horizon", "Target date", "Trading date used",
                             "TSLA cumulative return", "S&P 500 cumulative return",
                             "Abnormal return"]].copy()
        for col in ["TSLA cumulative return", "S&P 500 cumulative return", "Abnormal return"]:
            shown[col] = shown[col].map(lambda v: f"{v * 100:+.2f}%")
        shown.columns = ["Horizon", "Target", "Used", "TSLA", "S&P 500", "Abnormal"]
        print(shown.to_string(index=False))
        print("  Non-trading target dates use the next trading day's close.")
        # Paths are shown relative to the project folder (portable, and no
        # personal folder names end up in logs).
        print(f"\n  Chart saved: {os.path.relpath(chart_path, PROJECT_DIR)}")
        print(f"  Table saved: {os.path.relpath(table_path, PROJECT_DIR)}")

    print(f"\nSummary saved: {os.path.relpath(SUMMARY_PATH, PROJECT_DIR)}")
    if spacex["status"] != "LIVE":
        print("WARNING: SpaceX valuation is the instructor-provided FALLBACK, not live data.")
    if history["status"] in ("CACHED", "BUNDLED"):
        print(f"WARNING: Event study used {history['status']} historical prices "
              f"(downloaded {history['timestamp']}), not a fresh download.")
    line()


if __name__ == "__main__":
    main()
