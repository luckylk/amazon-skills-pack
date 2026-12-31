from __future__ import annotations

import copy
import importlib.util
import sys
import unittest
from pathlib import Path


SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "keyword_package_contract.py"
SPEC = importlib.util.spec_from_file_location("keyword_package_contract", SCRIPT)
assert SPEC and SPEC.loader
MODULE = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = MODULE
SPEC.loader.exec_module(MODULE)


def valid_package(source: str = "sif", run_mode: str = "production") -> dict:
    source_id = f"SRC-{source.upper()}-FILE-001"
    package = {
        "schema_version": "2.0",
        "package_id": f"KWP-{source.upper()}-001",
        "package_version": 1,
        "package_hash": "",
        "supersedes": None,
        "change_reason": "initial",
        "run_id": "RUN-001",
        "run_mode": run_mode,
        "demo_label": "DEMO_ONLY_NOT_UPLOADABLE" if run_mode == "demo_direct_run" else None,
        "marketplace": "US",
        "product_id": "PRODUCT-001",
        "source_mode": source,
        "source_line_policy": "isolated",
        "data_sources": [
            {
                "source_id": source_id,
                "provider": source,
                "acquisition_method": "file",
                "relative_path": f"input/{source}.xlsx",
                "sha256": "sha256:" + "1" * 64,
                "source_sheet": "Sheet1",
                "marketplace": "US",
                "as_of": "2026-08-09",
                "period": {"start": "2026-08-01", "end": "2026-08-08", "month": "2026-08", "timezone": "America/Los_Angeles"},
                "units": {"search_volume": "weekly"},
                "field_mapping": {"keyword": "关键词"},
                "missing_fields": [],
            }
        ],
        "mcp": {"status": "skipped", "skipped_reason": "not_called_this_run", "calls": []},
        "records": [
            {
                "keyword_id": "KW-001",
                "keyword": "dog ear cleaner",
                "normalized_keyword": "dog ear cleaner",
                "source_keyword": "Dog Ear Cleaner",
                "disposition": "retained",
                "retention_status": "retained_core",
                "claim_restricted": False,
                "labels": ["core"],
                "six_dimensions": {"D1": [], "D2": ["cleaning"], "D3": [], "D4": [], "D5": ["dog ear"], "D6": ["purchase"]},
                "metrics": {
                    "search_volume": {
                        "value": 1000,
                        "status": "provided",
                        "source_id": source_id,
                        "semantic": "weekly_search_volume",
                        "period": {"start": "2026-08-01", "end": "2026-08-08", "month": "2026-08"},
                    },
                    "cpc": {
                        "value": 1.2,
                        "status": "provided",
                        "source_id": source_id,
                        "semantic": "third_party_cpc_signal",
                        "period": {"start": "2026-08-01", "end": "2026-08-08", "month": "2026-08"},
                    },
                    "cvr": {
                        "value": None,
                        "status": "missing",
                        "missing_reason": "source_field_null",
                        "source_id": source_id,
                        "semantic": "third_party_metric_not_amazon_account_cvr",
                        "period": {"start": "2026-08-01", "end": "2026-08-08", "month": "2026-08"},
                    },
                },
                "coverage": {
                    "confirmed_competitor_count": 0,
                    "competitor_coverage_count": 0,
                    "competitor_asins": [],
                    "coverage_ratio": None,
                    "coverage_missing_reason": "no_confirmed_competitors",
                    "export_observed_asins": [],
                },
                "listing_eligibility": {"allowed": True, "blocked_reasons": []},
                "ad_eligibility": {"allowed": True, "blocked_reasons": []},
                "unassigned_reason": None,
                "lineage": [{"source_id": source_id, "source_sheet": "Sheet1", "source_row": 2, "semantic": "keyword_export"}],
            }
        ],
        "listing_pools": {
            "title_candidates": ["KW-001"], "highlights_candidates": [], "bullet_feature": [],
            "bullet_scenario": [], "description_aplus": [], "search_terms_candidates": [],
            "attributes": [], "qa": [], "fitment_review": [],
        },
        "pools": {
            "exact": ["KW-001"], "exact_p1": ["KW-001"], "exact_p2": [],
            "phrase_feature": [], "phrase_scenario": [], "broad_discovery": [], "observe": [],
        },
        "negative_records": [],
        "negative_pools": {"exact": [], "phrase": []},
        "asin_records": [],
        "asin_pools": {"pat_candidates": [], "defense_candidates": [], "brand_review": []},
        "compliance": {"blacklist_source": None, "removed_terms": [], "brand_isolated_terms": [], "claim_restricted_terms": []},
        "conservation": {
            "raw_rows": 1, "blank_keyword_rows": 0, "invalid_rows": 0,
            "normalized_valid_rows": 1, "unique_keywords": 1, "merged_duplicate_rows": 0,
            "disposition_counts": {
                "retained": 1, "observe": 0, "brand_isolated": 0,
                "compliance_negative": 0, "low_relevance_negative": 0,
            },
            "records_count": 1,
        },
        "analysis": {
            "traffic_concentration": {"status": "available", "source_id": source_id, "top10_share": 1.0, "keywords_to_80pct": 1},
            "seasonality": {"status": "unavailable", "source_ids": [], "classification": "unknown", "as_of": None},
            "competitor_coverage": {"confirmed_competitor_count": 0, "source_id": None},
            "metric_fill_rates": {"search_volume": 1.0},
        },
        "handoff": {
            "strategy_brief_inputs": {
                "package_ref": {"package_id": "", "package_version": 1, "package_hash": ""},
                "source_refs": [source_id], "pool_counts": {"exact": 1},
                "market_signals": {}, "data_caveats": [], "strongest_counterargument": "small sample",
            },
            "ad_plan_pool_mapping": {
                "exact": {"target_type": "keyword", "match_type": "exact"},
                "phrase_feature": {"target_type": "keyword", "match_type": "phrase"},
                "phrase_scenario": {"target_type": "keyword", "match_type": "phrase"},
                "broad_discovery": {"target_type": "keyword", "match_type": "broad"},
                "pat_candidates": {"target_type": "asin", "match_type": "product"},
            },
            "never_authorizes_external_upload": True,
        },
        "downstream_eligibility": {
            "strategy": "eligible", "builder": "conditional",
            "external_upload": "never_authorized_by_keyword_package", "reasons": [],
        },
        "data_explanation_window": {
            "obtained_facts": ["one keyword"], "derived": [], "simulated": [],
            "missing_and_impact": ["cvr missing"], "continue_and_revision": ["use scenario only"],
        },
        "late_data_revision": {
            "policy": "impact_scoped", "changed_source_ids": [], "changed_record_ids": [],
            "changed_fields": [], "affected_artifacts": [], "unaffected_artifacts": [],
            "invalidates_downstream_hashes": True,
        },
        "acceptance_checks": {"fixture": {"status": "passed", "evidence": "unit-test"}},
        "_meta": {"generated_at": "2026-08-09T00:00:00Z", "canonicalization_version": "kwp-c14n-1"},
    }
    MODULE.stamp_self_reference(package, "")
    package["package_hash"] = MODULE.compute_package_hash(package)
    MODULE.stamp_self_reference(package, package["package_hash"])
    return package


