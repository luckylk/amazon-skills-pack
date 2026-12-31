#!/usr/bin/env python3
"""Prepare local trial files (bot specs, Bot copyable messages, Claude MCP config).

Run after unzipping: python3 -I bin/prepare_trial.py
Only writes generated helper files under bot/ and mcp/; never modifies bundle/.
"""

from __future__ import annotations

import argparse
import json
import shutil
import sys
from pathlib import Path

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[1]


def _configure_stdio() -> None:
    for _stream in (sys.stdout, sys.stderr):
        try:
            _stream.reconfigure(encoding="utf-8", errors="replace", newline="\n")
        except (AttributeError, ValueError, OSError):
            pass


_configure_stdio()
sys.path.insert(0, str(ROOT / "bin"))
import importlib.util

_spec = importlib.util.spec_from_file_location("verify_bundle", ROOT / "bin" / "verify-bundle.py")
verify_bundle = importlib.util.module_from_spec(_spec)
assert _spec and _spec.loader
_spec.loader.exec_module(verify_bundle)


def _cli_command(root: Path) -> str:
    """Command prefix that works on this machine without assuming python3 exists."""
    posix_root = root.as_posix()
    node_bin = shutil.which("node")
    node_cli = root / "bin" / "amazon-skills-cli.js"
    if node_bin and node_cli.is_file():
        return f'node "{posix_root}/bin/amazon-skills-cli.js"'
    py = Path(sys.executable or "python3").as_posix()
    return f'"{py}" -I -B "{posix_root}/bin/amazon-skills-cli"'


def _render(template: str, mapping: dict[str, str]) -> str:
    out = template
    for key, value in mapping.items():
        out = out.replace(key, value)
    return out


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--quiet", action="store_true")
    args = parser.parse_args()
    result = verify_bundle.verify()
    if not result["ok"]:
        print(json.dumps(result, ensure_ascii=False, indent=2), file=sys.stderr)
        return 1
    root = str(ROOT)
    mapping = {"__TRIAL_DIR__": root, "__CLI_CMD__": _cli_command(ROOT)}
    bot_dir = ROOT / "bot"
    mcp_dir = ROOT / "mcp"
    for mode in ("start", "liuwen"):
        tpl_path = bot_dir / f"claude-worker-spec-{mode}.template.txt"
        if not tpl_path.is_file():
            print(f"missing template: {tpl_path}", file=sys.stderr)
            return 1
        rendered = _render(tpl_path.read_text(encoding="utf-8"), mapping)
        (bot_dir / f"claude-worker-spec-{mode}.txt").write_text(rendered, encoding="utf-8")
        msg_tpl = bot_dir / f"bot-message-{mode}.template.txt"
        if msg_tpl.is_file():
            (bot_dir / f"bot-message-{mode}.txt").write_text(
                _render(msg_tpl.read_text(encoding="utf-8"), mapping), encoding="utf-8"
            )
    (bot_dir / "claude-worker-spec.txt").write_text(
        (bot_dir / "claude-worker-spec-start.txt").read_text(encoding="utf-8"), encoding="utf-8"
    )
    (bot_dir / "bot-message.txt").write_text(
        (bot_dir / "bot-message-start.txt").read_text(encoding="utf-8"), encoding="utf-8"
    )
    server_js = mcp_dir / "server.js"
    node_bin = shutil.which("node") if server_js.is_file() else None
    if node_bin:
        # Prefer the Node.js server (no Python dependency, same read-only tools).
        mcp_entry = {"command": node_bin, "args": [str(server_js)]}
    else:
        # Fall back to the current working Python interpreter (no "python3" assumption).
        mcp_entry = {"command": sys.executable, "args": ["-I", "-B", str(mcp_dir / "server.py")]}
    mcp_config = {"mcpServers": {"amazon-practical-skills": mcp_entry}}
    (mcp_dir / "claude-mcp-config.json").write_text(
        json.dumps(mcp_config, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    if not args.quiet:
        print(
            json.dumps(
                {
                    "ok": True,
                    "trial_dir": root,
                    "bundle_verified": True,
                    "bundle_files": result["matched"],
                    "skill_md_count": result["skill_md_count"],
                    "generated": [
                        "bot/claude-worker-spec-start.txt",
                        "bot/claude-worker-spec-liuwen.txt",
                        "bot/claude-worker-spec.txt",
                        "bot/bot-message-start.txt",
                        "bot/bot-message-liuwen.txt",
                        "bot/bot-message.txt",
                        "mcp/claude-mcp-config.json",
                    ],
                },
                ensure_ascii=False,
                indent=2,
            )
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
