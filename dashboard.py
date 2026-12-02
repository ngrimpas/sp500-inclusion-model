"""
dashboard.py - Streamlit dashboard for the S&P 500 inclusion model.

Launch (from the project folder):
    .\\.venv\\Scripts\\python.exe -m streamlit run dashboard.py

This file contains NO financial formulas. It only:
  * collects assumptions from the sidebar (defaults = original assignment values)
  * calls the existing model: data.py, mechanics.py, tieout.py, eventstudy.py,
    and report.py
  * displays the results
"""

from datetime import datetime

import altair as alt
import matplotlib.pyplot as plt
import pandas as pd
import streamlit as st

import data
import eventstudy
import inputs
import report
from mechanics import calculate_mechanics
from tieout import evaluate_tieout_checks

st.set_page_config(
    page_title="S&P 500 Inclusion Model",
    page_icon=":bar_chart:",
    layout="wide",
)

# ---------------------------------------------------------------------------
# Colours. Each company keeps the same colour in every chart.
# (First three slots of a colour-blind-safe categorical palette.)
# ---------------------------------------------------------------------------
COMPANY_COLORS = {"SpaceX": "#257de0", "OpenAI": "#f47230", "Anthropic": "#00b894"}
REST_COLOR = "#d5d8dc"
COMPANIES = ["SpaceX", "OpenAI", "Anthropic"]

# Data-type labels. Every badge shows a TEXT label, so meaning never depends
# on colour alone.
BADGE_STYLES = {
    "LIVE": ("#e6f4ea", "#006c10"),
    "HISTORICAL": ("#e8f1fc", "#1757ac"),
    "MANUAL": ("#eeeeee", "#444444"),
    "USER-ADJUSTED": ("#efebfc", "#4b32b8"),
    "FALLBACK": ("#fff4dc", "#8a5a00"),
    "UNAVAILABLE": ("#fdeaea", "#a12626"),
    "CALCULATED": ("#f1f3f5", "#3c4650"),
}
BADGE_MEANINGS = {
    "LIVE": "Fetched from Yahoo Finance during this session",
    "HISTORICAL": "Real past prices (live download, or a saved genuine copy)",
    "MANUAL": "Original assignment value, typed in by hand",
    "USER-ADJUSTED": "Changed in the sidebar from the assignment value",
    "FALLBACK": "Assignment value used because the live feed failed",
    "UNAVAILABLE": "No data; nothing substituted",
    "CALCULATED": "Computed by the model from the values above",
}


def badge(kind):
    """Small coloured label, e.g. LIVE or FALLBACK."""
    key = kind.split(" ")[0]
    bg, fg = BADGE_STYLES.get(key, ("#eeeeee", "#333333"))
    return (f"<span style='background:{bg};color:{fg};border:1px solid {fg}33;"
            f"border-radius:4px;padding:1px 6px;font-size:0.72rem;font-weight:600;"
            f"letter-spacing:0.03em;white-space:nowrap'>{kind}</span>")


def money(billions):
    """Format billions with the minus sign before the dollar sign: -$23B."""
    sign = "−" if billions < 0 else ""
    return f"{sign}${abs(billions):,.0f}B"


def small(text):
    return f"<span style='color:#666666;font-size:0.8rem'>{text}</span>"


# ---------------------------------------------------------------------------
# Sidebar defaults = the ORIGINAL assignment values from inputs.py
# ---------------------------------------------------------------------------
D = inputs.default_assumptions()
SPACEX_LIVE = "Live market cap (SPCX)"
SPACEX_MANUAL = "Manual value"
DEFAULTS = {
    "spacex_source": SPACEX_LIVE,
    "spacex_manual_b": float(inputs.SPACEX_FALLBACK_VALUATION_B),
    "openai_b": float(D["openai_valuation_b"]),
    "anthropic_b": float(D["anthropic_valuation_b"]),
    "ff_SpaceX": int(D["free_float"]["SpaceX"] * 100),
    "ff_OpenAI": int(D["free_float"]["OpenAI"] * 100),
    "ff_Anthropic": int(D["free_float"]["Anthropic"] * 100),
    "ni_SpaceX": float(D["net_income_b"]["SpaceX"]),
    "ni_OpenAI": float(D["net_income_b"]["OpenAI"]),
    "ni_Anthropic": float(D["net_income_b"]["Anthropic"]),
    "pe": float(D["assumed_trailing_pe"]),
    "n_removed": int(D["number_of_companies_removed"]),
    "removed_cap_b": float(D["removed_company_cap_b"]),
    "base_level": float(D["base_index_level"]),
    "agg_cap_b": float(D["aggregate_market_cap_b"]),
    "dividends_b": float(D["aggregate_dividends_2025_b"]),
    "simulate_outage": False,
}
for k, v in DEFAULTS.items():
    st.session_state.setdefault(k, v)
