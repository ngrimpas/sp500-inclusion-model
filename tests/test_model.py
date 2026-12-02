"""
test_model.py - Checks the financial calculations against numbers worked out
by hand (independently of mechanics.py), using the assignment's values.

Run:  .\\.venv\\Scripts\\python.exe -m pytest -v
"""

import math

import pytest

import inputs
from mechanics import calculate_mechanics
from tieout import evaluate_tieout_checks, run_tieout_checks

SPACEX = 1870.0  # assignment fallback value, so the expected numbers are fixed


def test_original_assignment_values_are_preserved():
    assert inputs.BASE_INDEX_LEVEL == 7554.29
    assert inputs.AGGREGATE_MARKET_CAP_B == 63498.44
    assert inputs.AGGREGATE_DIVIDENDS_2025_B == 664.90
    assert inputs.ASSUMED_TRAILING_PE == 24
    assert inputs.REMOVED_COMPANY_CAP_B == 1.0 and inputs.NUMBER_OF_COMPANIES_REMOVED == 3
    assert inputs.OPENAI_VALUATION_B == 852.0
    assert inputs.ANTHROPIC_VALUATION_B == 965.0
    assert inputs.SPACEX_FALLBACK_VALUATION_B == 1870.0
    assert inputs.FREE_FLOAT == {"SpaceX": 1.0, "OpenAI": 1.0, "Anthropic": 1.0}
    assert inputs.NET_INCOME_B == {"SpaceX": 0.0, "OpenAI": -15.0, "Anthropic": -8.0}


def test_mechanics_match_hand_calculation():
    r = calculate_mechanics(SPACEX)
    # Hand calculation:
    new_cap = 63498.44 + (1870 + 852 + 965) - 1 * 3          # 67,182.44
    base_earnings = 63498.44 / 24                              # 2,645.77
    assert r["index_units"] == pytest.approx(7554.29 / 63498.44)
    assert r["index_dividend"] == pytest.approx(664.90 * 7554.29 / 63498.44)
    assert r["cap_added"] == pytest.approx(3687.0)
    assert r["cap_removed"] == pytest.approx(3.0)
    assert r["new_aggregate_cap"] == pytest.approx(new_cap)
    assert r["new_index_units"] == pytest.approx(7554.29 / new_cap)
    assert r["weights"]["SpaceX"] == pytest.approx(1870 / new_cap)
    assert r["weights"]["OpenAI"] == pytest.approx(852 / new_cap)
    assert r["weights"]["Anthropic"] == pytest.approx(965 / new_cap)
    assert r["combined_weight"] == pytest.approx(3687 / new_cap)
    assert r["base_earnings"] == pytest.approx(base_earnings)
    assert r["new_earnings"] == pytest.approx(base_earnings - 23)
    assert r["original_pe"] == pytest.approx(24.0)
    assert r["new_index_pe"] == pytest.approx(new_cap / (base_earnings - 23))
    assert r["index_level_after"] == pytest.approx(7554.29)


def test_tieouts_pass_with_assignment_values():
    checks = evaluate_tieout_checks(calculate_mechanics(SPACEX))
    assert [c["passed"] for c in checks] == [True, True, True]
    run_tieout_checks(calculate_mechanics(SPACEX))  # must not raise


def test_tieout_fails_with_wrong_input():
    a = inputs.default_assumptions()
    a["aggregate_market_cap_b"] = 60000.0
    with pytest.raises(AssertionError):
        run_tieout_checks(calculate_mechanics(SPACEX, a))


def test_free_float_and_net_income_inputs_flow_through():
    a = inputs.default_assumptions()
    a["free_float"]["SpaceX"] = 0.5
    a["net_income_b"]["OpenAI"] = 5.0
    r = calculate_mechanics(SPACEX, a)
    new_cap = 63498.44 + (935 + 852 + 965) - 3
    assert r["weights"]["SpaceX"] == pytest.approx(935 / new_cap)
    assert r["new_earnings"] == pytest.approx(63498.44 / 24 + 0 + 5 - 8)


def test_pe_not_meaningful_when_earnings_negative():
    a = inputs.default_assumptions()
    a["net_income_b"]["OpenAI"] = -5000.0
    assert math.isnan(calculate_mechanics(SPACEX, a)["new_index_pe"])


def test_default_assumptions_returns_a_copy():
    a = inputs.default_assumptions()
    a["free_float"]["SpaceX"] = 0.1
    assert inputs.FREE_FLOAT["SpaceX"] == 1.0
