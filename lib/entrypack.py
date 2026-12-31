#!/usr/bin/env python3
"""Small local JSON entry for the S2 compatibility increment.

This module only:
  * reads the static chain navigation file (entry/chains.json)
  * resolves the original SKILL.md / references / contract reads through skillpack.py
    (path, SHA-256, line count, original line numbers)
  * reads an existing project run's original progress / gate / review artifacts read-only
  * stores a per-project session + explicit user-reply decision ledger as local JSON
    under an explicitly given --store-dir
  * lists / reads project reports from the project's run directory read-only

It never:
  * writes to the run directory or bundle/ (the run dir is read-only)
  * executes bundled scripts, validators or the old workbench / old job runner
  * implements keyword filtering, listing copy, ads, business thresholds or approvals
  * defines a second workflow/state machine, database, web service or HTML page
  * opens network connections, spawns child processes or imports network/dynamic modules

Progress, gates and review states shown by this module are always read verbatim
from the original package/run files; decisions are only recorded from an explicit
user reply passed on the command line. Recording a reply never changes the
original run and never marks anything approved/passed.
"""

from __future__ import annotations

import datetime
import hashlib
import json
import os
import re
import sys
from pathlib import Path
from typing import Any

import skillpack

PLUGIN_ROOT = Path(__file__).resolve().parents[1]
CHAIN_FILE = PLUGIN_ROOT / "entry" / "chains.json"
ORCA_PLUGIN_FILE = PLUGIN_ROOT / "orca-plugin.json"
MAX_BYTES = 2 * 1024 * 1024
MAX_SEARCH_MATCHES = 20
PROJECT_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,63}$")
TEXT_EXTS = {".md", ".yaml", ".yml", ".json", ".txt", ".csv"}
REPORT_DIRS = ("生成报告", "阶段日志", "对照")
REPORT_ROOT_RE = re.compile(r"^(_NEXT_.*\.md|README.*\.md)$")


def _now() -> str:
    return datetime.datetime.now(datetime.timezone.utc).astimezone().isoformat(timespec="seconds")


def _sha_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _read_bytes(path: Path, display: str, max_bytes: int = MAX_BYTES) -> bytes:
    try:
        size = path.stat().st_size
    except OSError:
        raise skillpack.PackError("E_NOT_FOUND", f"file not found: {display}")
    if size > max_bytes:
        raise skillpack.PackError("E_TOO_LARGE", f"file exceeds {max_bytes} bytes: {display}")
    try:
        return path.read_bytes()
    except OSError:
        raise skillpack.PackError("E_NOT_FOUND", f"file not found: {display}")


def _read_text(path: Path, display: str, max_bytes: int = MAX_BYTES) -> tuple[str, bytes]:
    data = _read_bytes(path, display, max_bytes)
    try:
        text = data.decode("utf-8")
    except UnicodeDecodeError:
        raise skillpack.PackError("E_BINARY", f"binary file is not readable as UTF-8 text: {display}")
    if "\x00" in text:
        raise skillpack.PackError("E_BINARY", f"binary file is not readable as text: {display}")
    return text, data


def _normalize_rel(rel: str) -> str:
    if not isinstance(rel, str):
        raise skillpack.PackError("E_ARGS", "path must be a string")
    if not rel or len(rel) > 1024:
        raise skillpack.PackError("E_ARGS", "path is empty or too long")
    if "\x00" in rel or "\r" in rel or "\n" in rel:
        raise skillpack.PackError("E_PATH_FORBIDDEN", "path contains forbidden characters")
    if rel.startswith("/") or rel.startswith("\\") or re.match(r"^[A-Za-z]:", rel):
        raise skillpack.PackError("E_PATH_FORBIDDEN", "absolute paths are not allowed")
    if rel.startswith("~"):
        raise skillpack.PackError("E_PATH_FORBIDDEN", "home-relative paths are not allowed")
    parts = rel.replace("\\", "/").split("/")
    if any(part in ("", ".", "..") for part in parts):
        raise skillpack.PackError("E_PATH_FORBIDDEN", "path must be a clean relative path without '.' or '..'")
    return "/".join(parts)


def _safe_file(base: Path, rel: str) -> Path:
    rel_n = _normalize_rel(rel)
    base_r = base.resolve()
    candidate = base_r / rel_n
    try:
        resolved = candidate.resolve(strict=True)
    except (FileNotFoundError, OSError):
        raise skillpack.PackError("E_NOT_FOUND", f"file not found: {rel_n}")
    if resolved != base_r and base_r not in resolved.parents:
        raise skillpack.PackError("E_PATH_FORBIDDEN", "path escapes its allowed root")
    if not resolved.is_file():
        raise skillpack.PackError("E_NOT_FOUND", f"not a file: {rel_n}")
    return resolved


def _validate_project(project: str) -> str:
    if not isinstance(project, str) or not PROJECT_RE.match(project):
        raise skillpack.PackError("E_ARGS", "project must match [A-Za-z0-9][A-Za-z0-9._-]{0,63}")
    return project


def _store_root(store_dir: str) -> Path:
    if not isinstance(store_dir, str) or not store_dir.strip():
        raise skillpack.PackError("E_ARGS", "store-dir is required")
    root = Path(store_dir).expanduser()
    if root.exists() and not root.is_dir():
        raise skillpack.PackError("E_ARGS", "store-dir is not a directory")
    return root.resolve()


