#!/usr/bin/env python3
"""Minimal read-only stdio MCP server for the bundled original Amazon skills.

Protocol: JSON-RPC 2.0 over stdio, newline-delimited (also tolerates Content-Length framing on input).
No network, no subprocess, no file writes, no skill logic beyond discovery/read/guide.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

sys.dont_write_bytecode = True
PLUGIN_ROOT = Path(__file__).resolve().parents[1]
if str(PLUGIN_ROOT / "lib") not in sys.path:
    sys.path.insert(0, str(PLUGIN_ROOT / "lib"))

import skillpack  # noqa: E402

SERVER_NAME = "amazon-skills-pack"
SERVER_VERSION = "0.2.0"
SUPPORTED_PROTOCOLS = ("2025-06-18", "2025-03-26", "2024-11-05")


def _write_message(payload: dict) -> None:
    data = json.dumps(payload, ensure_ascii=False, separators=(",", ":"))
    sys.stdout.write(data + "\n")
    sys.stdout.flush()


def _result(req_id, result: dict) -> None:
    _write_message({"jsonrpc": "2.0", "id": req_id, "result": result})


def _error(req_id, code: int, message: str) -> None:
    _write_message({"jsonrpc": "2.0", "id": req_id, "error": {"code": code, "message": message}})


def _read_message(stream) -> dict | None:
    """Read one JSON-RPC message; returns None at EOF. Supports newline or Content-Length framing."""
    while True:
        line = stream.readline()
        if not line:
            return None
        if not line.strip():
            continue
        if line.lower().startswith(b"content-length:"):
            try:
                length = int(line.split(b":", 1)[1].strip())
            except ValueError:
                return {"__parse_error__": "invalid Content-Length"}
            # consume remaining headers until blank line
            while True:
                h = stream.readline()
                if not h or h in (b"\r\n", b"\n"):
                    break
            body = stream.read(length)
            try:
                return json.loads(body.decode("utf-8"))
            except Exception as exc:  # noqa: BLE001
                return {"__parse_error__": f"invalid JSON: {exc}"}
        try:
            return json.loads(line.decode("utf-8"))
        except Exception as exc:  # noqa: BLE001
            return {"__parse_error__": f"invalid JSON: {exc}"}


def _handle(message: dict) -> None:
    if "__parse_error__" in message:
        _error(None, -32700, "Parse error")
        return
    if not isinstance(message, dict) or message.get("jsonrpc") != "2.0":
        _error(None, -32600, "Invalid Request")
        return
    method = message.get("method")
    req_id = message.get("id")
    has_id = "id" in message
    params = message.get("params") or {}

    if not isinstance(method, str):
        if has_id:
            _error(req_id, -32600, "Invalid Request")
        return

    if method == "notifications/initialized" or method.startswith("notifications/"):
        return
    if method == "initialize":
        requested = params.get("protocolVersion") if isinstance(params, dict) else None
        version = requested if requested in SUPPORTED_PROTOCOLS else "2025-06-18"
        _result(
            req_id,
            {
                "protocolVersion": version,
                "capabilities": {"tools": {"listChanged": False}},
                "serverInfo": {"name": SERVER_NAME, "version": SERVER_VERSION},
                "instructions": (
                    "Read-only access to the original bundled Codex 亚马逊实战 skills (28 SKILL.md + "
                    "_keyword_system_contract), 口令台, 总说明 and blank enterprise templates. "
                    "Use list_skills, build_skill_guide, then read_skill to load the original SKILL.md text. "
                    "This server never replaces the skill's own rules or executes bundled scripts."
                ),
            },
        )
        return
    if method == "ping":
        if has_id:
            _result(req_id, {})
        return
    if method == "tools/list":
        if has_id:
            _result(req_id, {"tools": skillpack.TOOLS})
        return
    if method == "tools/call":
        if not has_id:
            return
        if not isinstance(params, dict):
            _error(req_id, -32602, "Invalid params")
            return
        name = params.get("name")
        arguments = params.get("arguments", {})
        if not isinstance(name, str) or not isinstance(arguments, dict):
            _error(req_id, -32602, "Invalid params")
            return
        try:
            result = skillpack.dispatch_tool(name, arguments)
            _result(
                req_id,
                {
                    "content": [{"type": "text", "text": json.dumps(result, ensure_ascii=False)}],
                    "isError": False,
                },
            )
        except skillpack.PackError as exc:
            _result(
                req_id,
                {
                    "content": [{"type": "text", "text": json.dumps(exc.as_dict(), ensure_ascii=False)}],
                    "isError": True,
                },
            )
        except Exception as exc:  # noqa: BLE001 - never leak stack traces or paths
            err = {"ok": False, "error": {"code": "E_INTERNAL", "message": f"internal error: {type(exc).__name__}"}}
            _result(
                req_id,
                {
                    "content": [{"type": "text", "text": json.dumps(err, ensure_ascii=False)}],
                    "isError": True,
                },
            )
        return
    if has_id:
        _error(req_id, -32601, f"Method not found: {method}")


def main() -> int:
    stream = sys.stdin.buffer
    while True:
        message = _read_message(stream)
        if message is None:
            return 0
        _handle(message)


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except BrokenPipeError:
        raise SystemExit(0)
