from __future__ import annotations

import copy
import sys
import unittest
from pathlib import Path


SCRIPT_DIR = Path(__file__).resolve().parents[1] / "scripts"
sys.path.insert(0, str(SCRIPT_DIR))

from ad_strategy_lib import (  # noqa: E402
    calculate_economics,
    compose_effective_bid,
    compute_strategy_hash,
    safe_div,
    validate_strategy,
)


def valid_strategy() -> dict:
    value = {
        "schema_version": "2.0",
        "run_id": "RUN-TEST",
        "cycle_id": "CYCLE-TEST-001",
        "run_mode": "production",
        "entry_mode": "architecture",
        "strategy_id": "STRAT-TEST",
        "strategy_version": 1,
        "strategy_hash": "",
        "supersedes": None,
        "change_reason": "initial",
        "market": {"marketplace": "US", "currency": "USD", "timezone": "America/Los_Angeles"},
        "product": {
            "product_id": "P1", "child_asins": ["B000000001"], "seller_skus": ["SKU-1"],
            "form": "standard", "lifecycle": "new",
        },
        "business_goal": {"primary": "stable_orders", "target_kpis": {}, "guardrails": {}},
        "unit_economics": {
            "selling_price": 100,
            "contribution_margin_before_ads": 30,
            "break_even_acos": 0.30,
            "target_acos": 0.20,
            "target_cpa": 20,
        },
        "budget": {"daily_total": 50, "currency": "USD"},
        "complexity": {"requested": "simple", "evidence_maturity": "limited"},
        "ad_product_decisions": {
            "SP": {
                "capability": {"status": "available", "evidence": ["account"], "missing": []},
                "readiness": {"decision": "open", "decision_basis": ["primary launch channel"]},
            },
            "SB": {
                "capability": {"status": "available", "evidence": ["brand registry"], "missing": []},
                "readiness": {"decision": "partial", "decision_basis": ["controlled experiment"]},
            },
            "SD": {
                "capability": {"status": "unknown", "evidence": [], "missing": ["eligibility"]},
                "readiness": {"decision": "defer", "decision_basis": ["eligibility unknown"]},
            },
        },
        "architecture": {
            "campaign_blueprints": [{
                "campaign_key": "SP-FOUNDATION", "ad_product": "SP", "role": "foundation",
                "primary_goal": "discovery", "ad_groups": [],
            }],
            "transfers": [],
        },
        "res_per_policy": {"source_negative_after": "destination_validated"},
        "source_manifest": [{"source_id": "SRC-1", "sha256": "a" * 64}],
        "case_defaults_used": [],
        "data_explanation_window": {
            "obtained_facts": [], "derived": [], "simulated": [],
            "missing_and_impact": [], "continue_and_revision": [],
        },
        "review_status": "pending",
    }
    value["strategy_hash"] = compute_strategy_hash(value)
    return value


class StrategyContractTests(unittest.TestCase):
    def test_zero_division_is_null(self) -> None:
        self.assertEqual(safe_div(2, 0, "acos")["reason"], "acos_denominator_zero")

    def test_hash_drift_is_blocked(self) -> None:
        strategy = valid_strategy()
        self.assertTrue(validate_strategy(strategy)["valid"])
        strategy["budget"]["daily_total"] = 60
        result = validate_strategy(strategy)
        self.assertFalse(result["valid"])
        self.assertIn("strategy_hash_mismatch", result["errors"])

    def test_economics_and_verified_bid_stack(self) -> None:
        result = calculate_economics({
            "selling_price": 100,
            "contribution_margin_before_ads": 30,
            "target_acos": 0.20,
            "market_cpc_signal": {"value": 2.50, "source_class": "market_evidence", "source_id": "SIF-1"},
            "cvr_scenarios": [{"scenario_id": "BASE", "cvr": 0.10, "clicks": 100, "orders": 10,
                               "source_class": "account_current_fact", "source_id": "AMZ-1"}],
            "current_adjustment_rule": {
                "composition": "multiplicative",
                "platform_max_multiplier": 2.0,
                "adjustments": [{"name": "placement", "percent": 0.50}],
                "source_class": "account_current_fact",
                "source_id": "ACCOUNT-UI-1",
            },
        })
        self.assertAlmostEqual(result["break_even_acos"]["value"], 0.30)
        scenario = result["cvr_scenarios"][0]
        self.assertAlmostEqual(scenario["allowable_cpc"], 2.0)
        self.assertAlmostEqual(scenario["initial_bid"], 2.0)
        self.assertAlmostEqual(scenario["worst_case_effective_bid"]["value"], 6.0)
        self.assertFalse(scenario["economic_guardrail_passed"])

    def test_unverified_bid_rule_returns_null(self) -> None:
        result = compose_effective_bid(1.0, {
            "composition": "multiplicative", "platform_max_multiplier": 2,
            "source_class": "case_default", "source_id": "OLD-COURSE",
        })
        self.assertIsNone(result["value"])
        self.assertFalse(result["rule_verified"])

    def test_res_per_early_negative_is_blocked(self) -> None:
        strategy = valid_strategy()
        strategy["res_per_policy"]["source_negative_after"] = "destination_created"
        strategy["strategy_hash"] = compute_strategy_hash(strategy)
        result = validate_strategy(strategy)
        self.assertIn("res_per_source_negative_must_wait_for_destination_validated", result["errors"])


if __name__ == "__main__":
    unittest.main()
