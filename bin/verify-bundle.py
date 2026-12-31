#!/usr/bin/env python3
"""Verify every bundled file against manifest/BUNDLE_SHA256.txt (read-only)."""

from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def _configure_stdio() -> None:
    for _stream in (sys.stdout, sys.stderr):
        try:
            _stream.reconfigure(encoding="utf-8", errors="replace", newline="\n")
        except (AttributeError, ValueError, OSError):
            pass


_configure_stdio()
BUNDLE = ROOT / "bundle"
MANIFEST = ROOT / "manifest" / "BUNDLE_SHA256.txt"


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def verify() -> dict:
    errors: list[str] = []
    expected: dict[str, str] = {}
    for lineno, line in enumerate(MANIFEST.read_text(encoding="utf-8").splitlines(), start=1):
        if not line.strip():
            continue
        parts = line.split("  ", 1)
        if len(parts) != 2:
            errors.append(f"manifest line {lineno}: malformed")
            continue
        digest, rel = parts
        if not rel.startswith("bundle/") or ".." in rel.split("/"):
            errors.append(f"manifest line {lineno}: path not under bundle/: {rel}")
            continue
        expected[rel] = digest
    actual: dict[str, str] = {}
    for p in sorted(BUNDLE.rglob("*")):
        if p.is_symlink():
            errors.append(f"symlink not allowed: {p.relative_to(ROOT).as_posix()}")
            continue
        if p.is_file():
            rel = p.relative_to(ROOT).as_posix()
            actual[rel] = p.relative_to(ROOT).as_posix()
    missing = sorted(set(expected) - set(actual))
    extra = sorted(set(actual) - set(expected))
    for rel in missing:
        errors.append(f"missing: {rel}")
    for rel in extra:
        errors.append(f"unexpected file in bundle: {rel}")
    mismatched: list[str] = []
    for rel, digest in sorted(expected.items()):
        if rel not in actual:
            continue
        got = sha256_file(ROOT / rel)
        if got != digest:
            mismatched.append(rel)
            errors.append(f"sha256 mismatch: {rel}")
    skill_md = sorted(p for p in BUNDLE.rglob("SKILL.md") if p.is_file())
    return {
        "ok": not errors,
        "bundle_root": "bundle",
        "expected_files": len(expected),
        "actual_files": len(actual),
        "matched": len(expected) - len(missing) - len(mismatched),
        "skill_md_count": len(skill_md),
        "contract_dirs": sorted(
            p.name for p in (BUNDLE / "02_工具包" / "Codex亚马逊实战_工具包_2026-0822" / "Codex亚马逊实战_工具包" / "skills").iterdir()
            if p.is_dir() and (p / "README.md").is_file() and not (p / "SKILL.md").is_file()
        ) if (BUNDLE / "02_工具包" / "Codex亚马逊实战_工具包_2026-0822" / "Codex亚马逊实战_工具包" / "skills").is_dir() else [],
        "errors": errors[:50],
        "error_count": len(errors),
    }


def main() -> int:
    result = verify()
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0 if result["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
