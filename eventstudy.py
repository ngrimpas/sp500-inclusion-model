"""
eventstudy.py - Event study of Tesla's S&P 500 inclusion (2020).

Method (a "market-adjusted" event study):
  * Base date  : Nov 16, 2020 close (announcement came AFTER that close).
  * Cumulative return at date t = Price(t) / Price(base) - 1
  * Abnormal return = Tesla cumulative return - S&P 500 cumulative return
    (i.e. how much Tesla beat or lagged the overall market).

Measurement dates: the inclusion date (Dec 21, 2020) and 1, 3, 6, 12 months
after it.

HANDLING NON-TRADING DATES:
  Adding calendar months can land on a weekend or market holiday (for
  example, Dec 21, 2020 + 3 months = Sunday, Mar 21, 2021). In that case we
  use the FIRST TRADING DAY ON OR AFTER the target date (Monday, Mar 22,
  2021). We never interpolate or invent a price. The actual date used is
  shown in the results table next to the target date.

CONSISTENT PRICE DATA:
  Tesla and the S&P 500 come from the same yfinance download with
  auto_adjust=True (split/dividend-adjusted closes), and only dates where
  BOTH have a price are kept, so both returns are always measured over the
  exact same days.

WHY NOT AIV:
  We do not use Apartment Investment & Management (AIV), the stock removed to
  make room for Tesla, as a comparison company. A spinoff separating AIV from
  Apartment Income REIT (AIR) was completed on Dec 15, 2020, immediately
  before this event. The spinoff mechanically changed AIV's share price, so
  its returns around the event reflect the corporate action rather than the
  index change, which would distort the comparison.
"""

import os

import matplotlib
matplotlib.use("Agg")  # draw charts to files, no pop-up window
import matplotlib.pyplot as plt
import matplotlib.ticker as mticker
import pandas as pd

import inputs

OUTPUT_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "outputs")

# Chart colours (colour-blind-safe pair from a validated palette)
TESLA_COLOR = "#257de0"   # blue
SP500_COLOR = "#f47230"   # orange
INK = "#191919"
INK_SECONDARY = "#666666"
GRID = "#e7e7e7"
AXIS = "#c2c2c2"


def _first_trading_day_on_or_after(prices, target_date):
    """Return the first date in the price index that is >= target_date."""
    position = prices.index.searchsorted(target_date)  # position of first date >= target
    if position >= len(prices.index):
        raise ValueError(f"No trading data on or after {target_date.date()}")
    return prices.index[position]


def run_event_study(prices):
    """Compute cumulative and abnormal returns. Returns (table, cumulative)."""
    prices = prices[["TSLA", "^GSPC"]].dropna().sort_index()

    base_date = pd.Timestamp(inputs.TESLA_ANNOUNCEMENT_DATE)
    if base_date not in prices.index:
        raise ValueError("Announcement date is missing from price data")

    # Cumulative return for every day, relative to the Nov 16, 2020 close.
    cumulative = prices.loc[base_date:] / prices.loc[base_date] - 1

    inclusion_date = pd.Timestamp(inputs.TESLA_INCLUSION_DATE)
    rows = []
    for months in inputs.EVENT_HORIZONS_MONTHS:
        target = inclusion_date + pd.DateOffset(months=months)
        actual = _first_trading_day_on_or_after(prices, target)
        tesla_return = cumulative.loc[actual, "TSLA"]
        market_return = cumulative.loc[actual, "^GSPC"]
        rows.append({
            "Horizon": "Inclusion" if months == 0 else f"+{months} month" + ("s" if months > 1 else ""),
            "Target date": target.strftime("%Y-%m-%d"),
            "Trading date used": actual.strftime("%Y-%m-%d"),
            "TSLA close": round(prices.loc[actual, "TSLA"], 4),
            "S&P 500 close": round(prices.loc[actual, "^GSPC"], 2),
            "TSLA cumulative return": tesla_return,
            "S&P 500 cumulative return": market_return,
            "Abnormal return": tesla_return - market_return,
        })
    table = pd.DataFrame(rows)
    return table, cumulative


def save_event_study_outputs(table, cumulative, data_label):
    """Save the results table (CSV) and a chart (PNG). Returns their paths."""
    os.makedirs(OUTPUT_DIR, exist_ok=True)

    table_path = os.path.join(OUTPUT_DIR, "event_study_table.csv")
    table.to_csv(table_path, index=False, float_format="%.6f")

    fig = build_event_study_figure(table, cumulative, data_label)
    chart_path = os.path.join(OUTPUT_DIR, "tesla_event_study.png")
    fig.savefig(chart_path, dpi=150, facecolor="white")
    plt.close(fig)
    return table_path, chart_path