def codes(result: dict) -> set[str]:
    return set(result["errors"])


class KeywordPackageContractTests(unittest.TestCase):
    def test_valid_sif_package_passes(self) -> None:
        result = MODULE.validate_package(valid_package("sif"), "sif")
        self.assertEqual(result["status"], "pass", result)

    def test_hash_drift_is_detected(self) -> None:
        package = valid_package("sif")
        package["records"][0]["keyword"] = "changed"
        self.assertIn("PACKAGE_HASH_MISMATCH", codes(MODULE.validate_package(package, "sif")))

    def test_cross_source_provider_is_rejected(self) -> None:
        package = valid_package("sif")
        package["data_sources"][0]["provider"] = "xiyou"
        package["package_hash"] = MODULE.compute_package_hash(package)
        MODULE.stamp_self_reference(package, package["package_hash"])
        self.assertTrue(any(code.startswith("CROSS_SOURCE_PROVIDER") for code in codes(MODULE.validate_package(package, "sif"))))

    def test_mcp_used_requires_real_call(self) -> None:
        package = valid_package("sif")
        package["mcp"] = {"status": "used", "calls": []}
        package["package_hash"] = MODULE.compute_package_hash(package)
        MODULE.stamp_self_reference(package, package["package_hash"])
        self.assertIn("MCP_USED_WITHOUT_SUCCESSFUL_CALL_THIS_RUN", codes(MODULE.validate_package(package, "sif")))

    def test_sellersprite_purchase_rate_cannot_be_cvr(self) -> None:
        package = valid_package("sellersprite")
        package["records"][0]["metrics"]["cvr"] = {
            "value": 0.19, "status": "provided", "source_id": "SRC-SELLERSPRITE-FILE-001",
            "semantic": "sellersprite_purchase_rate", "period": {"start": None, "end": None, "month": "2026-08"},
        }
        package["package_hash"] = MODULE.compute_package_hash(package)
        MODULE.stamp_self_reference(package, package["package_hash"])
        self.assertTrue(any(code.startswith("PURCHASE_RATE_MAPPED_TO_CVR") for code in codes(MODULE.validate_package(package, "sellersprite"))))

    def test_null_metric_requires_reason(self) -> None:
        package = valid_package("xiyou")
        package["records"][0]["metrics"]["cvr"].pop("missing_reason")
        package["package_hash"] = MODULE.compute_package_hash(package)
        MODULE.stamp_self_reference(package, package["package_hash"])
        self.assertTrue(any(code.startswith("NULL_METRIC_WITHOUT_REASON") for code in codes(MODULE.validate_package(package, "xiyou"))))

    def test_conservation_mismatch_is_rejected(self) -> None:
        package = valid_package("sif")
        package["conservation"]["unique_keywords"] = 2
        package["package_hash"] = MODULE.compute_package_hash(package)
        MODULE.stamp_self_reference(package, package["package_hash"])
        result_codes = codes(MODULE.validate_package(package, "sif"))
        self.assertIn("CONSERVATION_DISPOSITION_SUM_MISMATCH", result_codes)
        self.assertIn("CONSERVATION_RECORD_COUNT_MISMATCH", result_codes)

    def test_demo_requires_not_uploadable_label(self) -> None:
        package = valid_package("sif", "demo_direct_run")
        package["demo_label"] = None
        package["package_hash"] = MODULE.compute_package_hash(package)
        MODULE.stamp_self_reference(package, package["package_hash"])
        self.assertIn("DEMO_LABEL_MISSING", codes(MODULE.validate_package(package, "sif")))

    def test_period_month_key_is_required_even_when_null_is_allowed(self) -> None:
        package = valid_package("sif")
        package["records"][0]["metrics"]["cpc"]["period"].pop("month")
        package["package_hash"] = MODULE.compute_package_hash(package)
        MODULE.stamp_self_reference(package, package["package_hash"])
        self.assertIn(
            "METRIC:KW-001:cpc_PERIOD_FIELD_MISSING:month",
            codes(MODULE.validate_package(package, "sif")),
        )

    def test_all_standard_pools_must_exist_even_when_empty(self) -> None:
        package = valid_package("sif")
        package["pools"].pop("broad_discovery")
        package["package_hash"] = MODULE.compute_package_hash(package)
        MODULE.stamp_self_reference(package, package["package_hash"])
        self.assertIn("ADS_POOL_MISSING:broad_discovery", codes(MODULE.validate_package(package, "sif")))

    def test_top3_conversion_share_cannot_be_cvr(self) -> None:
        package = valid_package("xiyou")
        package["records"][0]["metrics"]["cvr"] = {
            "value": 0.42,
            "status": "provided",
            "source_id": "SRC-XIYOU-FILE-001",
            "semantic": "top3_conversion_share",
            "period": {"start": None, "end": None, "month": "2026-08"},
        }
        package["package_hash"] = MODULE.compute_package_hash(package)
        MODULE.stamp_self_reference(package, package["package_hash"])
        self.assertIn("TOP3_CONVERSION_SHARE_MAPPED_TO_CVR:KW-001", codes(MODULE.validate_package(package, "xiyou")))

    def test_brand_isolated_record_cannot_enter_positive_ad_pool(self) -> None:
        package = valid_package("sif")
        package["records"][0]["disposition"] = "brand_isolated"
        package["conservation"]["disposition_counts"]["retained"] = 0
        package["conservation"]["disposition_counts"]["brand_isolated"] = 1
        package["package_hash"] = MODULE.compute_package_hash(package)
        MODULE.stamp_self_reference(package, package["package_hash"])
        self.assertIn(
            "INELIGIBLE_RECORD_IN_POSITIVE_AD_POOL:KW-001:brand_isolated",
            codes(MODULE.validate_package(package, "sif")),
        )

    def test_negative_lineage_must_reference_known_source(self) -> None:
        package = valid_package("sif")
        package["negative_records"] = [
            {
                "negative_id": "NEG-001",
                "expression": "unrelated",
                "match_type": "exact",
                "reason": "pollution",
                "lineage": [{"source_id": "SRC-UNKNOWN", "semantic": "keyword_export"}],
            }
        ]
        package["negative_pools"]["exact"] = ["NEG-001"]
        package["package_hash"] = MODULE.compute_package_hash(package)
        MODULE.stamp_self_reference(package, package["package_hash"])
        self.assertIn(
            "NEGATIVE_UNKNOWN_SOURCE:NEG-001:0:SRC-UNKNOWN",
            codes(MODULE.validate_package(package, "sif")),
        )

    def test_revision_requires_supersedes_reference(self) -> None:
        package = valid_package("sif")
        package["package_version"] = 2
        package["supersedes"] = None
        package["change_reason"] = "late_data_revision"
        MODULE.stamp_self_reference(package, "")
        package["package_hash"] = MODULE.compute_package_hash(package)
        MODULE.stamp_self_reference(package, package["package_hash"])
        self.assertIn("SUPERSEDES_REQUIRED_FOR_REVISION", codes(MODULE.validate_package(package, "sif")))

    def test_zero_rank_status_is_valid_with_null_and_reason(self) -> None:
        package = valid_package("xiyou")
        package["records"][0]["metrics"]["avg_keyword_rank"] = {
            "value": None,
            "status": "not_observed_zero_rank",
            "missing_reason": "source_rank_was_zero",
            "source_id": "SRC-XIYOU-FILE-001",
            "semantic": "xiyou_weekly_average_keyword_rank",
            "period": {"start": "2026-08-01", "end": "2026-08-08", "month": "2026-08"},
        }
        package["package_hash"] = MODULE.compute_package_hash(package)
        MODULE.stamp_self_reference(package, package["package_hash"])
        result = MODULE.validate_package(package, "xiyou")
        self.assertEqual("pass", result["status"], result)


if __name__ == "__main__":
    unittest.main()
