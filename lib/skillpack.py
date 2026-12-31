#!/usr/bin/env python3
"""Read-only access to the bundled original Amazon practical-skills package.

This module only:
  * discovers the original SKILL.md files and docs copied byte-for-byte into bundle/
  * reads a skill body or one of its relative dependencies on demand
  * builds a navigation guide that cites original path + line ranges + SHA-256
  * rejects paths outside the bundle, binary files and malformed ranges

It never executes bundled scripts, never opens sockets, never writes files and
never decides business steps. The original SKILL.md text remains the authority.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
from pathlib import Path
from typing import Any

PLUGIN_ROOT = Path(__file__).resolve().parents[1]
BUNDLE_ROOT = (PLUGIN_ROOT / "bundle").resolve()

TOOLKIT_REL = "02_工具包/Codex亚马逊实战_工具包_2026-0822/Codex亚马逊实战_工具包"
SKILLS_REL = TOOLKIT_REL + "/skills"
MAX_READ_BYTES = 2 * 1024 * 1024
MAX_HEADINGS = 200
MAX_TOKENS = 80

ALLOWED_BUNDLE_PREFIXES = (
    "00_先读我_学员包总说明.md",
    "01_安装指引/",
    "02_工具包/",
    "03_口令台/",
    "05_企业资料_空白模板/",
)

# Pointers to original usage documents (not business rules).
RELATED_DOCS = {
    "codex-amazon-salon-quickstart": [
        "00_先读我_学员包总说明.md",
        "03_口令台/00_口令台_总目录.md",
        "03_口令台/口令_案例A_新手全链.md",
        "03_口令台/口令_案例B_单点切入.md",
        "03_口令台/口令_案例C_企业资料.md",
        "03_口令台/口令_新手选品引导_六问定锚.md",
        TOOLKIT_REL + "/★先读我.md",
        TOOLKIT_REL + "/Skill布局总览.md",
    ],
    "amazon-salon-workflow": [
        "00_先读我_学员包总说明.md",
        "03_口令台/00_口令台_总目录.md",
        "03_口令台/口令_案例A_新手全链.md",
        "03_口令台/口令_案例B_单点切入.md",
        "03_口令台/口令_案例C_企业资料.md",
        TOOLKIT_REL + "/Skill布局总览.md",
    ],
    "category-adapter": [
        "00_先读我_学员包总说明.md",
        "05_企业资料_空白模板/_把这个文件夹改成你的类目名/供应链/_这里放什么.md",
        "05_企业资料_空白模板/00_共享规则/违规词与敏感词/_这里放什么.md",
    ],
}

GUIDE_NOTICE = (
    "本指引只给出原文位置与相对依赖索引，不替代原 SKILL.md 的任何规则或业务判断。"
    "执行前必须通过 read_skill 读取完整 SKILL.md 原文；遇到停顿点、硬闸门、缺失数据时按原文处理。"
    "不要调用外部网络/MCP/店铺/凭据，除非用户明确授权并配置。"
)


class PackError(Exception):
    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code
        self.message = message

    def as_dict(self) -> dict[str, Any]:
        return {"ok": False, "error": {"code": self.code, "message": self.message}}


def _sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _plugin_version() -> str:
    try:
        data = json.loads((PLUGIN_ROOT / "orca-plugin.json").read_text(encoding="utf-8"))
        version = data.get("version")
        if isinstance(version, str) and version:
            return version
    except Exception:  # noqa: BLE001
        pass
    return "0.2.1"


def _sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def _line_count(text: str) -> int:
    return len(text.splitlines())


def _normalize_rel(rel: str) -> str:
    if not isinstance(rel, str):
        raise PackError("E_ARGS", "path must be a string")
    if not rel or len(rel) > 1024:
        raise PackError("E_ARGS", "path is empty or too long")
    if "\x00" in rel or "\r" in rel or "\n" in rel:
        raise PackError("E_PATH_FORBIDDEN", "path contains forbidden characters")
    if rel.startswith("/") or rel.startswith("\\") or re.match(r"^[A-Za-z]:", rel):
        raise PackError("E_PATH_FORBIDDEN", "absolute paths are not allowed")
    if rel.startswith("~"):
        raise PackError("E_PATH_FORBIDDEN", "home-relative paths are not allowed")
    parts = rel.replace("\\", "/").split("/")
    if any(part in ("", ".", "..") for part in parts):
        raise PackError("E_PATH_FORBIDDEN", "path must be a clean relative path without '.' or '..'")
    return "/".join(parts)


def _safe_file(base: Path, rel: str) -> Path:
    rel_n = _normalize_rel(rel)
    base_r = base.resolve()
    candidate = base_r / rel_n
    try:
        resolved = candidate.resolve(strict=True)
    except FileNotFoundError:
        raise PackError("E_NOT_FOUND", f"file not found: {rel_n}")
    except OSError:
        raise PackError("E_NOT_FOUND", f"file not found: {rel_n}")
    if resolved != base_r and base_r not in resolved.parents:
        raise PackError("E_PATH_FORBIDDEN", "path escapes its allowed root")
    if not resolved.is_file():
        raise PackError("E_NOT_FOUND", f"not a file: {rel_n}")
    return resolved


def _read_text(path: Path, rel_display: str, max_bytes: int = MAX_READ_BYTES) -> tuple[str, bytes]:
    size = path.stat().st_size
    if size > max_bytes:
        raise PackError("E_TOO_LARGE", f"file exceeds {max_bytes} bytes: {rel_display}")
    data = path.read_bytes()
    try:
        text = data.decode("utf-8")
    except UnicodeDecodeError:
        raise PackError("E_BINARY", f"binary file is not readable as UTF-8 text: {rel_display}")
    if "\x00" in text:
        raise PackError("E_BINARY", f"binary file is not readable as text: {rel_display}")
    return text, data


def _parse_frontmatter(text: str) -> tuple[dict[str, Any], int, int]:
    """Return (fields, start_line, end_line) using 1-based inclusive lines.

    A UTF-8 BOM and CRLF are tolerated for parsing; the file itself is never changed.
    """
    stripped = text.lstrip("\ufeff")
    lines = stripped.splitlines()
    if not lines or lines[0].strip() != "---":
        return {}, 0, 0
    end_idx = None
    for i in range(1, len(lines)):
        if lines[i].strip() == "---":
            end_idx = i
            break
    if end_idx is None:
        return {}, 0, 0
    fm_lines = lines[1:end_idx]
    fields: dict[str, Any] = {}
    i = 0
    while i < len(fm_lines):
        line = fm_lines[i]
        m = re.match(r"^([A-Za-z0-9_\-]+):\s*(.*)$", line)
        if not m:
            i += 1
            continue
        key, val = m.group(1), m.group(2).strip()
        if val in (">", "|", ">-", "|-"):
            block: list[str] = []
            i += 1
            while i < len(fm_lines) and (fm_lines[i].startswith(" ") or fm_lines[i].startswith("\t") or fm_lines[i].strip() == ""):
                block.append(fm_lines[i].strip())
                i += 1
            joiner = " " if val.startswith(">") else "\n"
            fields[key] = joiner.join(x for x in block if x != "").strip()
            continue
        if val == "":
            # nested mapping (e.g. brand:) - keep raw count only
            i += 1
            continue
        if len(val) >= 2 and val[0] == val[-1] and val[0] in ("'", '"'):
            val = val[1:-1]
        fields[key] = val
        i += 1
    return fields, 1, end_idx + 1


def _first_heading(text: str, after_line: int = 0) -> str:
    for idx, line in enumerate(text.splitlines(), start=1):
        if idx <= after_line:
            continue
        m = re.match(r"^#\s+(.+?)\s*$", line)
        if m:
            return m.group(1).strip()
    return ""


def _scan_skill_dir(skill_dir: Path) -> list[dict[str, Any]]:
    files: list[dict[str, Any]] = []
    for p in sorted(skill_dir.rglob("*")):
        if p.is_symlink():
            raise PackError("E_PACKAGE_INTEGRITY", "symlinks are not allowed in bundle")
        if p.is_file():
            rel = p.relative_to(skill_dir).as_posix()
            data = p.read_bytes()
            files.append(
                {
                    "path": rel,
                    "size": len(data),
                    "sha256": _sha256_bytes(data),
                }
            )
    return files


def _discover_skill_entries() -> list[dict[str, Any]]:
    skills_root = BUNDLE_ROOT / SKILLS_REL
    if not skills_root.is_dir():
        raise PackError("E_PACKAGE_INTEGRITY", "bundle skills directory is missing")
    entries: list[dict[str, Any]] = []
    for d in sorted(skills_root.iterdir()):
        if not d.is_dir() or d.name.startswith("."):
            continue
        skill_md = d / "SKILL.md"
        readme = d / "README.md"
        if skill_md.is_file():
            entry_file = "SKILL.md"
            kind = "skill"
        elif d.name == "_keyword_system_contract" and readme.is_file():
            entry_file = "README.md"
            kind = "contract"
        else:
            continue
        text, data = _read_text(entry_file_path := d / entry_file, f"{d.name}/{entry_file}")
        fields, fm_start, fm_end = _parse_frontmatter(text)
        files = _scan_skill_dir(d)
        title = _first_heading(text, after_line=fm_end) or fields.get("name") or d.name
        description = str(fields.get("description", "")).strip()
        if not description:
            # fallback: first non-empty paragraph after the first heading
            body = text.splitlines()[fm_end:]
            para: list[str] = []
            for line in body:
                s = line.strip()
                if not s or s.startswith("#") or s == "---":
                    if para:
                        break
                    continue
                para.append(s)
                if len(" ".join(para)) > 240:
                    break
            description = " ".join(para)[:400]
        entries.append(
            {
                "id": d.name,
                "kind": kind,
                "name": str(fields.get("name") or d.name),
                "title": title,
                "description": description,
                "version": str(fields.get("version") or ""),
                "entry_path": f"{SKILLS_REL}/{d.name}/{entry_file}",
                "skill_rel_dir": f"{SKILLS_REL}/{d.name}",
                "entry_file": entry_file,
                "sha256": _sha256_bytes(data),
                "size": len(data),
                "line_count": _line_count(text),
                "frontmatter": {"start_line": fm_start, "end_line": fm_end} if fm_start else None,
                "file_count": len(files),
                "files": files,
            }
        )
    return entries


def _skill_map() -> dict[str, dict[str, Any]]:
    return {entry["id"]: entry for entry in _discover_skill_entries()}


def _doc_entries() -> list[dict[str, Any]]:
    paths: list[tuple[str, str]] = [
        ("00_先读我_学员包总说明.md", "guide"),
    ]
    prompt_dir = BUNDLE_ROOT / "03_口令台"
    if prompt_dir.is_dir():
        for p in sorted(prompt_dir.glob("*.md")):
            paths.append((p.relative_to(BUNDLE_ROOT).as_posix(), "prompt"))
    template_dir = BUNDLE_ROOT / "05_企业资料_空白模板"
    if template_dir.is_dir():
        for p in sorted(template_dir.rglob("*.md")):
            paths.append((p.relative_to(BUNDLE_ROOT).as_posix(), "template"))
    install_dir = BUNDLE_ROOT / "01_安装指引"
    if install_dir.is_dir():
        for p in sorted(install_dir.glob("*.html")):
            paths.append((p.relative_to(BUNDLE_ROOT).as_posix(), "install"))
    for name, kind in [
        (TOOLKIT_REL + "/★先读我.md", "readme"),
        (TOOLKIT_REL + "/这个文件夹怎么用.md", "readme"),
        (TOOLKIT_REL + "/Skill布局总览.md", "readme"),
        (TOOLKIT_REL + "/整合记录_20260810.md", "readme"),
    ]:
        paths.append((name, kind))
    docs: list[dict[str, Any]] = []
    for rel, kind in paths:
        p = BUNDLE_ROOT / rel
        if not p.is_file():
            continue
        data = p.read_bytes()
        text = ""
        try:
            text = data.decode("utf-8")
        except UnicodeDecodeError:
            pass
        title = _first_heading(text) if text else ""
        docs.append(
            {
                "id": rel,
                "kind": kind,
                "title": title or p.stem,
                "path": rel,
                "sha256": _sha256_bytes(data),
                "size": len(data),
                "line_count": _line_count(text) if text else 0,
            }
        )
    return docs


def list_skills() -> dict[str, Any]:
    skills = _discover_skill_entries()
    docs = _doc_entries()
    return {
        "ok": True,
        "package": {
            "name": "amazon-skills-pack",
            "version": _plugin_version(),
            "bundle_root": "bundle",
            "read_only": True,
        },
        "counts": {
            "skills": sum(1 for s in skills if s["kind"] == "skill"),
            "contracts": sum(1 for s in skills if s["kind"] == "contract"),
            "docs": len(docs),
        },
        "skills": [
            {
                "id": s["id"],
                "kind": s["kind"],
                "name": s["name"],
                "title": s["title"],
                "description": s["description"],
                "version": s["version"],
                "entry_path": s["entry_path"],
                "sha256": s["sha256"],
                "size": s["size"],
                "line_count": s["line_count"],
                "file_count": s["file_count"],
            }
            for s in skills
        ],
        "docs": docs,
    }


def _slice_lines(text: str, start_line: int | None, end_line: int | None, numbered: bool) -> tuple[str, dict[str, int]]:
    lines = text.splitlines()
    total = len(lines)
    if start_line is None and end_line is None:
        if not numbered:
            return text, {"start_line": 1, "end_line": total, "line_count": total}
        start, end = 1, total
    else:
        start = 1 if start_line is None else start_line
        end = total if end_line is None else end_line
    if not isinstance(start, int) or not isinstance(end, int) or isinstance(start, bool) or isinstance(end, bool):
        raise PackError("E_ARGS", "line ranges must be integers")
    if total == 0:
        if start == 1 and end == 0:
            return "", {"start_line": 1, "end_line": 0, "line_count": 0}
        raise PackError("E_ARGS", "file is empty")
    if start < 1 or end < start or end > total:
        raise PackError("E_ARGS", f"invalid line range {start}-{end} for file with {total} lines")
    chosen = lines[start - 1 : end]
    if numbered:
        out = "\n".join(f"{start + i:6d}| {line}" for i, line in enumerate(chosen))
    else:
        out = "\n".join(chosen)
    return out, {"start_line": start, "end_line": end, "line_count": total}


def read_skill(
    skill: str,
    path: str | None = None,
    start_line: int | None = None,
    end_line: int | None = None,
    numbered: bool = False,
) -> dict[str, Any]:
    if not isinstance(skill, str) or not skill or "/" in skill or "\\" in skill or ".." in skill:
        raise PackError("E_ARGS", "skill must be a plain skill id")
    smap = _skill_map()
    entry = smap.get(skill)
    if entry is None:
        raise PackError("E_SKILL_NOT_FOUND", f"unknown skill: {skill}")
    rel_in_skill = path if path is not None else entry["entry_file"]
    rel_n = _normalize_rel(rel_in_skill)
    skill_dir = BUNDLE_ROOT / entry["skill_rel_dir"]
    resolved = _safe_file(skill_dir, rel_n)
    # Must be a file listed in the skill directory listing (no traversal into siblings).
    if not any(f["path"] == rel_n for f in entry["files"]):
        raise PackError("E_NOT_FOUND", f"file is not part of skill {skill}: {rel_n}")
    text, data = _read_text(resolved, f"{entry['skill_rel_dir']}/{rel_n}")
    out_text, rng = _slice_lines(text, start_line, end_line, bool(numbered))
    return {
        "ok": True,
        "skill": skill,
        "kind": entry["kind"],
        "path": f"{entry['skill_rel_dir']}/{rel_n}",
        "sha256": _sha256_bytes(data),
        "size": len(data),
        "full_line_count": rng["line_count"],
        "range": {"start_line": rng["start_line"], "end_line": rng["end_line"]},
        "numbered": bool(numbered),
        "text": out_text,
    }


def read_bundle(
    path: str,
    start_line: int | None = None,
    end_line: int | None = None,
    numbered: bool = False,
) -> dict[str, Any]:
    rel_n = _normalize_rel(path)
    if not any(rel_n == p or rel_n.startswith(p) for p in ALLOWED_BUNDLE_PREFIXES):
        raise PackError("E_PATH_FORBIDDEN", "path is outside the allowed bundle sections")
    resolved = _safe_file(BUNDLE_ROOT, rel_n)
    text, data = _read_text(resolved, f"bundle/{rel_n}")
    out_text, rng = _slice_lines(text, start_line, end_line, bool(numbered))
    return {
        "ok": True,
        "path": f"bundle/{rel_n}",
        "sha256": _sha256_bytes(data),
        "size": len(data),
        "full_line_count": rng["line_count"],
        "range": {"start_line": rng["start_line"], "end_line": rng["end_line"]},
        "numbered": bool(numbered),
        "text": out_text,
    }


def _headings(text: str) -> list[dict[str, Any]]:
    lines = text.splitlines()
    heads: list[dict[str, Any]] = []
    in_fence = False
    for idx, line in enumerate(lines, start=1):
        if re.match(r"^\s*(```|~~~)", line):
            in_fence = not in_fence
            continue
        if in_fence:
            continue
        m = re.match(r"^(#{1,6})\s+(.+?)\s*$", line)
        if m:
            heads.append({"line": idx, "level": len(m.group(1)), "text": m.group(2).strip()})
    for i, h in enumerate(heads):
        h["end_line"] = (heads[i + 1]["line"] - 1) if i + 1 < len(heads) else len(lines)
    return heads[:MAX_HEADINGS]


def _referenced_skill_files(entry: dict[str, Any], text: str) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    for f in entry["files"]:
        if f["path"] == entry["entry_file"]:
            continue
        rel = f["path"]
        base = rel.rsplit("/", 1)[-1]
        if rel in text or (len(base) > 3 and base in text):
            out.append({"path": rel, "size": f["size"], "sha256": f["sha256"], "exists": True})
    return out[:MAX_TOKENS]


_TOKEN_RE = re.compile(r"(?:templates|scripts|assets|skills|references)[/\\][A-Za-z0-9_\-./\\\u4e00-\u9fff]+")


def _toolkit_dependencies(toolkit_root: Path, text: str) -> list[dict[str, Any]]:
    found: dict[str, dict[str, Any]] = {}
    for m in _TOKEN_RE.finditer(text):
        tok = m.group(0).replace("\\", "/").rstrip(".,;:`'\"）)】、。")
        if ".." in tok.split("/"):
            continue
        p = toolkit_root / tok
        try:
            p_r = p.resolve(strict=True)
        except OSError:
            continue
        if toolkit_root.resolve() not in p_r.parents and p_r != toolkit_root.resolve():
            continue
        if not p_r.is_file():
            continue
        key = p_r.relative_to(toolkit_root.resolve()).as_posix()
        if key not in found:
            data = p_r.read_bytes()
            found[key] = {
                "path": f"bundle/{TOOLKIT_REL}/{key}",
                "toolkit_rel": key,
                "size": len(data),
                "sha256": _sha256_bytes(data),
                "exists": True,
            }
        if len(found) >= MAX_TOKENS:
            break
    return list(found.values())


def _referenced_skills(all_skills: dict[str, dict[str, Any]], skill_id: str, text: str) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    for sid, entry in sorted(all_skills.items()):
        if sid == skill_id:
            continue
        if re.search(r"(?<![A-Za-z0-9_\-])" + re.escape(sid) + r"(?![A-Za-z0-9_\-])", text):
            out.append(
                {
                    "skill": sid,
                    "kind": entry["kind"],
                    "entry_path": entry["entry_path"],
                    "sha256": entry["sha256"],
                    "line_count": entry["line_count"],
                }
            )
    return out[:MAX_TOKENS]


def build_skill_guide(skill: str) -> dict[str, Any]:
    if not isinstance(skill, str) or not skill:
        raise PackError("E_ARGS", "skill must be a non-empty string")
    smap = _skill_map()
    entry = smap.get(skill)
    if entry is None:
        raise PackError("E_SKILL_NOT_FOUND", f"unknown skill: {skill}")
    entry_abs = BUNDLE_ROOT / entry["entry_path"]
    text, data = _read_text(entry_abs, entry["entry_path"])
    heads = _headings(text)
    toolkit_root = BUNDLE_ROOT / TOOLKIT_REL
    related_doc_paths = RELATED_DOCS.get(skill, [])
    related_docs: list[dict[str, Any]] = []
    for rel in related_doc_paths:
        p = BUNDLE_ROOT / rel
        if p.is_file():
            d = p.read_bytes()
            t = ""
            try:
                t = d.decode("utf-8")
            except UnicodeDecodeError:
                pass
            related_docs.append(
                {
                    "path": f"bundle/{rel}",
                    "bundle_path": rel,
                    "sha256": _sha256_bytes(d),
                    "size": len(d),
                    "line_count": _line_count(t) if t else 0,
                    "title": (_first_heading(t) if t else "") or p.stem,
                }
            )
    files = [
        {"path": f["path"], "size": f["size"], "sha256": f["sha256"]}
        for f in entry["files"]
    ]
    guide = {
        "ok": True,
        "skill": skill,
        "kind": entry["kind"],
        "name": entry["name"],
        "title": entry["title"],
        "version": entry["version"],
        "description": entry["description"],
        "original_entry": {
            "path": f"bundle/{entry['entry_path']}",
            "bundle_path": entry["entry_path"],
            "sha256": entry["sha256"],
            "size": entry["size"],
            "line_count": entry["line_count"],
            "frontmatter_range": entry["frontmatter"],
            "read_with": {
                "tool": "read_skill",
                "arguments": {"skill": skill, "path": entry["entry_file"]},
                "cli": f"python3 -I bin/amazon-skills-cli read {skill}",
            },
        },
        "original_text_positions": {
            "full_file": {"start_line": 1, "end_line": entry["line_count"]},
            "frontmatter": entry["frontmatter"],
            "sections": heads,
        },
        "skill_files": files,
        "referenced_skill_files": _referenced_skill_files(entry, text),
        "referenced_toolkit_dependencies": _toolkit_dependencies(toolkit_root, text),
        "referenced_skills": _referenced_skills(smap, skill, text),
        "related_docs": related_docs,
        "guide_notice": GUIDE_NOTICE,
        "next_steps_for_agent": [
            "1. Call read_skill for this skill's entry file and read the original text in full before acting.",
            "2. Use read_skill with relative paths (listed in skill_files / referenced_skill_files) for dependencies actually needed.",
            "3. Use read_bundle for shared templates/scripts/assets or the docs in related_docs when the original text points to them.",
            "4. Cite the original path, sha256 and line range you used; do not invent rules absent from the original text.",
            "5. Stop at every original pause/gate and wait for the user's decision; do not start business actions the user did not request.",
        ],
    }
    return guide


def dispatch_tool(name: str, arguments: dict[str, Any] | None) -> dict[str, Any]:
    args = arguments or {}
    if not isinstance(args, dict):
        raise PackError("E_ARGS", "arguments must be an object")
    if name == "list_skills":
        _reject_extra(args, set())
        return list_skills()
    if name == "read_skill":
        _reject_extra(args, {"skill", "path", "start_line", "end_line", "numbered"})
        if "skill" not in args:
            raise PackError("E_ARGS", "missing required argument: skill")
        return read_skill(
            args["skill"],
            args.get("path"),
            args.get("start_line"),
            args.get("end_line"),
            bool(args.get("numbered", False)),
        )
    if name == "build_skill_guide":
        _reject_extra(args, {"skill"})
        if "skill" not in args:
            raise PackError("E_ARGS", "missing required argument: skill")
        return build_skill_guide(args["skill"])
    if name == "read_bundle":
        _reject_extra(args, {"path", "start_line", "end_line", "numbered"})
        if "path" not in args:
            raise PackError("E_ARGS", "missing required argument: path")
        return read_bundle(
            args["path"],
            args.get("start_line"),
            args.get("end_line"),
            bool(args.get("numbered", False)),
        )
    raise PackError("E_UNKNOWN_TOOL", f"unknown tool: {name}")


def _reject_extra(args: dict[str, Any], allowed: set[str]) -> None:
    extra = set(args) - allowed
    if extra:
        raise PackError("E_ARGS", f"unknown argument(s): {', '.join(sorted(extra))}")


TOOLS = [
    {
        "name": "list_skills",
        "description": (
            "List the 28 original SKILL.md skills, the _keyword_system_contract directory and the bundled "
            "usage docs/口令台/blank templates, with path, SHA-256 and line counts. Read-only."
        ),
        "inputSchema": {"type": "object", "properties": {}, "additionalProperties": False},
    },
    {
        "name": "read_skill",
        "description": (
            "Read a skill's original SKILL.md or one of its relative dependency files on demand. "
            "Returns exact UTF-8 text plus path, SHA-256 and line count; optional line range and line numbers. Read-only."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "skill": {"type": "string", "description": "Skill id, e.g. codex-amazon-salon-quickstart"},
                "path": {"type": "string", "description": "Relative path inside the skill directory; defaults to SKILL.md"},
                "start_line": {"type": "integer", "minimum": 1},
                "end_line": {"type": "integer", "minimum": 1},
                "numbered": {"type": "boolean", "default": False},
            },
            "required": ["skill"],
            "additionalProperties": False,
        },
    },
    {
        "name": "build_skill_guide",
        "description": (
            "Build a navigation guide for a skill: original entry path/SHA-256, frontmatter range, heading line "
            "ranges, relative dependencies and related original docs. It only indexes original text and does not "
            "replace the skill's rules."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {"skill": {"type": "string", "description": "Skill id"}},
            "required": ["skill"],
            "additionalProperties": False,
        },
    },
    {
        "name": "read_bundle",
        "description": (
            "Read a bundled usage document, prompt (口令台), blank enterprise template, install guide or shared "
            "toolkit template/script/reference by bundle-relative path. Read-only; restricted to bundle sections."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "path": {
                    "type": "string",
                    "description": "Path relative to bundle/, e.g. 03_口令台/00_口令台_总目录.md",
                },
                "start_line": {"type": "integer", "minimum": 1},
                "end_line": {"type": "integer", "minimum": 1},
                "numbered": {"type": "boolean", "default": False},
            },
            "required": ["path"],
            "additionalProperties": False,
        },
    },
]


def json_dumps(obj: Any) -> str:
    return json.dumps(obj, ensure_ascii=False, indent=2) + "\n"
