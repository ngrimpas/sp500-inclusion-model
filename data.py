"""
data.py - Live market data, fetched with yfinance every time the model runs.

Three things are fetched:
  1. SpaceX market capitalization (ticker SPCX)        -> used in the model
  2. Current S&P 500 level (ticker ^GSPC)               -> DISPLAY ONLY
  3. Historical TSLA and ^GSPC prices                    -> event study

Every fetch is wrapped in try/except. Each result is returned as a small
dictionary that records:
  - value      : the number (or price table) itself, or None if unavailable
  - status     : "LIVE", "CACHED", "BUNDLED", "FALLBACK", or "UNAVAILABLE"
  - source     : where the number came from, in plain English
  - timestamp  : when it was fetched (or when the cache was created)
  - note       : any extra explanation (e.g. the error message)

Rules this file follows:
  * A fallback value is NEVER labeled "LIVE".
  * Historical prices are NEVER made up. If they cannot be downloaded, we use,
    in order:
      1. cache/          - this computer's copy from its last good download (CACHED)
      2. fallback_data/  - a genuine download bundled with the project (BUNDLED)
    Both are labeled with their original download time. If neither is
    available, the event study is skipped.

Set the environment variable SIMULATE_FEED_FAILURE=1 (or run
`python main.py --simulate-failure`) to force every live fetch to fail, so you
can see the fallback behaviour.
"""

import hashlib
import json
import os
from datetime import datetime

import pandas as pd
import yfinance as yf

import inputs

# Folder where we keep a copy of real downloaded historical prices.
CACHE_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "cache")
PRICE_CACHE_FILE = os.path.join(CACHE_DIR, "event_study_prices.csv")
PRICE_CACHE_META = os.path.join(CACHE_DIR, "event_study_prices_meta.json")

# Permanent, bundled copy of genuine downloaded prices. Unlike cache/, this
# folder is part of the submission, so a fresh copy of the project can still
# run the event study with no internet connection. It is never overwritten.
BUNDLED_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "fallback_data")
BUNDLED_META = os.path.join(BUNDLED_DIR, "tsla_gspc_prices_meta.json")


def _now():
    """Current local time as a readable string, including the time zone."""
    return datetime.now().astimezone().strftime("%Y-%m-%d %H:%M:%S %Z")


def _check_simulated_failure(simulate_failure=False):
    """Raise an error on purpose if the user asked to simulate a feed outage
    (either with the argument, used by the dashboard, or the environment
    variable, used by `python main.py --simulate-failure`)."""
    if simulate_failure or os.environ.get("SIMULATE_FEED_FAILURE") == "1":
        raise ConnectionError("Simulated data-feed failure (SIMULATE_FEED_FAILURE=1)")


# ---------------------------------------------------------------------------
# 1. SpaceX market cap
# ---------------------------------------------------------------------------
def fetch_spacex_market_cap(simulate_failure=False):
    """Return SpaceX market cap in BILLIONS of dollars, with its source."""
    try:
        _check_simulated_failure(simulate_failure)
        ticker = yf.Ticker("SPCX")
        info = ticker.info
        market_cap = info.get("marketCap")

        # Sanity checks: must be a positive number, and the ticker must really
        # be SpaceX (protects against a ticker being reassigned).
        name = (info.get("longName") or info.get("shortName") or "")
        if market_cap is None or market_cap <= 0:
            raise ValueError("yfinance returned no market cap for SPCX")
        if "space" not in name.lower():
            raise ValueError(f"SPCX resolved to unexpected company: {name!r}")

        return {
            "value": market_cap / 1e9,  # dollars -> billions
            "status": "LIVE",
            "source": f"Yahoo Finance via yfinance, ticker SPCX ({name})",
            "timestamp": _now(),
            "note": f"Share price ${info.get('regularMarketPrice')}",
        }
    except Exception as error:
        return {
            "value": inputs.SPACEX_FALLBACK_VALUATION_B,
            "status": "FALLBACK",
            "source": "inputs.py SPACEX_FALLBACK_VALUATION_B "
                      "(instructor-provided assumption, NOT live data)",
            "timestamp": _now(),
            "note": f"Live fetch failed: {type(error).__name__}: {error}",
        }


