"""
inputs.py - Manual (hard-coded) inputs for the S&P 500 inclusion model.

Every number in sections 1-3 is the ORIGINAL ASSIGNMENT VALUE, typed in
exactly as given. Nothing has been changed or "updated".

How to read the source comments:
  * "Source date" is filled in ONLY when the assignment states one.
    If no date was given, it says "not provided" - no date is guessed.
  * "Verified" says whether THIS MODEL independently checked the number
    against a live data source.

The ONLY independently verified valuation in the model is SpaceX's market
cap, which data.py fetches live from Yahoo Finance (ticker SPCX) on every run
and timestamps. Everything below is an assignment value.

All dollar amounts are in BILLIONS of US dollars unless stated otherwise.
"""

# Source labels used in the printed summary and summary.csv
DAMODARAN_SOURCE = ("Assignment value, cited as Damodaran snapshot "
                    "(source date 2026-06-15; not independently verified by this model)")
INSTRUCTOR_SOURCE = ("Instructor-provided assignment value "
                     "(source date not provided; not independently verified)")

# ---------------------------------------------------------------------------
# 1. Index-level inputs
# ---------------------------------------------------------------------------

# Source: assignment, citing Damodaran snapshot. Source date: June 15, 2026.
# Verified: no (taken as given).
BASE_INDEX_LEVEL = 7554.29

# Source: assignment, citing Damodaran snapshot. Source date: June 15, 2026.
# Verified: no (taken as given). Units: billions of dollars, float-adjusted.
AGGREGATE_MARKET_CAP_B = 63498.44

# Source: INSTRUCTOR-PROVIDED ASSUMPTION. Source date: not provided.
# Verified: no. 2025 aggregate dividends paid by S&P 500 constituents ($B).
AGGREGATE_DIVIDENDS_2025_B = 664.90

# Source: INSTRUCTOR-PROVIDED ASSUMPTION. Source date: not provided.
# Verified: no. Trailing P/E used to back out aggregate index earnings
# (earnings = market cap / P/E).
ASSUMED_TRAILING_PE = 24

# ---------------------------------------------------------------------------
# 2. Companies removed to make room (small caps that leave the index)
# ---------------------------------------------------------------------------

# Source: INSTRUCTOR-PROVIDED ASSUMPTION. Source date: not provided.
# Verified: no. Market cap of EACH removed company ($B).
REMOVED_COMPANY_CAP_B = 1.0

# Source: INSTRUCTOR-PROVIDED ASSUMPTION. Three companies leave so three can join.
NUMBER_OF_COMPANIES_REMOVED = 3

# ---------------------------------------------------------------------------
# 3. Companies added
# ---------------------------------------------------------------------------

# Source: INSTRUCTOR-PROVIDED ASSUMPTION. Source date: not provided.
# Verified: no. Private company, so there is no market price to check against.
OPENAI_VALUATION_B = 852.0

# Source: INSTRUCTOR-PROVIDED ASSUMPTION. Source date: not provided.
# Verified: no. Private company, so there is no market price to check against.
ANTHROPIC_VALUATION_B = 965.0

# Source: INSTRUCTOR-PROVIDED ASSUMPTION. Source date: not provided.
# Verified: no. Used ONLY if the live SpaceX market cap (ticker SPCX via
# yfinance) cannot be fetched. When the live fetch works, the LIVE value is
# used instead and this number is shown only for comparison. See data.py.
SPACEX_FALLBACK_VALUATION_B = 1870.0

# Source: INSTRUCTOR-PROVIDED ASSUMPTION. Source date: not provided.
# Verified: no. Fraction of shares counted by the index (1.0 = 100% free
# float). Real S&P float adjustments would usually be lower for
# founder/insider-heavy companies.
FREE_FLOAT = {
    "SpaceX": 1.00,
    "OpenAI": 1.00,
    "Anthropic": 1.00,
}

# Source: INSTRUCTOR-PROVIDED ASSUMPTION. Source date: not provided.
# Verified: no. Annual net income in $B (negative numbers are losses).
NET_INCOME_B = {
    "SpaceX": 0.0,
    "OpenAI": -15.0,
    "Anthropic": -8.0,
}


def default_assumptions():
    """Return the original assignment values above as one dictionary.

    The model (mechanics.py) and the dashboard both start from this. The
    dashboard lets users change a COPY of these values; the constants above
    are never modified.
    """
    return {
        "base_index_level": BASE_INDEX_LEVEL,
        "aggregate_market_cap_b": AGGREGATE_MARKET_CAP_B,
        "aggregate_dividends_2025_b": AGGREGATE_DIVIDENDS_2025_B,
        "assumed_trailing_pe": ASSUMED_TRAILING_PE,
        "removed_company_cap_b": REMOVED_COMPANY_CAP_B,
        "number_of_companies_removed": NUMBER_OF_COMPANIES_REMOVED,
        "openai_valuation_b": OPENAI_VALUATION_B,
        "anthropic_valuation_b": ANTHROPIC_VALUATION_B,
        "free_float": dict(FREE_FLOAT),
        "net_income_b": dict(NET_INCOME_B),
    }


# ---------------------------------------------------------------------------
# 4. Tie-out targets (expected answers the model must reproduce)
# ---------------------------------------------------------------------------

# Source: assignment answer key (INSTRUCTOR-PROVIDED).
EXPECTED_INDEX_UNITS = 0.1190
INDEX_UNITS_TOLERANCE = 0.001

# Source: assignment answer key (INSTRUCTOR-PROVIDED). Index points.
EXPECTED_INDEX_DIVIDEND = 79.12
INDEX_DIVIDEND_TOLERANCE = 0.1

# ---------------------------------------------------------------------------
# 5. Event-study settings (Tesla's 2020 S&P 500 inclusion)
# ---------------------------------------------------------------------------

# S&P Dow Jones Indices announced Tesla's addition AFTER the market close on
# Monday, November 16, 2020. The Nov 16 close is therefore the last
# "pre-announcement" price and is used as the base (return = 0%).
TESLA_ANNOUNCEMENT_DATE = "2020-11-16"

# Tesla was added effective prior to the open on Monday, December 21, 2020
# (index funds bought at the Dec 18 close). Dec 21 is the first trading day
# Tesla was an index member, so we treat it as the "inclusion" date.
TESLA_INCLUSION_DATE = "2020-12-21"

# Months after inclusion at which we measure returns. 0 = inclusion date.
EVENT_HORIZONS_MONTHS = [0, 1, 3, 6, 12]

# NOTE ON AIV: Apartment Investment & Management (AIV) was the stock removed
# from the S&P 500 to make room for Tesla, but we deliberately do NOT use it
# as a comparison. Aimco completed a spinoff separating AIV from Apartment
# Income REIT (AIR) on Dec 15, 2020, immediately before the index change.
# A spinoff mechanically changes the share price by the value of the business
# that was split off, so AIV's price move around the event reflects the
# corporate action, not the market's reaction to the index change. Using it
# would distort the comparison.
