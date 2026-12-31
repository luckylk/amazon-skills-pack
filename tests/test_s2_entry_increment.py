#!/usr/bin/env python3
"""Offline tests for the 0.2.0 S2 local JSON compatibility increment.

Run from anywhere:
  python3 -I tests/test_s2_entry_increment.py

The historical read-only run is located through $AMAZON_SKILLS_HISTORY_RUN or by
walking up from this plugin/trial directory. Tests never write into the run;
they only use temporary store directories.
"""

from __future__ import annotations

import ast
import hashlib
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CLI = ROOT / "bin" / "amazon-skills-cli"
CHAIN_ID = "gou131-history-sif-s2"


def run_cli(*args: str, env: dict | None = None) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, "-I", "-B", str(CLI), *args],
        capture_output=True,
        text=True,
        encoding="utf-8",
        cwd=str(ROOT),
        env=env,
    )


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def find_history_run() -> Path | None:
    env = os.environ.get("AMAZON_SKILLS_HISTORY_RUN")
    if env:
        p = Path(env)
        if p.is_dir():
            return p.resolve()
    cur = ROOT
    for _ in range(10):
        cand = cur / "product_runs" / "gou131_history_rehearsal"
        if cand.is_dir():
            return cand.resolve()
        if cur.parent == cur:
            break
        cur = cur.parent
    return None


