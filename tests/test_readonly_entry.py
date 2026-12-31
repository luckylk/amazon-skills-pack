#!/usr/bin/env python3
"""Offline tests for the read-only entry (CLI, MCP, bundle hashes, security, bootstrap).

Run from anywhere:
  python3 -I tests/test_readonly_entry.py
"""

from __future__ import annotations

import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CLI = ROOT / "bin" / "amazon-skills-cli"
SERVER = ROOT / "mcp" / "server.py"


def run_cli(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, "-I", str(CLI), *args],
        capture_output=True,
        text=True,
        encoding="utf-8",
        cwd=str(ROOT),
    )


def start_mcp(env: dict | None = None, command: list[str] | None = None):
    cmd = command or [sys.executable, "-I", str(SERVER)]
    proc = subprocess.Popen(
        cmd,
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        encoding="utf-8",
        env=env,
    )
    return proc


def rpc(proc, obj):
    proc.stdin.write(json.dumps(obj, ensure_ascii=False) + "\n")
    proc.stdin.flush()
    line = proc.stdout.readline()
    if not line:
        raise RuntimeError("MCP EOF: " + proc.stderr.read())
    return json.loads(line)


class ReadonlyEntryTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.manifest = {}
        for line in (ROOT / "manifest" / "BUNDLE_SHA256.txt").read_text(encoding="utf-8").splitlines():
            if line.strip():
                d, rel = line.split("  ", 1)
                cls.manifest[rel] = d

    def test_bundle_hashes_match_manifest(self):
        result = subprocess.run(
            [sys.executable, "-I", str(ROOT / "bin" / "verify-bundle.py")],
            capture_output=True,
            text=True,
            encoding="utf-8",
        )
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        data = json.loads(result.stdout)
        self.assertTrue(data["ok"])
        self.assertEqual(data["expected_files"], 263)
        self.assertEqual(data["matched"], 263)
        self.assertEqual(data["skill_md_count"], 28)
        self.assertEqual(data["contract_dirs"], ["_keyword_system_contract"])

    def test_cli_list_counts(self):
        r = run_cli("list")
        self.assertEqual(r.returncode, 0, r.stderr)
        data = json.loads(r.stdout)
        self.assertEqual(data["counts"]["skills"], 28)
        self.assertEqual(data["counts"]["contracts"], 1)
        self.assertEqual(data["counts"]["docs"], 26)
        ids = {s["id"] for s in data["skills"]}
        self.assertIn("codex-amazon-salon-quickstart", ids)
        self.assertIn("amazon-salon-workflow", ids)
        self.assertIn("_keyword_system_contract", ids)
        self.assertEqual(len(ids), 29)

    def test_all_28_skill_md_hashes(self):
        data = json.loads(run_cli("list").stdout)
        skills = [s for s in data["skills"] if s["kind"] == "skill"]
        self.assertEqual(len(skills), 28)
        for s in skills:
            r = run_cli("read", s["id"])
            self.assertEqual(r.returncode, 0, (s["id"], r.stderr))
            out = json.loads(r.stdout)
            self.assertEqual(out["sha256"], s["sha256"], s["id"])
            self.assertEqual(out["path"], s["entry_path"])
            self.assertIn("bundle/" + s["entry_path"], self.manifest)
            self.assertEqual(self.manifest["bundle/" + s["entry_path"]], out["sha256"])

    def test_guide_has_original_positions(self):
        r = run_cli("guide", "codex-amazon-salon-quickstart")
        self.assertEqual(r.returncode, 0, r.stderr)
        data = json.loads(r.stdout)
        entry = data["original_entry"]
        self.assertEqual(entry["sha256"], self.manifest["bundle/" + entry["bundle_path"]])
        self.assertEqual(entry["line_count"], 221)
        self.assertTrue(entry["frontmatter_range"]["start_line"] >= 1)
        self.assertGreater(len(data["original_text_positions"]["sections"]), 5)
        for sec in data["original_text_positions"]["sections"]:
            self.assertLessEqual(sec["line"], sec["end_line"])
        self.assertIn("references/single-point-routing.md", [f["path"] for f in data["referenced_skill_files"]])
        self.assertIn("guide_notice", data)
        r2 = run_cli("guide", "amazon-salon-workflow")
        self.assertEqual(r2.returncode, 0, r2.stderr)
        self.assertGreater(json.loads(r2.stdout)["original_entry"]["line_count"], 1000)

    def test_relative_dependency_read(self):
        r = run_cli("read", "amazon-sif-keyword-research", "references/sif_source_contract.md", "--start", "1", "--end", "3")
        self.assertEqual(r.returncode, 0, r.stderr)
        data = json.loads(r.stdout)
        self.assertEqual(data["range"], {"start_line": 1, "end_line": 3})
        self.assertIn("SIF", data["text"])
        self.assertEqual(len(data["sha256"]), 64)

    def test_bundle_read_docs(self):
        r = run_cli("bundle-read", "03_口令台/00_口令台_总目录.md")
        self.assertEqual(r.returncode, 0, r.stderr)
        data = json.loads(r.stdout)
        self.assertTrue(data["path"].startswith("bundle/03_口令台/"))
        self.assertEqual(data["sha256"], self.manifest["bundle/03_口令台/00_口令台_总目录.md"])

    def test_cli_security_errors(self):
        cases = [
            ("read", "no-such-skill"),
            ("read", "amazon-salon-workflow", "../../orca-plugin.json"),
            ("read", "amazon-salon-workflow", "/etc/passwd"),
            ("bundle-read", "../orca-plugin.json"),
            ("bundle-read", "/etc/passwd"),
            ("bundle-read", "02_工具包/Codex亚马逊实战_工具包_2026-0822/Codex亚马逊实战_工具包/assets/fonts/Inter-Regular.ttf"),
            ("bundle-read", "00_先读我_学员包总说明.md", "--start", "0"),
        ]
        for args in cases:
            r = run_cli(*args)
            self.assertEqual(r.returncode, 2, args)
            err = json.loads(r.stderr)
            self.assertFalse(err["ok"], args)
            self.assertTrue(err["error"]["code"].startswith("E_"), args)

    def test_mcp_protocol_and_errors(self):
        p = start_mcp()
        try:
            init = rpc(p, {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {"protocolVersion": "2025-06-18", "capabilities": {}, "clientInfo": {"name": "t", "version": "1"}}})
            self.assertEqual(init["result"]["serverInfo"]["name"], "amazon-skills-pack")
            p.stdin.write(json.dumps({"jsonrpc": "2.0", "method": "notifications/initialized"}) + "\n")
            p.stdin.flush()
            tools = rpc(p, {"jsonrpc": "2.0", "id": 2, "method": "tools/list"})
            self.assertEqual([t["name"] for t in tools["result"]["tools"]], ["list_skills", "read_skill", "build_skill_guide", "read_bundle"])
            res = rpc(p, {"jsonrpc": "2.0", "id": 3, "method": "tools/call", "params": {"name": "list_skills", "arguments": {}}})
            self.assertFalse(res["result"]["isError"])
            data = json.loads(res["result"]["content"][0]["text"])
            self.assertEqual(data["counts"]["skills"], 28)
            g = rpc(p, {"jsonrpc": "2.0", "id": 4, "method": "tools/call", "params": {"name": "build_skill_guide", "arguments": {"skill": "codex-amazon-salon-quickstart"}}})
            gd = json.loads(g["result"]["content"][0]["text"])
            self.assertEqual(gd["original_entry"]["sha256"], self.manifest["bundle/" + gd["original_entry"]["bundle_path"]])
            bad = rpc(p, {"jsonrpc": "2.0", "id": 5, "method": "tools/call", "params": {"name": "read_bundle", "arguments": {"path": "../orca-plugin.json"}}})
            self.assertTrue(bad["result"]["isError"])
            self.assertEqual(json.loads(bad["result"]["content"][0]["text"])["error"]["code"], "E_PATH_FORBIDDEN")
            bad2 = rpc(p, {"jsonrpc": "2.0", "id": 6, "method": "tools/call", "params": {"name": "read_skill", "arguments": {"skill": "amazon-listing-copywriter", "path": "../amazon-sif-keyword-research/SKILL.md"}}})
            self.assertTrue(bad2["result"]["isError"])
            bad3 = rpc(p, {"jsonrpc": "2.0", "id": 7, "method": "tools/call", "params": {"name": "read_skill", "arguments": {"skill": "no-such-skill"}}})
            self.assertTrue(bad3["result"]["isError"])
            unknown = rpc(p, {"jsonrpc": "2.0", "id": 8, "method": "unknown/method"})
            self.assertEqual(unknown["error"]["code"], -32601)
            p.stdin.close()
            self.assertEqual(p.wait(timeout=5), 0)
        finally:
            if p.poll() is None:
                p.kill()
            for stream in (p.stdin, p.stdout, p.stderr):
                try:
                    stream.close()
                except Exception:
                    pass

    def test_no_execution_or_network_imports(self):
        import ast

        forbidden_modules = {"subprocess", "socket", "urllib", "requests", "http", "ftplib", "telnetlib", "asyncio", "multiprocessing", "ctypes"}
        forbidden_calls = {"eval", "exec", "compile", "__import__"}
        for rel in ("lib/skillpack.py", "mcp/server.py"):
            source = (ROOT / rel).read_text(encoding="utf-8")
            tree = ast.parse(source)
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

    def test_bootstrap_locates_installed_layout(self):
        manifest = json.loads((ROOT / "orca-plugin.json").read_text(encoding="utf-8"))
        server = manifest["contributes"]["mcpServers"][0]
        args = server["args"]
        self.assertEqual(server["command"], "node")
        self.assertEqual(args[0], "-e")
        self.assertEqual(len(args), 2)
        self.assertNotIn("/home/", args[1])
        self.assertNotIn("/tmp/", args[1])
        self.assertNotIn("C:\\", args[1])
        node = shutil.which("node")
        if not node:
            self.skipTest("node is not installed on this machine")
        with tempfile.TemporaryDirectory(prefix="askp-home-") as td:
            cfg = Path(td) / ".config" / "orca" / "plugins" / "luckylk.amazon-skills-pack"
            h = cfg / ("a" * 64)
            h.parent.mkdir(parents=True, exist_ok=True)
            os.symlink(ROOT, h)
            (cfg / "current").write_text("a" * 64, encoding="utf-8")
            env = {
                "PATH": os.environ.get("PATH", "/usr/bin:/bin"),
                "HOME": td,
                "XDG_CONFIG_HOME": str(Path(td) / ".config"),
            }
            p = start_mcp(env=env, command=[node, *args])
            try:
                init = rpc(p, {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {"protocolVersion": "2024-11-05", "capabilities": {}, "clientInfo": {"name": "t", "version": "1"}}})
                self.assertEqual(init["result"]["protocolVersion"], "2024-11-05")
                res = rpc(p, {"jsonrpc": "2.0", "id": 2, "method": "tools/call", "params": {"name": "list_skills", "arguments": {}}})
                data = json.loads(res["result"]["content"][0]["text"])
                self.assertEqual(data["counts"]["skills"], 28)
                p.stdin.close()
                self.assertEqual(p.wait(timeout=5), 0)
            finally:
                if p.poll() is None:
                    p.kill()
                for stream in (p.stdin, p.stdout, p.stderr):
                    try:
                        stream.close()
                    except Exception:
                        pass


if __name__ == "__main__":
    unittest.main(verbosity=2)