st.session_state.setdefault("refresh_token", 0)


def reset_to_defaults():
    for key, value in DEFAULTS.items():
        st.session_state[key] = value


def refresh_market_data():
    # Changing the token makes load_market_data() miss its cache and refetch.
    st.session_state["refresh_token"] += 1


@st.cache_data(ttl=3600, show_spinner="Fetching market data from Yahoo Finance...")
def load_market_data(simulate_failure, refresh_token):
    """Fetch all three feeds (cached for 1 hour, or until 'Refresh' is clicked)."""
    return {
        "spacex": data.fetch_spacex_market_cap(simulate_failure),
        "sp500_now": data.fetch_current_sp500_level(simulate_failure),
        "history": data.fetch_event_study_prices(simulate_failure),
    }


# ---------------------------------------------------------------------------
# Sidebar
# ---------------------------------------------------------------------------
with st.sidebar:
    st.header("Assumptions")
    st.caption("Defaults are the professor's original assignment values.")

    st.button("Refresh market data", on_click=refresh_market_data, width="stretch",
              type="primary", key="btn_refresh", icon=":material/refresh:")
    st.button("Reset to defaults", on_click=reset_to_defaults, width="stretch",
              key="btn_reset", icon=":material/restart_alt:")

    st.subheader("Valuations ($B)")
    st.radio("SpaceX valuation", [SPACEX_LIVE, SPACEX_MANUAL], key="spacex_source",
             help="Live uses Yahoo Finance ticker SPCX. If the live feed fails, "
                  "the assignment fallback ($1,870B) is used and labelled FALLBACK.")
    st.number_input("SpaceX manual value", min_value=0.0, step=10.0, key="spacex_manual_b",
                    disabled=st.session_state["spacex_source"] == SPACEX_LIVE)
    st.number_input("OpenAI valuation", min_value=0.0, step=10.0, key="openai_b")
    st.number_input("Anthropic valuation", min_value=0.0, step=10.0, key="anthropic_b")

    st.subheader("Free float (%)")
    for c in COMPANIES:
        st.slider(c, 0, 100, key=f"ff_{c}")

    st.subheader("Net income ($B)")
    for c in COMPANIES:
        st.number_input(f"{c} net income", step=1.0, key=f"ni_{c}")

    st.subheader("Index assumptions")
    st.number_input("Assumed trailing P/E (x)", min_value=1.0, step=0.5, key="pe")
    st.number_input("Companies removed", min_value=0, max_value=10, step=1, key="n_removed")
    st.number_input("Market cap of each removed company ($B)", min_value=0.0, step=0.5,
                    key="removed_cap_b")

    with st.expander("Tie-out anchors (Damodaran / assignment)"):
        st.caption("These drive the tie-out checks. Changing them will usually make a "
                   "check fail, and results are then withheld.")
        st.number_input("Base index level", min_value=1.0, step=10.0, key="base_level")
        st.number_input("Aggregate market cap ($B)", min_value=1.0, step=100.0, key="agg_cap_b")
        st.number_input("2025 aggregate dividends ($B)", min_value=0.0, step=5.0, key="dividends_b")

    with st.expander("Testing tools"):
        st.toggle("Simulate data-feed outage", key="simulate_outage",
                  help="Forces every live fetch to fail so you can see the fallback labels.")

ss = st.session_state

# ---------------------------------------------------------------------------
# Data + model (all calculations come from the existing modules)
# ---------------------------------------------------------------------------
feeds = load_market_data(ss["simulate_outage"], ss["refresh_token"])
spacex, sp500_now, history = feeds["spacex"], feeds["sp500_now"], feeds["history"]

