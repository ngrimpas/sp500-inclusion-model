"""
tieout.py - Tie-out checks: does the model reproduce the expected answers?

evaluate_tieout_checks() measures each check and returns the results (used by
the dashboard to display them). run_tieout_checks() prints them and uses a
Python `assert` for each one; if any fails, Python raises an AssertionError
and main.py refuses to report model results.
"""

import inputs

# How close "after" must be to "before" to count as equal. Floating-point
# arithmetic can differ in the ~15th decimal place, so we allow a tiny gap.
LEVEL_TOLERANCE = 1e-9


def evaluate_tieout_checks(results):
    """Return a list of dictionaries, one per check, with a 'passed' flag."""
    units = results["index_units"]
    dividend = results["index_dividend"]
    before = results["index_level_before"]
    after = results["index_level_after"]
    return [
        {
            "check": "Index units",
            "value": units,
            "target": inputs.EXPECTED_INDEX_UNITS,
            "tolerance": inputs.INDEX_UNITS_TOLERANCE,
            "passed": abs(units - inputs.EXPECTED_INDEX_UNITS) <= inputs.INDEX_UNITS_TOLERANCE,
            "detail": f"{units:.6f} vs target {inputs.EXPECTED_INDEX_UNITS} "
                      f"+/- {inputs.INDEX_UNITS_TOLERANCE}",
        },
        {
            "check": "Index dividend",
            "value": dividend,
            "target": inputs.EXPECTED_INDEX_DIVIDEND,
            "tolerance": inputs.INDEX_DIVIDEND_TOLERANCE,
            "passed": abs(dividend - inputs.EXPECTED_INDEX_DIVIDEND) <= inputs.INDEX_DIVIDEND_TOLERANCE,
            "detail": f"{dividend:.4f} vs target {inputs.EXPECTED_INDEX_DIVIDEND} "
                      f"+/- {inputs.INDEX_DIVIDEND_TOLERANCE}",
        },
        {
            "check": "Index level unchanged at inclusion",
            "value": after,
            "target": before,
            "tolerance": LEVEL_TOLERANCE,
            "passed": abs(after - before) <= LEVEL_TOLERANCE,
            "detail": f"before {before:.2f} = after {after:.2f}",
        },
    ]


def run_tieout_checks(results):
    """Run all required checks. Prints TIE for each pass.
    Raises AssertionError on the first failure."""
    print("TIE-OUT CHECKS")
    print("-" * 70)
    for check in evaluate_tieout_checks(results):
        assert check["passed"], f"{check['check']} failed: {check['detail']}"
        print(f"  TIE  {check['check']:<36} {check['detail']}")
    print("-" * 70)
    print("  All tie-out checks passed.\n")
