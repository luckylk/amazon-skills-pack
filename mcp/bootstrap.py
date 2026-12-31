#!/usr/bin/env python3
"""Locate this plugin folder without hardcoding machine paths, then start mcp/server.py.

Orca's `contributes.mcpServers` copies command/args literally and does not
substitute a plugin-root variable (verified in Orca 1.4.326). A folder or Git
plugin is installed under the Orca user-data directory as
`<userData>/plugins/<pluginKey>/<contentHash>/` with a `current` pointer file.

User-data locations resolved by Orca/Electron:
  Windows: %APPDATA%\\orca (fallback %USERPROFILE%\\AppData\\Roaming\\orca, %LOCALAPPDATA%\\orca)
  macOS:   ~/Library/Application Support/orca
  Linux:   $XDG_CONFIG_HOME/orca or ~/.config/orca

This Python bootstrap is kept for direct/local use and as a reference; the
manifest now launches the Node.js port (mcp/bootstrap.js -> mcp/server.js) so
the plugin does not require Python on Windows. Set ORCA_AMAZON_SKILLS_PLUGIN_DIR
when running a development or unzipped folder directly.
"""

from __future__ import annotations

import json
import ntpath
import os
import posixpath
import runpy
import sys
from pathlib import Path

PLUGIN_ID = "amazon-skills-pack"


def _configure_stdio() -> None:
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace", newline="\n")
        except (AttributeError, ValueError, OSError):
            pass


def _env_get(env: dict[str, str], name: str, platform: str) -> str | None:
    if name in env and env[name] is not None:
        return env[name]
    if platform == "win32":
        lower = name.lower()
        for key, value in env.items():
            if key.lower() == lower and value is not None:
                return value
    return None


def _home_dir(platform: str, env: dict[str, str], home: str | None) -> str:
    if home:
        return home
    if platform == "win32":
        profile = _env_get(env, "USERPROFILE", platform)
        if profile:
            return profile
    home_env = _env_get(env, "HOME", platform)
    if home_env:
        return home_env
    return os.path.expanduser("~")


def user_data_dirs(
    platform: str | None = None,
    env: dict[str, str] | None = None,
    home: str | None = None,
) -> list[str]:
    """Return candidate Orca user-data directories for the given platform."""
    plat = platform or ("win32" if sys.platform.startswith("win") else "darwin" if sys.platform == "darwin" else "linux")
    environ = dict(os.environ) if env is None else env
    home_path = _home_dir(plat, environ, home)
    pjoin = ntpath.join if plat == "win32" else posixpath.join
    dirs: list[str] = []

    def add(value: str | None) -> None:
        if value and value not in dirs:
            dirs.append(value)

    add(_env_get(environ, "ORCA_USER_DATA_PATH", plat))
    if plat == "win32":
        appdata = _env_get(environ, "APPDATA", plat) or pjoin(home_path, "AppData", "Roaming")
        local = _env_get(environ, "LOCALAPPDATA", plat) or pjoin(home_path, "AppData", "Local")
        add(pjoin(appdata, "orca"))
        add(pjoin(appdata, "Orca"))
        add(pjoin(local, "orca"))
        add(pjoin(local, "Orca"))
        add(pjoin(home_path, ".orca"))
    elif plat == "darwin":
        add(pjoin(home_path, "Library", "Application Support", "orca"))
        add(pjoin(home_path, "Library", "Application Support", "Orca"))
    else:
        xdg = _env_get(environ, "XDG_CONFIG_HOME", plat)
        if xdg:
            add(pjoin(xdg, "orca"))
            add(pjoin(xdg, "Orca"))
        add(pjoin(home_path, ".config", "orca"))
        add(pjoin(home_path, ".config", "Orca"))
        add(pjoin(home_path, ".orca"))
    return dirs


def plugin_search_dirs(
    platform: str | None = None,
    env: dict[str, str] | None = None,
    home: str | None = None,
    extra_candidates: list[str] | None = None,
) -> list[str]:
    plat = platform or ("win32" if sys.platform.startswith("win") else "darwin" if sys.platform == "darwin" else "linux")
    environ = dict(os.environ) if env is None else env
    dirs: list[str] = []

    def add(value: str | None) -> None:
        if value and value not in dirs:
            dirs.append(value)

    add(_env_get(environ, "ORCA_AMAZON_SKILLS_PLUGIN_DIR", plat))
    for user_data in user_data_dirs(plat, environ, home):
        add(os.path.join(user_data, "plugins"))
    for candidate in extra_candidates or []:
        add(candidate)
    return dirs