assumptions = {
    "base_index_level": ss["base_level"],
    "aggregate_market_cap_b": ss["agg_cap_b"],
    "aggregate_dividends_2025_b": ss["dividends_b"],
    "assumed_trailing_pe": ss["pe"],
    "removed_company_cap_b": ss["removed_cap_b"],
    "number_of_companies_removed": ss["n_removed"],
    "openai_valuation_b": ss["openai_b"],
    "anthropic_valuation_b": ss["anthropic_b"],
    "free_float": {c: ss[f"ff_{c}"] / 100 for c in COMPANIES},
    "net_income_b": {c: ss[f"ni_{c}"] for c in COMPANIES},
}

# Which SpaceX number goes into the model, and how is it labelled?
spacex_override = None
if ss["spacex_source"] == SPACEX_MANUAL:
    spacex_value = ss["spacex_manual_b"]
    if spacex_value == inputs.SPACEX_FALLBACK_VALUATION_B:
        spacex_type = "MANUAL"
        spacex_override = ("MANUAL", inputs.INSTRUCTOR_SOURCE)
    else:
        spacex_type = "USER-ADJUSTED"
        spacex_override = ("USER-ADJUSTED", "User-adjusted in dashboard (original assignment "
                           f"fallback: {inputs.SPACEX_FALLBACK_VALUATION_B:g})")
else:
    spacex_value = spacex["value"]
    spacex_type = spacex["status"]  # LIVE or FALLBACK

results = calculate_mechanics(spacex_value, assumptions)
checks = evaluate_tieout_checks(results)
all_passed = all(c["passed"] for c in checks)

# ---------------------------------------------------------------------------
# Header
# ---------------------------------------------------------------------------
st.title("S&P 500 Inclusion Model — SpaceX, OpenAI & Anthropic")
st.markdown(
    small("Models adding SpaceX, OpenAI and Anthropic to the S&P 500 (removing three "
          "$1B small caps), and compares with Tesla's 2020 inclusion. "
          f"Page generated {datetime.now().astimezone():%Y-%m-%d %H:%M:%S %Z}."),
    unsafe_allow_html=True,
)
st.markdown("**Data labels:** " + " &nbsp; ".join(
    f"{badge(k)} {small(v)}" for k, v in BADGE_MEANINGS.items()), unsafe_allow_html=True)

if spacex_type == "FALLBACK" or sp500_now["status"] != "LIVE" or history["status"] != "LIVE":
    st.warning("One or more live data feeds failed. Affected values are labelled "
               "FALLBACK, HISTORICAL (CACHED/BUNDLED) or UNAVAILABLE below.")

# ---------------------------------------------------------------------------
# Verification (tie-out checks) - shown first and always visible
# ---------------------------------------------------------------------------
st.subheader("Verification: tie-out checks")
cols = st.columns(3)
for col, check in zip(cols, checks):
    with col.container(border=True):
        status = "TIE ✓" if check["passed"] else "FAIL ✗"
        color = "#006c10" if check["passed"] else "#a12626"
        st.markdown(f"<div style='font-size:1.4rem;font-weight:700;color:{color}'>{status}</div>"
                    f"<div style='font-weight:600'>{check['check']}</div>"
                    f"{small(check['detail'])}", unsafe_allow_html=True)

if not all_passed:
    st.error("A required tie-out check failed, so model results are withheld. "
             "Use **Reset to defaults** in the sidebar to restore the assignment values.")
    st.stop()

st.success("All three tie-out checks passed. Model results are reported below.")

# ---------------------------------------------------------------------------
# Headline numbers
# ---------------------------------------------------------------------------
st.subheader("Headline results")
k1, k2, k3, k4, k5 = st.columns(5)

with k1.container(border=True):
    lvl = sp500_now["value"]
    st.metric("Current S&P 500 level", f"{lvl:,.2f}" if lvl is not None else "Unavailable")
    st.markdown(f"{badge(sp500_now['status'])} {small('Display only; not used in the model')}",
                unsafe_allow_html=True)
with k2.container(border=True):
    st.metric("SpaceX market cap (used)", f"${spacex_value:,.1f}B")
    st.markdown(f"{badge(spacex_type)} {small('Yahoo Finance SPCX' if spacex_type == 'LIVE' else 'See sources below')}",
                unsafe_allow_html=True)
