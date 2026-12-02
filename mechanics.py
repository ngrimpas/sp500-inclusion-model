"""
mechanics.py - S&P 500 index-divisor ("index units") mechanics.

Key idea: the S&P 500 is a cap-weighted index.

    index level = index units x aggregate market cap

where "index units" (the inverse of the S&P divisor) converts dollars of
market cap into index points. When companies are added or removed, S&P
re-scales the units so the index level does NOT jump on the change date -
only real price moves should change the index.

This is the ONLY place the model's formulas live. main.py and the Streamlit
dashboard both call calculate_mechanics().
"""

import inputs


def calculate_mechanics(spacex_valuation_b, assumptions=None):
    """Run every index calculation and return the results in a dictionary.

    spacex_valuation_b : SpaceX market cap in billions (live or fallback).
    assumptions        : optional dictionary shaped like
                         inputs.default_assumptions(). If omitted, the
                         original assignment values are used.
    """
    a = assumptions if assumptions is not None else inputs.default_assumptions()
    results = {}

    # --- Step 1: index units before the change --------------------------------
    # index points per billion dollars of market cap
    index_units = a["base_index_level"] / a["aggregate_market_cap_b"]
    results["index_units"] = index_units

    # Index dividend (in index points) = aggregate dividends x index units.
    results["index_dividend"] = a["aggregate_dividends_2025_b"] * index_units
    results["dividend_yield"] = results["index_dividend"] / a["base_index_level"]

    # --- Step 2: market cap added (valuation x free float) --------------------
    valuations = {
        "SpaceX": spacex_valuation_b,
        "OpenAI": a["openai_valuation_b"],
        "Anthropic": a["anthropic_valuation_b"],
    }
    float_caps = {}
    for company, valuation in valuations.items():
        float_caps[company] = valuation * a["free_float"][company]
    results["valuations"] = valuations
    results["float_caps"] = float_caps

    cap_added = sum(float_caps.values())
    results["cap_added"] = cap_added

    # --- Step 3: market cap removed (3 small caps x $1B each) -----------------
    cap_removed = a["removed_company_cap_b"] * a["number_of_companies_removed"]
    results["cap_removed"] = cap_removed

    # --- Step 4: new aggregate market cap -------------------------------------
    new_aggregate_cap = a["aggregate_market_cap_b"] + cap_added - cap_removed
    results["new_aggregate_cap"] = new_aggregate_cap

    # --- Step 5: new index units, re-scaled so the level is unchanged ---------
    new_index_units = a["base_index_level"] / new_aggregate_cap
    results["new_index_units"] = new_index_units

    # Index level BEFORE the swap (old units x old cap) and AFTER (new x new).
    results["index_level_before"] = index_units * a["aggregate_market_cap_b"]
    results["index_level_after"] = new_index_units * new_aggregate_cap

    # --- Step 6: index weights -------------------------------------------------
    weights = {}
    for company, cap in float_caps.items():
        weights[company] = cap / new_aggregate_cap
    results["weights"] = weights
    results["combined_weight"] = sum(weights.values())

    # --- Step 7: earnings and P/E ---------------------------------------------
    # Back out aggregate earnings from the assumed trailing P/E.
    base_earnings = a["aggregate_market_cap_b"] / a["assumed_trailing_pe"]
    new_earnings = base_earnings + sum(a["net_income_b"].values())
    results["base_earnings"] = base_earnings
    results["new_earnings"] = new_earnings
    results["original_pe"] = a["aggregate_market_cap_b"] / base_earnings
    # A P/E is not meaningful when earnings are zero or negative, so report
    # "not a number" (NaN) instead of a misleading negative ratio.
    if new_earnings > 0:
        results["new_index_pe"] = new_aggregate_cap / new_earnings
    else:
        results["new_index_pe"] = float("nan")

    return results
