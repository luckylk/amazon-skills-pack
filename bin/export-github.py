#!/usr/bin/env python3
"""Export the plugin source directory to a clean GitHub/release folder.

Usage:
  python3 -I bin/export-github.py --dest <export-dir> [--source <plugin-dir>] [--no-verify]

- Copies every plugin file except caches/generated helper files, preserving the
  destination's `.git/` directory when present (useful for committing into a
  local clone). Files in the destination that are not in the source are removed,
  so source and export never drift.
- Verifies the embedded Node bootstrap (`build-embed.py --check`), the 263 bundle
  hashes (`verify-bundle.py`) and scans exported text for private local paths.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import stat
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

SKIP_DIRS = {".git", ".orca", "__pycache__", ".pytest_cache", ".mypy_cache", "node_modules", ".local-store"}
SKIP_SUFFIXES = {".pyc", ".pyo"}
SKIP_NAMES = {".DS_Store"}
GENERATED_REL = {
    "bot/claude-worker-spec.txt",
    "bot/claude-worker-spec-start.txt",
    "bot/claude-worker-spec-liuwen.txt",
    "bot/bot-message.txt",
    "bot/bot-message-start.txt",
    "bot/bot-message-liuwen.txt",
    "mcp/claude-mcp-config.json",
}
PRIVATE_NEEDLES = ("/home/lukget", "amazon-ai-studio", "isolated-test-0.2")

EXECUTABLE_REL = {
    "bin/amazon-skills-cli",
    "bin/amazon-skills-cli.js",
    "bin/build-embed.py",
    "bin/export-github.py",
    "bin/prepare-trial.sh",
    "bin/prepare_trial.js",
    "bin/prepare_trial.py",
    "bin/repack-release.py",
    "bin/run-mcp-server",
    "bin/verify-bundle.js",
    "bin/verify-bundle.py",
    "bot/make-bot-message.sh",
    "mcp/bootstrap.js",
    "mcp/bootstrap.py",
    "mcp/server.js",
    "mcp/server.py",
    "tests/test_cross_platform.py",
    "tests/test_readonly_entry.py",
}


def _configure_stdio() -> None:
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace", newline="\n")
        except (AttributeError, ValueError, OSError):
            pass


def _is_executable(path: Path, rel: str) -> bool:
    """Preserve Unix +x; on Windows (no POSIX +x bit) use EXECUTABLE_REL."""
    if os.name == "nt":
        return rel in EXECUTABLE_REL
    try:
        return bool(path.stat().st_mode & stat.S_IXUSR)
    except OSError:
        return False


def collect_source_files(source: Path) -> list[tuple[Path, str]]:
    files: list[tuple[Path, str]] = []
    for dirpath, dirnames, filenames in os.walk(source):
        dirnames[:] = sorted(d for d in dirnames if d not in SKIP_DIRS)
        for name in sorted(filenames):
            p = Path(dirpath) / name
            rel = p.relative_to(source).as_posix()
            if p.is_symlink():
                raise SystemExit(f"symlink not allowed in source: {rel}")
            if p.suffix in SKIP_SUFFIXES or name in SKIP_NAMES or rel in GENERATED_REL:
                continue
            files.append((p, rel))
    files.sort(key=lambda item: item[1])
    return files


def _remove_extra(dest: Path, wanted: set[str]) -> list[str]:
    removed: list[str] = []
    for dirpath, dirnames, filenames in os.walk(dest, topdown=False):
        rel_dir = Path(dirpath).relative_to(dest)
        if rel_dir.parts and rel_dir.parts[0] == ".git":
            continue
        for name in filenames:
            p = Path(dirpath) / name
            rel = p.relative_to(dest).as_posix()
            if rel not in wanted:
                p.unlink()
                removed.append(rel)
        try:
            if not any(Path(dirpath).iterdir()):
                Path(dirpath).rmdir()
        except OSError:
            pass
    return sorted(removed)


def _verify(source: Path, files: list[tuple[Path, str]]) -> dict:
    errors: list[str] = []
    embed = subprocess.run(
        [sys.executable, "-I", str(source / "bin" / "build-embed.py"), "--check"],
        capture_output=True,
        text=True,
        encoding="utf-8",
    )
    if embed.returncode != 0:
        errors.append("build-embed --check failed: " + (embed.stdout + embed.stderr).strip())
    bundle = subprocess.run(
        [sys.executable, "-I", str(source / "bin" / "verify-bundle.py")],
        capture_output=True,
        text=True,
        encoding="utf-8",
    )
    if bundle.returncode != 0:
        errors.append("verify-bundle failed: " + (bundle.stdout + bundle.stderr).strip()[:500])
    manifest = json.loads((source / "orca-plugin.json").read_text(encoding="utf-8"))
    version_json = json.loads((source / "manifest" / "VERSION.json").read_text(encoding="utf-8"))
    if manifest.get("version") != version_json.get("plugin", {}).get("version"):
        errors.append("orca-plugin.json version != manifest/VERSION.json plugin.version")
    private_hits: list[str] = []
    for p, rel in files:
        if rel == "bin/export-github.py":
            continue
        if rel.startswith("bundle/") and p.suffix.lower() in (".ttf", ".otf", ".woff", ".woff2", ".png", ".jpg"):
            continue
        try:
            text = p.read_text(encoding="utf-8")
        except (UnicodeDecodeError, OSError):
            continue
        for needle in PRIVATE_NEEDLES:
            if needle in text:
                private_hits.append(f"{rel}: {needle}")
    if private_hits:
        errors.append("private local path(s) found: " + "; ".join(private_hits[:10]))
    return {"ok": not errors, "errors": errors, "version": manifest.get("version")}


def main() -> int:
    _configure_stdio()
    ap = argparse.ArgumentParser()
    ap.add_argument("--source", default=str(ROOT))
    ap.add_argument("--dest", required=True)
    ap.add_argument("--no-verify", action="store_true")
    args = ap.parse_args()
    source = Path(args.source).resolve()
    dest = Path(args.dest).resolve()
    if not (source / "orca-plugin.json").is_file():
        raise SystemExit(f"not a plugin source dir: {source}")
    if dest == source:
        raise SystemExit("--dest must differ from --source")
    dest.mkdir(parents=True, exist_ok=True)
    files = collect_source_files(source)
    verify = {"ok": True, "errors": []} if args.no_verify else _verify(source, files)
    if not verify["ok"]:
        print(json.dumps({"ok": False, "verify": verify}, ensure_ascii=False, indent=2))
        return 1
    wanted = {rel for _, rel in files}
    removed = _remove_extra(dest, wanted)
    copied = 0
    total_bytes = 0
    for p, rel in files:
        target = dest / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(p, target)
        data = target.read_bytes()
        total_bytes += len(data)
        os.chmod(target, 0o755 if _is_executable(p, rel) else 0o644)
        copied += 1
    print(
        json.dumps(
            {
                "ok": True,
                "source": str(source),
                "dest": str(dest),
                "version": verify.get("version"),
                "copied_files": copied,
                "removed_files": removed[:20],
                "removed_count": len(removed),
                "bytes": total_bytes,
                "verify": verify,
            },
            ensure_ascii=False,
            indent=2,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