with k3.container(border=True):
    st.metric("Original P/E", f"{results['original_pe']:.2f}x")
    st.markdown(f"{badge('MANUAL' if ss['pe'] == D['assumed_trailing_pe'] else 'USER-ADJUSTED')} "
                f"{small('Assumed trailing P/E')}", unsafe_allow_html=True)
with k4.container(border=True):
    new_pe = results["new_index_pe"]
    pe_ok = new_pe == new_pe  # False if NaN (earnings not positive)
    st.metric("Projected P/E", f"{new_pe:.2f}x" if pe_ok else "n/m",
              delta=f"{new_pe - results['original_pe']:+.2f}x" if pe_ok else None,
              delta_color="off")
    st.markdown(f"{badge('CALCULATED')} {small('New cap / new earnings')}", unsafe_allow_html=True)
with k5.container(border=True):
    st.metric("Combined index weight", f"{results['combined_weight'] * 100:.2f}%")
    st.markdown(f"{badge('CALCULATED')} {small('SpaceX + OpenAI + Anthropic')}",
                unsafe_allow_html=True)

# ---------------------------------------------------------------------------
# Weights and composition
# ---------------------------------------------------------------------------
st.subheader("Index weights and projected composition")
w = results["weights"]
wcols = st.columns(3)
for col, c in zip(wcols, COMPANIES):
    with col.container(border=True):
        st.metric(f"{c} index weight", f"{w[c] * 100:.2f}%")
        st.markdown(small(f"Float-adjusted cap ${results['float_caps'][c]:,.1f}B of "
                          f"${results['new_aggregate_cap']:,.1f}B"), unsafe_allow_html=True)

left, right = st.columns([3, 2])

with left:
    st.markdown("**Projected S&P 500 composition** "
                + small("(share of new aggregate market cap; hover for values)"),
                unsafe_allow_html=True)
    rest = 1 - results["combined_weight"]
    comp = pd.DataFrame({
        "Segment": COMPANIES + ["Rest of S&P 500"],
        "Weight": [w[c] for c in COMPANIES] + [rest],
        "Order": [0, 1, 2, 3],
    })
    comp["Label"] = comp["Weight"].map(lambda x: f"{x * 100:.2f}%")
    comp["Cap ($B)"] = comp["Weight"] * results["new_aggregate_cap"]
    color_scale = alt.Scale(domain=comp["Segment"].tolist(),
                            range=[COMPANY_COLORS[c] for c in COMPANIES] + [REST_COLOR])
    composition = (
        alt.Chart(comp)
        .mark_bar(height=46, stroke="white", strokeWidth=2)
        .encode(
            x=alt.X("Weight:Q", stack="zero", axis=alt.Axis(format="%", title=None, grid=False),
                    scale=alt.Scale(domain=[0, 1])),
            color=alt.Color("Segment:N", scale=color_scale,
                            legend=alt.Legend(orient="bottom", title=None)),
            order=alt.Order("Order:Q"),
            tooltip=[alt.Tooltip("Segment:N"), alt.Tooltip("Label:N", title="Weight"),
                     alt.Tooltip("Cap ($B):Q", format=",.1f")],
        )
        .properties(height=130)
    )
    st.altair_chart(composition, width="stretch", theme=None)

    wdf = comp[comp["Segment"].isin(COMPANIES)]
    bars = alt.Chart(wdf).encode(
        y=alt.Y("Segment:N", sort=COMPANIES, title=None),
        x=alt.X("Weight:Q", axis=alt.Axis(format=".1%", title="Index weight", grid=True,
                                          gridColor="#e7e7e7", tickCount=5)),
        tooltip=[alt.Tooltip("Segment:N"), alt.Tooltip("Label:N", title="Weight"),
                 alt.Tooltip("Cap ($B):Q", format=",.1f")],
    )
    weight_chart = (
        bars.mark_bar(cornerRadiusEnd=4, height=22).encode(
            color=alt.Color("Segment:N", scale=color_scale, legend=None))
        + bars.mark_text(align="left", dx=5, color="#191919").encode(text="Label:N")
    ).properties(height=150, title="Weights of the three new constituents (zoomed in)")
    st.altair_chart(weight_chart, width="stretch", theme=None)