def _project_dir(store_dir: str, project: str) -> Path:
    _validate_project(project)
    root = _store_root(store_dir)
    pdir = (root / "projects" / project).resolve()
    if root not in pdir.parents:
        raise skillpack.PackError("E_PATH_FORBIDDEN", "project path escapes store-dir")
    return pdir


def _atomic_write_json(path: Path, obj: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    data = json.dumps(obj, ensure_ascii=False, indent=2) + "\n"
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(data, encoding="utf-8")
    os.replace(tmp, path)


def _unquote(value: str) -> Any:
    value = value.strip()
    if value in ("", "null", "~"):
        return None
    if value.startswith('"') and value.endswith('"') and len(value) >= 2:
        try:
            return json.loads(value)
        except Exception:  # noqa: BLE001
            return value[1:-1]
    if value.startswith("'") and value.endswith("'") and len(value) >= 2:
        return value[1:-1].replace("''", "'")
    if value == "[]":
        return []
    if value in ("true", "false"):
        return value == "true"
    return value


def _cli_command() -> str:
    """Command the generated worker spec should call on this machine (no python3 assumption)."""
    py = Path(sys.executable or "python3").as_posix()
    cli = (PLUGIN_ROOT / "bin" / "amazon-skills-cli").as_posix()
    return f'"{py}" -I -B "{cli}"'


def _plugin_info() -> dict[str, Any]:
    try:
        data = json.loads(ORCA_PLUGIN_FILE.read_text(encoding="utf-8"))
        return {"id": data.get("id"), "version": data.get("version"), "name": data.get("name")}
    except Exception:  # noqa: BLE001
        return {"id": "amazon-skills-pack", "version": "unknown", "name": "unknown"}


def _load_chain_file() -> dict[str, Any]:
    try:
        data = json.loads(CHAIN_FILE.read_text(encoding="utf-8"))
    except FileNotFoundError:
        raise skillpack.PackError("E_PACKAGE_INTEGRITY", "entry/chains.json is missing")
    except Exception as exc:  # noqa: BLE001
        raise skillpack.PackError("E_PACKAGE_INTEGRITY", f"entry/chains.json is invalid: {type(exc).__name__}")
    if not isinstance(data, dict) or not isinstance(data.get("chains"), list):
        raise skillpack.PackError("E_PACKAGE_INTEGRITY", "entry/chains.json has no chains list")
    return data


def _get_chain(chain_id: str) -> dict[str, Any]:
    data = _load_chain_file()
    for chain in data["chains"]:
        if isinstance(chain, dict) and chain.get("id") == chain_id:
            return chain
    raise skillpack.PackError("E_CHAIN_NOT_FOUND", f"unknown chain: {chain_id}")


def list_chains() -> dict[str, Any]:
    data = _load_chain_file()
    chains = []
    for chain in data["chains"]:
        if not isinstance(chain, dict):
            continue
        chains.append(
            {
                "id": chain.get("id"),
                "title": chain.get("title"),
                "description": chain.get("description"),
                "required_reads_count": len(chain.get("required_reads") or []),
                "stop_point_anchors_count": len(chain.get("stop_point_anchors") or []),
            }
        )
    return {
        "ok": True,
        "plugin": _plugin_info(),
        "schema": data.get("schema"),
        "notice": data.get("notice"),
        "chains": chains,
    }


def _read_original(entry: dict[str, Any]) -> dict[str, Any]:
    """Resolve one original read through the existing read-only skillpack."""
    if entry.get("skill"):
        out = skillpack.read_skill(entry["skill"], entry.get("path"))
        bundle_path = out["path"] if out["path"].startswith("bundle/") else "bundle/" + out["path"]
        return {
            "kind": "skill",
            "skill": entry["skill"],
            "path": entry["path"],
            "bundle_path": bundle_path,
            "role": entry.get("role", ""),
            "sha256": out["sha256"],
            "size": out["size"],
            "line_count": out["full_line_count"],
            "read_with": {
                "tool": "read_skill",
                "arguments": {"skill": entry["skill"], "path": entry["path"]},
                "cli_args": ["read", entry["skill"], entry["path"]],
            },
        }
    if entry.get("toolkit_path"):
        rel = skillpack.TOOLKIT_REL + "/" + entry["toolkit_path"]
        out = skillpack.read_bundle(rel)
        bundle_path = out["path"] if out["path"].startswith("bundle/") else "bundle/" + out["path"]
        return {
            "kind": "toolkit",
            "toolkit_path": entry["toolkit_path"],
            "bundle_path": bundle_path,
            "role": entry.get("role", ""),
            "sha256": out["sha256"],
            "size": out["size"],
            "line_count": out["full_line_count"],
            "read_with": {
                "tool": "read_bundle",
                "arguments": {"path": rel},
                "cli_args": ["bundle-read", rel],
            },
        }
    raise skillpack.PackError("E_PACKAGE_INTEGRITY", "chain read entry has neither skill nor toolkit_path")


def resolve_reads(chain: dict[str, Any]) -> list[dict[str, Any]]:
    reads = chain.get("required_reads")
    if not isinstance(reads, list) or not reads:
        raise skillpack.PackError("E_PACKAGE_INTEGRITY", "chain has no required_reads")
    return [_read_original(entry) for entry in reads]


def resolve_stop_points(chain: dict[str, Any]) -> list[dict[str, Any]]:
    anchors = chain.get("stop_point_anchors") or []
    if not isinstance(anchors, list):
        raise skillpack.PackError("E_PACKAGE_INTEGRITY", "stop_point_anchors must be a list")
    cache: dict[str, dict[str, Any]] = {}
    out: list[dict[str, Any]] = []
    for anchor in anchors:
        needle = anchor.get("contains")
        if not isinstance(needle, str) or not needle:
            raise skillpack.PackError("E_PACKAGE_INTEGRITY", "stop point anchor has no contains text")
        key = json.dumps(
            {"skill": anchor.get("skill"), "path": anchor.get("path"), "toolkit_path": anchor.get("toolkit_path")},
            sort_keys=True,
            ensure_ascii=False,
        )
        if key not in cache:
            if anchor.get("skill"):
                res = skillpack.read_skill(anchor["skill"], anchor.get("path"))
                bp = res["path"] if res["path"].startswith("bundle/") else "bundle/" + res["path"]
                cache[key] = {
                    "tool": "read_skill",
                    "arguments": {"skill": anchor["skill"], "path": anchor.get("path")},
                    "bundle_path": bp,
                    "sha256": res["sha256"],
                    "text": res["text"],
                }
            elif anchor.get("toolkit_path"):
                rel = skillpack.TOOLKIT_REL + "/" + anchor["toolkit_path"]
                res = skillpack.read_bundle(rel)
                bp = res["path"] if res["path"].startswith("bundle/") else "bundle/" + res["path"]
                cache[key] = {
                    "tool": "read_bundle",
                    "arguments": {"path": rel},
                    "bundle_path": bp,
                    "sha256": res["sha256"],
                    "text": res["text"],
                }
            else:
                raise skillpack.PackError("E_PACKAGE_INTEGRITY", "stop point anchor target is missing")
        src = cache[key]
        lines = src["text"].splitlines()
        found = False
        for idx, line in enumerate(lines, start=1):
            if needle in line:
                found = True
                out.append(
                    {
                        "label": anchor.get("label", ""),
                        "bundle_path": src["bundle_path"],
                        "sha256": src["sha256"],
                        "line": idx,
                        "text": line.strip(),
                        "anchor_text": needle,
                        "read_with": {"tool": src["tool"], "arguments": src["arguments"]},
                    }
                )
        if not found:
            raise skillpack.PackError(
                "E_PACKAGE_INTEGRITY", f"stop point anchor not found in original text: {anchor.get('label', needle)}"
            )
    return out


def _parse_block_state(text: str) -> dict[str, Any]:
    """Targeted reader for the original package's workflow_state 3.6 block YAML.

    It only extracts the fields this local entry displays (top-level scalars,
    stage_acceptance, next_step, decisions). It never writes or re-serializes
    the original file and is not a general YAML implementation.
    """
    result: dict[str, Any] = {"top_level": {}, "stage_acceptance": {}, "next_step": {}, "decisions": []}
    current_block: str | None = None
    current_stage: str | None = None
    for line in text.splitlines():
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        indent = len(line) - len(line.lstrip(" "))
        stripped = line.strip()
        if indent == 0:
            m = re.match(r"^([A-Za-z0-9_]+):\s*(.*)$", line)
            if not m:
                continue
            key, val = m.group(1), m.group(2).strip()
            current_stage = None
            if key == "stage_acceptance":
                current_block = "stage_acceptance"
                continue
            if key == "next_step":
                current_block = "next_step"
                continue
            if key == "decisions":
                current_block = "decisions"
                continue
            current_block = None
            result["top_level"][key] = _unquote(val)
            continue
        if current_block == "stage_acceptance" and indent == 2:
            m = re.match(r"^([A-Za-z0-9_]+):\s*(.*)$", stripped)
            if m:
                current_stage = m.group(1)
                result["stage_acceptance"].setdefault(current_stage, {})
                if m.group(2).strip():
                    result["stage_acceptance"][current_stage]["_value"] = _unquote(m.group(2).strip())
        elif current_block == "stage_acceptance" and indent >= 4 and current_stage:
            m = re.match(r"^([A-Za-z0-9_]+):\s*(.*)$", stripped)
            if m:
                result["stage_acceptance"][current_stage][m.group(1)] = _unquote(m.group(2).strip())
        elif current_block == "next_step":
            m = re.match(r"^([A-Za-z0-9_]+):\s*(.*)$", stripped)
            if m:
                result["next_step"][m.group(1)] = _unquote(m.group(2).strip())
        elif current_block == "decisions":
            if stripped.startswith("- "):
                result["decisions"].append(_unquote(stripped[2:].strip()))
    return result


def _summarize_workflow_state(path: Path) -> dict[str, Any]:
    info: dict[str, Any] = {"path": "workflow_state.yaml", "exists": path.is_file()}
    if not path.is_file():
        return info
    text, data = _read_text(path, "workflow_state.yaml")
    info.update({"sha256": _sha_bytes(data), "bytes": len(data), "line_count": len(text.splitlines())})
    try:
        parsed = json.loads(text)
        fmt = "json"
    except Exception:  # noqa: BLE001
        parsed = None
        fmt = "block_yaml_subset"
    if isinstance(parsed, dict):
        next_step = parsed.get("next_step") if isinstance(parsed.get("next_step"), dict) else {}
        info["format"] = fmt
        info["summary"] = {
            "schema_version": parsed.get("schema_version"),
            "run_id": parsed.get("run_id"),
            "mode": parsed.get("mode"),
            "scenario": parsed.get("scenario"),
            "run_mode": parsed.get("run_mode"),
            "product_id": parsed.get("product_id"),
            "product_name": parsed.get("product_name"),
            "current_step": parsed.get("current_step"),
            "stage_acceptance": parsed.get("stage_acceptance"),
            "next_step": parsed.get("next_step"),
            "blocked_reason": next_step.get("blocked_reason", parsed.get("blocked_reason")),
            "decisions": parsed.get("decisions", []),
        }
    else:
        block = _parse_block_state(text)
        top = block["top_level"]
        next_step = block["next_step"]
        info["format"] = fmt
        info["summary"] = {
            "schema_version": top.get("schema_version"),
            "run_id": top.get("run_id"),
            "mode": top.get("mode"),
            "scenario": top.get("scenario"),
            "run_mode": top.get("run_mode"),
            "product_id": top.get("product_id"),
            "product_name": top.get("product_name"),
            "current_step": top.get("current_step"),
            "stage_acceptance": block["stage_acceptance"],
            "next_step": next_step,
            "blocked_reason": next_step.get("blocked_reason", top.get("blocked_reason")),
            "decisions": block["decisions"],
        }
    return info


def _run_root(run_dir: str) -> Path:
    if not isinstance(run_dir, str) or not run_dir.strip():
        raise skillpack.PackError("E_ARGS", "run-dir is required")
    root = Path(run_dir).expanduser()
    if not root.exists():
        raise skillpack.PackError("E_RUN_NOT_FOUND", f"run dir not found: {run_dir}")
    resolved = root.resolve()
    if not resolved.is_dir():
        raise skillpack.PackError("E_RUN_NOT_FOUND", f"run dir is not a directory: {run_dir}")
    return resolved


def original_progress(run_dir: str) -> dict[str, Any]:
    root = _run_root(run_dir)
    ws = _summarize_workflow_state(root / "workflow_state.yaml")
    return {
        "run_dir": str(root),
        "read_only": True,
        "workflow_state": ws,
    }


def _stage_hint(data: dict[str, Any]) -> str | None:
    for key in ("stage", "cycle_id"):
        val = data.get(key)
        if isinstance(val, str):
            token = val.split("-", 1)[0].strip()
            if re.match(r"^S\d+$", token):
                return token
    return None


def extract_pending_reviews(run_dir: str) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Read non-pass gate items / pending review artifacts verbatim from a run.

    Returns (pending_reviews, scanned_sources). No thresholds or business rules
    are evaluated here: a review is listed purely because the original artifact
    records a non-"pass" status.
    """
    root = _run_root(run_dir)
    report_dir = root / "生成报告"
    reviews: list[dict[str, Any]] = []
    scanned: list[dict[str, Any]] = []
    if report_dir.is_symlink() or not report_dir.is_dir():
        return reviews, scanned
    try:
        if root not in report_dir.resolve().parents:
            return reviews, scanned
    except OSError:
        return reviews, scanned
    candidates = []
    for p in sorted(report_dir.iterdir()):
        if p.is_file() and p.suffix.lower() in (".yaml", ".yml", ".json"):
            candidates.append(p)
    for p in candidates:
        if p.is_symlink():
            continue
        rel = p.relative_to(root).as_posix()
        try:
            text, data = _read_text(p, rel)
            parsed = json.loads(text)
        except skillpack.PackError:
            continue
        except Exception:  # noqa: BLE001
            continue
        if not isinstance(parsed, dict):
            continue
        sha = _sha_bytes(data)
        scanned.append({"path": rel, "sha256": sha})
        stage = _stage_hint(parsed)
        gate_items = parsed.get("gate_items")
        if isinstance(gate_items, list):
            for item in gate_items:
                if not isinstance(item, dict):
                    continue
                status = item.get("status")
                if isinstance(status, str) and status.strip().lower() == "pass":
                    continue
                name = item.get("item") or "item"
                item_stage = parsed.get("stage") or stage or "unknown"
                reviews.append(
                    {
                        "review_id": f"gate:{item_stage}:{name}",
                        "kind": "acceptance_gate_item",
                        "stage": item_stage,
                        "item": name,
                        "status": status,
                        "artifact_status": parsed.get("status"),
                        "evidence": item.get("evidence"),
                        "source": {"path": rel, "sha256": sha},
                    }
                )
        sr = parsed.get("strategy_review")
        if isinstance(sr, dict):
            status = sr.get("status")
            if isinstance(status, str) and status.strip() and status.strip() != "approved":
                strategy_id = parsed.get("strategy_id") or rel
                reviews.append(
                    {
                        "review_id": f"strategy_review:{strategy_id}",
                        "kind": "strategy_review",
                        "stage": stage,
                        "status": status,
                        "strategy_id": parsed.get("strategy_id"),
                        "strategy_version": parsed.get("strategy_version"),
                        "strategy_hash": parsed.get("strategy_hash"),
                        "reviewed_by": sr.get("reviewed_by"),
                        "approved_strategy_hash": sr.get("approved_strategy_hash"),
                        "pending_reason": sr.get("pending_reason"),
                        "source": {"path": rel, "sha256": sha},
                    }
                )
    return reviews, scanned


def _decision_fresh(decision: dict[str, Any], review: dict[str, Any]) -> bool:
    source_sha = (review.get("source") or {}).get("sha256")
    return bool(decision.get("review_source_sha256")) and decision.get("review_source_sha256") == source_sha


def _apply_decisions(pending: list[dict[str, Any]], decisions: list[dict[str, Any]]) -> dict[str, Any]:
    pending_out: list[dict[str, Any]] = []
    unresolved: list[str] = []
    for review in pending:
        matching = [d for d in decisions if isinstance(d, dict) and d.get("review_id") == review["review_id"]]
        fresh = [d for d in matching if _decision_fresh(d, review)]
        stale = [d for d in matching if not _decision_fresh(d, review)]
        item = dict(review)
        item["recorded_explicit_replies"] = [
            {
                "decision_id": d.get("decision_id"),
                "user_reply": d.get("user_reply"),
                "user_reply_sha256": d.get("user_reply_sha256"),
                "recorded_at": d.get("recorded_at"),
                "source_message_id": d.get("source_message_id"),
                "interpreted": False,
            }
            for d in fresh
        ]
        item["stale_decisions_ignored"] = [
            {"decision_id": d.get("decision_id"), "reason": "review_source_sha256_changed_or_missing"} for d in stale
        ]
        item["has_fresh_explicit_reply"] = bool(fresh)
        if not fresh:
            unresolved.append(review["review_id"])
        pending_out.append(item)
    return {"pending_reviews": pending_out, "unresolved_review_ids": unresolved}


def _session_path(project: str, store_dir: str) -> Path:
    return _project_dir(store_dir, project) / "session.json"


def _load_session(project: str, store_dir: str) -> dict[str, Any]:
    path = _session_path(project, store_dir)
    if not path.is_file():
        raise skillpack.PackError(
            "E_SESSION_NOT_FOUND", f"no session for project {project}; run select first with the same --store-dir"
        )
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except Exception:  # noqa: BLE001
        raise skillpack.PackError("E_SESSION_INVALID", "session.json is not valid JSON")
    if not isinstance(data, dict) or data.get("project") != project:
        raise skillpack.PackError("E_SESSION_INVALID", "session.json does not match project")
    return data


def _render_template(name: str, mapping: dict[str, str]) -> str:
    path = PLUGIN_ROOT / "bot" / name
    try:
        text = path.read_text(encoding="utf-8")
    except OSError:
        raise skillpack.PackError("E_PACKAGE_INTEGRITY", f"missing template: bot/{name}")
    for key, val in mapping.items():
        text = text.replace(key, val)
    return text


def _status_summary(progress: dict[str, Any]) -> dict[str, Any]:
    ws = progress.get("workflow_state") or {}
    summary = ws.get("summary") or {}
    return {
        "workflow_state_path": ws.get("path"),
        "workflow_state_sha256": ws.get("sha256"),
        "workflow_state_format": ws.get("format"),
        "current_step": summary.get("current_step"),
        "stage_acceptance": summary.get("stage_acceptance"),
        "next_step": summary.get("next_step"),
        "blocked_reason": summary.get("blocked_reason"),
        "original_decisions": summary.get("decisions"),
    }


def _decision_public(decision: dict[str, Any], review_lookup: dict[str, dict[str, Any]]) -> dict[str, Any]:
    review = review_lookup.get(decision.get("review_id"))
    out = {
        "decision_id": decision.get("decision_id"),
        "review_id": decision.get("review_id"),
        "user_reply": decision.get("user_reply"),
        "user_reply_sha256": decision.get("user_reply_sha256"),
        "recorded_at": decision.get("recorded_at"),
        "source_message_id": decision.get("source_message_id"),
        "review_source_path": decision.get("review_source_path"),
        "review_source_sha256": decision.get("review_source_sha256"),
        "interpreted": False,
        "applied_to_original_run": False,
        "fresh": bool(review and _decision_fresh(decision, review)),
        "stale": bool(review and not _decision_fresh(decision, review)),
    }
    if review is None:
        out["review_present_now"] = False
    else:
        out["review_present_now"] = True
        out["review_status_now"] = review.get("status")
    return out


def select_chain(chain_id: str, project: str, run_dir: str, store_dir: str) -> dict[str, Any]:
    _validate_project(project)
    chain = _get_chain(chain_id)
    run_root = _run_root(run_dir)
    reads = resolve_reads(chain)
    stop_points = resolve_stop_points(chain)
    progress = original_progress(str(run_root))
    pending, scanned = extract_pending_reviews(str(run_root))
    pdir = _project_dir(store_dir, project)
    session_path = pdir / "session.json"
    handoff_dir = pdir / "handoff"
    spec_path = handoff_dir / "claude-worker-spec.txt"
    bot_message_path = handoff_dir / "bot-message.txt"
    entry_path = handoff_dir / "entry.json"

    existing: dict[str, Any] | None = None
    if session_path.is_file():
        existing = _load_session(project, store_dir)
        if existing.get("chain_id") != chain_id or existing.get("run_dir") != str(run_root):
            raise skillpack.PackError(
                "E_PROJECT_CONFLICT", "existing session for this project uses a different chain or run_dir"
            )
    decisions = list(existing.get("decisions", [])) if existing else []
    now = _now()
    session = {
        "schema": "amazon-skills-pack/project-session/v1",
        "project": project,
        "chain_id": chain_id,
        "plugin": _plugin_info(),
        "trial_dir": str(PLUGIN_ROOT),
        "run_dir": str(run_root),
        "run_dir_access": "read_only",
        "created_at": existing.get("created_at") if existing else now,
        "updated_at": now,
        "checkpoint": {
            "workflow_state_sha256": (progress.get("workflow_state") or {}).get("sha256"),
            "original_progress": _status_summary(progress),
            "pending_review_ids": [r["review_id"] for r in pending],
            "pending_review_sources": {
                r["review_id"]: (r.get("source") or {}).get("sha256") for r in pending
            },
        },
        "decisions": decisions,
        "notes": "本地会话索引与用户明确答复记录；不是工作流/状态机，不修改原 run；业务进度、门槛与审批状态以原 run 文件原文为准。",
    }
    decision_view = _apply_decisions(pending, decisions)
    mapping = {
        "__TRIAL_DIR__": str(PLUGIN_ROOT),
        "__PROJECT__": project,
        "__RUN_DIR__": str(run_root),
        "__STORE_DIR__": str(_store_root(store_dir)),
        "__CHAIN_ID__": chain_id,
        "__SPEC_FILE__": str(spec_path),
        "__PLUGIN_VERSION__": str(_plugin_info().get("version")),
        "__CLI_CMD__": _cli_command(),
    }
    spec_text = _render_template("claude-worker-spec-s2.template.txt", mapping)
    bot_text = _render_template("bot-message-s2.template.txt", mapping)
    handoff_dir.mkdir(parents=True, exist_ok=True)
    spec_path.write_text(spec_text, encoding="utf-8")
    bot_message_path.write_text(bot_text, encoding="utf-8")
    blocked = bool(decision_view["unresolved_review_ids"])
    result = {
        "ok": True,
        "entry": "select",
        "plugin": _plugin_info(),
        "project": project,
        "chain": {
            "id": chain.get("id"),
            "title": chain.get("title"),
            "description": chain.get("description"),
        },
        "run_dir": str(run_root),
        "run_dir_access": "read_only",
        "store": {
            "session_path": str(session_path),
            "handoff_dir": str(handoff_dir),
            "entry_json_path": str(entry_path),
        },
        "required_reads": reads,
        "stop_points": stop_points,
        "original_progress": _status_summary(progress),
        "original_pending_reviews": pending,
        "pending_reviews": decision_view["pending_reviews"],
        "unresolved_review_ids": decision_view["unresolved_review_ids"],
        "recorded_user_decisions": [_decision_public(d, {r["review_id"]: r for r in pending}) for d in decisions],
        "blocked_without_user_reply": blocked,
        "handoff_ready_for_original_skill": not blocked,
        "blocked_reason": (
            "awaiting_explicit_user_reply_for: " + ", ".join(decision_view["unresolved_review_ids"])
            if blocked
            else None
        ),
        "approval_or_pass_asserted_by_interface": False,
        "execution": "not_executed_by_interface",
        "delegation": {
            "via": "orca orchestration worker-start (reuse existing Orca delegation; not sent by this CLI)",
            "spec_file": str(spec_path),
            "bot_message_file": str(bot_message_path),
            "command": (
                "orca orchestration worker-start --environment local --agent claude "
                f"--worktree current --task-title '狗131历史SIF单源S2 读取与停点' "
                f"--spec-file '{spec_path}' --json"
            ),
            "worktree_note": "若 current 不被接受，先 orca worktree ps --json 取当前工作区 address.worktree，不新建/不修改工作区。",
        },
        "read_only_run": True,
    }
    _atomic_write_json(entry_path, result)
    _atomic_write_json(session_path, session)
    return result


def pending_view(project: str, store_dir: str) -> dict[str, Any]:
    session = _load_session(project, store_dir)
    run_root = _run_root(session.get("run_dir", ""))
    progress = original_progress(str(run_root))
    pending, scanned = extract_pending_reviews(str(run_root))
    decisions = session.get("decisions", [])
    if not isinstance(decisions, list):
        decisions = []
    view = _apply_decisions(pending, decisions)
    lookup = {r["review_id"]: r for r in pending}
    return {
        "ok": True,
        "entry": "pending",
        "project": project,
        "chain_id": session.get("chain_id"),
        "run_dir": str(run_root),
        "original_progress": _status_summary(progress),
        "pending_reviews": view["pending_reviews"],
        "unresolved_review_ids": view["unresolved_review_ids"],
        "recorded_user_decisions": [_decision_public(d, lookup) for d in decisions],
        "blocked_without_user_reply": bool(view["unresolved_review_ids"]),
        "approval_or_pass_asserted_by_interface": False,
        "execution": "not_executed_by_interface",
        "scanned_original_sources": scanned,
    }


def record_decision(
    project: str, store_dir: str, review_id: str, user_reply: str, source_message_id: str | None = None
) -> dict[str, Any]:
    session = _load_session(project, store_dir)
    if not isinstance(user_reply, str) or not user_reply.strip():
        raise skillpack.PackError(
            "E_USER_REPLY_REQUIRED", "an explicit non-empty user reply is required; no decision was recorded"
        )
    run_root = _run_root(session.get("run_dir", ""))
    pending, _ = extract_pending_reviews(str(run_root))
    review = next((r for r in pending if r["review_id"] == review_id), None)
    if review is None:
        raise skillpack.PackError("E_REVIEW_NOT_FOUND", f"pending review not found: {review_id}")
    decisions = session.get("decisions", [])
    if not isinstance(decisions, list):
        decisions = []
    now = _now()
    decision = {
        "decision_id": f"DEC-{len(decisions) + 1:04d}",
        "project": project,
        "review_id": review_id,
        "review_kind": review.get("kind"),
        "review_status_at_record": review.get("status"),
        "review_source_path": (review.get("source") or {}).get("path"),
        "review_source_sha256": (review.get("source") or {}).get("sha256"),
        "user_reply": user_reply,
        "user_reply_sha256": _sha_bytes(user_reply.encode("utf-8")),
        "source_message_id": source_message_id if isinstance(source_message_id, str) and source_message_id else None,
        "recorded_at": now,
        "recorded_by": "local_json_interface",
        "interpreted": False,
        "applied_to_original_run": False,
        "note": "仅记录用户明确答复原文；不替代原 Skill / 原 run 的审核、豁免或闸门判断，不修改原 run，不标记通过。",
    }
    decisions.append(decision)
    session["decisions"] = decisions
    session["updated_at"] = now
    _atomic_write_json(_session_path(project, store_dir), session)
    return {
        "ok": True,
        "entry": "decide",
        "project": project,
        "recorded": decision,
        "decisions_path": str(_session_path(project, store_dir)),
        "original_run_modified": False,
        "approval_or_pass_asserted_by_interface": False,
    }


def resume(project: str, store_dir: str) -> dict[str, Any]:
    session = _load_session(project, store_dir)
    chain = _get_chain(session.get("chain_id", ""))
    run_root = _run_root(session.get("run_dir", ""))
    reads_ok = True
    reads = []
    reads_error = None
    try:
        reads = resolve_reads(chain)
    except skillpack.PackError as exc:
        reads_ok = False
        reads_error = exc.as_dict()["error"]
    stop_points = resolve_stop_points(chain)
    progress = original_progress(str(run_root))
    pending, _ = extract_pending_reviews(str(run_root))
    decisions = session.get("decisions", [])
    if not isinstance(decisions, list):
        decisions = []
    view = _apply_decisions(pending, decisions)
    lookup = {r["review_id"]: r for r in pending}
    checkpoint = session.get("checkpoint") or {}
    ws_sha_now = (progress.get("workflow_state") or {}).get("sha256")
    changed = {
        "workflow_state": bool(ws_sha_now and checkpoint.get("workflow_state_sha256") != ws_sha_now),
        "pending_review_sources": {
            r["review_id"]: (r.get("source") or {}).get("sha256") != (checkpoint.get("pending_review_sources") or {}).get(r["review_id"])
            for r in pending
            if (r.get("source") or {}).get("sha256") != (checkpoint.get("pending_review_sources") or {}).get(r["review_id"])
        },
    }
    blocked = bool(view["unresolved_review_ids"]) or not reads_ok
    blocked_reasons = []
    if view["unresolved_review_ids"]:
        blocked_reasons.append("awaiting_explicit_user_reply_for: " + ", ".join(view["unresolved_review_ids"]))
    if not reads_ok:
        blocked_reasons.append("required original reads not verified")
    spec_path = _project_dir(store_dir, project) / "handoff" / "claude-worker-spec.txt"
    return {
        "ok": True,
        "entry": "resume",
        "project": project,
        "chain_id": session.get("chain_id"),
        "run_dir": str(run_root),
        "session": {
            "path": str(_session_path(project, store_dir)),
            "created_at": session.get("created_at"),
            "updated_at": session.get("updated_at"),
            "checkpoint_workflow_state_sha256": checkpoint.get("workflow_state_sha256"),
            "checkpoint_pending_review_ids": checkpoint.get("pending_review_ids", []),
        },
        "original_progress": _status_summary(progress),
        "changed_since_select": changed,
        "required_reads_verified": reads_ok,
        "required_reads_error": reads_error,
        "required_reads": reads,
        "stop_points": stop_points,
        "pending_reviews": view["pending_reviews"],
        "unresolved_review_ids": view["unresolved_review_ids"],
        "recorded_user_decisions": [_decision_public(d, lookup) for d in decisions],
        "blocked_without_user_reply": bool(view["unresolved_review_ids"]),
        "blocked": blocked,
        "blocked_reason": "; ".join(blocked_reasons) if blocked_reasons else None,
        "handoff_ready_for_original_skill": not blocked,
        "approval_or_pass_asserted_by_interface": False,
        "execution": "not_executed_by_interface",
        "next_handoff": (
            {
                "spec_file": str(spec_path),
                "note": "用户已对全部原包待审核项给出明确答复；可由 Claude Code 读取原 SKILL.md/references/契约并按原包规则继续。本接口不执行、不判定审批。",
            }
            if not blocked and spec_path.is_file()
            else None
        ),
    }


def _iter_report_files(root: Path) -> list[Path]:
    files: list[Path] = []
    for dirname in REPORT_DIRS:
        d = root / dirname
        if d.is_symlink() or not d.is_dir():
            continue
        try:
            if root not in d.resolve().parents:
                continue
        except OSError:
            continue
        for p in sorted(d.rglob("*")):
            if p.is_symlink():
                continue
            try:
                resolved = p.resolve(strict=True)
            except OSError:
                continue
            if root not in resolved.parents or not resolved.is_file():
                continue
            files.append(p)
    for p in sorted(root.iterdir()):
        if p.is_symlink() or not p.is_file():
            continue
        if REPORT_ROOT_RE.match(p.name) or p.name == "workflow_state.yaml":
            files.append(p)
    seen: set[str] = set()
    unique: list[Path] = []
    for p in files:
        rel = p.relative_to(root).as_posix()
        if rel not in seen:
            seen.add(rel)
            unique.append(p)
    return sorted(unique, key=lambda x: x.relative_to(root).as_posix())


def _report_allowed(rel: str) -> bool:
    if rel == "workflow_state.yaml":
        return True
    if any(rel == d or rel.startswith(d + "/") for d in REPORT_DIRS):
        return True
    if "/" not in rel and REPORT_ROOT_RE.match(rel):
        return True
    return False


def list_reports(project: str, store_dir: str, search: str | None = None, ext: str | None = None) -> dict[str, Any]:
    session = _load_session(project, store_dir)
    root = _run_root(session.get("run_dir", ""))
    items: list[dict[str, Any]] = []
    ext_n = None
    if ext is not None:
        ext_n = ext.strip().lower()
        if ext_n and not ext_n.startswith("."):
            ext_n = "." + ext_n
    for p in _iter_report_files(root):
        rel = p.relative_to(root).as_posix()
        if ext_n and p.suffix.lower() != ext_n:
            continue
        try:
            resolved = p.resolve(strict=True)
            if root not in resolved.parents or not resolved.is_file():
                continue
            size = p.stat().st_size
            sha = _sha_bytes(_read_bytes(p, rel, max_bytes=64 * 1024 * 1024))
        except skillpack.PackError:
            continue
        item: dict[str, Any] = {
            "path": rel,
            "ext": p.suffix.lower(),
            "size": size,
            "sha256": sha,
        }
        if search is not None:
            if p.suffix.lower() not in TEXT_EXTS or size > MAX_BYTES:
                continue
            try:
                text, _ = _read_text(p, rel)
            except skillpack.PackError:
                continue
            if search not in text:
                continue
            matches = []
            for idx, line in enumerate(text.splitlines(), start=1):
                if search in line:
                    matches.append({"line": idx, "text": line.strip()[:500]})
                    if len(matches) >= MAX_SEARCH_MATCHES:
                        break
            item["matches"] = matches
        items.append(item)
    return {
        "ok": True,
        "entry": "reports",
        "project": project,
        "chain_id": session.get("chain_id"),
        "run_dir": str(root),
        "search": search,
        "ext": ext_n,
        "count": len(items),
        "reports": items,
        "read_only_run": True,
        "execution": "not_executed_by_interface",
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
    if any(not isinstance(v, int) or isinstance(v, bool) for v in (start, end)):
        raise skillpack.PackError("E_ARGS", "line ranges must be integers")
    if total == 0:
        if start == 1 and end == 0:
            return "", {"start_line": 1, "end_line": 0, "line_count": 0}
        raise skillpack.PackError("E_ARGS", "file is empty")
    if start < 1 or end < start or end > total:
        raise skillpack.PackError("E_ARGS", f"invalid line range {start}-{end} for file with {total} lines")
    chosen = lines[start - 1 : end]
    if numbered:
        out = "\n".join(f"{start + i:6d}| {line}" for i, line in enumerate(chosen))
    else:
        out = "\n".join(chosen)
    return out, {"start_line": start, "end_line": end, "line_count": total}


def read_report(
    project: str,
    store_dir: str,
    rel_path: str,
    start_line: int | None = None,
    end_line: int | None = None,
    numbered: bool = False,
) -> dict[str, Any]:
    session = _load_session(project, store_dir)
    root = _run_root(session.get("run_dir", ""))
    rel_n = _normalize_rel(rel_path)
    if not _report_allowed(rel_n):
        raise skillpack.PackError("E_PATH_FORBIDDEN", "path is outside the allowed report sections of this project run")
    resolved = _safe_file(root, rel_n)
    text, data = _read_text(resolved, rel_n)
    out_text, rng = _slice_lines(text, start_line, end_line, bool(numbered))
    return {
        "ok": True,
        "entry": "report-read",
        "project": project,
        "path": rel_n,
        "sha256": _sha_bytes(data),
        "size": len(data),
        "full_line_count": rng["line_count"],
        "range": {"start_line": rng["start_line"], "end_line": rng["end_line"]},
        "numbered": bool(numbered),
        "text": out_text,
        "read_only_run": True,
        "execution": "not_executed_by_interface",
    }
