#!/usr/bin/env python3
"""Regenerate the embedded Node bootstrap in orca-plugin.json from mcp/bootstrap.js.

Usage:
  python3 -I bin/build-embed.py            # write mcp/bootstrap-embedded.txt + orca-plugin.json
  python3 -I bin/build-embed.py --check    # verify both are up to date (exit 1 on drift)

The manifest only supports `command`/`args`/`env` (no platform override, no
variable substitution, no plugin-root placeholder), so the bootstrap source is
zlib-compressed and base64-encoded into one `node -e` argument (<= 4096 chars).
"""

from __future__ import annotations

import argparse
import base64
import json
import sys
import zlib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BOOTSTRAP_JS = ROOT / "mcp" / "bootstrap.js"
EMBEDDED_TXT = ROOT / "mcp" / "bootstrap-embedded.txt"
MANIFEST = ROOT / "orca-plugin.json"
MAX_ARG_CHARS = 4096


def _configure_stdio() -> None:
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace", newline="\n")
        except (AttributeError, ValueError, OSError):
            pass


def minify_source(source: str) -> str:
    """Safe, conservative minification: drop block/line comments and blank lines."""
    import re

    text = re.sub(r"/\*.*?\*/", "", source, flags=re.S)
    lines = []
    for line in text.splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("//"):
            continue
        lines.append(stripped)
    return "\n".join(lines) + "\n"


def make_loader(bootstrap_source: bytes) -> str:
    compressed = zlib.compress(bootstrap_source, level=9)
    encoded = base64.b64encode(compressed).decode("ascii")
    loader = (
        "const z=require('zlib');"
        "eval(z.inflateSync(Buffer.from('" + encoded + "','base64')).toString('utf8'))"
    )
    if len(loader) > MAX_ARG_CHARS:
        raise SystemExit(
            f"embedded bootstrap arg is {len(loader)} chars, exceeds manifest argument limit {MAX_ARG_CHARS}"
        )
    return loader


def render_embedded_txt(loader: str) -> str:
    return (
        "command: node\n"
        "args[0]: -e\n"
        "args[1] (loader: zlib.inflateSync + base64 of mcp/bootstrap.js):\n"
        f"{loader}\n"
    )


def main() -> int:
    _configure_stdio()
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true")
    args = ap.parse_args()
    source = minify_source(BOOTSTRAP_JS.read_text(encoding="utf-8")).encode("utf-8")
    loader = make_loader(source)
    embedded_txt = render_embedded_txt(loader)
    manifest_text = MANIFEST.read_text(encoding="utf-8")
    manifest = json.loads(manifest_text)
    servers = manifest.get("contributes", {}).get("mcpServers")
    if not isinstance(servers, list) or not servers:
        raise SystemExit("orca-plugin.json has no contributes.mcpServers entry")
    server = servers[0]
    changed = False
    if server.get("command") != "node":
        changed = True
        server["command"] = "node"
    new_args = ["-e", loader]
    if server.get("args") != new_args:
        changed = True
        server["args"] = new_args
    new_manifest = json.dumps(manifest, ensure_ascii=False, indent=2) + "\n"
    if args.check:
        errors = []
        if EMBEDDED_TXT.read_text(encoding="utf-8") != embedded_txt:
            errors.append("mcp/bootstrap-embedded.txt is out of date")
        if manifest_text != new_manifest:
            errors.append("orca-plugin.json embedded bootstrap/command is out of date")
        if errors:
            print(json.dumps({"ok": False, "errors": errors}, ensure_ascii=False, indent=2))
            return 1
        print(json.dumps({"ok": True, "loader_chars": len(loader), "up_to_date": True}, ensure_ascii=False, indent=2))
        return 0
    if not changed and EMBEDDED_TXT.is_file() and EMBEDDED_TXT.read_text(encoding="utf-8") == embedded_txt:
        print(json.dumps({"ok": True, "changed": False, "loader_chars": len(loader)}, ensure_ascii=False, indent=2))
        return 0
    EMBEDDED_TXT.write_text(embedded_txt, encoding="utf-8", newline="\n")
    MANIFEST.write_text(new_manifest, encoding="utf-8", newline="\n")
    print(json.dumps({"ok": True, "changed": True, "loader_chars": len(loader)}, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