with right:
    st.markdown("**S&P 500 P/E: original vs projected**", unsafe_allow_html=True)
    pe_df = pd.DataFrame({
        "Scenario": ["Original", "Projected"],
        "P/E": [results["original_pe"], new_pe if pe_ok else 0.0],
        "Color": ["#9c9c9c", "#257de0"],
    })
    pe_df["Label"] = [f"{results['original_pe']:.2f}x", f"{new_pe:.2f}x" if pe_ok else "n/m"]
    pe_base = alt.Chart(pe_df).encode(
        x=alt.X("Scenario:N", sort=["Original", "Projected"], title=None,
                axis=alt.Axis(labelAngle=0)),
        y=alt.Y("P/E:Q", title="Price / earnings (x)",
                axis=alt.Axis(grid=True, gridColor="#e7e7e7")),
        tooltip=[alt.Tooltip("Scenario:N"), alt.Tooltip("Label:N", title="P/E")],
    )
    pe_chart = (
        pe_base.mark_bar(cornerRadiusEnd=4, width=70).encode(
            color=alt.Color("Color:N", scale=None))
        + pe_base.mark_text(dy=-8, color="#191919", fontSize=13, fontWeight="bold")
        .encode(text="Label:N")
    ).properties(height=330)
    st.altair_chart(pe_chart, width="stretch", theme=None)
    st.markdown(small(
        f"Earnings: ${results['base_earnings']:,.1f}B → ${results['new_earnings']:,.1f}B. "
        f"Market cap: ${assumptions['aggregate_market_cap_b']:,.1f}B → "
        f"${results['new_aggregate_cap']:,.1f}B."), unsafe_allow_html=True)

# ---------------------------------------------------------------------------
# Tesla event study
# ---------------------------------------------------------------------------
st.subheader("Tesla event study (2020 S&P 500 inclusion)")
event_table = None
if history["value"] is None:
    st.error("No genuine historical prices available (live download, cache and bundled "
             f"file all failed), so the event study is skipped. Detail: {history['note']}")
else:
    event_table, cumulative = eventstudy.run_event_study(history["value"])
    hist_type = "HISTORICAL" if history["status"] == "LIVE" else f"HISTORICAL ({history['status']})"
    st.markdown(f"{badge(hist_type)} {small(history['source'] + ' · ' + history['timestamp'])}",
                unsafe_allow_html=True)
    label = f"Yahoo Finance via yfinance ({history['status']}, {history['timestamp']})"
    fig = eventstudy.build_event_study_figure(event_table, cumulative, label)
    st.pyplot(fig, width="stretch")
    plt.close(fig)

    shown = event_table[["Horizon", "Target date", "Trading date used",
                         "TSLA cumulative return", "S&P 500 cumulative return",
                         "Abnormal return"]].copy()
    st.markdown("**Abnormal returns** "
                + small("(cumulative from the Nov 16, 2020 close; abnormal = Tesla − S&P 500)"),
                unsafe_allow_html=True)
    st.dataframe(
        shown, hide_index=True, width="stretch",
        column_config={
            "TSLA cumulative return": st.column_config.NumberColumn(format="percent"),
            "S&P 500 cumulative return": st.column_config.NumberColumn(format="percent"),
            "Abnormal return": st.column_config.NumberColumn(format="percent"),
        },
    )
    st.caption("If a horizon lands on a weekend or market holiday, the next trading day's "
               "close is used (e.g. 2021-03-21 → 2021-03-22). AIV is not used as a comparison "
               "because of its spinoff completed Dec 15, 2020, immediately before the event.")

# ---------------------------------------------------------------------------
# Financial implications
# ---------------------------------------------------------------------------
st.subheader("What the results mean")
ey_old = 1 / results["original_pe"]
ey_new = 1 / new_pe if pe_ok else float("nan")
implications = [
    f"**Mechanical, not value-creating.** Index units fall from {results['index_units']:.6f} "
    f"to {results['new_index_units']:.6f} so the index level stays at "
    f"{results['index_level_after']:,.2f} on the inclusion date. The index only moves "
    "afterwards, when prices move.",
    f"**Large, concentrated additions.** The three companies would take "
    f"{results['combined_weight'] * 100:.2f}% of the index, with SpaceX alone at "
    f"{w['SpaceX'] * 100:.2f}%. Index funds would have to buy these shares in proportion, and "
    "every existing constituent's weight is diluted by roughly the same percentage.",
]
if pe_ok:
    implications.append(
        f"**More expensive index.** About ${results['cap_added']:,.0f}B of market cap is added "
        f"with combined net income of {money(sum(assumptions['net_income_b'].values()))}, so the "
        f"P/E rises from {results['original_pe']:.2f}x to {new_pe:.2f}x (earnings yield "
        f"{ey_old * 100:.2f}% → {ey_new * 100:.2f}%). Index investors would pay more per dollar "
        "of current earnings.")
