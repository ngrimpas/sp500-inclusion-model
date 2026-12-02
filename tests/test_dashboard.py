"""
test_dashboard.py - Drives the Streamlit dashboard headlessly with
Streamlit's AppTest: changes sidebar inputs, clicks buttons, and checks the
numbers shown. These tests use the internet (live Yahoo Finance data),
except the outage test, which forces the fallbacks.

Run:  .\\.venv\\Scripts\\python.exe -m pytest -v
"""

import os
import time

import pytest
from streamlit.testing.v1 import AppTest

import inputs
from mechanics import calculate_mechanics

DASHBOARD = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                         "dashboard.py")


def new_app():
    at = AppTest.from_file(DASHBOARD, default_timeout=180)
    at.run()
    assert not at.exception, at.exception
    return at


def metric(at, label):
    return next(m.value for m in at.metric if m.label == label)


def markdown_text(at):
    return "\n".join(m.value for m in at.markdown)


def test_dashboard_loads_with_title_and_tieouts():
    at = new_app()
    assert at.title[0].value == "S&P 500 Inclusion Model — SpaceX, OpenAI & Anthropic"
    text = markdown_text(at)
    assert text.count("TIE ✓") == 3 and "FAIL" not in text
    assert len(at.success) == 1
    for label in ["Current S&P 500 level", "SpaceX market cap (used)", "Original P/E",
                  "Projected P/E", "Combined index weight", "SpaceX index weight",
                  "OpenAI index weight", "Anthropic index weight"]:
        metric(at, label)  # raises StopIteration if missing
    assert len(at.get("download_button")) == 2


def test_dashboard_numbers_match_model():
    at = new_app()
    spx = float(metric(at, "SpaceX market cap (used)").strip("$B").replace(",", ""))
    r = calculate_mechanics(spx)
    assert metric(at, "Original P/E") == "24.00x"
    assert metric(at, "Projected P/E") == f"{r['new_index_pe']:.2f}x"
    assert metric(at, "Combined index weight") == f"{r['combined_weight'] * 100:.2f}%"
    assert metric(at, "OpenAI index weight") == f"{r['weights']['OpenAI'] * 100:.2f}%"


def test_sidebar_inputs_change_results_and_reset_restores_defaults():
    at = new_app()
    # Use the assignment's SpaceX value manually so expected numbers are fixed.
    at.radio(key="spacex_source").set_value("Manual value").run()
    assert metric(at, "SpaceX market cap (used)") == "$1,870.0B"
    assert metric(at, "Combined index weight") == f"{3687 / 67182.44 * 100:.2f}%"

    at.number_input(key="openai_b").set_value(1000.0).run()
    at.slider(key="ff_SpaceX").set_value(50).run()
    at.number_input(key="ni_Anthropic").set_value(2.0).run()
    at.number_input(key="pe").set_value(20.0).run()
    assert not at.exception
    new_cap = 63498.44 + 935 + 1000 + 965 - 3
    earnings = 63498.44 / 20 + 0 - 15 + 2
    assert metric(at, "SpaceX index weight") == f"{935 / new_cap * 100:.2f}%"
    assert metric(at, "OpenAI index weight") == f"{1000 / new_cap * 100:.2f}%"
    assert metric(at, "Original P/E") == "20.00x"
    assert metric(at, "Projected P/E") == f"{new_cap / earnings:.2f}x"
    assert "USER-ADJUSTED" in markdown_text(at)

    at.button(key="btn_reset").click().run()
    for key, value in [("openai_b", 852.0), ("ff_SpaceX", 100), ("ni_Anthropic", -8.0),
                       ("pe", 24.0), ("spacex_source", "Live market cap (SPCX)")]:
        assert at.session_state[key] == value
    assert metric(at, "Original P/E") == "24.00x"


def test_refresh_button_refetches_market_data():
    at = new_app()
    token_before = at.session_state["refresh_token"]
    feeds_before = at.dataframe[-2].value  # market data feeds table
    time.sleep(1.5)  # timestamps have 1-second resolution
    at.button(key="btn_refresh").click().run()
    assert not at.exception
    assert at.session_state["refresh_token"] == token_before + 1
    feeds_after = at.dataframe[-2].value
    assert list(feeds_after["Timestamp"])[:2] != list(feeds_before["Timestamp"])[:2]


def test_simulated_outage_shows_labelled_fallbacks():
    at = new_app()
    at.toggle(key="simulate_outage").set_value(True).run()
    assert not at.exception
    assert metric(at, "SpaceX market cap (used)") == "$1,870.0B"
    assert metric(at, "Current S&P 500 level") == "Unavailable"
    text = markdown_text(at)
    assert "FALLBACK" in text and "UNAVAILABLE" in text
    assert "HISTORICAL (CACHED)" in text or "HISTORICAL (BUNDLED)" in text
    assert len(at.warning) >= 1
    assert text.count("TIE ✓") == 3  # tie-outs still pass on fallback values


def test_failed_tieout_withholds_results():
    at = new_app()
    at.number_input(key="base_level").set_value(8000.0).run()
    assert not at.exception
    assert "FAIL ✗" in markdown_text(at)
    assert len(at.error) == 1 and "withheld" in at.error[0].value
    assert not any(m.label == "Projected P/E" for m in at.metric)
    assert len(at.get("download_button")) == 0
    at.button(key="btn_reset").click().run()
    assert markdown_text(at).count("TIE ✓") == 3
