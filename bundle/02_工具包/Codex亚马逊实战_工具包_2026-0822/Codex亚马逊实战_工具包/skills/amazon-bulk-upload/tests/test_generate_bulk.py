from __future__ import annotations

import argparse
import sys
import tempfile
import unittest
from copy import deepcopy
from pathlib import Path

import openpyxl
import yaml

SKILL_DIR = Path(__file__).resolve().parents[1]
SCRIPTS_DIR = SKILL_DIR / "scripts"
sys.path.insert(0, str(SCRIPTS_DIR))

from bulk_core import (  # noqa: E402
    ContractError,
    DEMO_MARKER,
    HASH_SCHEMA,
    LEGACY_HASH_SCHEMA,
    SP_HEADERS,
    canonical_plan_hash,
    legacy_plan_hash_text,
    sha256_file,
)
from generate_bulk import generate  # noqa: E402


def write_yaml(path: Path, data: dict) -> None:
    path.write_text(
        yaml.safe_dump(data, allow_unicode=True, sort_keys=False, width=120),
        encoding="utf-8",
    )


class GenerateBulkTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp_ctx = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp_ctx.name)

    def tearDown(self) -> None:
        self.tmp_ctx.cleanup()

    def make_template(self, *, bad_campaign_header: bool = False) -> Path:
        path = self.root / "template.xlsx"
        wb = openpyxl.Workbook()
        ws = wb.active
        ws.title = "Sponsored Products Campaigns"
        headers = list(SP_HEADERS)
        if bad_campaign_header:
            headers[headers.index("Campaign ID")] = "Campaign Id"
        ws.append(headers)
        cfg = wb.create_sheet("Config")
        cfg.sheet_state = "veryHidden"
        cfg["A1"] = "fixture only"
        wb.save(path)
        wb.close()
        return path

    def mixed_plan(self, ad_product: str = "SP") -> dict:
        operations: list[dict] = [
            {
                "action_id": "CREATE-CAMPAIGN",
                "ad_product": ad_product,
                "entity": "Campaign",
                "operation": "Create",
                "campaign_id": "TmpCampaign65",
                "campaign_name": "SP-MIXED-65",
                "start_date": "20260809",
                "targeting_type": "MANUAL",
                "state": "enabled",
                "daily_budget": 10,
                "bidding_strategy": "Dynamic bids - down only",
            },
            {
                "action_id": "CREATE-ADGROUP",
                "ad_product": ad_product,
                "entity": "Ad Group",
                "operation": "Create",
                "campaign_id": "TmpCampaign65",
                "ad_group_id": "TmpGroup65",
                "campaign_name": "SP-MIXED-65",
                "ad_group_name": "AG-MIXED-65",
                "ad_group_default_bid": 0.5,
                "state": "enabled",
            },
            {
                "action_id": "CREATE-PRODUCT-AD",
                "ad_product": ad_product,
                "entity": "Product Ad",
                "operation": "Create",
                "campaign_id": "TmpCampaign65",
                "ad_group_id": "TmpGroup65",
                "campaign_name": "SP-MIXED-65",
                "ad_group_name": "AG-MIXED-65",
                "sku": "REAL-CHILD-SKU",
                "state": "enabled",
            },
        ]
        for index in range(30):
            operations.append(
                {
                    "action_id": f"CREATE-KEYWORD-{index:02d}",
                    "ad_product": ad_product,
                    "entity": "Keyword",
                    "operation": "Create",
                    "campaign_id": "TmpCampaign65",
                    "ad_group_id": "TmpGroup65",
                    "campaign_name": "SP-MIXED-65",
                    "ad_group_name": "AG-MIXED-65",
                    "keyword_text": f"new keyword {index}",
                    "match_type": "exact",
                    "bid": 0.5,
                    "state": "enabled",
                }
            )
        for index in range(30):
            operations.append(
                {
                    "action_id": f"UPDATE-KEYWORD-{index:02d}",
                    "ad_product": ad_product,
                    "entity": "Keyword",
                    "operation": "Update",
                    "campaign_id": "9000001",
                    "ad_group_id": "9100001",
                    "keyword_id": str(9200000 + index),
                    "bid": 0.45,
                    "state": "enabled",
                }
            )
        operations.extend(
            [
                {
                    "action_id": "CREATE-PLACEMENT",
                    "ad_product": ad_product,
                    "entity": "Bidding Adjustment",
                    "operation": "Create",
                    "campaign_id": "TmpCampaign65",
                    "campaign_name": "SP-MIXED-65",
                    "placement": "placementTop",
                    "percentage": 20,
                },
                {
                    "action_id": "UPDATE-CAMPAIGN",
                    "ad_product": ad_product,
                    "entity": "Campaign",
                    "operation": "Update",
                    "campaign_id": "9000001",
                    "state": "enabled",
                },
            ]
        )
        plan = {
            "schema_version": "2.0",
            "plan_id": "ADP-MIXED-65",
            "plan_version": 2,
            "hash_schema": "ad-plan-c14n-v1",
            "marketplace": "US",
            "ad_product": ad_product,
            "sku_asin_map": {"REAL-CHILD-SKU": "B012345678"},
            "bulk_operations": operations,
            "expected_counts": {
                "total_rows": 65,
                "by_entity": {
                    "Ad Group": 1,
                    "Bidding Adjustment": 1,
                    "Campaign": 2,
                    "Keyword": 60,
                    "Product Ad": 1,
                },
                "by_operation": {"Create": 34, "Update": 31},
                "daily_budget_sum": "10.00",
            },
        }
        plan["plan_hash"] = canonical_plan_hash(plan)
        return plan

    def make_inputs(
        self,
        *,
        mode: str = "production",
        bad_header: bool = False,
        plan: dict | None = None,
        template_source: str | None = None,
        review_status: str | None = None,
    ) -> argparse.Namespace:
        template = self.make_template(bad_campaign_header=bad_header)
        plan = deepcopy(plan or self.mixed_plan())
        plan_path = self.root / "ad_plan.yaml"
        write_yaml(plan_path, plan)
        gate_path = self.root / "review_gate.yaml"
        write_yaml(
            gate_path,
            {
                "schema_version": "1.0",
                "status": review_status
                or ("approved_for_bulk" if mode == "production" else "approved_for_demo_bulk"),
                "plan_id": plan["plan_id"],
                "plan_version": plan["plan_version"],
                "plan_hash": plan["plan_hash"],
                "reviewed_by": "unit-test",
                "reviewed_at": "2026-08-09T00:00:00Z",
                "checks": {
                    "identity_scope": "passed",
                    "campaign_role_and_goal": "passed",
                    "daily_budget_reconciliation": "passed",
                    "profit_and_inventory_guardrails": "passed",
                    "maximum_effective_bid": "passed",
                    "placement_and_bidding": "passed",
                    "targeting_source_traceability": "passed",
                    "negative_relevance_and_res_per_safety": "passed",
                    "sp_sb_sd_eligibility": "passed",
                },
                "archive_review": {"status": "not_applicable", "approved_action_ids": []},
            },
        )
        template_ref_path = self.root / "template_ref.yaml"
        write_yaml(
            template_ref_path,
            {
                "source": template_source or ("amazon_account_download" if mode == "production" else "fixture"),
                "downloaded_at": "2026-08-09T00:00:00Z",
                "marketplace": "US",
                "locale": "en-US",
                "ad_product": plan.get("ad_product", "SP"),
                "sheet_name": "Sponsored Products Campaigns",
                "adapter": "SP_V1",
                "blank_template": True,
                "file_sha256": sha256_file(template),
            },
        )
        return argparse.Namespace(
            plan=str(plan_path),
            review_gate=str(gate_path),
            template=str(template),
            template_ref=str(template_ref_path),
            output=str(self.root / "bulk.xlsx"),
            manifest=str(self.root / "bulk_manifest.yaml"),
            mode=mode,
            ad_product=plan.get("ad_product", "SP"),
            compile_context=None,
        )

    def test_mixed_65_rows_production(self) -> None:
        args = self.make_inputs()
        template_hash = sha256_file(Path(args.template))
        manifest = generate(args)
        output = Path(manifest["bulk_file"]["path"])
        self.assertEqual(manifest["actual_counts"]["total_rows"], 65)
        self.assertEqual(manifest["actual_counts"]["by_operation"], {"Create": 34, "Update": 31})
        self.assertEqual(manifest["uploadability"]["amazon_upload_status"], "not_submitted")
        self.assertEqual(sha256_file(Path(args.template)), template_hash)
        wb = openpyxl.load_workbook(output, read_only=True)
        try:
            ws = wb["Sponsored Products Campaigns"]
            self.assertEqual(ws.max_row, 66)
            self.assertEqual([cell.value for cell in ws[1]], SP_HEADERS)
        finally:
            wb.close()

    def test_demo_is_marked_without_header_mutation(self) -> None:
        plan = self.mixed_plan()
        args = self.make_inputs(mode="demo_direct_run", plan=plan)
        manifest = generate(args)
        output = Path(manifest["bulk_file"]["path"])
        self.assertIn(DEMO_MARKER, output.name)
        self.assertEqual(manifest["uploadability"]["status"], "demo_only_not_uploadable")
        wb = openpyxl.load_workbook(output, read_only=True)
        try:
            ws = wb["Sponsored Products Campaigns"]
            headers = [cell.value for cell in ws[1]]
            self.assertEqual(headers, SP_HEADERS)
            header_map = {value: idx + 1 for idx, value in enumerate(headers)}
            self.assertIn(DEMO_MARKER, str(ws.cell(2, header_map["Campaign Name"]).value))
            self.assertEqual(ws.cell(4, header_map["SKU"]).value, DEMO_MARKER)
        finally:
            wb.close()

    def test_legacy_hash_is_accepted_with_warning(self) -> None:
        plan = self.mixed_plan()
        plan["hash_schema"] = LEGACY_HASH_SCHEMA
        plan["plan_hash"] = "PLACEHOLDER"
        raw = yaml.safe_dump(plan, allow_unicode=True, sort_keys=False, width=120)
        plan["plan_hash"] = legacy_plan_hash_text(raw)
        args = self.make_inputs(mode="demo_direct_run", plan=plan)
        manifest = generate(args)
        self.assertTrue(any("legacy_hash" in item for item in manifest["warnings"]))

    def test_canonical_hash_normalizes_unicode_keys_and_values(self) -> None:
        composed = {
            "hash_schema": HASH_SCHEMA,
            "plan_hash": "sha256:" + "1" * 64,
            "_meta": {"generated_at": "2026-08-09T00:00:00Z"},
            "café": "résumé",
        }
        decomposed = {
            "hash_schema": HASH_SCHEMA,
            "plan_hash": "sha256:" + "2" * 64,
            "_meta": {"generated_at": "2030-01-01T00:00:00Z"},
            "cafe\u0301": "re\u0301sume\u0301",
        }
        self.assertEqual(canonical_plan_hash(composed), canonical_plan_hash(decomposed))

        changed_schema = deepcopy(composed)
        changed_schema["hash_schema"] = "different-schema"
        self.assertNotEqual(
            canonical_plan_hash(composed), canonical_plan_hash(changed_schema)
        )

    def test_canonical_hash_rejects_normalized_key_collision(self) -> None:
        with self.assertRaises(ContractError) as caught:
            canonical_plan_hash({"é": 1, "e\u0301": 2})
        self.assertEqual("CANONICAL_KEY_COLLISION", caught.exception.code)

    def test_legacy_review_status_is_accepted_with_migration_warning(self) -> None:
        args = self.make_inputs(review_status="approved")
        manifest = generate(args)
        self.assertTrue(
            any("legacy_review_status_accepted" in item for item in manifest["warnings"])
        )

    def test_nested_architecture_review_is_legacy_compatible_with_warning(self) -> None:
        args = self.make_inputs()
        flat = yaml.safe_load(Path(args.review_gate).read_text(encoding="utf-8"))
        archive_review = flat.pop("archive_review")
        nested = {
            "schema_version": "1.0",
            "architecture_review": flat,
            "archive_review": archive_review,
        }
        write_yaml(Path(args.review_gate), nested)
        manifest = generate(args)
        self.assertTrue(
            any(
                "legacy_nested_architecture_review_accepted" in item
                for item in manifest["warnings"]
            )
        )

    def test_bulk_release_review_cannot_be_embedded_in_architecture_review(self) -> None:
        args = self.make_inputs()
        review = yaml.safe_load(Path(args.review_gate).read_text(encoding="utf-8"))
        review["bulk_release_review"] = {"status": "pending"}
        write_yaml(Path(args.review_gate), review)
        with self.assertRaises(ContractError) as caught:
            generate(args)
        self.assertEqual(
            "BULK_RELEASE_REVIEW_MUST_BE_SEPARATE", caught.exception.code
        )

    def test_flat_and_nested_architecture_reviews_cannot_coexist(self) -> None:
        args = self.make_inputs()
        review = yaml.safe_load(Path(args.review_gate).read_text(encoding="utf-8"))
        nested = deepcopy(review)
        nested.pop("archive_review")
        review["status"] = "rejected"
        review["architecture_review"] = nested
        write_yaml(Path(args.review_gate), review)
        with self.assertRaises(ContractError) as caught:
            generate(args)
        self.assertEqual("ARCHITECTURE_REVIEW_AMBIGUOUS", caught.exception.code)

    def test_approved_architecture_review_requires_identity_time_and_checks(self) -> None:
        mutations = [
            ("blank_reviewer", lambda review: review.__setitem__("reviewed_by", "   ")),
            ("invalid_time", lambda review: review.__setitem__("reviewed_at", "not-a-time")),
            (
                "pending_check",
                lambda review: review["checks"].__setitem__(
                    "maximum_effective_bid", "pending"
                ),
            ),
        ]
        for label, mutate in mutations:
            with self.subTest(label=label):
                args = self.make_inputs()
                review = yaml.safe_load(
                    Path(args.review_gate).read_text(encoding="utf-8")
                )
                mutate(review)
                write_yaml(Path(args.review_gate), review)
                with self.assertRaises(ContractError) as caught:
                    generate(args)
                self.assertEqual(
                    "ARCHITECTURE_REVIEW_INCOMPLETE", caught.exception.code
                )

    def test_wrong_header_is_blocked(self) -> None:
        args = self.make_inputs(bad_header=True)
        with self.assertRaises(ContractError) as caught:
            generate(args)
        self.assertEqual(caught.exception.code, "TEMPLATE_HEADERS_MISSING")

    def test_sb_without_adapter_is_capability_blocked(self) -> None:
        plan = self.mixed_plan(ad_product="SB")
        args = self.make_inputs(plan=plan)
        with self.assertRaises(ContractError) as caught:
            generate(args)
        self.assertEqual(caught.exception.code, "CAPABILITY_BLOCK_ADAPTER_MISSING")

    def test_existing_output_is_not_overwritten(self) -> None:
        args = self.make_inputs()
        manifest = generate(args)
        bulk_path = Path(manifest["bulk_file"]["path"])
        original_bulk_hash = sha256_file(bulk_path)
        original_manifest_hash = sha256_file(Path(args.manifest))
        with self.assertRaises(ContractError) as caught:
            generate(args)
        self.assertEqual(caught.exception.code, "OUTPUT_ALREADY_EXISTS")
        self.assertEqual(sha256_file(bulk_path), original_bulk_hash)
        self.assertEqual(sha256_file(Path(args.manifest)), original_manifest_hash)

    def test_malformed_create_parent_id_is_blocked(self) -> None:
        plan = self.mixed_plan()
        next(
            row for row in plan["bulk_operations"] if row["action_id"] == "CREATE-ADGROUP"
        )["campaign_id"] = "123ABC"
        plan["plan_hash"] = canonical_plan_hash(plan)
        args = self.make_inputs(plan=plan)
        with self.assertRaises(ContractError) as caught:
            generate(args)
        self.assertEqual(caught.exception.code, "PARENT_CAMPAIGN_ID_INVALID")
        self.assertFalse(Path(args.output).exists())
        self.assertFalse(Path(args.manifest).exists())

    def test_update_requires_real_parent_ids(self) -> None:
        plan = self.mixed_plan()
        next(
            row for row in plan["bulk_operations"] if row["action_id"] == "UPDATE-KEYWORD-00"
        )["campaign_id"] = "TmpCampaign65"
        plan["plan_hash"] = canonical_plan_hash(plan)
        args = self.make_inputs(plan=plan)
        with self.assertRaises(ContractError) as caught:
            generate(args)
        self.assertEqual(caught.exception.code, "REAL_PARENT_ID_REQUIRED")

    def test_update_bidding_adjustment_requires_placement(self) -> None:
        plan = self.mixed_plan()
        adjustment = next(
            row for row in plan["bulk_operations"] if row["action_id"] == "CREATE-PLACEMENT"
        )
        adjustment["operation"] = "Update"
        adjustment["campaign_id"] = "9000001"
        adjustment.pop("placement")
        plan["plan_hash"] = canonical_plan_hash(plan)
        args = self.make_inputs(plan=plan)
        with self.assertRaises(ContractError) as caught:
            generate(args)
        self.assertEqual(caught.exception.code, "REQUIRED_FIELDS_MISSING")

    def test_unicode_numeric_id_is_not_accepted_as_amazon_id(self) -> None:
        plan = self.mixed_plan()
        next(
            row for row in plan["bulk_operations"] if row["action_id"] == "UPDATE-KEYWORD-00"
        )["keyword_id"] = "９２０００００"
        plan["plan_hash"] = canonical_plan_hash(plan)
        args = self.make_inputs(plan=plan)
        with self.assertRaises(ContractError) as caught:
            generate(args)
        self.assertEqual(caught.exception.code, "REAL_ID_REQUIRED")

    def test_duplicate_temporary_campaign_id_is_blocked(self) -> None:
        plan = self.mixed_plan()
        duplicate = deepcopy(plan["bulk_operations"][0])
        duplicate["action_id"] = "CREATE-CAMPAIGN-DUPLICATE"
        plan["bulk_operations"].append(duplicate)
        plan["plan_hash"] = canonical_plan_hash(plan)
        args = self.make_inputs(plan=plan)
        with self.assertRaises(ContractError) as caught:
            generate(args)
        self.assertEqual(caught.exception.code, "DUPLICATE_TEMP_CAMPAIGN_ID")

    def test_conflicting_actions_on_same_existing_entity_are_blocked(self) -> None:
        plan = self.mixed_plan()
        conflict = deepcopy(
            next(
                row
                for row in plan["bulk_operations"]
                if row["action_id"] == "UPDATE-CAMPAIGN"
            )
        )
        conflict["action_id"] = "ARCHIVE-SAME-CAMPAIGN"
        conflict["operation"] = "Archive"
        plan["bulk_operations"].append(conflict)
        plan["plan_hash"] = canonical_plan_hash(plan)
        args = self.make_inputs(plan=plan)
        with self.assertRaises(ContractError) as caught:
            generate(args)
        self.assertEqual(caught.exception.code, "CONFLICTING_ENTITY_ACTIONS")

    def test_archive_review_requires_exact_scope_reviewer_and_time(self) -> None:
        plan = self.mixed_plan()
        plan["bulk_operations"].append(
            {
                "action_id": "ARCHIVE-OLD-CAMPAIGN",
                "ad_product": "SP",
                "entity": "Campaign",
                "operation": "Archive",
                "campaign_id": "9999999",
            }
        )
        plan["expected_counts"]["total_rows"] = 66
        plan["expected_counts"]["by_entity"]["Campaign"] = 3
        plan["expected_counts"]["by_operation"]["Archive"] = 1
        plan["plan_hash"] = canonical_plan_hash(plan)
        args = self.make_inputs(plan=plan)

        with self.assertRaises(ContractError) as missing:
            generate(args)
        self.assertEqual("ARCHIVE_REVIEW_REQUIRED", missing.exception.code)

        review = yaml.safe_load(Path(args.review_gate).read_text(encoding="utf-8"))
        review["archive_review"] = {
            "status": "approved",
            "approved_action_ids": ["ARCHIVE-OLD-CAMPAIGN"],
        }
        write_yaml(Path(args.review_gate), review)
        with self.assertRaises(ContractError) as incomplete:
            generate(args)
        self.assertEqual("ARCHIVE_REVIEW_INCOMPLETE", incomplete.exception.code)

        review["archive_review"].update(
            {
                "reviewed_by": "unit-test",
                "reviewed_at": "2026-08-09T00:00:00Z",
            }
        )
        write_yaml(Path(args.review_gate), review)
        manifest = generate(args)
        self.assertEqual(66, manifest["actual_counts"]["total_rows"])


if __name__ == "__main__":
    unittest.main()
