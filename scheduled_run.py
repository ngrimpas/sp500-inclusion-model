"""
scheduled_run.py - Wrapper that Windows Task Scheduler runs every day.

It does NOT contain any financial logic. It simply:
  1. Runs main.py (the full model) with the project's virtual environment.
  2. Saves everything main.py printed to a timestamped log:
        logs/run_YYYYMMDD_HHMMSS.log
  3. If the run succeeded (all tie-outs passed), archives that day's results:
        results_history/YYYYMMDD_HHMMSS/summary.csv
        results_history/YYYYMMDD_HHMMSS/event_study_table.csv
     (main.py also updates summary.csv and outputs/ in place, as usual.)
  4. Appends one line per run to logs/run_history.csv (a quick overview).
  5. Deletes logs and archived results older than KEEP_DAYS days.
  6. Exits with main.py's exit code, so Task Scheduler's "Last Run Result"
     shows 0x0 for success and 0x1 if the model refused to report
     (e.g. a failed tie-out check).

Run it by hand to test:
    .\\.venv\\Scripts\\python.exe scheduled_run.py
"""

import csv
import os
import shutil
import subprocess
import sys
import time
from datetime import datetime, timedelta

PROJECT_DIR = os.path.dirname(os.path.abspath(__file__))
LOG_DIR = os.path.join(PROJECT_DIR, "logs")
RESULTS_DIR = os.path.join(PROJECT_DIR, "results_history")
HISTORY_FILE = os.path.join(LOG_DIR, "run_history.csv")

def _python_for_model():
    """The Python that runs main.py: the same environment that started this
    script (the project's .venv when launched by Task Scheduler). If this
    script was started with pythonw.exe (the no-window version), use the
    python.exe next to it so main.py's printed output can be captured."""
    folder, name = os.path.split(sys.executable)
    if name.lower() == "pythonw.exe":
        candidate = os.path.join(folder, "python.exe")
        if os.path.exists(candidate):
            return candidate
    return sys.executable


VENV_PYTHON = _python_for_model()
KEEP_DAYS = 90            # how long to keep old logs and archived results
TIMEOUT_SECONDS = 20 * 60  # stop the model if it hangs for 20 minutes

HISTORY_COLUMNS = ["run_started", "run_finished", "seconds", "exit_code", "status",
                   "tieouts_passed", "spacex_status", "spacex_market_cap_b",
                   "sp500_level", "new_index_pe", "combined_weight", "log_file"]


def read_summary_value(summary_path, metric):
    """Return (value, data_type) for one metric in summary.csv, or ("", "")."""
    with open(summary_path, newline="", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            if row["Metric"] == metric:
                return row["Value"], row["Data type"]
    return "", ""


def prune_old_files(now):
    """Delete logs and archived result folders older than KEEP_DAYS."""
    cutoff = (now - timedelta(days=KEEP_DAYS)).timestamp()
    for name in os.listdir(LOG_DIR):
        path = os.path.join(LOG_DIR, name)
        if name.startswith("run_") and name.endswith(".log") and os.path.getmtime(path) < cutoff:
            os.remove(path)
    for name in os.listdir(RESULTS_DIR):
        path = os.path.join(RESULTS_DIR, name)
        if os.path.isdir(path) and os.path.getmtime(path) < cutoff:
            shutil.rmtree(path)


def main():
    os.makedirs(LOG_DIR, exist_ok=True)
    os.makedirs(RESULTS_DIR, exist_ok=True)
    started = datetime.now().astimezone()
    stamp = started.strftime("%Y%m%d_%H%M%S")
    log_path = os.path.join(LOG_DIR, f"run_{stamp}.log")

    # Run the model as a separate process and capture everything it prints.
    env = dict(os.environ, PYTHONIOENCODING="utf-8")
    t0 = time.time()
    try:
        proc = subprocess.run(
            [VENV_PYTHON, "main.py"], cwd=PROJECT_DIR, env=env,
            capture_output=True, text=True, encoding="utf-8", errors="replace",
            timeout=TIMEOUT_SECONDS,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),  # no pop-up window
        )
        exit_code, stdout, stderr = proc.returncode, proc.stdout, proc.stderr
    except Exception as error:  # e.g. timeout, or python.exe missing
        exit_code, stdout, stderr = 1, "", f"Could not run main.py: {type(error).__name__}: {error}"
    finished = datetime.now().astimezone()
    seconds = round(time.time() - t0, 1)

    tieouts = stdout.count("  TIE  ")
    status = "SUCCESS" if exit_code == 0 and tieouts == 3 else "FAILED"
    if status == "FAILED" and exit_code == 0:
        exit_code = 1  # never report success unless all three tie-outs printed TIE

    # ---- 1. Timestamped execution log ----
    with open(log_path, "w", encoding="utf-8") as log:
        log.write("S&P 500 Inclusion Model - scheduled run\n")
        log.write(f"Started:   {started:%Y-%m-%d %H:%M:%S %Z}\n")
        log.write(f"Finished:  {finished:%Y-%m-%d %H:%M:%S %Z}  ({seconds} s)\n")
        # Paths are written relative to the project folder so logs contain no
        # personal folder names and stay meaningful on any computer.
        python_shown = os.path.relpath(VENV_PYTHON, PROJECT_DIR) if VENV_PYTHON.startswith(PROJECT_DIR) \
            else os.path.basename(VENV_PYTHON) + " (outside project)"
        log.write(f"Command:   {python_shown} main.py\n")
        log.write("Directory: <project folder>\n")
        log.write(f"Exit code: {exit_code}   Tie-outs passed: {tieouts} of 3   Status: {status}\n")
        log.write("=" * 78 + "\nOUTPUT\n" + "=" * 78 + "\n")
        log.write(stdout)
        if stderr.strip():
            log.write("\n" + "=" * 78 + "\nERRORS / WARNINGS (stderr)\n" + "=" * 78 + "\n")
            log.write(stderr)

    # ---- 2. Archive the day's results (only if the model reported them) ----
    row = {c: "" for c in HISTORY_COLUMNS}
    row.update(run_started=f"{started:%Y-%m-%d %H:%M:%S %Z}",
               run_finished=f"{finished:%Y-%m-%d %H:%M:%S %Z}", seconds=seconds,
               exit_code=exit_code, status=status, tieouts_passed=f"{tieouts}/3",
               log_file=os.path.relpath(log_path, PROJECT_DIR))
    summary_path = os.path.join(PROJECT_DIR, "summary.csv")
    if status == "SUCCESS" and os.path.exists(summary_path):
        archive = os.path.join(RESULTS_DIR, stamp)
        os.makedirs(archive, exist_ok=True)
        shutil.copy2(summary_path, archive)
        event_table = os.path.join(PROJECT_DIR, "outputs", "event_study_table.csv")
        if os.path.exists(event_table):
            shutil.copy2(event_table, archive)
        spx, spx_type = read_summary_value(summary_path, "SpaceX valuation USED in model")
        row.update(
            spacex_status=spx_type,
            spacex_market_cap_b=spx,
            sp500_level=read_summary_value(summary_path, "Current S&P 500 level (not used in model)")[0],
            new_index_pe=read_summary_value(summary_path, "New index P/E")[0],
            combined_weight=read_summary_value(summary_path, "Combined weight (3 companies)")[0],
        )

    # ---- 3. One-line run history ----
    new_file = not os.path.exists(HISTORY_FILE)
    with open(HISTORY_FILE, "a", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=HISTORY_COLUMNS)
        if new_file:
            writer.writeheader()
        writer.writerow(row)

    prune_old_files(started)
    return exit_code


if __name__ == "__main__":
    sys.exit(main())