# ---------------------------------------------------------------------------
# 2. Current S&P 500 level (display only - NOT used in any calculation)
# ---------------------------------------------------------------------------
def fetch_current_sp500_level(simulate_failure=False):
    """Return the latest S&P 500 level for display. No fallback number is
    substituted, because showing the June base level as 'current' would be
    misleading."""
    try:
        _check_simulated_failure(simulate_failure)
        history = yf.Ticker("^GSPC").history(period="5d")
        if history.empty:
            raise ValueError("yfinance returned no ^GSPC prices")
        last_close = float(history["Close"].iloc[-1])
        last_date = history.index[-1].strftime("%Y-%m-%d")
        return {
            "value": last_close,
            "status": "LIVE",
            "source": "Yahoo Finance via yfinance, ticker ^GSPC",
            "timestamp": _now(),
            "note": f"Latest price for trading date {last_date} "
                    "(may be intraday if the market is open)",
        }
    except Exception as error:
        return {
            "value": None,
            "status": "UNAVAILABLE",
            "source": "Yahoo Finance via yfinance, ticker ^GSPC",
            "timestamp": _now(),
            "note": f"Live fetch failed: {type(error).__name__}: {error}",
        }


# ---------------------------------------------------------------------------
# 3. Historical prices for the Tesla event study
# ---------------------------------------------------------------------------
def fetch_event_study_prices(simulate_failure=False):
    """Download daily adjusted closing prices for TSLA and ^GSPC covering the
    announcement through ~12 months after inclusion.

    Both tickers come from ONE download call with the same settings
    (auto_adjust=True, so prices are adjusted for Tesla's 2020 and 2022 stock
    splits). That keeps the two series consistent with each other.
    """
    start = "2020-11-01"   # a little before the Nov 16, 2020 announcement
    end = "2022-01-31"     # a little after Dec 21, 2021 (+12 months)

    try:
        _check_simulated_failure(simulate_failure)
        raw = yf.download(["TSLA", "^GSPC"], start=start, end=end,
                          auto_adjust=True, progress=False)
        prices = raw["Close"][["TSLA", "^GSPC"]].dropna()
        if prices.empty or len(prices) < 250:
            raise ValueError(f"Only {len(prices)} rows of price data returned")

        timestamp = _now()
        # Save a copy of these REAL prices so a later run can still work offline.
        os.makedirs(CACHE_DIR, exist_ok=True)
        prices.to_csv(PRICE_CACHE_FILE)
        with open(PRICE_CACHE_META, "w") as f:
            json.dump({"downloaded_at": timestamp,
                       "source": "Yahoo Finance via yfinance (auto_adjust=True)"}, f)

        return {
            "value": prices,
            "status": "LIVE",
            "source": "Yahoo Finance via yfinance, TSLA and ^GSPC "
                      "daily adjusted closes (auto_adjust=True)",
            "timestamp": timestamp,
            "note": f"{len(prices)} trading days, {start} to {end}",
        }
    except Exception as error:
        failure = f"Live fetch failed: {type(error).__name__}: {error}"

        # Fallback 1: the local cache written by this computer's last good run.
        if os.path.exists(PRICE_CACHE_FILE) and os.path.exists(PRICE_CACHE_META):
            prices = pd.read_csv(PRICE_CACHE_FILE, index_col=0, parse_dates=True)
            with open(PRICE_CACHE_META) as f:
                meta = json.load(f)
            return {
                "value": prices,
                "status": "CACHED",
                "source": f"Local cache of {meta['source']} "
                          f"(downloaded {meta['downloaded_at']}), NOT a fresh download",
                "timestamp": meta["downloaded_at"],
                "note": failure,
            }

        # Fallback 2: the bundled CSV shipped with the project (real prices).
        try:
            prices, meta = load_bundled_prices()
            return {
                "value": prices,
                "status": "BUNDLED",
                "source": f"Bundled file fallback_data/{meta['file']}: {meta['source']} "
                          f"(downloaded {meta['downloaded_at']}), NOT a fresh download",
                "timestamp": meta["downloaded_at"],
                "note": f"{failure} | no local cache; used bundled prices "
                        f"{meta['first_date']} to {meta['last_date']} "
                        f"({meta['trading_days']} trading days, SHA-256 verified)",
            }
        except Exception as bundle_error:
            failure += f" | bundled fallback unusable: {bundle_error}"

        # Nothing real is available: do NOT invent prices.
        return {
            "value": None,
            "status": "UNAVAILABLE",
            "source": "Yahoo Finance via yfinance",
            "timestamp": _now(),
            "note": failure + " | event study will be skipped",
        }


def load_bundled_prices():
    """Load the bundled historical CSV and check it has not been altered.

    The SHA-256 fingerprint of the file was recorded in the metadata JSON when
    the file was bundled. If even one character of the CSV changes, the
    fingerprint will not match and we refuse to use the file.
    """
    with open(BUNDLED_META) as f:
        meta = json.load(f)
    csv_path = os.path.join(BUNDLED_DIR, meta["file"])
    with open(csv_path, "rb") as f:
        actual_hash = hashlib.sha256(f.read()).hexdigest()
    if actual_hash != meta["sha256"]:
        raise ValueError("bundled CSV fingerprint does not match its metadata "
                         "(file was modified)")
    prices = pd.read_csv(csv_path, index_col=0, parse_dates=True)
    return prices, meta