class S2EntryIncrementTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.manifest = {}
        for line in (ROOT / "manifest" / "BUNDLE_SHA256.txt").read_text(encoding="utf-8").splitlines():
            if line.strip():
                digest, rel = line.split("  ", 1)
                cls.manifest[rel] = digest
        cls.history_run = find_history_run()

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory(prefix="askp-s2-store-")
        self.store = Path(self._tmp.name)

    def tearDown(self):
        self._tmp.cleanup()

    def _require_history(self) -> Path:
        if self.history_run is None:
            self.skipTest("historical run not found; set AMAZON_SKILLS_HISTORY_RUN")
        return self.history_run

    def _select(self, project: str = "gou131", store: Path | None = None) -> dict:
        run = self._require_history()
        r = run_cli(
            "select",
            CHAIN_ID,
            "--project",
            project,
            "--run-dir",
            str(run),
            "--store-dir",
            str(store or self.store),
        )
        self.assertEqual(r.returncode, 0, r.stderr)
        return json.loads(r.stdout)

    def test_chains_exposes_only_the_s2_chain(self):
        r = run_cli("chains")
        self.assertEqual(r.returncode, 0, r.stderr)
        data = json.loads(r.stdout)
        self.assertTrue(data["ok"])
        self.assertEqual([c["id"] for c in data["chains"]], [CHAIN_ID])
        self.assertEqual(data["plugin"]["version"], "0.2.0")
        self.assertGreaterEqual(data["chains"][0]["required_reads_count"], 10)
        self.assertGreaterEqual(data["chains"][0]["stop_point_anchors_count"], 5)
        self.assertIn("不定义业务步骤", data["notice"])

    def test_select_resolves_original_reads_and_stop_points(self):
        data = self._select()
        reads = data["required_reads"]
        self.assertGreaterEqual(len(reads), 10)
        skill_ids = {r.get("skill") for r in reads if r.get("skill")}
        for required in (
            "amazon-salon-workflow",
            "amazon-sif-keyword-research",
            "_keyword_system_contract",
            "amazon-listing-copywriter",
            "github-tabler-html-report",
        ):
            self.assertIn(required, skill_ids)
        for item in reads:
            self.assertEqual(len(item["sha256"]), 64)
            self.assertIn(item["bundle_path"], self.manifest)
            self.assertEqual(self.manifest[item["bundle_path"]], item["sha256"])
            self.assertGreater(item["line_count"], 0)
            self.assertTrue(item["role"])
        # stop points are actual lines in the original text (not hardcoded numbers)
        self.assertGreaterEqual(len(data["stop_points"]), 6)
        labels = " ".join(s["label"] for s in data["stop_points"])
        self.assertIn("导词表", labels)
        self.assertIn("显式豁免", labels)
        self.assertIn("审核 ①", labels)
        for sp in data["stop_points"]:
            self.assertIn(sp["bundle_path"], self.manifest)
            self.assertEqual(self.manifest[sp["bundle_path"]], sp["sha256"])
            rw = sp["read_with"]
            if rw["tool"] == "read_skill":
                r = run_cli(
                    "read",
                    rw["arguments"]["skill"],
                    rw["arguments"]["path"],
                    "--start",
                    str(sp["line"]),
                    "--end",
                    str(sp["line"]),
                )
            else:
                r = run_cli(
                    "bundle-read",
                    rw["arguments"]["path"],
                    "--start",
                    str(sp["line"]),
                    "--end",
                    str(sp["line"]),
                )
            self.assertEqual(r.returncode, 0, (sp, r.stderr))
            out = json.loads(r.stdout)
            self.assertEqual(out["sha256"], sp["sha256"])
            self.assertIn(sp["anchor_text"], out["text"])
            self.assertEqual(out["range"]["start_line"], sp["line"])

    def test_existing_readonly_cli_reads_s2_skill_and_contract(self):
        cases = [
            ("amazon-sif-keyword-research", None, "bundle/" + "02_工具包/Codex亚马逊实战_工具包_2026-0822/Codex亚马逊实战_工具包/skills/amazon-sif-keyword-research/SKILL.md"),
            ("amazon-sif-keyword-research", "references/sif_source_contract.md", None),
            ("_keyword_system_contract", "references/keyword_package_2_contract.md", None),
            ("amazon-listing-copywriter", None, None),
        ]
        for skill, path, explicit_bundle in cases:
            args = ["read", skill] + ([path] if path else [])
            r = run_cli(*args)
            self.assertEqual(r.returncode, 0, (args, r.stderr))
            out = json.loads(r.stdout)
            self.assertEqual(len(out["sha256"]), 64)
            if explicit_bundle:
                self.assertEqual(out["sha256"], self.manifest[explicit_bundle])
            self.assertGreater(out["full_line_count"], 20)
            self.assertIn("text", out)
        # relative dependency of the control skill and SIF references are readable
        r = run_cli("read", "amazon-salon-workflow", "references/s2-keyword-copy-path.md")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("三文件夹自动检测", json.loads(r.stdout)["text"])

    def test_select_preserves_historical_conclusions_verbatim(self):
        run = self._require_history()
        s2_acc = json.loads((run / "生成报告" / "阶段_S2_acceptance_check.yaml").read_text(encoding="utf-8"))
        review_src = json.loads((run / "生成报告" / "strategy_review.yaml").read_text(encoding="utf-8"))
        ws_text = (run / "workflow_state.yaml").read_text(encoding="utf-8")
        data = self._select()
        by_id = {r["review_id"]: r for r in data["pending_reviews"]}
        gate = next(i for i in s2_acc["gate_items"] if i["item"] == "retention_rate_v2_6_gate")
        item = by_id["gate:S2:retention_rate_v2_6_gate"]
        self.assertEqual(item["status"], gate["status"])
        self.assertEqual(item["evidence"], gate["evidence"])
        self.assertIn("14.52%", item["evidence"])
        self.assertIn("15%", item["evidence"])
        self.assertEqual(data["original_pending_reviews"][0]["review_id"], "strategy_review:ADS-GOU131-US-REHEARSAL-20261230")
        sr_item = by_id["strategy_review:ADS-GOU131-US-REHEARSAL-20261230"]
        self.assertEqual(sr_item["status"], review_src["strategy_review"]["status"])
        self.assertEqual(sr_item["pending_reason"], review_src["strategy_review"]["pending_reason"])
        self.assertIsNone(sr_item["reviewed_by"])
        # S2 status and blocked reason come verbatim from the original run workflow_state
        self.assertIn("S2:", ws_text)
        self.assertEqual(
            data["original_progress"]["stage_acceptance"]["S2"]["status"],
            "conditional_complete_with_quant_gate_conflict_not_formal_pass",
        )
        self.assertIn("14.52%", data["original_progress"]["stage_acceptance"]["S2"]["blocked_reason"])
        # the interface never asserts approval/pass or execution
        self.assertFalse(data["approval_or_pass_asserted_by_interface"])
        self.assertEqual(data["execution"], "not_executed_by_interface")
        self.assertTrue(data["blocked_without_user_reply"])
        self.assertFalse(data["handoff_ready_for_original_skill"])
        session = json.loads(Path(data["store"]["session_path"]).read_text(encoding="utf-8"))
        self.assertEqual(session["run_dir_access"], "read_only")
        self.assertEqual(session["run_dir"], str(run))

    def test_cross_process_resume_and_no_decision_without_explicit_user_reply(self):
        run = self._require_history()
        watched = [
            run / "workflow_state.yaml",
            run / "生成报告" / "阶段_S2_acceptance_check.yaml",
            run / "生成报告" / "strategy_review.yaml",
            run / "生成报告" / "06_关键词库报告_sif.md",
            run / "_NEXT_S2到S3.md",
        ]
        before = {str(p): sha256_file(p) for p in watched}
        self._select()

        # process B: fresh Python process resumes from the session file
        r = run_cli("resume", "--project", "gou131", "--store-dir", str(self.store))
        self.assertEqual(r.returncode, 0, r.stderr)
        first = json.loads(r.stdout)
        self.assertTrue(first["blocked"])
        self.assertTrue(first["blocked_without_user_reply"])
        self.assertIn("awaiting_explicit_user_reply_for", first["blocked_reason"])
        self.assertTrue(first["required_reads_verified"])
        self.assertGreaterEqual(len(first["unresolved_review_ids"]), 2)
        self.assertFalse(first["approval_or_pass_asserted_by_interface"])

        # no explicit reply -> refused, nothing recorded
        r_empty = run_cli(
            "decide", "--project", "gou131", "--store-dir", str(self.store),
            "--review-id", "gate:S2:retention_rate_v2_6_gate", "--user-reply", "   ",
        )
        self.assertEqual(r_empty.returncode, 2)
        self.assertEqual(json.loads(r_empty.stderr)["error"]["code"], "E_USER_REPLY_REQUIRED")
        r_unknown = run_cli(
            "decide", "--project", "gou131", "--store-dir", str(self.store),
            "--review-id", "no-such-review", "--user-reply", "测试答复",
        )
        self.assertEqual(r_unknown.returncode, 2)
        self.assertEqual(json.loads(r_unknown.stderr)["error"]["code"], "E_REVIEW_NOT_FOUND")

        reply = "我先不豁免；保持待审核，等待补充真实资料。"
        r_dec = run_cli(
            "decide", "--project", "gou131", "--store-dir", str(self.store),
            "--review-id", "gate:S2:retention_rate_v2_6_gate",
            "--user-reply", reply, "--message-id", "unit-test-msg-1",
        )
        self.assertEqual(r_dec.returncode, 0, r_dec.stderr)
        recorded = json.loads(r_dec.stdout)["recorded"]
        self.assertEqual(recorded["user_reply"], reply)
        self.assertEqual(recorded["user_reply_sha256"], hashlib.sha256(reply.encode("utf-8")).hexdigest())
        self.assertFalse(recorded["interpreted"])
        self.assertFalse(recorded["applied_to_original_run"])
        self.assertEqual(recorded["source_message_id"], "unit-test-msg-1")

        # process C: fresh process sees the recorded reply; other pending items still block
        r2 = run_cli("resume", "--project", "gou131", "--store-dir", str(self.store))
        self.assertEqual(r2.returncode, 0, r2.stderr)
        second = json.loads(r2.stdout)
        self.assertNotIn("gate:S2:retention_rate_v2_6_gate", second["unresolved_review_ids"])
        self.assertTrue(second["blocked_without_user_reply"])
        self.assertTrue(second["blocked"])
        self.assertFalse(second["changed_since_select"]["workflow_state"])
        gate_view = next(x for x in second["pending_reviews"] if x["review_id"] == "gate:S2:retention_rate_v2_6_gate")
        self.assertTrue(gate_view["has_fresh_explicit_reply"])
        self.assertEqual(gate_view["recorded_explicit_replies"][0]["user_reply"], reply)
        self.assertEqual(gate_view["evidence"], json.loads((run / "生成报告" / "阶段_S2_acceptance_check.yaml").read_text(encoding="utf-8"))["gate_items"][2]["evidence"])
        self.assertEqual(second["original_progress"]["stage_acceptance"]["S2"]["status"], "conditional_complete_with_quant_gate_conflict_not_formal_pass")
        self.assertFalse(second["approval_or_pass_asserted_by_interface"])

        # process D: pending command is read-only and shows the same unresolved state
        r3 = run_cli("pending", "--project", "gou131", "--store-dir", str(self.store))
        self.assertEqual(r3.returncode, 0, r3.stderr)
        pend = json.loads(r3.stdout)
        self.assertTrue(pend["blocked_without_user_reply"])
        self.assertEqual(pend["pending_reviews"][0]["kind"], "strategy_review")
        self.assertEqual(pend["pending_reviews"][0]["status"], "pending")

        # original run files were not modified by any command
        after = {str(p): sha256_file(p) for p in watched}
        self.assertEqual(before, after)

    def test_reports_query_and_read_by_project(self):
        self._select()
        r = run_cli("reports", "--project", "gou131", "--store-dir", str(self.store))
        self.assertEqual(r.returncode, 0, r.stderr)
        data = json.loads(r.stdout)
        paths = {x["path"] for x in data["reports"]}
        for expected in (
            "生成报告/06_关键词库报告_sif.md",
            "生成报告/07_Listing文案.md",
            "生成报告/阶段_S2_acceptance_check.yaml",
            "生成报告/strategy_review.yaml",
            "生成报告/keyword_package_sif.yaml",
            "_NEXT_S2到S3.md",
            "workflow_state.yaml",
        ):
            self.assertIn(expected, paths)
        for item in data["reports"]:
            self.assertEqual(len(item["sha256"]), 64)
            self.assertGreater(item["size"], 0)

        r_search = run_cli("reports", "--project", "gou131", "--store-dir", str(self.store), "--search", "14.52%")
        self.assertEqual(r_search.returncode, 0, r_search.stderr)
        found = json.loads(r_search.stdout)
        found_paths = {x["path"] for x in found["reports"]}
        self.assertIn("生成报告/06_关键词库报告_sif.md", found_paths)
        self.assertIn("_NEXT_S2到S3.md", found_paths)
        first = next(x for x in found["reports"] if x["path"] == "生成报告/06_关键词库报告_sif.md")
        self.assertTrue(any("14.52%" in m["text"] for m in first["matches"]))

        r_md = run_cli("reports", "--project", "gou131", "--store-dir", str(self.store), "--ext", "md")
        self.assertEqual(r_md.returncode, 0, r_md.stderr)
        md = json.loads(r_md.stdout)
        self.assertTrue(md["reports"])
        self.assertTrue(all(x["ext"] == ".md" for x in md["reports"]))

        r_read = run_cli(
            "report-read", "--project", "gou131", "--store-dir", str(self.store),
            "--path", "生成报告/06_关键词库报告_sif.md", "--start", "1", "--end", "5",
        )
        self.assertEqual(r_read.returncode, 0, r_read.stderr)
        out = json.loads(r_read.stdout)
        self.assertEqual(out["range"], {"start_line": 1, "end_line": 5})
        self.assertIn("SIF", out["text"])
        listed = next(x for x in data["reports"] if x["path"] == "生成报告/06_关键词库报告_sif.md")
        self.assertEqual(out["sha256"], listed["sha256"])

        for bad in (
            "../workflow_state.yaml",
            "读取记录/skill_text/copywriter.md",
            "/etc/passwd",
            "生成报告/../../orca-plugin.json",
        ):
            r_bad = run_cli(
                "report-read", "--project", "gou131", "--store-dir", str(self.store), "--path", bad
            )
            self.assertEqual(r_bad.returncode, 2, bad)
            self.assertEqual(json.loads(r_bad.stderr)["error"]["code"], "E_PATH_FORBIDDEN", bad)

    def test_handoff_contains_orca_delegation_and_read_only_instructions(self):
        data = self._select()
        spec = Path(data["delegation"]["spec_file"])
        msg = Path(data["delegation"]["bot_message_file"])
        self.assertTrue(spec.is_file())
        self.assertTrue(msg.is_file())
        spec_text = spec.read_text(encoding="utf-8")
        msg_text = msg.read_text(encoding="utf-8")
        for needle in (
            "amazon-salon-workflow",
            "amazon-sif-keyword-research",
            "_keyword_system_contract",
            "amazon-listing-copywriter",
            "github-tabler-html-report",
            "resume",
            "pending_reviews",
            "不运行 bundle 内任何脚本",
            "不联网",
            "不修改原 run",
        ):
            self.assertIn(needle, spec_text)
        self.assertIn("orca orchestration worker-start", msg_text)
        self.assertIn(f"--spec-file '{spec}'", msg_text)
        self.assertIn("orca worktree ps --json", msg_text)
        self.assertIn("不要替我批准", msg_text)
        self.assertTrue(Path(data["store"]["entry_json_path"]).is_file())
        entry = json.loads(Path(data["store"]["entry_json_path"]).read_text(encoding="utf-8"))
        self.assertEqual(entry["chain"]["id"], CHAIN_ID)
        self.assertFalse(entry["approval_or_pass_asserted_by_interface"])

    def test_static_boundaries_and_no_hardcoded_gate_in_new_code(self):
        rel = "lib/entrypack.py"
        source = (ROOT / rel).read_text(encoding="utf-8")
        tree = ast.parse(source)
        forbidden_modules = {"subprocess", "socket", "urllib", "requests", "http", "ftplib", "telnetlib", "asyncio", "multiprocessing", "ctypes", "sqlite3"}
        forbidden_calls = {"eval", "exec", "compile", "__import__"}
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    self.assertNotIn(alias.name.split(".")[0], forbidden_modules, f"{rel} imports {alias.name}")
            elif isinstance(node, ast.ImportFrom):
                mod = (node.module or "").split(".")[0]
                self.assertNotIn(mod, forbidden_modules, f"{rel} imports from {node.module}")
            elif isinstance(node, ast.Call) and isinstance(node.func, ast.Name):
                self.assertNotIn(node.func.id, forbidden_calls, f"{rel} calls {node.func.id}")
            elif isinstance(node, ast.Attribute) and node.attr in {"system", "popen", "remove", "unlink", "rmdir"}:
                self.fail(f"{rel} uses forbidden attribute {node.attr}")
        for forbidden_text in ("pipeline", "amazon-ai-workbench", "bot_s2_job", "14.52", "15%", "0.15"):
            self.assertNotIn(forbidden_text, source)
        chains_text = (ROOT / "entry" / "chains.json").read_text(encoding="utf-8")
        self.assertNotIn("15%", chains_text)
        self.assertNotIn("14.52", chains_text)
        self.assertNotIn("retention", chains_text)


if __name__ == "__main__":
    unittest.main(verbosity=2)
