#!/usr/bin/env python3
"""Cross-platform regression tests (Windows/macOS/Linux path logic, Node MCP, encodings).

Run from anywhere:
  python3 -I tests/test_cross_platform.py

The host is Linux; Windows/macOS behavior is covered by pure path/platform unit
tests and platform-parameterized bootstrap search. Node.js is optional: Node-only
cases skip when `node` is not installed.
"""

from __future__ import annotations

import importlib.util
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
NODE = shutil.which("node")
SERVER_PY = ROOT / "mcp" / "server.py"
SERVER_JS = ROOT / "mcp" / "server.js"
CLI_PY = ROOT / "bin" / "amazon-skills-cli"
CLI_JS = ROOT / "bin" / "amazon-skills-cli.js"
MANIFEST = json.loads((ROOT / "orca-plugin.json").read_text(encoding="utf-8"))
MCP_SERVER = MANIFEST["contributes"]["mcpServers"][0]


def run_bytes(cmd, env=None, input_bytes=None, cwd=None):
    return subprocess.run(
        cmd,
        input=input_bytes,
        capture_output=True,
        env=env,
        cwd=str(cwd) if cwd else None,
    )


def clean_env(**extra):
    env = {"PATH": os.environ.get("PATH", "/usr/bin:/bin"), "HOME": tempfile.gettempdir()}
    env.update(extra)
    return env


def rpc_session(cmd, requests, env=None):
    payload = "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in requests).encode("utf-8")
    result = run_bytes(cmd, env=env, input_bytes=payload)
    lines = [json.loads(line.decode("utf-8")) for line in result.stdout.splitlines() if line.strip()]
    return result, lines


def normalize_rpc(obj):
    """Normalize tool-call content text so Python/Node JSON whitespace does not matter."""
    if isinstance(obj, dict) and isinstance(obj.get("result"), dict):
        result = dict(obj["result"])
        content = result.get("content")
        if isinstance(content, list):
            new_content = []
            for item in content:
                if isinstance(item, dict) and item.get("type") == "text":
                    try:
                        parsed = json.loads(item["text"])
                    except Exception:  # noqa: BLE001
                        parsed = item["text"]
                    new_content.append({"type": "text", "parsed": parsed})
                else:
                    new_content.append(item)
            result["content"] = new_content
        return {**obj, "result": result}
    return obj


def load_python_bootstrap():
    spec = importlib.util.spec_from_file_location("askp_bootstrap", ROOT / "mcp" / "bootstrap.py")
    mod = importlib.util.module_from_spec(spec)
    assert spec and spec.loader
    spec.loader.exec_module(mod)
    return mod


class CrossPlatformTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.bootstrap_py = load_python_bootstrap()

    def _require_node(self):
        if not NODE:
            self.skipTest("node is not installed on this machine")
        return NODE

    def _make_installed_layout(self, home: Path, kind: str) -> Path:
        if kind == "linux":
            plugins = home / ".config" / "orca" / "plugins"
        elif kind == "darwin":
            plugins = home / "Library" / "Application Support" / "orca" / "plugins"
        else:
            plugins = home / "AppData" / "Roaming" / "orca" / "plugins"
        key_dir = plugins / "luckylk.amazon-skills-pack"
        hash_dir = key_dir / ("e" * 64)
        hash_dir.parent.mkdir(parents=True, exist_ok=True)
        os.symlink(ROOT, hash_dir)
        (key_dir / "current").write_text("e" * 64, encoding="utf-8")
        return hash_dir

    def _copy_plugin(self, parent: Path, name: str = "amazon-skills-pack") -> Path:
        dest = parent / name
        shutil.copytree(
            ROOT,
            dest,
            symlinks=True,
            ignore=shutil.ignore_patterns(".git", "__pycache__", ".pytest_cache", ".mypy_cache"),
        )
        return dest

    # ---- manifest / embedded bootstrap -------------------------------------------- #
    def test_manifest_is_cross_platform_node_entry(self):
        self.assertEqual(MANIFEST["version"], "0.2.1")
        version_json = json.loads((ROOT / "manifest" / "VERSION.json").read_text(encoding="utf-8"))
        self.assertEqual(version_json["plugin"]["version"], "0.2.1")
        self.assertEqual(MCP_SERVER["command"], "node")
        self.assertEqual(len(MCP_SERVER["args"]), 2)
        self.assertEqual(MCP_SERVER["args"][0], "-e")
        loader = MCP_SERVER["args"][1]
        self.assertLessEqual(len(loader), 4096)
        for forbidden in ("/home/", "/tmp/", "C:\\", "python3"):
            self.assertNotIn(forbidden, loader)
        check = subprocess.run(
            [sys.executable, "-I", str(ROOT / "bin" / "build-embed.py"), "--check"],
            capture_output=True,
            text=True,
            encoding="utf-8",
        )
        self.assertEqual(check.returncode, 0, check.stdout + check.stderr)
        embedded = (ROOT / "mcp" / "bootstrap-embedded.txt").read_text(encoding="utf-8")
        self.assertIn("command: node", embedded)
        self.assertIn("args[0]: -e", embedded)
        self.assertIn(loader, embedded)

    # ---- Node MCP server parity ---------------------------------------------------- #
    def test_node_mcp_matches_python_mcp(self):
        node = self._require_node()
        requests = [
            {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {"protocolVersion": "2025-06-18", "capabilities": {}, "clientInfo": {"name": "t", "version": "1"}}},
            {"jsonrpc": "2.0", "method": "notifications/initialized"},
            {"jsonrpc": "2.0", "id": 2, "method": "tools/list"},
            {"jsonrpc": "2.0", "id": 3, "method": "tools/call", "params": {"name": "list_skills", "arguments": {}}},
            {"jsonrpc": "2.0", "id": 4, "method": "tools/call", "params": {"name": "build_skill_guide", "arguments": {"skill": "codex-amazon-salon-quickstart"}}},
            {"jsonrpc": "2.0", "id": 5, "method": "tools/call", "params": {"name": "read_skill", "arguments": {"skill": "amazon-sif-keyword-research", "path": "references/sif_source_contract.md", "start_line": 1, "end_line": 3}}},
            {"jsonrpc": "2.0", "id": 6, "method": "tools/call", "params": {"name": "read_skill", "arguments": {"skill": "amazon-listing-copywriter", "path": "../amazon-sif-keyword-research/SKILL.md"}}},
            {"jsonrpc": "2.0", "id": 7, "method": "tools/call", "params": {"name": "read_bundle", "arguments": {"path": "03_口令台/00_口令台_总目录.md"}}},
            {"jsonrpc": "2.0", "id": 8, "method": "tools/call", "params": {"name": "read_bundle", "arguments": {"path": "../orca-plugin.json"}}},
            {"jsonrpc": "2.0", "id": 9, "method": "tools/call", "params": {"name": "read_bundle", "arguments": {"path": "02_工具包/Codex亚马逊实战_工具包_2026-0822/Codex亚马逊实战_工具包/assets/fonts/Inter-Regular.ttf"}}},
            {"jsonrpc": "2.0", "id": 10, "method": "tools/call", "params": {"name": "no_such_tool", "arguments": {}}},
            {"jsonrpc": "2.0", "id": 11, "method": "unknown/method"},
            {"jsonrpc": "2.0", "id": 12, "method": "ping"},
        ]
        py_result, py_lines = rpc_session([sys.executable, "-I", "-B", str(SERVER_PY)], requests)
        js_result, js_lines = rpc_session([node, str(SERVER_JS)], requests)
        self.assertEqual(py_result.returncode, 0, py_result.stderr.decode("utf-8", "replace"))
        self.assertEqual(js_result.returncode, 0, js_result.stderr.decode("utf-8", "replace"))
        self.assertEqual(len(py_lines), len(js_lines))
        self.assertEqual([normalize_rpc(x) for x in py_lines], [normalize_rpc(x) for x in js_lines])

    def test_node_mcp_content_length_framing_and_utf8(self):
        node = self._require_node()
        body = json.dumps({"jsonrpc": "2.0", "id": 7, "method": "tools/call", "params": {"name": "read_bundle", "arguments": {"path": "00_先读我_学员包总说明.md", "start_line": 1, "end_line": 2}}}, ensure_ascii=False).encode("utf-8")
        framed = f"Content-Length: {len(body)}\r\n\r\n".encode("ascii") + body + b"\n"
        result = run_bytes([node, str(SERVER_JS)], input_bytes=framed)
        self.assertEqual(result.returncode, 0, result.stderr.decode("utf-8", "replace"))
        line = result.stdout.splitlines()[0]
        text = line.decode("utf-8")
        obj = json.loads(text)
        tool_text = obj["result"]["content"][0]["text"]
        self.assertIn("学员包", tool_text)

    def test_python_server_and_cli_force_utf8_on_windows_like_locale(self):
        env = clean_env(PYTHONIOENCODING="ascii", LANG="C", LC_ALL="C")
        requests = [
            {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {"protocolVersion": "2025-06-18", "capabilities": {}, "clientInfo": {"name": "t", "version": "1"}}},
            {"jsonrpc": "2.0", "id": 2, "method": "tools/call", "params": {"name": "list_skills", "arguments": {}}},
        ]
        result, lines = rpc_session([sys.executable, "-I", "-B", str(SERVER_PY)], requests, env=env)
        self.assertEqual(result.returncode, 0, result.stderr.decode("utf-8", "replace"))
        text = result.stdout.decode("utf-8")
        self.assertIn("亚马逊", text)
        self.assertEqual(len(lines), 2)
        cli = run_bytes([sys.executable, "-I", "-B", str(CLI_PY), "bundle-read", "03_口令台/00_口令台_总目录.md"], env=env)
        self.assertEqual(cli.returncode, 0, cli.stderr.decode("utf-8", "replace"))
        cli_data = json.loads(cli.stdout.decode("utf-8"))
        self.assertIn("口令台", cli_data["text"])

    # ---- bootstrap path logic ------------------------------------------------------ #
    def test_python_bootstrap_user_data_dirs_all_platforms(self):
        b = self.bootstrap_py
        win = b.user_data_dirs(
            "win32",
            {"APPDATA": r"C:\Users\Alice\AppData\Roaming", "LOCALAPPDATA": r"C:\Users\Alice\AppData\Local"},
            r"C:\Users\Alice",
        )
        self.assertEqual(win[0], r"C:\Users\Alice\AppData\Roaming\orca")
        self.assertIn(r"C:\Users\Alice\AppData\Roaming\Orca", win)
        self.assertIn(r"C:\Users\Alice\AppData\Local\orca", win)
        self.assertIn(r"C:\Users\Alice\.orca", win)
        win_fallback = b.user_data_dirs("win32", {}, r"C:\Users\Bob")
        self.assertEqual(win_fallback[0], r"C:\Users\Bob\AppData\Roaming\orca")
        self.assertEqual(b._env_get({"AppData": r"C:\x"}, "APPDATA", "win32"), r"C:\x")
        mac = b.user_data_dirs("darwin", {}, "/Users/alice")
        self.assertIn("/Users/alice/Library/Application Support/orca", mac)
        self.assertIn("/Users/alice/Library/Application Support/Orca", mac)
        linux = b.user_data_dirs("linux", {}, "/home/alice")
        self.assertIn("/home/alice/.config/orca", linux)
        xdg = b.user_data_dirs("linux", {"XDG_CONFIG_HOME": "/tmp/xdg"}, "/home/alice")
        self.assertIn("/tmp/xdg/orca", xdg)
        override = b.user_data_dirs("win32", {"ORCA_USER_DATA_PATH": r"D:\orca-data"}, r"C:\Users\Alice")
        self.assertEqual(override[0], r"D:\orca-data")

    def test_python_bootstrap_finds_layouts_for_linux_macos_windows(self):
        b = self.bootstrap_py
        for kind, platform_name in (("linux", "linux"), ("darwin", "darwin"), ("windows", "win32")):
            with tempfile.TemporaryDirectory(prefix="askp-boot-") as td:
                home = Path(td) / "home"
                home.mkdir()
                installed = self._make_installed_layout(home, kind)
                if kind == "linux":
                    found = b.find_plugin_root(platform="linux", env={"HOME": str(home)}, home=str(home))
                elif kind == "darwin":
                    found = b.find_plugin_root(platform="darwin", env={"HOME": str(home)}, home=str(home))
                else:
                    # Temp dirs live on the host POSIX filesystem; point ORCA_USER_DATA_PATH at it.
                    found = b.find_plugin_root(
                        platform="win32",
                        env={"ORCA_USER_DATA_PATH": str(home / "AppData" / "Roaming" / "orca"), "HOME": str(home)},
                        home=str(home),
                    )
                self.assertEqual(found, str(installed), (kind, platform_name))

    def test_node_bootstrap_user_data_dirs_all_platforms(self):
        node = self._require_node()
        script = (
            "const b=require(process.argv[1]);"
            "console.log(JSON.stringify({"
            "win:b.userDataDirs('win32',{APPDATA:'C:\\\\Users\\\\Alice\\\\AppData\\\\Roaming',LOCALAPPDATA:'C:\\\\Users\\\\Alice\\\\AppData\\\\Local'},'C:\\\\Users\\\\Alice'),"
            "winCase:b.userDataDirs('win32',{AppData:'C:\\\\Users\\\\Alice\\\\AppData\\\\Roaming'},'C:\\\\Users\\\\Alice'),"
            "mac:b.userDataDirs('darwin',{},'/Users/alice'),"
            "linux:b.userDataDirs('linux',{},'/home/alice'),"
            "xdg:b.userDataDirs('linux',{XDG_CONFIG_HOME:'/tmp/xdg'},'/home/alice'),"
            "orca:b.userDataDirs('win32',{ORCA_USER_DATA_PATH:'D:\\\\orca-data'},'C:\\\\Users\\\\Alice')"
            "}));"
        )
        result = run_bytes([node, "-e", script, str(ROOT / "mcp" / "bootstrap.js")])
        self.assertEqual(result.returncode, 0, result.stderr.decode("utf-8", "replace"))
        data = json.loads(result.stdout.decode("utf-8"))
        self.assertEqual(data["win"][0], r"C:\Users\Alice\AppData\Roaming\orca")
        self.assertIn(r"C:\Users\Alice\AppData\Roaming\Orca", data["win"])
        self.assertIn(r"C:\Users\Alice\AppData\Local\orca", data["win"])
        self.assertIn(r"C:\Users\Alice\.orca", data["win"])
        self.assertEqual(data["win"][0], data["winCase"][0])
        self.assertIn("/Users/alice/Library/Application Support/orca", data["mac"])
        self.assertIn("/home/alice/.config/orca", data["linux"])
        self.assertIn("/tmp/xdg/orca", data["xdg"])
        self.assertEqual(data["orca"][0], r"D:\orca-data")

    def test_embedded_bootstrap_finds_linux_and_macos_layouts_and_overrides(self):
        node = self._require_node()
        loader = [node, *MCP_SERVER["args"]]
        requests = [
            {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {"protocolVersion": "2024-11-05", "capabilities": {}, "clientInfo": {"name": "t", "version": "1"}}},
            {"jsonrpc": "2.0", "id": 2, "method": "tools/call", "params": {"name": "list_skills", "arguments": {}}},
        ]
        # Linux XDG layout + macOS "Application Support" layout (via ORCA_USER_DATA_PATH on Linux).
        for kind in ("linux", "darwin"):
            with tempfile.TemporaryDirectory(prefix="askp-emb-") as td:
                home = Path(td) / "home"
                home.mkdir()
                self._make_installed_layout(home, kind)
                env = clean_env(HOME=str(home), XDG_CONFIG_HOME=str(home / ".config"))
                if kind == "darwin":
                    env.pop("XDG_CONFIG_HOME", None)
                    env["ORCA_USER_DATA_PATH"] = str(home / "Library" / "Application Support" / "orca")
                result, lines = rpc_session(loader, requests, env=env)
                self.assertEqual(result.returncode, 0, (kind, result.stderr.decode("utf-8", "replace")))
                self.assertEqual(lines[0]["result"]["serverInfo"]["name"], "amazon-skills-pack")
                data = json.loads(lines[1]["result"]["content"][0]["text"])
                self.assertEqual(data["counts"]["skills"], 28)
        # Explicit override works without installing anything.
        with tempfile.TemporaryDirectory(prefix="askp-emb-") as td:
            env = clean_env(HOME=td, XDG_CONFIG_HOME=str(Path(td) / ".config"), ORCA_AMAZON_SKILLS_PLUGIN_DIR=str(ROOT))
            result, lines = rpc_session(loader, requests, env=env, )
            self.assertEqual(result.returncode, 0, result.stderr.decode("utf-8", "replace"))
            self.assertEqual(len(lines), 2)
        # Missing plugin -> exit 2 and actionable bilingual message listing searched paths.
        with tempfile.TemporaryDirectory(prefix="askp-emb-miss-") as td:
            env = clean_env(HOME=td, XDG_CONFIG_HOME=str(Path(td) / ".config"))
            result = run_bytes(loader, env=env, cwd=Path(td))
            self.assertEqual(result.returncode, 2)
            err = result.stderr.decode("utf-8")
            self.assertIn("plugin folder not found", err)
            self.assertIn("ORCA_AMAZON_SKILLS_PLUGIN_DIR", err)
            self.assertIn("中文", err)
            self.assertIn(".config", err)

    def test_node_bootstrap_windows_search_with_user_data_override(self):
        node = self._require_node()
        with tempfile.TemporaryDirectory(prefix="askp-emb-win-") as td:
            home = Path(td) / "home"
            home.mkdir()
            installed = self._make_installed_layout(home, "windows")
            user_data = home / "AppData" / "Roaming" / "orca"
            script = (
                "const b=require(process.argv[1]);"
                "const r=b.findPluginRoot({platform:'win32',env:{ORCA_USER_DATA_PATH:process.argv[2]},home:process.argv[3]});"
                "console.log(JSON.stringify(r));"
            )
            result = run_bytes([node, "-e", script, str(ROOT / "mcp" / "bootstrap.js"), str(user_data), str(home)])
            self.assertEqual(result.returncode, 0, result.stderr.decode("utf-8", "replace"))
            data = json.loads(result.stdout.decode("utf-8"))
            self.assertEqual(data["root"], str(installed))

    # ---- CLI / scripts ------------------------------------------------------------- #
    def test_node_cli_matches_python_cli(self):
        node = self._require_node()
        cases = [
            ("list",),
            ("guide", "codex-amazon-salon-quickstart"),
            ("read", "amazon-sif-keyword-research", "references/sif_source_contract.md", "--start", "1", "--end", "3"),
            ("read", "amazon-salon-workflow", "SKILL.md", "--start", "1", "--end", "2", "--numbered"),
            ("bundle-read", "03_口令台/00_口令台_总目录.md"),
            ("read", "amazon-listing-copywriter", "C:/Windows/win.ini"),
            ("read", "amazon-listing-copywriter", r"..\orca-plugin.json"),
            ("bundle-read", "../orca-plugin.json"),
            ("bundle-read", "/etc/passwd"),
        ]
        for args in cases:
            py = run_bytes([sys.executable, "-I", "-B", str(CLI_PY), *args])
            js = run_bytes([node, str(CLI_JS), *args])
            self.assertEqual(py.returncode, js.returncode, args)
            if py.returncode == 0:
                self.assertEqual(json.loads(py.stdout.decode("utf-8")), json.loads(js.stdout.decode("utf-8")), args)
            else:
                self.assertEqual(json.loads(py.stderr.decode("utf-8")), json.loads(js.stderr.decode("utf-8")), args)

    def test_node_cli_delegates_s2_commands_to_python(self):
        node = self._require_node()
        js = run_bytes([node, str(CLI_JS), "chains"])
        py = run_bytes([sys.executable, "-I", "-B", str(CLI_PY), "chains"])
        self.assertEqual(js.returncode, 0, js.stderr.decode("utf-8", "replace"))
        self.assertEqual(json.loads(js.stdout.decode("utf-8")), json.loads(py.stdout.decode("utf-8")))

    def test_node_verify_bundle_matches_python(self):
        node = self._require_node()
        py = run_bytes([sys.executable, "-I", "-B", str(ROOT / "bin" / "verify-bundle.py")])
        js = run_bytes([node, str(ROOT / "bin" / "verify-bundle.js")])
        self.assertEqual(py.returncode, 0, py.stderr.decode("utf-8", "replace"))
        self.assertEqual(js.returncode, 0, js.stderr.decode("utf-8", "replace"))
        self.assertEqual(json.loads(py.stdout.decode("utf-8")), json.loads(js.stdout.decode("utf-8")))

    def test_node_prepare_trial_in_space_and_chinese_path(self):
        node = self._require_node()
        with tempfile.TemporaryDirectory(prefix="askp-cn-") as td:
            copy = self._copy_plugin(Path(td), "插件 副本")
            result = run_bytes([node, str(copy / "bin" / "prepare_trial.js"), "--quiet"], cwd=copy)
            self.assertEqual(result.returncode, 0, result.stderr.decode("utf-8", "replace"))
            for rel in (
                "bot/claude-worker-spec-start.txt",
                "bot/claude-worker-spec-liuwen.txt",
                "bot/claude-worker-spec.txt",
                "bot/bot-message-start.txt",
                "bot/bot-message-liuwen.txt",
                "bot/bot-message.txt",
                "mcp/claude-mcp-config.json",
            ):
                self.assertTrue((copy / rel).is_file(), rel)
            cfg = json.loads((copy / "mcp" / "claude-mcp-config.json").read_text(encoding="utf-8"))
            entry = cfg["mcpServers"]["amazon-practical-skills"]
            self.assertTrue(Path(entry["command"]).is_file())
            self.assertTrue(Path(entry["args"][0]).is_file())
            spec = (copy / "bot" / "claude-worker-spec-start.txt").read_text(encoding="utf-8")
            self.assertNotIn("__TRIAL_DIR__", spec)
            self.assertNotIn("__CLI_CMD__", spec)
            self.assertIn("插件 副本", spec)
            # Python prepare_trial.py must also work on the same copy.
            py = run_bytes([sys.executable, "-I", "-B", str(copy / "bin" / "prepare_trial.py"), "--quiet"], cwd=copy)
            self.assertEqual(py.returncode, 0, py.stderr.decode("utf-8", "replace"))
            # Node MCP server reads Chinese bundle paths from the copy.
            requests = [{"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": {"name": "read_bundle", "arguments": {"path": "03_口令台/00_口令台_总目录.md", "start_line": 1, "end_line": 3}}}]
            res, lines = rpc_session([node, str(copy / "mcp" / "server.js")], requests)
            self.assertEqual(res.returncode, 0, res.stderr.decode("utf-8", "replace"))
            data = json.loads(lines[0]["result"]["content"][0]["text"])
            self.assertIn("口令台", data["text"])

    def test_posix_shell_scripts_and_missing_runtime_diagnostics(self):
        with tempfile.TemporaryDirectory(prefix="askp-sh-") as td:
            copy = self._copy_plugin(Path(td))
            # start message generation (uses node when available)
            res = run_bytes(["/bin/sh", str(copy / "bot" / "make-bot-message.sh"), "start"], cwd=copy)
            self.assertEqual(res.returncode, 0, res.stderr.decode("utf-8", "replace"))
            out = res.stdout.decode("utf-8")
            self.assertIn("worker-start", out)
            self.assertNotIn("__TRIAL_DIR__", out)
            self.assertNotIn("__CLI_CMD__", out)
            # prepare-trial.sh works through node or python fallback
            res = run_bytes(["/bin/sh", str(copy / "bin" / "prepare-trial.sh"), "--quiet"], cwd=copy)
            self.assertEqual(res.returncode, 0, res.stderr.decode("utf-8", "replace"))
            # run-mcp-server works with node
            req = json.dumps({"jsonrpc": "2.0", "id": 1, "method": "ping"}) + "\n"
            res = run_bytes(["/bin/sh", str(copy / "bin" / "run-mcp-server")], input_bytes=req.encode("utf-8"), cwd=copy)
            self.assertEqual(res.returncode, 0, res.stderr.decode("utf-8", "replace"))
            self.assertEqual(json.loads(res.stdout.decode("utf-8"))["result"], {})
            # run-mcp-server falls back to Python when node is not on PATH
            res = run_bytes(
                ["/bin/sh", str(copy / "bin" / "run-mcp-server")],
                input_bytes=req.encode("utf-8"),
                env={"PATH": "/usr/bin:/bin", "HOME": td},
                cwd=copy,
            )
            self.assertEqual(res.returncode, 0, res.stderr.decode("utf-8", "replace"))
            self.assertEqual(json.loads(res.stdout.decode("utf-8"))["result"], {})
            # Missing runtime: actionable bilingual error (no guessing / no silent failure)
            res = run_bytes(
                ["/bin/sh", str(copy / "bin" / "run-mcp-server")],
                env={"PATH": "/nonexistent", "HOME": td},
                cwd=copy,
            )
            self.assertEqual(res.returncode, 127)
            err = res.stderr.decode("utf-8")
            self.assertIn("Node.js 12+", err)
            self.assertIn("未找到", err)

    def test_windows_cmd_wrappers_and_templates(self):
        for rel in (
            "bin/_runtime.cmd",
            "bin/run-mcp-server.cmd",
            "bin/prepare-trial.cmd",
            "bin/verify-bundle.cmd",
            "bin/amazon-skills-cli.cmd",
            "bot/make-bot-message.cmd",
        ):
            path = ROOT / rel
            self.assertTrue(path.is_file(), rel)
            data = path.read_bytes()
            data.decode("ascii")
            self.assertIn(b"\r\n", data)
        runtime = (ROOT / "bin" / "_runtime.cmd").read_text(encoding="ascii")
        for needle in ("where node", "py -3", "python", "python3", "SKPK_NODE", "SKPK_PYTHON"):
            self.assertIn(needle, runtime)
        self.assertIn("mcp\\server.js", (ROOT / "bin" / "run-mcp-server.cmd").read_text(encoding="ascii"))
        self.assertIn("prepare_trial.js", (ROOT / "bin" / "prepare-trial.cmd").read_text(encoding="ascii"))
        self.assertIn("verify-bundle.js", (ROOT / "bin" / "verify-bundle.cmd").read_text(encoding="ascii"))
        self.assertIn("amazon-skills-cli", (ROOT / "bin" / "amazon-skills-cli.cmd").read_text(encoding="ascii"))
        for rel in (
            "bot/claude-worker-spec-start.template.txt",
            "bot/claude-worker-spec-liuwen.template.txt",
            "bot/claude-worker-spec-s2.template.txt",
            "bot/bot-message-s2.template.txt",
        ):
            text = (ROOT / rel).read_text(encoding="utf-8")
            self.assertIn("__CLI_CMD__", text, rel)
            self.assertNotIn("python3 -I", text, rel)


    def test_export_script_syncs_without_touching_git(self):
        with tempfile.TemporaryDirectory(prefix="askp-exp-") as td:
            dest = Path(td) / "export"
            (dest / ".git").mkdir(parents=True)
            (dest / ".git" / "HEAD").write_text("ref: refs/heads/main\n", encoding="utf-8")
            (dest / "stale.txt").write_text("stale", encoding="utf-8")
            result = run_bytes(
                [sys.executable, "-I", str(ROOT / "bin" / "export-github.py"), "--source", str(ROOT), "--dest", str(dest)]
            )
            self.assertEqual(result.returncode, 0, result.stderr.decode("utf-8", "replace") + result.stdout.decode("utf-8", "replace"))
            data = json.loads(result.stdout.decode("utf-8"))
            self.assertTrue(data["ok"])
            self.assertEqual(data["version"], "0.2.1")
            self.assertTrue((dest / ".git" / "HEAD").is_file())
            self.assertFalse((dest / "stale.txt").exists())
            exported_manifest = json.loads((dest / "orca-plugin.json").read_text(encoding="utf-8"))
            self.assertEqual(exported_manifest, MANIFEST)
            self.assertTrue(os.access(dest / "bin" / "run-mcp-server", os.X_OK))
            self.assertTrue(os.access(dest / "mcp" / "server.js", os.X_OK))
            bundle_py = dest / "bundle" / "02_工具包" / "Codex亚马逊实战_工具包_2026-0822" / "Codex亚马逊实战_工具包" / "scripts" / "sorftime_mcp.py"
            self.assertFalse(os.access(bundle_py, os.X_OK))
            self.assertFalse((dest / "__pycache__").exists())
            self.assertTrue((dest / "mcp" / "server.js").is_file())
            self.assertTrue((dest / "CHANGELOG.md").is_file())

    def test_shell_scripts_are_posix_not_bash_only(self):
        for rel in ("bin/run-mcp-server", "bin/prepare-trial.sh", "bot/make-bot-message.sh"):
            text = (ROOT / rel).read_text(encoding="utf-8")
            self.assertTrue(text.startswith("#!/bin/sh"), rel)
            self.assertNotIn("BASH_SOURCE", text, rel)
            self.assertNotIn("[[ ", text, rel)
            self.assertTrue(
                "command -v python3" in text or "find_python" in text,
                rel,
            )


if __name__ == "__main__":
    unittest.main(verbosity=2)
