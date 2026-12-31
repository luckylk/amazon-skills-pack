#!/usr/bin/env python3
"""Locate this plugin folder without hardcoding machine paths, then start mcp/server.py.

Orca's `contributes.mcpServers` copies command/args literally and does not
substitute a plugin-root variable (verified in Orca 1.4.326). An installed
folder plugin lives under the Orca user-data plugins directory as
`<plugins>/<pluginKey>/<contentHash>/` with a `current` pointer file.
Set ORCA_AMAZON_SKILLS_PLUGIN_DIR when running a development folder directly.
"""

from __future__ import annotations

import json
import os
import runpy
import sys


def find_plugin_root() -> str | None:
    candidates: list[str] = []
    env_root = os.environ.get("ORCA_AMAZON_SKILLS_PLUGIN_DIR")
    if env_root:
        candidates.append(env_root)
    home = os.path.expanduser("~")
    xdg = os.environ.get("XDG_CONFIG_HOME") or os.path.join(home, ".config")
    bases = []
    for base in (os.path.join(xdg, "orca", "plugins"), os.path.join(home, ".config", "orca", "plugins")):
        if base not in bases:
            bases.append(base)
    for base in bases:
        try:
            keys = sorted(os.listdir(base), reverse=True)
        except OSError:
            continue
        for key in keys:
            key_dir = os.path.join(base, key)
            if not os.path.isdir(key_dir):
                continue
            try:
                with open(os.path.join(key_dir, "current"), encoding="utf-8") as fh:
                    pointer = fh.read().strip()
                if pointer:
                    candidates.append(os.path.join(key_dir, pointer))
            except OSError:
                pass
            try:
                for sub in sorted(os.listdir(key_dir), reverse=True):
                    sub_dir = os.path.join(key_dir, sub)
                    if os.path.isdir(sub_dir):
                        candidates.append(sub_dir)
            except OSError:
                pass
    for candidate in candidates:
        manifest = os.path.join(candidate, "orca-plugin.json")
        server = os.path.join(candidate, "mcp", "server.py")
        try:
            with open(manifest, encoding="utf-8") as fh:
                data = json.load(fh)
        except Exception:  # noqa: BLE001
            continue
        if isinstance(data, dict) and data.get("id") == "amazon-skills-pack" and os.path.isfile(server):
            return candidate
    return None


def main() -> int:
    sys.dont_write_bytecode = True
    root = find_plugin_root()
    if root is None:
        sys.stderr.write(
            "amazon-skills-pack MCP: plugin folder not found. "
            "Install the plugin under Orca's plugins folder or set ORCA_AMAZON_SKILLS_PLUGIN_DIR.\n"
        )
        return 2
    server = os.path.join(root, "mcp", "server.py")
    sys.argv = [server] + sys.argv[1:]
    runpy.run_path(server, run_name="__main__")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
