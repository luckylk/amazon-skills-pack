#!/usr/bin/env python3
"""Build a deterministic versioned ZIP from the plugin directory.

Usage:
  python3 -I bin/repack-release.py --plugin <plugin-dir> --out <zip-path> --name amazon-skills-pack-0.1.0

- Entries are sorted, use fixed timestamp 2026-01-01 00:00:00 UTC, fixed unix permissions
  (0755 for executable files, 0644 otherwise) and no extra fields, so re-running on the
  same tree yields the same ZIP bytes and SHA-256.
- Skips caches and local trial-generated helper files (bundle/ is always included verbatim).
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import stat
import sys
import zipfile
from pathlib import Path


def _configure_stdio() -> None:
    for _stream in (sys.stdout, sys.stderr):
        try:
            _stream.reconfigure(encoding="utf-8", errors="replace", newline="\n")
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

SKIP_DIRS = {".git", ".orca", "__pycache__", ".pytest_cache", ".mypy_cache"}
SKIP_SUFFIXES = {".pyc", ".pyo"}
GENERATED_REL = {
    "bot/claude-worker-spec.txt",
    "bot/claude-worker-spec-start.txt",
    "bot/claude-worker-spec-liuwen.txt",
    "bot/bot-message.txt",
    "bot/bot-message-start.txt",
    "bot/bot-message-liuwen.txt",
    "mcp/claude-mcp-config.json",
}
FIXED_DATE = (2026, 1, 1, 0, 0, 0)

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


def collect_files(plugin: Path) -> list[Path]:
    files: list[Path] = []
    for dirpath, dirnames, filenames in os.walk(plugin):
        dirnames[:] = sorted(d for d in dirnames if d not in SKIP_DIRS)
        for fn in sorted(filenames):
            p = Path(dirpath) / fn
            rel = p.relative_to(plugin).as_posix()
            if p.is_symlink():
                raise SystemExit(f"symlink not allowed: {rel}")
            if p.suffix in SKIP_SUFFIXES:
                continue
            if rel in GENERATED_REL or fn == ".DS_Store":
                continue
            files.append(p)
    return sorted(files, key=lambda p: p.relative_to(plugin).as_posix())


def main() -> int:
    _configure_stdio()
    ap = argparse.ArgumentParser()
    ap.add_argument("--plugin", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--name", default=None)
    ap.add_argument("--sha256-out", default=None)
    args = ap.parse_args()
    plugin = Path(args.plugin).resolve()
    if not (plugin / "orca-plugin.json").is_file():
        raise SystemExit(f"not a plugin dir: {plugin}")
    name = args.name or plugin.name
    out = Path(args.out).resolve()
    out.parent.mkdir(parents=True, exist_ok=True)
    files = collect_files(plugin)
    tmp = out.with_suffix(out.suffix + ".tmp")
    with zipfile.ZipFile(tmp, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=9) as zf:
        for p in files:
            rel = p.relative_to(plugin).as_posix()
            arcname = f"{name}/{rel}"
            mode = 0o755 if _is_executable(p, rel) else 0o644
            zi = zipfile.ZipInfo(filename=arcname, date_time=FIXED_DATE)
            zi.compress_type = zipfile.ZIP_DEFLATED
            zi.create_system = 3
            zi.external_attr = (stat.S_IFREG | mode) << 16
            zi.extra = b""
            zi.comment = b""
            data = p.read_bytes()
            zf.writestr(zi, data, compress_type=zipfile.ZIP_DEFLATED, compresslevel=9)
    os.replace(tmp, out)
    digest = hashlib.sha256(out.read_bytes()).hexdigest()
    sha_path = Path(args.sha256_out).resolve() if args.sha256_out else out.with_name(out.name + ".sha256")
    sha_path.write_text(f"{digest}  {out.name}\n", encoding="utf-8")
    info = {
        "ok": True,
        "zip": str(out),
        "sha256": digest,
        "sha256_file": str(sha_path),
        "file_count": len(files),
        "bytes": out.stat().st_size,
        "top_level": name,
    }
    print(json.dumps(info, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