def build_event_study_figure(table, cumulative, data_label):
    """Draw the two-panel event-study chart and return the matplotlib figure.
    (Used both for the saved PNG and for the dashboard.)"""
    last_date = pd.Timestamp(table["Trading date used"].iloc[-1])
    window = cumulative.loc[:last_date] * 100  # in percent

    fig, (ax1, ax2) = plt.subplots(
        2, 1, figsize=(11, 8.5), gridspec_kw={"height_ratios": [3, 2]})
    for ax in (ax1, ax2):
        ax.set_facecolor("white")
        for side in ("top", "right", "left"):
            ax.spines[side].set_visible(False)
        ax.spines["bottom"].set_color(AXIS)
        ax.tick_params(colors=INK_SECONDARY, labelsize=9, length=0)
        ax.grid(axis="y", color=GRID, linewidth=0.8)
        ax.set_axisbelow(True)

    # Top panel: cumulative returns
    ax1.plot(window.index, window["TSLA"], color=TESLA_COLOR, linewidth=2, label="Tesla (TSLA)")
    ax1.plot(window.index, window["^GSPC"], color=SP500_COLOR, linewidth=2, label="S&P 500 (^GSPC)")
    ax1.axhline(0, color=AXIS, linewidth=1)
    ax1.yaxis.set_major_formatter(mticker.PercentFormatter(decimals=0))

    # Mark the horizon dates with dots on both lines
    for _, row in table.iterrows():
        d = pd.Timestamp(row["Trading date used"])
        ax1.plot(d, row["TSLA cumulative return"] * 100, "o", color=TESLA_COLOR,
                 markersize=7, zorder=3)
        ax1.plot(d, row["S&P 500 cumulative return"] * 100, "o", color=SP500_COLOR,
                 markersize=7, zorder=3)

    # Event markers
    # (labels are staggered vertically so the two close-together dates don't overlap)
    for date_str, label, y in [(inputs.TESLA_ANNOUNCEMENT_DATE, "Announced Nov 16, 2020", 1.0),
                               (inputs.TESLA_INCLUSION_DATE, "Included Dec 21, 2020", 0.93)]:
        d = pd.Timestamp(date_str)
        ax1.axvline(d, color=INK_SECONDARY, linewidth=1, linestyle=(0, (3, 3)))
        ax1.annotate(label, xy=(d, y), xycoords=("data", "axes fraction"),
                     xytext=(4, -4), textcoords="offset points",
                     va="top", fontsize=8, color=INK_SECONDARY,
                     bbox=dict(facecolor="white", edgecolor="none", pad=1), zorder=4)

    # Direct labels at the right end of each line
    end = window.index[-1]
    ax1.annotate("Tesla", xy=(end, window["TSLA"].iloc[-1]), xytext=(6, 0),
                 textcoords="offset points", va="center", fontsize=9, color=INK)
    ax1.annotate("S&P 500", xy=(end, window["^GSPC"].iloc[-1]), xytext=(6, 0),
                 textcoords="offset points", va="center", fontsize=9, color=INK)
    ax1.set_ylabel("Cumulative return", color=INK_SECONDARY, fontsize=9)
    ax2.set_ylabel("Abnormal return", color=INK_SECONDARY, fontsize=9)
    ax1.legend(loc="upper center", frameon=False, fontsize=9,
               labelcolor=INK_SECONDARY, ncols=2, handlelength=1.5)
    ax1.set_title("Cumulative return since the Nov 16, 2020 close",
                  loc="left", fontsize=11, color=INK, pad=10)

    # Bottom panel: abnormal returns at each horizon (single series, no legend)
    labels = [f"{h}\n{d}" for h, d in zip(table["Horizon"], table["Trading date used"])]
    values = table["Abnormal return"] * 100
    bars = ax2.bar(labels, values, color=TESLA_COLOR, width=0.55)
    ax2.axhline(0, color=AXIS, linewidth=1)
    ax2.yaxis.set_major_formatter(mticker.PercentFormatter(decimals=0))
    for bar, v in zip(bars, values):
        offset = 4 if v >= 0 else -12
        ax2.annotate(f"{v:+.1f}%", xy=(bar.get_x() + bar.get_width() / 2, v),
                     xytext=(0, offset), textcoords="offset points",
                     ha="center", fontsize=9, color=INK)
    ax2.set_ylim(min(0, values.min()) * 1.2, max(0, values.max()) * 1.2)
    ax2.set_title("Abnormal return (Tesla minus S&P 500), measured from Nov 16, 2020",
                  loc="left", fontsize=11, color=INK, pad=10)

    fig.suptitle("Tesla's S&P 500 inclusion: event study", x=0.06, ha="left",
                 fontsize=14, fontweight="bold", color=INK)
    fig.text(0.06, 0.01,
             f"Data: {data_label}. Split-adjusted daily closes. Horizons that fall on "
             "non-trading days use the next trading day.",
             fontsize=7.5, color=INK_SECONDARY)
    fig.tight_layout(rect=(0.04, 0.03, 0.97, 0.96))
    return fig
