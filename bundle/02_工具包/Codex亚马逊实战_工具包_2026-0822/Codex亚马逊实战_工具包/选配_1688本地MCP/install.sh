#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
ROOT="$(pwd)"

pick_python() {
  local c
  for c in python3.13 python3.12 python3.11 python3.10 python3; do
    if command -v "$c" >/dev/null 2>&1; then
      if "$c" -c 'import sys; raise SystemExit(0 if sys.version_info >= (3, 10) else 1)'; then
        echo "$c"
        return 0
      fi
    fi
  done
  return 1
}

PY="$(pick_python || true)"
if [[ -z "${PY}" ]]; then
  echo "需要 Python 3.10+。先装 python.org 或 brew install python@3.12"
  exit 1
fi
echo "使用：$PY ($("$PY" --version))"

"$PY" -m venv .venv
./.venv/bin/python -m pip install -U pip
./.venv/bin/pip install -r requirements.txt
./.venv/bin/playwright install chromium

PY_ABS="$ROOT/.venv/bin/python"
SRV_ABS="$ROOT/server.py"
echo
echo "安装完成。把下面这段追加到 ~/.codex/config.toml，然后完全退出再开 Codex："
echo
cat <<EOF
[mcp_servers.1688_scraper]
command = "$PY_ABS"
args = ["$SRV_ABS"]
startup_timeout_sec = 60
EOF
