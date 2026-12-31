#!/usr/bin/env python3
"""Regression suite for the Strategy Brief -> ad_plan compiler."""

from __future__ import annotations

import copy
import importlib.util
import json
import sys
import unittest
from pathlib import Path


SKILL_ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = SKILL_ROOT / "scripts"
FIXTURES = Path(__file__).resolve().parent / "fixtures"
KEYWORD_CONTRACT = (
    SKILL_ROOT.parent / "_keyword_system_contract" / "scripts" / "keyword_package_contract.py"
)
sys.path.insert(0, str(SCRIPTS))

from ad_plan_lib import (  # noqa: E402
    build_plan,
    compute_plan_hash,
    compute_strategy_hash,
    deep_merge,
    load_data,
    validate_plan,
)

KEYWORD_SPEC = importlib.util.spec_from_file_location(
    "builder_test_keyword_package_contract", KEYWORD_CONTRACT
)
assert KEYWORD_SPEC and KEYWORD_SPEC.loader
KEYWORD_MODULE = importlib.util.module_from_spec(KEYWORD_SPEC)
KEYWORD_SPEC.loader.exec_module(KEYWORD_MODULE)


class BuilderRegressionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.defaults = load_data(SKILL_ROOT / "references" / "case_defaults.yaml")
        cls.standard_strategy = load_data(FIXTURES / "standard" / "strategy.json")
        cls.standard_keywords = load_data(FIXTURES / "standard" / "keywords.json")

    def compile_standard(self):
        return build_plan(
            copy.deepcopy(self.standard_strategy),
            copy.deepcopy(self.standard_keywords),
            copy.deepcopy(self.defaults),
        )

    @staticmethod
    def rehash_keyword_package(package):
        KEYWORD_MODULE.stamp_self_reference(package, "")
        package["package_hash"] = KEYWORD_MODULE.compute_package_hash(package)
        KEYWORD_MODULE.stamp_self_reference(package, package["package_hash"])
        return package

    @staticmethod
    def approved_strategy_review(strategy):
        return {
            "schema_version": "2.0",
            "strategy_review": {
                "status": (
                    "approved_for_demo_builder"
                    if strategy.get("run_mode") == "demo_direct_run"
                    else "approved_for_builder"
                ),
                "approved_strategy_id": strategy.get("strategy_id"),
                "approved_strategy_version": strategy.get("strategy_version"),
                "approved_strategy_hash": strategy.get("strategy_hash"),
                "reviewed_by": "TEST-REVIEWER",
                "reviewed_at": "2026-08-09T00:00:00Z",
            },
        }

    def test_standard_product_compiles_with_lineage_and_budget_guardrail(self) -> None:
        plan, gate, handoff, diagnostics = self.compile_standard()
        result = validate_plan(plan, gate, handoff)
        self.assertEqual([], diagnostics["blockers"])
        self.assertEqual([], result["errors"])
        self.assertEqual("standard", plan["complexity"]["selected"])
        self.assertEqual(5, plan["totals"]["campaign_count"])
        self.assertAlmostEqual(60.0, plan["totals"]["daily_budget"], places=2)
        self.assertEqual("pending", gate["status"])
        self.assertEqual("architecture_review", gate["artifact_type"])
        self.assertEqual(plan["plan_hash"], gate["plan_hash"])
        self.assertEqual("ad-plan-c14n-v1", plan["hash_schema"])
        self.assertEqual(plan["plan_hash"], compute_plan_hash(plan))
        targets = [target for campaign in plan["campaigns"] for group in campaign["ad_groups"] for target in group["targets"]]
        self.assertTrue(targets)
        self.assertTrue(all(target["lineage"] for target in targets))
        self.assertTrue(
            all(
                campaign["bid_guardrail"]["worst_case_effective_bid"]
                <= campaign["bid_guardrail"]["allowable_cpc"] + 0.011
                for campaign in plan["campaigns"]
            )
        )

    def test_nonstandard_low_budget_compresses_and_demo_is_not_uploadable(self) -> None:
        strategy = load_data(FIXTURES / "nonstandard" / "strategy.json")
        keywords = load_data(FIXTURES / "nonstandard" / "keywords.json")
        plan, gate, handoff, _ = build_plan(strategy, keywords, copy.deepcopy(self.defaults))
        result = validate_plan(plan, gate, handoff)
        self.assertEqual([], result["errors"])
        self.assertEqual("simple", plan["complexity"]["selected"])
        self.assertEqual(3, plan["totals"]["campaign_count"])
        omitted = {item["campaign_key"]: item for item in plan["complexity"]["compression_log"]}
        self.assertEqual("omitted_by_complexity", omitted["SP-PER-EXACT"]["status"])
        self.assertEqual("blocked", plan["upload_eligibility"]["status"])
        self.assertIn("DEMO_ONLY_NOT_UPLOADABLE", plan["upload_eligibility"]["reasons"])

    def test_per_source_negative_is_held_until_destination_validation(self) -> None:
        overlay = load_data(FIXTURES / "per_unsafe" / "overlay.json")
        strategy = deep_merge(copy.deepcopy(self.standard_strategy), overlay)
        plan, gate, handoff, diagnostics = build_plan(strategy, copy.deepcopy(self.standard_keywords), copy.deepcopy(self.defaults))
        transfer = plan["transfers"][0]
        self.assertEqual("destination_validated", transfer["source_negative"]["activate_after"])
        self.assertEqual("immediate", transfer["source_negative"]["requested_activate_after"])
        self.assertEqual("held", transfer["source_negative"]["status"])
        self.assertIn("TRANSFER_GATE_NORMALIZED", [item["code"] for item in diagnostics["normalizations"]])
        self.assertEqual([], validate_plan(plan, gate, handoff)["errors"])

    def test_small_sample_cannot_authorize_bid_increase(self) -> None:
        overlay = load_data(FIXTURES / "small_sample" / "overlay.json")
        strategy = copy.deepcopy(self.standard_strategy)
        target_key = overlay["campaign_key"]
        blueprint = next(item for item in strategy["architecture"]["campaign_blueprints"] if item["campaign_key"] == target_key)
        blueprint["expected_cvr"] = overlay["expected_cvr"]
        blueprint["bid_signal"] = overlay["bid_signal"]
        plan, gate, handoff, diagnostics = build_plan(strategy, copy.deepcopy(self.standard_keywords), copy.deepcopy(self.defaults))
        campaign = next(item for item in plan["campaigns"] if item["campaign_key"] == target_key)
        self.assertEqual("low", campaign["bid_guardrail"]["expected_cvr"]["sample_reliability"])
        self.assertFalse(campaign["bid_guardrail"]["increase_allowed"])
        self.assertIn(f"SMALL_SAMPLE_BID_INCREASE_BLOCKED:{target_key}", diagnostics["warnings"])
        self.assertEqual([], validate_plan(plan, gate, handoff)["errors"])

    def test_hash_drift_is_rejected(self) -> None:
        plan, gate, handoff, _ = self.compile_standard()
        mutation = json.loads((FIXTURES / "hash_drift" / "mutation.json").read_text(encoding="utf-8"))
        target = plan
        for part in mutation["path"][:-1]:
            target = target[part]
        field = mutation["path"][-1]
        target[field] += mutation["delta"]
        result = validate_plan(plan, gate, handoff)
        self.assertIn(mutation["expected_error"], result["errors"])

    def test_plan_hash_is_unicode_nfc_and_generated_time_stable(self) -> None:
        left, _, _, _ = self.compile_standard()
        right = copy.deepcopy(left)
        left["assumptions"].append("cafe\u0301")
        right["assumptions"].append("caf\u00e9")
        left["_meta"]["generated_at"] = "2026-08-09T00:00:00Z"
        right["_meta"]["generated_at"] = "2099-01-01T00:00:00Z"
        self.assertEqual(compute_plan_hash(left), compute_plan_hash(right))

    def test_strategy_v2_hash_drift_blocks_compilation(self) -> None:
        strategy = copy.deepcopy(self.standard_strategy)
        strategy["schema_version"] = "2.0"
        strategy["strategy_hash"] = compute_strategy_hash(strategy)
        strategy["budget"]["daily_total"] += 0.01
        plan, gate, handoff, diagnostics = build_plan(
            strategy,
            copy.deepcopy(self.standard_keywords),
            copy.deepcopy(self.defaults),
            strategy_review=self.approved_strategy_review(strategy),
        )
        self.assertIn("STRATEGY_HASH_MISMATCH", diagnostics["blockers"])
        self.assertEqual("failed", plan["strategy_ref"]["hash_verification"])
        self.assertEqual("blocked", gate["status"])
        self.assertEqual("blocked", handoff["status"])

    def test_strategy_v2_hash_is_recomputed_and_verified(self) -> None:
        strategy = copy.deepcopy(self.standard_strategy)
        strategy["schema_version"] = "2.0"
        strategy["strategy_hash"] = compute_strategy_hash(strategy)
        plan, gate, handoff, diagnostics = build_plan(
            strategy,
            copy.deepcopy(self.standard_keywords),
            copy.deepcopy(self.defaults),
            strategy_review=self.approved_strategy_review(strategy),
        )
        self.assertNotIn("STRATEGY_HASH_MISMATCH", diagnostics["blockers"])
        self.assertEqual("verified", plan["strategy_ref"]["hash_verification"])
        self.assertEqual("verified", plan["strategy_ref"]["review_verification"])
        self.assertEqual([], validate_plan(plan, gate, handoff)["errors"])

    def test_strategy_v2_without_review_is_blocked(self) -> None:
        strategy = copy.deepcopy(self.standard_strategy)
        strategy["schema_version"] = "2.0"
        strategy["strategy_hash"] = compute_strategy_hash(strategy)
        plan, gate, handoff, diagnostics = build_plan(
            strategy,
            copy.deepcopy(self.standard_keywords),
            copy.deepcopy(self.defaults),
        )
        self.assertIn("STRATEGY_REVIEW_MISSING", diagnostics["blockers"])
        self.assertEqual("missing", plan["strategy_ref"]["review_verification"])
        self.assertEqual("blocked", gate["status"])
        self.assertEqual("blocked", handoff["status"])

    def test_keyword_package_hash_drift_blocks_production(self) -> None:
        keywords = copy.deepcopy(self.standard_keywords)
        keywords["records"][0]["keyword"] += " changed"
        plan, gate, handoff, diagnostics = build_plan(
            copy.deepcopy(self.standard_strategy), keywords, copy.deepcopy(self.defaults)
        )
        self.assertIn(
            "KEYWORD_PACKAGE_INVALID:PACKAGE_HASH_MISMATCH", diagnostics["blockers"]
        )
        self.assertEqual("failed", plan["keyword_package_ref"]["contract_verification"])
        self.assertEqual("blocked", plan["upload_eligibility"]["status"])
        self.assertEqual("blocked", gate["status"])
        self.assertEqual("blocked", handoff["status"])

    def test_keyword_package_v2_record_without_lineage_blocks_production(self) -> None:
        keywords = copy.deepcopy(self.standard_keywords)
        record_id = keywords["records"][0]["keyword_id"]
        keywords["records"][0]["lineage"] = []
        self.rehash_keyword_package(keywords)
        plan, _, _, diagnostics = build_plan(
            copy.deepcopy(self.standard_strategy), keywords, copy.deepcopy(self.defaults)
        )
        self.assertTrue(
            any(
                item.startswith(f"KEYWORD_PACKAGE_INVALID:RECORD_LINEAGE_EMPTY:{record_id}")
                for item in diagnostics["blockers"]
            ),
            diagnostics,
        )
        self.assertEqual("blocked", plan["upload_eligibility"]["status"])

    def test_keyword_metric_period_missing_blocks_production(self) -> None:
        keywords = copy.deepcopy(self.standard_keywords)
        record_id = keywords["records"][0]["keyword_id"]
        metric_name = next(iter(keywords["records"][0]["metrics"]))
        keywords["records"][0]["metrics"][metric_name].pop("period", None)
        self.rehash_keyword_package(keywords)
        plan, _, _, diagnostics = build_plan(
            copy.deepcopy(self.standard_strategy), keywords, copy.deepcopy(self.defaults)
        )
        self.assertTrue(
            any(
                item.startswith(
                    f"KEYWORD_PACKAGE_INVALID:METRIC:{record_id}:{metric_name}_PERIOD_NOT_OBJECT"
                )
                for item in diagnostics["blockers"]
            ),
            diagnostics,
        )
        self.assertEqual("blocked", plan["upload_eligibility"]["status"])

    def test_keyword_package_cross_source_provider_blocks_production(self) -> None:
        keywords = copy.deepcopy(self.standard_keywords)
        keywords["data_sources"][0]["provider"] = "xiyou"
        self.rehash_keyword_package(keywords)
        plan, _, _, diagnostics = build_plan(
            copy.deepcopy(self.standard_strategy), keywords, copy.deepcopy(self.defaults)
        )
        self.assertTrue(
            any(
                item.startswith("KEYWORD_PACKAGE_INVALID:CROSS_SOURCE_PROVIDER")
                for item in diagnostics["blockers"]
            ),
            diagnostics,
        )
        self.assertEqual("blocked", plan["upload_eligibility"]["status"])

    def test_legacy_keyword_package_is_never_production_eligible(self) -> None:
        legacy = {
            "schema_version": "1.0",
            "source": "legacy_fixture",
            "package_id": "LEGACY-KWP-001",
            "advertising_pools": {"exact": ["dog ear cleaner"]},
        }
        plan, gate, handoff, diagnostics = build_plan(
            copy.deepcopy(self.standard_strategy), legacy, copy.deepcopy(self.defaults)
        )
        self.assertIn(
            "LEGACY_KEYWORD_PACKAGE_NOT_ALLOWED_IN_PRODUCTION", diagnostics["blockers"]
        )
        self.assertEqual(
            "legacy_blocked", plan["keyword_package_ref"]["contract_verification"]
        )
        self.assertEqual("blocked", plan["upload_eligibility"]["status"])
        self.assertEqual("blocked", gate["status"])
        self.assertEqual("blocked", handoff["status"])

    def test_keyword_package_identity_mismatch_blocks_production(self) -> None:
        cases = (
            ("run_id", "RUN-FOREIGN", "RUN_ID_MISMATCH_STRATEGY_KEYWORD_PACKAGE"),
            ("marketplace", "CA", "MARKETPLACE_MISMATCH_STRATEGY_KEYWORD_PACKAGE"),
            ("product_id", "FOREIGN-PRODUCT", "PRODUCT_ID_MISMATCH_STRATEGY_KEYWORD_PACKAGE"),
        )
        for field, value, expected in cases:
            with self.subTest(field=field):
                keywords = copy.deepcopy(self.standard_keywords)
                keywords[field] = value
                self.rehash_keyword_package(keywords)
                plan, _, _, diagnostics = build_plan(
                    copy.deepcopy(self.standard_strategy),
                    keywords,
                    copy.deepcopy(self.defaults),
                )
                self.assertIn(expected, diagnostics["blockers"])
                self.assertEqual("blocked", plan["upload_eligibility"]["status"])

    def test_production_missing_real_identifiers_is_blocked(self) -> None:
        for field, expected in (
            ("seller_skus", "PRODUCTION_MISSING_SELLER_SKU"),
            ("child_asins", "PRODUCTION_MISSING_CHILD_ASIN"),
        ):
            with self.subTest(field=field):
                strategy = copy.deepcopy(self.standard_strategy)
                strategy["product"][field] = []
                plan, gate, handoff, diagnostics = build_plan(
                    strategy,
                    copy.deepcopy(self.standard_keywords),
                    copy.deepcopy(self.defaults),
                )
                self.assertIn(expected, diagnostics["blockers"])
                self.assertEqual("blocked", plan["upload_eligibility"]["status"])
                self.assertEqual("blocked", gate["status"])
                self.assertEqual("blocked", handoff["status"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