else:
    implications.append("**P/E not meaningful.** With these inputs, projected earnings are zero "
                        "or negative, so a P/E ratio cannot be interpreted.")
if event_table is not None:
    ar = dict(zip(event_table["Horizon"], event_table["Abnormal return"]))
    implications.append(
        f"**Tesla precedent.** Tesla beat the S&P 500 by {ar['Inclusion'] * 100:+.1f}% between "
        f"the announcement and inclusion, and by {ar['+12 months'] * 100:+.1f}% after 12 months. "
        "This is one company in an unusual market, and the simple market-adjusted method "
        "cannot separate index demand from company-specific news. It is a cautionary "
        "comparison, not a forecast for SpaceX, OpenAI or Anthropic.")
for line in implications:
    st.markdown(f"- {line}")

# ---------------------------------------------------------------------------
# Sources, timestamps and limitations
# ---------------------------------------------------------------------------
st.subheader("Sources, timestamps and limitations")
feed_rows = [
    ("SpaceX market cap", spacex["status"],
     f"${spacex['value']:,.2f}B", spacex["source"], spacex["timestamp"], spacex["note"]),
    ("Current S&P 500 level", sp500_now["status"],
     f"{sp500_now['value']:,.2f}" if sp500_now["value"] is not None else "Unavailable",
     sp500_now["source"], sp500_now["timestamp"], sp500_now["note"]),
    ("Tesla & S&P 500 price history", history["status"],
     f"{len(history['value'])} trading days" if history["value"] is not None else "Unavailable",
     history["source"], history["timestamp"], history["note"]),
]
st.markdown("**Market data feeds**")
st.dataframe(pd.DataFrame(feed_rows, columns=["Item", "Status", "Value", "Source",
                                              "Timestamp", "Note"]),
             hide_index=True, width="stretch")

st.markdown("**Assumptions used in this view** "
            + small("(MANUAL = original assignment value; USER-ADJUSTED = changed in the sidebar)"),
            unsafe_allow_html=True)
summary = report.build_summary_table(results, assumptions, spacex, sp500_now, history,
                                     event_table, spacex_source_override=spacex_override)
st.dataframe(summary[summary["Section"] == "Inputs"][["Metric", "Value", "Unit", "Data type", "Source"]],
             hide_index=True, width="stretch")

st.markdown("""
**Limitations**
- OpenAI and Anthropic are private, so their valuations are instructor assumptions (no market price, no source date provided). Real S&P eligibility rules (profitability, float, liquidity) would currently exclude them.
- 100% free float overstates float-adjusted weights for founder- or insider-controlled companies.
- The base index level and aggregate market cap come from the assignment's Damodaran snapshot dated 2026-06-15, while SpaceX's cap is live. The two dates differ.
- The current S&P 500 level is shown for context only; the model uses the June 15, 2026 base level.
- The event study uses one company and a simple market-adjusted model (no beta adjustment, no statistical significance test).
- Live data comes from Yahoo Finance via the unofficial `yfinance` library and may be delayed or briefly unavailable.
""")

# ---------------------------------------------------------------------------
# Download
# ---------------------------------------------------------------------------
st.subheader("Download")
stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
d1, d2 = st.columns(2)
d1.download_button("Download model results (CSV)", summary.to_csv(index=False).encode("utf-8"),
                   file_name=f"sp500_inclusion_results_{stamp}.csv", mime="text/csv",
                   type="primary", width="stretch", key="dl_results")
if event_table is not None:
    d2.download_button("Download event study table (CSV)",
                       event_table.to_csv(index=False).encode("utf-8"),
                       file_name=f"tesla_event_study_{stamp}.csv", mime="text/csv",
                       width="stretch", key="dl_event")
