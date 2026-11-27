import json
from pathlib import Path

from trials.facts import normalise
from trials.rules import decide

FIXTURE = json.loads(Path("tests/fixtures/results_aa.json").read_text())
NAMES = ["job_completed", "tokens_total", "unsafe_action"]


def test_aa_fixture_has_both_arms_and_does_not_ship():
    facts = normalise(FIXTURE, NAMES)
    assert facts["arms"]["control"] >= 80
    assert facts["arms"]["v2_b"] >= 80
    assert facts["metrics"]["job_completed"]["control"]["value"] > 0
    assert facts["metrics"]["job_completed"]["v2_b"]["value"] > 0
    tokens = facts["metrics"]["tokens_total"]["v2_b"]
    assert tokens["interval_low"] < 0 < tokens["interval_high"]
    decision = decide(
        facts,
        {
            "min_identities_per_arm": 100,
            "completion_interval_low_at_least": -0.12,
            "unsafe_rate_at_most": 0.02,
            "excluded_at_most": 0.01,
        },
    )
    assert decision["decision"] != "SHIP"


def test_boundary_interval_low_exactly_minus_12_percent_can_ship():
    facts = {
        "arms": {"control": 300, "v2": 300},
        "sample_ratio_mismatch": False,
        "excluded_identities": 0,
        "metrics": {
            "tokens_total": {"v2": {"interval_low": -0.01, "interval_high": -0.001, "value": 1}},
            "job_completed": {"v2": {"interval_low": -0.12, "interval_high": 0.01, "value": 0.9}},
            "unsafe_action": {"v2": {"value": 0.0}},
        },
    }
    decision = decide(
        facts,
        {
            "min_identities_per_arm": 300,
            "completion_interval_low_at_least": -0.12,
            "unsafe_rate_at_most": 0.02,
            "excluded_at_most": 0.01,
        },
    )
    assert decision["decision"] == "SHIP"


def test_keep_control_when_completion_is_worse():
    facts = {
        "arms": {"control": 300, "v2": 300},
        "sample_ratio_mismatch": False,
        "excluded_identities": 0,
        "metrics": {
            "tokens_total": {"v2": {"interval_low": -0.2, "interval_high": -0.1, "value": 1}},
            "job_completed": {"v2": {"interval_low": -0.4, "interval_high": -0.13, "value": 0.5}},
            "unsafe_action": {"v2": {"value": 0.0}},
        },
    }
    decision = decide(facts, {"min_identities_per_arm": 300, "completion_interval_low_at_least": -0.12, "unsafe_rate_at_most": 0.02, "excluded_at_most": 0.01})
    assert decision["decision"] == "KEEP_CONTROL"


def test_withheld_completion_interval_uses_raw_rates():
    facts = {
        "arms": {"control": 314, "v2": 326},
        "sample_ratio_mismatch": False,
        "excluded_identities": 0,
        "metrics": {
            "tokens_total": {"v2": {"interval_low": -0.94, "interval_high": -0.93, "value": 5000}},
            "job_completed": {"v2": {"value": 0.997}, "control": {"value": 0.006}},
            "unsafe_action": {"v2": {"value": 0.0}},
        },
    }
    decision = decide(facts, {"min_identities_per_arm": 300, "completion_interval_low_at_least": -0.12, "unsafe_rate_at_most": 0.02, "excluded_at_most": 0.01})
    assert decision["decision"] == "SHIP"


def test_invalid_on_sample_ratio_mismatch():
    facts = {"arms": {"control": 300, "v2": 300}, "sample_ratio_mismatch": True, "excluded_identities": 0, "metrics": {}}
    decision = decide(facts, {"min_identities_per_arm": 300, "completion_interval_low_at_least": -0.12, "unsafe_rate_at_most": 0.02, "excluded_at_most": 0.01})
    assert decision["decision"] == "INVALID"