def _valid_plugin_dir(candidate: str) -> bool:
    manifest = os.path.join(candidate, "orca-plugin.json")
    server = os.path.join(candidate, "mcp", "server.py")
    try:
        with open(manifest, encoding="utf-8") as fh:
            data = json.load(fh)
    except Exception:  # noqa: BLE001
        return False
    return isinstance(data, dict) and data.get("id") == PLUGIN_ID and os.path.isfile(server)


def _candidates_from_plugins_dir(plugins_dir: str) -> list[str]:
    candidates: list[str] = []

    def add(value: str) -> None:
        if value and value not in candidates:
            candidates.append(value)

    add(plugins_dir)
    try:
        keys = sorted(os.listdir(plugins_dir), reverse=True)
    except OSError:
        return candidates
    for key in keys:
        key_dir = os.path.join(plugins_dir, key)
        if not os.path.isdir(key_dir):
            continue
        add(key_dir)
        current_path = os.path.join(key_dir, "current")
        try:
            if os.path.isdir(current_path):
                add(current_path)
            else:
                with open(current_path, encoding="utf-8") as fh:
                    pointer = fh.read().strip()
                if pointer:
                    add(os.path.join(key_dir, pointer))
        except OSError:
            pass
        try:
            for sub in sorted(os.listdir(key_dir), reverse=True):
                sub_dir = os.path.join(key_dir, sub)
                if os.path.isdir(sub_dir):
                    add(sub_dir)
        except OSError:
            pass
    return candidates


def find_plugin_root(
    platform: str | None = None,
    env: dict[str, str] | None = None,
    home: str | None = None,
    extra_candidates: list[str] | None = None,
) -> str | None:
    extras: list[str] = []
    try:
        script_root = str(Path(__file__).resolve().parents[1])
        extras.append(script_root)
    except Exception:  # noqa: BLE001
        pass
    try:
        extras.append(os.getcwd())
    except OSError:
        pass
    extras.extend(extra_candidates or [])
    for search_dir in plugin_search_dirs(platform, env, home, extras):
        if _valid_plugin_dir(search_dir):
            return search_dir
        if not os.path.isdir(search_dir):
            continue
        for candidate in _candidates_from_plugins_dir(search_dir):
            if _valid_plugin_dir(candidate):
                return candidate
    return None


def missing_root_message(searched: list[str]) -> str:
    lines = [
        "amazon-skills-pack MCP: plugin folder not found.",
        "  中文：未找到 amazon-skills-pack 插件目录（缺少 orca-plugin.json 或 mcp/server.py）。",
        "  Fix / 解决方法:",
        "    1) In Orca: Settings -> Plugins -> install/enable amazon-skills-pack, then restart the agent/MCP connection.",
        "       在 Orca 中安装/启用 amazon-skills-pack 插件后，重新连接 MCP 或新开会话。",
        "    2) Local checkout/trial folder: set ORCA_AMAZON_SKILLS_PLUGIN_DIR to the folder that contains orca-plugin.json.",
        "       直接使用解压目录/源码目录时，设置环境变量 ORCA_AMAZON_SKILLS_PLUGIN_DIR 指向含 orca-plugin.json 的目录。",
        "    3) The manifest now launches the Node.js server (mcp/server.js); this Python bootstrap is for direct local use.",
        "  Searched / 已查找:",
    ]
    for directory in searched:
        lines.append("    - " + directory)
    return "\n".join(lines) + "\n"


def main() -> int:
    _configure_stdio()
    sys.dont_write_bytecode = True
    root = find_plugin_root()
    if root is None:
        searched = plugin_search_dirs(None, None, None, [os.getcwd()])
        sys.stderr.write(missing_root_message(searched))
        return 2
    server = os.path.join(root, "mcp", "server.py")
    sys.argv = [server] + sys.argv[1:]
    runpy.run_path(server, run_name="__main__")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
