from __future__ import annotations

import argparse
import csv
import importlib.util
import sys
import tempfile
import unittest
from copy import deepcopy
from pathlib import Path

import openpyxl
import yaml

SKILL_DIR = Path(__file__).resolve().parents[1]
GENERATOR_SCRIPTS = SKILL_DIR.parent / "amazon-bulk-upload" / "scripts"
TROUBLESHOOTER_SCRIPTS = SKILL_DIR / "scripts"
BUILDER_SKILL_DIR = SKILL_DIR.parent / "amazon-ad-campaign-builder"
sys.path.insert(0, str(GENERATOR_SCRIPTS))
sys.path.insert(0, str(TROUBLESHOOTER_SCRIPTS))

from bulk_core import (  # noqa: E402
    ContractError,
    DEMO_MARKER,
    LEGACY_HASH_SCHEMA,
    SP_HEADERS,
    canonical_plan_hash,
    legacy_plan_hash_text,
    review_scope_hash,
    sha256_file,
)
from build_retry_actions import build  # noqa: E402
from generate_bulk import generate  # noqa: E402
from validate_bulk import validate  # noqa: E402

BUILDER_SPEC = importlib.util.spec_from_file_location(
    "bulk_e2e_builder_ad_plan_lib",
    BUILDER_SKILL_DIR / "scripts" / "ad_plan_lib.py",
)
assert BUILDER_SPEC and BUILDER_SPEC.loader
BUILDER_MODULE = importlib.util.module_from_spec(BUILDER_SPEC)
BUILDER_SPEC.loader.exec_module(BUILDER_MODULE)


def write_yaml(path: Path, data: dict) -> None:
    path.write_text(
        yaml.safe_dump(data, allow_unicode=True, sort_keys=False, width=120),
        encoding="utf-8",
    )


def read_yaml(path: Path) -> dict:
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    assert isinstance(data, dict)
    return data


class ValidateBulkTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp_ctx = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp_ctx.name)

    def tearDown(self) -> None:
        self.tmp_ctx.cleanup()

    def make_template(self) -> Path:
        path = self.root / "template.xlsx"
        workbook = openpyxl.Workbook()
        worksheet = workbook.active
        worksheet.title = "Sponsored Products Campaigns"
        worksheet.append(list(SP_HEADERS))
        config = workbook.create_sheet("Config")
        config.sheet_state = "veryHidden"
        config["A1"] = "test fixture only"
        workbook.save(path)
        workbook.close()
        return path

    def real_builder_plan(self, *, run_mode: str = "production") -> dict:
        fixtures = BUILDER_SKILL_DIR / "tests" / "fixtures" / "standard"
        strategy = BUILDER_MODULE.load_data(fixtures / "strategy.json")
        strategy["run_mode"] = run_mode
        keywords = BUILDER_MODULE.load_data(fixtures / "keywords.json")
        defaults = BUILDER_MODULE.load_data(
            BUILDER_SKILL_DIR / "references" / "case_defaults.yaml"
        )
        plan, _, _, diagnostics = BUILDER_MODULE.build_plan(
            strategy, keywords, defaults
        )
        fatal = [
            item
            for item in diagnostics["blockers"]
            if item != "DEMO_ONLY_NOT_UPLOADABLE"
        ]
        self.assertEqual([], fatal, diagnostics)
        self.assertNotIn("bulk_operations", plan)
        self.assertEqual(plan["plan_hash"], canonical_plan_hash(plan))
        return plan

    def attach_compile_context(
        self,
        args: argparse.Namespace,
        *,
        include_sku_map: bool = True,
        bind_review: bool | None = None,
    ) -> Path:
        path = self.root / "bulk_compile_context.yaml"
        context = {
            "schema_version": "1.0",
            "start_date": "20260809",
            "default_state": "paused",
        }
        if include_sku_map:
            context["sku_asin_map"] = {"SKU-STD-01": "B012345678"}
        write_yaml(path, context)
        args.compile_context = str(path)
        if bind_review is None:
            bind_review = args.mode == "production"
        if bind_review:
            self.bind_compile_context_review(args, path)
        return path

    def bind_compile_context_review(
        self, args: argparse.Namespace, context_path: Path
    ) -> None:
        review = read_yaml(Path(args.review_gate))
        review["approved_compile_context_sha256"] = sha256_file(context_path)
        write_yaml(Path(args.review_gate), review)

    def mixed_plan(self) -> dict:
        operations: list[dict] = [
            {
                "action_id": "CREATE-CAMPAIGN",
                "ad_product": "SP",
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
                "ad_product": "SP",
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
                "ad_product": "SP",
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
                    "ad_product": "SP",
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
                    "ad_product": "SP",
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
                    "ad_product": "SP",
                    "entity": "Bidding Adjustment",
                    "operation": "Create",
                    "campaign_id": "TmpCampaign65",
                    "campaign_name": "SP-MIXED-65",
                    "placement": "placementTop",
                    "percentage": 20,
                },
                {
                    "action_id": "UPDATE-CAMPAIGN",
                    "ad_product": "SP",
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
            "ad_product": "SP",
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
        plan: dict | None = None,
    ) -> argparse.Namespace:
        template = self.make_template()
        plan = deepcopy(plan or self.mixed_plan())
        plan_path = self.root / "ad_plan.yaml"
        review_path = self.root / "review_gate.yaml"
        template_ref_path = self.root / "template_ref.yaml"
        write_yaml(plan_path, plan)
        write_yaml(
            review_path,
            {
                "schema_version": "1.0",
                "status": (
                    "approved_for_bulk"
                    if mode == "production"
                    else "approved_for_demo_bulk"
                ),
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
        write_yaml(
            template_ref_path,
            {
                "source": "amazon_account_download" if mode == "production" else "fixture",
                "downloaded_at": "2026-08-09T00:00:00Z",
                "marketplace": "US",
                "locale": "en-US",
                "advertising_account_id": "TEST-ACCOUNT-001",
                "ad_product": "SP",
                "sheet_name": "Sponsored Products Campaigns",
                "adapter": "SP_V1",
                "blank_template": True,
                "file_sha256": sha256_file(template),
            },
        )
        return argparse.Namespace(
            plan=str(plan_path),
            review_gate=str(review_path),
            template=str(template),
            template_ref=str(template_ref_path),
            output=str(self.root / "bulk.xlsx"),
            manifest=str(self.root / "bulk_manifest.yaml"),
            mode=mode,
            ad_product="SP",
            compile_context=None,
        )

    def generate_candidate(
        self, *, mode: str = "production", plan: dict | None = None
    ) -> tuple[argparse.Namespace, dict]:
        args = self.make_inputs(mode=mode, plan=plan)
        return args, generate(args)

    def validator_args(
        self,
        generator_args: argparse.Namespace,
        manifest: dict,
        *,
        processing_report: Path | None = None,
        processing_report_ref: Path | None = None,
        bulk_release_review: Path | None = None,
        approved_validation: Path | None = None,
        output_name: str = "bulk_validation.yaml",
    ) -> argparse.Namespace:
        return argparse.Namespace(
            plan=generator_args.plan,
            review_gate=generator_args.review_gate,
            template=generator_args.template,
            template_ref=generator_args.template_ref,
            bulk=manifest["bulk_file"]["path"],
            manifest=generator_args.manifest,
            output=str(self.root / output_name),
            processing_report=str(processing_report) if processing_report else None,
            processing_report_ref=(
                str(processing_report_ref) if processing_report_ref else None
            ),
            compile_context=generator_args.compile_context,
            bulk_release_review=(
                str(bulk_release_review) if bulk_release_review else None
            ),
            approved_validation=(
                str(approved_validation) if approved_validation else None
            ),
        )

    def sync_revised_plan(
        self,
        args: argparse.Namespace,
        manifest: dict,
        plan: dict,
    ) -> None:
        plan["plan_hash"] = canonical_plan_hash(plan)
        write_yaml(Path(args.plan), plan)
        review = read_yaml(Path(args.review_gate))
        review["plan_id"] = plan["plan_id"]
        review["plan_version"] = plan["plan_version"]
        review["plan_hash"] = plan["plan_hash"]
        write_yaml(Path(args.review_gate), review)
        manifest["plan_ref"] = {
            "plan_id": plan["plan_id"],
            "plan_version": plan["plan_version"],
            "plan_hash": plan["plan_hash"],
            "hash_schema": plan["hash_schema"],
        }
        manifest["review_gate_ref"]["sha256"] = sha256_file(Path(args.review_gate))
        manifest["review_gate_ref"]["scope_sha256"] = review_scope_hash(review)
        write_yaml(Path(args.manifest), manifest)

    def approve_release(
        self,
        args: argparse.Namespace,
        manifest: dict,
        *,
        approved_validation: Path,
        bulk_hash: str | None = None,
    ) -> Path:
        release_path = self.root / "bulk_release_review.yaml"
        release = {
            "schema_version": "1.0",
            "run_id": "RUN-TEST",
            "cycle_id": "CYCLE-TEST",
            "run_mode": manifest["mode"],
            "plan": {
                "plan_id": manifest["plan_ref"]["plan_id"],
                "plan_version": manifest["plan_ref"]["plan_version"],
                "plan_hash": manifest["plan_ref"]["plan_hash"],
            },
            "bulk": {
                "bulk_hash": bulk_hash or manifest["bulk_file"]["sha256"],
            },
            "validation": {
                "status": "pass",
                "validation_hash": sha256_file(approved_validation),
            },
            "status": (
                "demo_not_releasable"
                if manifest["mode"] == "demo_direct_run"
                else "approved_for_external_upload"
            ),
            "reviewed_by": "unit-test",
            "reviewed_at": "2026-08-09T00:00:00Z",
            "checks": {
                "real_child_sku_asin": "passed",
                "marketplace_account_scope": "passed",
                "current_official_template": "passed",
                "budget_and_profit_authorized": "passed",
                "plan_bulk_counts_match": "passed",
                "unresolved_high_risk_actions": "passed",
            },
            "external_action_authorized": False,
        }
        write_yaml(release_path, release)
        return release_path

    def update_manifest_bulk_hash(self, args: argparse.Namespace, manifest: dict) -> None:
        manifest["bulk_file"]["sha256"] = sha256_file(Path(manifest["bulk_file"]["path"]))
        write_yaml(Path(args.manifest), manifest)

    def test_mixed_65_rows_end_to_end_technical_pass(self) -> None:
        args, manifest = self.generate_candidate()
        result = validate(self.validator_args(args, manifest))
        self.assertEqual(result["technical_status"], "passed")
        self.assertEqual(result["actual_counts"]["total_rows"], 65)
        self.assertEqual(
            result["uploadability"]["status"], "candidate_needs_bulk_release_review"
        )
        self.assertEqual(result["uploadability"]["amazon_upload_status"], "not_submitted")
        self.assertEqual(result["hard_blocks"], [])

    def test_real_builder_campaigns_compile_and_validate_end_to_end(self) -> None:
        plan = self.real_builder_plan()
        args = self.make_inputs(plan=plan)
        context_path = self.attach_compile_context(args)

        manifest = generate(args)
        result = validate(self.validator_args(args, manifest))

        self.assertEqual("passed", result["technical_status"])
        self.assertEqual([], result["hard_blocks"])
        self.assertEqual(5, result["actual_counts"]["by_entity"]["Campaign"])
        self.assertEqual(5, result["actual_counts"]["by_entity"]["Ad Group"])
        self.assertEqual(5, result["actual_counts"]["by_entity"]["Product Ad"])
        self.assertEqual(1, result["actual_counts"]["by_entity"]["Negative Keyword"])
        self.assertGreaterEqual(
            result["actual_counts"]["by_entity"]["Product Targeting"], 2
        )
        self.assertEqual("60.00", result["actual_counts"]["daily_budget_sum"])
        self.assertEqual(
            sha256_file(context_path), manifest["compile_context_ref"]["sha256"]
        )
        self.assertIn(
            "canonical_campaigns_compiled_to_bulk_operations", result["warnings"]
        )

    def test_real_builder_demo_compiles_but_remains_not_uploadable(self) -> None:
        plan = self.real_builder_plan(run_mode="demo_direct_run")
        args = self.make_inputs(mode="demo_direct_run", plan=plan)
        self.attach_compile_context(args, include_sku_map=False)

        manifest = generate(args)
        result = validate(self.validator_args(args, manifest))

        self.assertEqual("passed", result["technical_status"])
        self.assertEqual("demo_only_not_uploadable", result["uploadability"]["status"])
        self.assertEqual("pending", result["uploadability"]["bulk_release_review"])
        self.assertIn(DEMO_MARKER, Path(result["bulk_file"]["path"]).name)
        self.assertTrue(
            any(
                "demo_compile_context_review_missing" in warning
                for warning in result["warnings"]
            )
        )

    def test_demo_builder_plan_cannot_be_promoted_to_production(self) -> None:
        demo_plan = self.real_builder_plan(run_mode="demo_direct_run")
        args = self.make_inputs(mode="production", plan=demo_plan)
        with self.assertRaises(ContractError) as mode_mismatch:
            generate(args)
        self.assertEqual("PLAN_RUN_MODE_MISMATCH", mode_mismatch.exception.code)

        forged_mode = deepcopy(demo_plan)
        forged_mode["run_mode"] = "production"
        forged_mode["plan_hash"] = canonical_plan_hash(forged_mode)
        args = self.make_inputs(mode="production", plan=forged_mode)
        with self.assertRaises(ContractError) as eligibility_block:
            generate(args)
        self.assertEqual(
            "PLAN_UPLOAD_ELIGIBILITY_BLOCKED", eligibility_block.exception.code
        )

    def test_validator_rejects_manifest_that_promotes_demo_plan(self) -> None:
        demo_plan = self.real_builder_plan(run_mode="demo_direct_run")
        args = self.make_inputs(mode="demo_direct_run", plan=demo_plan)
        self.attach_compile_context(args, include_sku_map=False)
        manifest = generate(args)
        manifest["mode"] = "production"
        write_yaml(Path(args.manifest), manifest)

        result = validate(
            self.validator_args(
                args,
                manifest,
                output_name="forged_demo_promotion_validation.yaml",
            )
        )
        self.assertEqual("failed", result["technical_status"])
        self.assertIn("PLAN_RUN_MODE_MISMATCH", result["hard_blocks"])

    def test_compile_context_hash_drift_is_blocked_after_generation(self) -> None:
        plan = self.real_builder_plan()
        args = self.make_inputs(plan=plan)
        context_path = self.attach_compile_context(args)
        manifest = generate(args)

        context = read_yaml(context_path)
        context["default_state"] = "enabled"
        write_yaml(context_path, context)
        result = validate(self.validator_args(args, manifest))

        self.assertEqual("failed", result["technical_status"])
        self.assertIn("COMPILE_CONTEXT_HASH_MISMATCH", result["hard_blocks"])

    def test_real_builder_compile_context_missing_fields_are_hard_blocked(self) -> None:
        plan = self.real_builder_plan()
        cases = [
            (None, "BULK_COMPILE_CONTEXT_REQUIRED"),
            (
                {
                    "default_state": "paused",
                    "sku_asin_map": {"SKU-STD-01": "B012345678"},
                },
                "COMPILE_START_DATE_INVALID",
            ),
            (
                {
                    "start_date": "20260809",
                    "sku_asin_map": {"SKU-STD-01": "B012345678"},
                },
                "COMPILE_DEFAULT_STATE_INVALID",
            ),
            (
                {"start_date": "20260809", "default_state": "paused"},
                "PRODUCTION_SKU_ASIN_UNVERIFIED",
            ),
        ]
        for index, (context, expected_code) in enumerate(cases, start=1):
            with self.subTest(expected_code=expected_code):
                args = self.make_inputs(plan=plan)
                if context is not None:
                    context_path = self.root / f"compile_context_missing_{index}.yaml"
                    write_yaml(context_path, context)
                    args.compile_context = str(context_path)
                    self.bind_compile_context_review(args, context_path)
                with self.assertRaises(ContractError) as caught:
                    generate(args)
                self.assertEqual(expected_code, caught.exception.code)

    def test_compile_context_rejects_invalid_calendar_date(self) -> None:
        plan = self.real_builder_plan()
        args = self.make_inputs(plan=plan)
        context_path = self.root / "invalid_calendar_context.yaml"
        write_yaml(
            context_path,
            {
                "start_date": "20260231",
                "default_state": "paused",
                "sku_asin_map": {"SKU-STD-01": "B012345678"},
            },
        )
        args.compile_context = str(context_path)
        self.bind_compile_context_review(args, context_path)
        with self.assertRaises(ContractError) as caught:
            generate(args)
        self.assertEqual("COMPILE_START_DATE_INVALID", caught.exception.code)

    def test_retry_builder_recompiles_real_builder_campaign_action_ids(self) -> None:
        plan = self.real_builder_plan()
        args = self.make_inputs(plan=plan)
        context_path = self.attach_compile_context(args)
        manifest = generate(args)
        validation_args = self.validator_args(args, manifest)
        validation = validate(validation_args)
        failed_action = next(
            item["action_id"]
            for item in manifest["row_map"]
            if "-TARGET-" in item["action_id"]
        )
        validation["processing_report"] = {
            "provided": True,
            "binding_verified": True,
            "amazon_upload_status": "processing_failed",
            "retry_action_ids": [failed_action],
            "path": "processing_report.csv",
            "sha256": "sha256:" + "1" * 64,
            "binding_ref": {"submission_reference": "TEST-SUBMISSION"},
            "details": [
                {
                    "action_id": failed_action,
                    "status": "failure",
                    "error": "fixture failure",
                }
            ],
        }
        write_yaml(Path(validation_args.output), validation)

        retry_path = self.root / "canonical_campaign_retry_actions.yaml"
        with self.assertRaises(ContractError) as missing_context:
            build(Path(args.plan), Path(validation_args.output), retry_path)
        self.assertEqual(
            "RETRY_COMPILE_CONTEXT_REQUIRED", missing_context.exception.code
        )

        retry = build(
            Path(args.plan),
            Path(validation_args.output),
            retry_path,
            context_path,
        )
        self.assertEqual([failed_action], retry["retry_action_ids"])
        self.assertEqual(
            [failed_action], [row["action_id"] for row in retry["bulk_operations"]]
        )
        self.assertEqual("blocked_parent_resolution_required", retry["status"])

    def test_production_compile_context_requires_architecture_review_binding(self) -> None:
        plan = self.real_builder_plan()
        args = self.make_inputs(plan=plan)
        context_path = self.attach_compile_context(args, bind_review=False)
        with self.assertRaises(ContractError) as missing:
            generate(args)
        self.assertEqual("COMPILE_CONTEXT_REVIEW_MISSING", missing.exception.code)

        review = read_yaml(Path(args.review_gate))
        review["approved_compile_context_sha256"] = "sha256:" + "0" * 64
        write_yaml(Path(args.review_gate), review)
        with self.assertRaises(ContractError) as mismatch:
            generate(args)
        self.assertEqual("COMPILE_CONTEXT_REVIEW_MISMATCH", mismatch.exception.code)
        self.assertNotEqual(
            review["approved_compile_context_sha256"], sha256_file(context_path)
        )

    def test_demo_remains_permanently_not_uploadable(self) -> None:
        args, manifest = self.generate_candidate(mode="demo_direct_run")
        pending_args = self.validator_args(
            args, manifest, output_name="demo_pending_validation.yaml"
        )
        pending = validate(pending_args)
        self.assertEqual(pending["technical_status"], "passed")
        release_path = self.approve_release(
            args,
            manifest,
            approved_validation=Path(pending_args.output),
        )
        result = validate(
            self.validator_args(
                args,
                manifest,
                bulk_release_review=release_path,
                approved_validation=Path(pending_args.output),
            )
        )
        self.assertEqual(result["technical_status"], "passed")
        self.assertEqual(
            result["uploadability"]["bulk_release_review"], "demo_not_releasable"
        )
        self.assertEqual(result["uploadability"]["status"], "demo_only_not_uploadable")
        self.assertIn(DEMO_MARKER, Path(result["bulk_file"]["path"]).name)

    def test_legacy_hash_is_accepted_with_warning(self) -> None:
        plan = self.mixed_plan()
        plan["hash_schema"] = LEGACY_HASH_SCHEMA
        plan["plan_hash"] = "PLACEHOLDER"
        raw = yaml.safe_dump(plan, allow_unicode=True, sort_keys=False, width=120)
        plan["plan_hash"] = legacy_plan_hash_text(raw)
        args, manifest = self.generate_candidate(mode="demo_direct_run", plan=plan)
        result = validate(self.validator_args(args, manifest))
        self.assertEqual(result["technical_status"], "passed")
        self.assertTrue(any("legacy_hash" in warning for warning in result["warnings"]))

    def test_wrong_bulk_header_is_blocked_even_if_manifest_hash_is_refreshed(self) -> None:
        args, manifest = self.generate_candidate()
        bulk_path = Path(manifest["bulk_file"]["path"])
        workbook = openpyxl.load_workbook(bulk_path)
        worksheet = workbook["Sponsored Products Campaigns"]
        headers = [cell.value for cell in worksheet[1]]
        worksheet.cell(1, headers.index("Campaign ID") + 1, "Campaign Id")
        workbook.save(bulk_path)
        workbook.close()
        self.update_manifest_bulk_hash(args, manifest)
        result = validate(self.validator_args(args, manifest))
        self.assertEqual(result["technical_status"], "failed")
        self.assertIn("WORKBOOK_TEMPLATE_BASELINE_MUTATED", result["hard_blocks"])

    def test_broken_parent_chain_is_blocked(self) -> None:
        args, manifest = self.generate_candidate()
        plan = read_yaml(Path(args.plan))
        ad_group = next(
            row for row in plan["bulk_operations"] if row["action_id"] == "CREATE-ADGROUP"
        )
        ad_group["campaign_id"] = "TmpMissingCampaign"

        bulk_path = Path(manifest["bulk_file"]["path"])
        excel_row = next(
            item["excel_row"]
            for item in manifest["row_map"]
            if item["action_id"] == "CREATE-ADGROUP"
        )
        workbook = openpyxl.load_workbook(bulk_path)
        worksheet = workbook["Sponsored Products Campaigns"]
        headers = [cell.value for cell in worksheet[1]]
        worksheet.cell(excel_row, headers.index("Campaign ID") + 1, "TmpMissingCampaign")
        workbook.save(bulk_path)
        workbook.close()
        self.update_manifest_bulk_hash(args, manifest)
        self.sync_revised_plan(args, manifest, plan)

        result = validate(self.validator_args(args, manifest))
        self.assertEqual(result["technical_status"], "failed")
        self.assertIn("PARENT_CAMPAIGN_BROKEN", result["hard_blocks"])

    def test_bulk_release_review_is_bound_to_exact_file_hash(self) -> None:
        args, manifest = self.generate_candidate()
        pending_args = self.validator_args(
            args, manifest, output_name="bulk_validation_pending.yaml"
        )
        pending = validate(pending_args)
        self.assertEqual(pending["technical_status"], "passed")
        release_path = self.approve_release(
            args,
            manifest,
            bulk_hash="sha256:" + "0" * 64,
            approved_validation=Path(pending_args.output),
        )
        stale = validate(
            self.validator_args(
                args,
                manifest,
                bulk_release_review=release_path,
                approved_validation=Path(pending_args.output),
                output_name="bulk_validation_stale.yaml",
            )
        )
        self.assertEqual(stale["technical_status"], "passed")
        self.assertEqual(stale["uploadability"]["bulk_release_review"], "stale")
        self.assertEqual(stale["uploadability"]["status"], "bulk_release_stale")
        self.assertIn("BULK_RELEASE_REVIEW_STALE", stale["release_blocks"])
        self.assertNotIn("BULK_RELEASE_REVIEW_STALE", stale["hard_blocks"])

        release_path = self.approve_release(
            args,
            manifest,
            approved_validation=Path(pending_args.output),
        )
        approved = validate(
            self.validator_args(
                args,
                manifest,
                bulk_release_review=release_path,
                approved_validation=Path(pending_args.output),
                output_name="bulk_validation_approved.yaml",
            )
        )
        self.assertEqual(approved["technical_status"], "passed")
        self.assertEqual(approved["uploadability"]["bulk_release_review"], "approved")
        self.assertEqual(
            approved["uploadability"]["status"], "reviewed_candidate_upload_prepared"
        )

    def test_bulk_release_review_is_bound_to_prior_validation_file_hash(self) -> None:
        args, manifest = self.generate_candidate()
        pending_args = self.validator_args(
            args, manifest, output_name="validation_before_release.yaml"
        )
        pending = validate(pending_args)
        self.assertEqual("passed", pending["technical_status"])
        prior_validation = Path(pending_args.output)
        release_path = self.approve_release(
            args,
            manifest,
            approved_validation=prior_validation,
        )

        changed = read_yaml(prior_validation)
        changed["warnings"] = ["tampered_after_release_review"]
        write_yaml(prior_validation, changed)
        stale = validate(
            self.validator_args(
                args,
                manifest,
                bulk_release_review=release_path,
                approved_validation=prior_validation,
                output_name="validation_after_prior_tamper.yaml",
            )
        )
        self.assertEqual("passed", stale["technical_status"])
        self.assertEqual("stale", stale["uploadability"]["bulk_release_review"])
        self.assertEqual("bulk_release_stale", stale["uploadability"]["status"])
        self.assertIn("BULK_RELEASE_REVIEW_STALE", stale["release_blocks"])

    def test_approved_release_requires_identity_time_and_completed_checks(self) -> None:
        args, manifest = self.generate_candidate()
        pending_args = self.validator_args(
            args, manifest, output_name="release_metadata_prior_validation.yaml"
        )
        pending = validate(pending_args)
        self.assertEqual("passed", pending["technical_status"])
        prior_validation = Path(pending_args.output)
        release_path = self.approve_release(
            args, manifest, approved_validation=prior_validation
        )

        mutations = [
            ("blank_reviewer", lambda review: review.__setitem__("reviewed_by", "   ")),
            ("invalid_time", lambda review: review.__setitem__("reviewed_at", "not-a-time")),
            (
                "pending_check",
                lambda review: review["checks"].__setitem__(
                    "current_official_template", "pending"
                ),
            ),
        ]
        original = read_yaml(release_path)
        for index, (label, mutate) in enumerate(mutations, start=1):
            with self.subTest(label=label):
                review = deepcopy(original)
                mutate(review)
                write_yaml(release_path, review)
                result = validate(
                    self.validator_args(
                        args,
                        manifest,
                        bulk_release_review=release_path,
                        approved_validation=prior_validation,
                        output_name=f"release_metadata_{index}.yaml",
                    )
                )
                self.assertEqual("passed", result["technical_status"])
                self.assertEqual(
                    "stale", result["uploadability"]["bulk_release_review"]
                )
                self.assertIn(
                    "BULK_RELEASE_REVIEW_STALE", result["release_blocks"]
                )

    def test_validation_output_cannot_overwrite_prior_validation(self) -> None:
        args, manifest = self.generate_candidate()
        pending_args = self.validator_args(
            args, manifest, output_name="immutable_prior_validation.yaml"
        )
        pending = validate(pending_args)
        self.assertEqual("passed", pending["technical_status"])
        prior_validation = Path(pending_args.output)
        release_path = self.approve_release(
            args, manifest, approved_validation=prior_validation
        )
        second_args = self.validator_args(
            args,
            manifest,
            bulk_release_review=release_path,
            approved_validation=prior_validation,
            output_name="unused.yaml",
        )
        second_args.output = str(prior_validation)
        prior_hash = sha256_file(prior_validation)
        with self.assertRaises(ContractError) as caught:
            validate(second_args)
        self.assertEqual("VALIDATION_OUTPUT_PATH_CONFLICT", caught.exception.code)
        self.assertEqual(prior_hash, sha256_file(prior_validation))

    def test_processing_failure_maps_to_reviewable_retry_actions(self) -> None:
        args, manifest = self.generate_candidate()
        failed_action = "CREATE-KEYWORD-00"
        success_action = "CREATE-KEYWORD-01"
        rows_by_action = {
            item["action_id"]: item["excel_row"] for item in manifest["row_map"]
        }
        processing_report = self.root / "processing_report.csv"
        with processing_report.open("w", encoding="utf-8-sig", newline="") as handle:
            writer = csv.DictWriter(
                handle,
                fieldnames=[
                    "Excel Row",
                    "Status",
                    "Error Message",
                    "Campaign ID",
                    "Ad Group ID",
                ],
            )
            writer.writeheader()
            for action_id, excel_row in rows_by_action.items():
                writer.writerow(
                    {
                        "Excel Row": excel_row,
                        "Status": "Failed" if action_id == failed_action else "Success",
                        "Error Message": "Invalid bid" if action_id == failed_action else "",
                        "Campaign ID": (
                            "811111" if action_id in {"CREATE-CAMPAIGN", "CREATE-ADGROUP"} else ""
                        ),
                        "Ad Group ID": "822222" if action_id == "CREATE-ADGROUP" else "",
                    }
                )

        processing_ref = self.root / "processing_report_ref.yaml"
        write_yaml(
            processing_ref,
            {
                "schema_version": "1.0",
                "artifact_type": "amazon_ad_bulk_processing_report_ref",
                "source_bulk_sha256": manifest["bulk_file"]["sha256"],
                "processing_report_sha256": sha256_file(processing_report),
                "submission_reference": "TEST-SUBMISSION-001",
                "marketplace": "US",
                "advertising_account_id": "TEST-ACCOUNT-001",
                "downloaded_at": "2026-08-09T01:00:00Z",
            },
        )

        validation_args = self.validator_args(
            args,
            manifest,
            processing_report=processing_report,
            processing_report_ref=processing_ref,
        )
        result = validate(validation_args)
        self.assertEqual(
            result["processing_report"]["amazon_upload_status"],
            "processing_partial_failure",
        )
        self.assertTrue(result["processing_report"]["coverage_complete"])
        self.assertTrue(result["processing_report"]["binding_verified"])
        self.assertEqual(result["processing_report"]["retry_action_ids"], [failed_action])

        retry_path = self.root / "bulk_retry_actions.yaml"
        retry = build(Path(args.plan), Path(validation_args.output), retry_path)
        self.assertEqual(retry["retry_action_ids"], [failed_action])
        self.assertEqual(
            [row["action_id"] for row in retry["bulk_operations"]], [failed_action]
        )
        self.assertEqual(retry["status"], "blocked_parent_resolution_required")
        self.assertEqual(len(retry["parent_resolution_required"]), 2)
        self.assertEqual(retry["failure_evidence"][0]["error"], "Invalid bid")
        campaign_requirement = next(
            item
            for item in retry["parent_resolution_required"]
            if item["parent_type"] == "Campaign"
        )
        self.assertEqual(
            campaign_requirement["parent_processing_evidence"]["returned_ids"]["campaign id"],
            "811111",
        )

    def test_validator_rechecks_production_sku_asin_mapping(self) -> None:
        args, manifest = self.generate_candidate()
        plan = read_yaml(Path(args.plan))
        plan["sku_asin_map"]["REAL-CHILD-SKU"] = "NOT-AN-ASIN"
        self.sync_revised_plan(args, manifest, plan)
        result = validate(self.validator_args(args, manifest))
        self.assertEqual(result["technical_status"], "failed")
        self.assertIn("PRODUCTION_SKU_ASIN_UNVERIFIED", result["hard_blocks"])

    def test_manifest_counts_are_independently_reconciled(self) -> None:
        args, manifest = self.generate_candidate()
        manifest["actual_counts"]["total_rows"] = 64
        write_yaml(Path(args.manifest), manifest)
        result = validate(self.validator_args(args, manifest))
        self.assertEqual(result["technical_status"], "failed")
        self.assertIn("MANIFEST_COUNTS_MISMATCH", result["hard_blocks"])

    def test_empty_bulk_cannot_pass_with_self_consistent_empty_manifest(self) -> None:
        args, manifest = self.generate_candidate()
        bulk_path = Path(manifest["bulk_file"]["path"])
        workbook = openpyxl.load_workbook(bulk_path)
        worksheet = workbook["Sponsored Products Campaigns"]
        worksheet.delete_rows(2, worksheet.max_row - 1)
        workbook.save(bulk_path)
        workbook.close()
        manifest["row_map"] = []
        manifest["actual_counts"] = {
            "total_rows": 0,
            "by_entity": {},
            "by_operation": {},
            "daily_budget_sum": "0.00",
        }
        self.update_manifest_bulk_hash(args, manifest)
        result = validate(self.validator_args(args, manifest))
        self.assertEqual(result["technical_status"], "failed")
        self.assertIn("PLAN_TO_BULK_ROW_MISMATCH", result["hard_blocks"])
        self.assertIn("COUNT_MISMATCH", result["hard_blocks"])

    def test_not_processed_is_not_success_and_incomplete_report_is_unresolved(self) -> None:
        args, manifest = self.generate_candidate()
        first = manifest["row_map"][0]
        processing_report = self.root / "not_processed.csv"
        with processing_report.open("w", encoding="utf-8-sig", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=["Excel Row", "Status", "Error Message"])
            writer.writeheader()
            writer.writerow(
                {"Excel Row": first["excel_row"], "Status": "Not Processed", "Error Message": ""}
            )
        result = validate(
            self.validator_args(args, manifest, processing_report=processing_report)
        )
        processing = result["processing_report"]
        self.assertEqual(processing["success_count"], 0)
        self.assertEqual(processing["failure_count"], 1)
        self.assertFalse(processing["coverage_complete"])
        self.assertEqual(processing["amazon_upload_status"], "processing_report_unresolved")
        self.assertEqual(processing["retry_action_ids"], [first["action_id"]])

    def test_retry_builder_rejects_a_different_plan(self) -> None:
        args, manifest = self.generate_candidate()
        validation_path = self.root / "foreign_validation.yaml"
        write_yaml(
            validation_path,
            {
                "schema_version": "1.0",
                "artifact_type": "amazon_ad_bulk_validation",
                "plan_ref": manifest["plan_ref"],
                "bulk_file": manifest["bulk_file"],
                "processing_report": {
                    "provided": True,
                    "path": "foreign.csv",
                    "sha256": "sha256:" + "1" * 64,
                    "retry_action_ids": ["CREATE-KEYWORD-00"],
                },
            },
        )
        foreign_plan = read_yaml(Path(args.plan))
        foreign_plan["plan_id"] = "FOREIGN-PLAN"
        foreign_plan["bulk_operations"][3]["bid"] = 999
        foreign_plan["plan_hash"] = canonical_plan_hash(foreign_plan)
        foreign_plan_path = self.root / "foreign_plan.yaml"
        write_yaml(foreign_plan_path, foreign_plan)
        with self.assertRaises(ContractError) as caught:
            build(foreign_plan_path, validation_path, self.root / "unsafe_retry.yaml")
        self.assertEqual(caught.exception.code, "RETRY_PLAN_REF_MISMATCH")

    def test_hidden_config_sheet_removal_is_blocked(self) -> None:
        args, manifest = self.generate_candidate()
        bulk_path = Path(manifest["bulk_file"]["path"])
        workbook = openpyxl.load_workbook(bulk_path)
        workbook.remove(workbook["Config"])
        workbook.save(bulk_path)
        workbook.close()
        self.update_manifest_bulk_hash(args, manifest)
        result = validate(self.validator_args(args, manifest))
        self.assertIn("WORKBOOK_SHEET_STRUCTURE_MUTATED", result["hard_blocks"])

    def test_blank_header_column_insertion_is_blocked(self) -> None:
        args, manifest = self.generate_candidate()
        bulk_path = Path(manifest["bulk_file"]["path"])
        workbook = openpyxl.load_workbook(bulk_path)
        worksheet = workbook["Sponsored Products Campaigns"]
        worksheet.insert_cols(4)
        workbook.save(bulk_path)
        workbook.close()
        self.update_manifest_bulk_hash(args, manifest)
        result = validate(self.validator_args(args, manifest))
        self.assertIn("WORKBOOK_TEMPLATE_BASELINE_MUTATED", result["hard_blocks"])

    def test_non_operation_orphan_data_row_is_blocked(self) -> None:
        args, manifest = self.generate_candidate()
        bulk_path = Path(manifest["bulk_file"]["path"])
        workbook = openpyxl.load_workbook(bulk_path)
        worksheet = workbook["Sponsored Products Campaigns"]
        headers = [cell.value for cell in worksheet[1]]
        worksheet.cell(worksheet.max_row + 1, headers.index("Campaign Name") + 1, "ORPHAN")
        workbook.save(bulk_path)
        workbook.close()
        self.update_manifest_bulk_hash(args, manifest)
        result = validate(self.validator_args(args, manifest))
        self.assertIn("UNTRACKED_BULK_ROW_DATA", result["hard_blocks"])

    def test_invalid_row_map_is_a_structured_hard_block(self) -> None:
        args, manifest = self.generate_candidate()
        manifest["row_map"][0]["excel_row"] = "abc"
        write_yaml(Path(args.manifest), manifest)
        result = validate(self.validator_args(args, manifest))
        self.assertEqual(result["technical_status"], "failed")
        self.assertIn("MANIFEST_ROW_MAP_INVALID", result["hard_blocks"])

    def test_not_successful_is_failure_not_success(self) -> None:
        args, manifest = self.generate_candidate()
        first = manifest["row_map"][0]
        processing_report = self.root / "not_successful.csv"
        with processing_report.open("w", encoding="utf-8-sig", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=["Excel Row", "Status", "Error Message"])
            writer.writeheader()
            writer.writerow(
                {"Excel Row": first["excel_row"], "Status": "Not Successful", "Error Message": ""}
            )
        result = validate(
            self.validator_args(args, manifest, processing_report=processing_report)
        )
        self.assertEqual(result["processing_report"]["success_count"], 0)
        self.assertEqual(result["processing_report"]["failure_count"], 1)

    def test_processing_report_bulk_hash_mismatch_is_unresolved(self) -> None:
        args, manifest = self.generate_candidate()
        processing_report = self.root / "full_success.csv"
        with processing_report.open("w", encoding="utf-8-sig", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=["Excel Row", "Status", "Error Message"])
            writer.writeheader()
            for item in manifest["row_map"]:
                writer.writerow(
                    {"Excel Row": item["excel_row"], "Status": "Success", "Error Message": ""}
                )
        processing_ref = self.root / "wrong_processing_ref.yaml"
        write_yaml(
            processing_ref,
            {
                "source_bulk_sha256": "sha256:" + "0" * 64,
                "processing_report_sha256": sha256_file(processing_report),
                "submission_reference": "FOREIGN-SUBMISSION",
                "marketplace": "US",
                "advertising_account_id": "TEST-ACCOUNT-001",
            },
        )
        result = validate(
            self.validator_args(
                args,
                manifest,
                processing_report=processing_report,
                processing_report_ref=processing_ref,
            )
        )
        processing = result["processing_report"]
        self.assertFalse(processing["binding_verified"])
        self.assertIn("source_bulk_sha256 mismatch", processing["binding_issues"])
        self.assertEqual(processing["amazon_upload_status"], "processing_report_unresolved")


if __name__ == "__main__":
    unittest.main()
