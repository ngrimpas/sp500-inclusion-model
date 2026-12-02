"""
report.py - Build the results table saved to summary.csv.

Used by BOTH main.py (command line) and dashboard.py (Streamlit), so the
downloadable CSV and summary.csv always have the same structure.

Every row records:
  Section, Metric, Value, Unit,
  Data type  - LIVE, HISTORICAL, MANUAL, FALLBACK, USER-ADJUSTED, CALCULATED,
               or UNAVAILABLE
  Source     - where the number came from (with dates/timestamps)
"""

import pandas as pd

import inputs

CALC = "Calculated"
COLUMNS = ["Section", "Metric", "Value", "Unit", "Data type", "Source"]


def _assumption_row(metric, value, default, unit, source_label):
    """A row for a manual input. If the user changed it in the dashboard,
    say so and show the original assignment value."""
    if value == default:
        return ("Inputs", metric, value, unit, "MANUAL", source_label)
    return ("Inputs", metric, value, unit, "USER-ADJUSTED",
            f"User-adjusted in dashboard (original assignment value: {default:g})")


def _feed_type(feed, historical=False):
    """Map a data.py status to the Data type column."""
    status = feed["status"]
    if status == "LIVE":
        return "HISTORICAL" if historical else "LIVE"
    if status in ("CACHED", "BUNDLED"):
        return f"HISTORICAL ({status})"
    return status  # FALLBACK or UNAVAILABLE


def build_summary_table(results, assumptions, spacex, sp500_now, history,
                        event_table, spacex_source_override=None):
    """Return a DataFrame with every input, result, and its source.

    spacex_source_override: optional (data_type, source) used when the
    dashboard user typed in a SpaceX value instead of using the live feed.
    """
    d = inputs.default_assumptions()
    a = assumptions
    D, I = inputs.DAMODARAN_SOURCE, inputs.INSTRUCTOR_SOURCE

    if spacex_source_override:
        spx_type, spx_src = spacex_source_override
    else:
        spx_type = spacex["status"]
        spx_src = f"{spacex['source']} @ {spacex['timestamp']}"

    rows = [
        _assumption_row("Base index level", a["base_index_level"], d["base_index_level"], "index points", D),
        _assumption_row("Aggregate float-adjusted market cap", a["aggregate_market_cap_b"], d["aggregate_market_cap_b"], "$B", D),
        _assumption_row("2025 aggregate dividends", a["aggregate_dividends_2025_b"], d["aggregate_dividends_2025_b"], "$B", I),
        _assumption_row("Assumed trailing P/E", a["assumed_trailing_pe"], d["assumed_trailing_pe"], "x", I),
        ("Inputs", "SpaceX valuation USED in model", results["valuations"]["SpaceX"], "$B", spx_type, spx_src),
        ("Inputs", "SpaceX fallback (assignment, used if live fails)",
         inputs.SPACEX_FALLBACK_VALUATION_B, "$B", "MANUAL", I),
        _assumption_row("OpenAI valuation", a["openai_valuation_b"], d["openai_valuation_b"], "$B", I),
        _assumption_row("Anthropic valuation", a["anthropic_valuation_b"], d["anthropic_valuation_b"], "$B", I),
    ]
    for company in ["SpaceX", "OpenAI", "Anthropic"]:
        rows.append(_assumption_row(f"Free float: {company}", a["free_float"][company],
                                    d["free_float"][company], "fraction", I))
    for company in ["SpaceX", "OpenAI", "Anthropic"]:
        rows.append(_assumption_row(f"Net income: {company}", a["net_income_b"][company],
                                    d["net_income_b"][company], "$B", I))
    rows += [
        _assumption_row("Number of companies removed", a["number_of_companies_removed"],
                        d["number_of_companies_removed"], "count", I),
        _assumption_row("Market cap of each removed company", a["removed_company_cap_b"],
                        d["removed_company_cap_b"], "$B", I),
        ("Display only", "Current S&P 500 level (not used in model)",
         sp500_now["value"] if sp500_now["value"] is not None else "UNAVAILABLE",
         "index points", sp500_now["status"], f"{sp500_now['source']} @ {sp500_now['timestamp']}"),
    ]

    calc = [
        ("Index units (before)", results["index_units"], "points per $B", "base level / aggregate cap"),
        ("Index dividend", results["index_dividend"], "index points", "2025 dividends x index units"),
        ("Dividend yield", results["dividend_yield"], "fraction", "index dividend / base level"),
    ]
    for company in ["SpaceX", "OpenAI", "Anthropic"]:
        calc.append((f"Float-adjusted cap added: {company}", results["float_caps"][company],
                     "$B", "valuation x free float"))
    calc += [
        ("Total capitalization added", results["cap_added"], "$B", "sum of float caps"),
        ("Capitalization removed", results["cap_removed"], "$B", "number removed x cap each"),
        ("New aggregate market cap", results["new_aggregate_cap"], "$B", "original + added - removed"),
        ("New index units", results["new_index_units"], "points per $B", "base level / new aggregate cap"),
        ("Index level before swap", results["index_level_before"], "index points", "old units x old cap"),
        ("Index level after swap", results["index_level_after"], "index points", "new units x new cap"),
    ]
    for company in ["SpaceX", "OpenAI", "Anthropic"]:
        calc.append((f"Index weight: {company}", results["weights"][company], "fraction",
                     "float cap / new aggregate cap"))
    calc += [
        ("Combined weight (3 companies)", results["combined_weight"], "fraction", "sum of weights"),
        ("Base earnings", results["base_earnings"], "$B", "aggregate cap / assumed P/E"),
        ("Net income added (3 companies)", sum(a["net_income_b"].values()), "$B", "sum of net incomes"),
        ("New earnings", results["new_earnings"], "$B", "base earnings + net incomes"),
        ("Original index P/E", results["original_pe"], "x", "aggregate cap / base earnings"),
        ("New index P/E", results["new_index_pe"], "x", "new aggregate cap / new earnings"),
    ]
    for metric, value, unit, formula in calc:
        rows.append(("Mechanics", metric, value, unit, "CALCULATED", f"{CALC}: {formula}"))

    if event_table is not None:
        es_type = _feed_type(history, historical=True)
        es_src = f"{CALC} from {history['source']} @ {history['timestamp']}"
        for _, r in event_table.iterrows():
            tag = f"{r['Horizon']} ({r['Trading date used']})"
            rows.append(("Event study", f"TSLA cumulative return, {tag}", r["TSLA cumulative return"], "fraction", es_type, es_src))
            rows.append(("Event study", f"S&P 500 cumulative return, {tag}", r["S&P 500 cumulative return"], "fraction", es_type, es_src))
            rows.append(("Event study", f"Abnormal return, {tag}", r["Abnormal return"], "fraction", es_type, es_src))
    else:
        rows.append(("Event study", "Event study", "SKIPPED", "", "UNAVAILABLE",
                     f"No price data: {history['note']}"))

    return pd.DataFrame(rows, columns=COLUMNS)
