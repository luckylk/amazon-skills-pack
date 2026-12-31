#!/bin/sh
# Generate and print the Bot delegation message (start|liuwen|s2 <project> <run-dir> <store-dir>).
set -eu
case "$0" in
  */*) SELF_DIR=${0%/*} ;;
  *) SELF_DIR=. ;;
esac
DIR=$(CDPATH= cd -- "$SELF_DIR/.." && pwd)
MODE="${1:-start}"

find_python() {
  if command -v python3 >/dev/null 2>&1 &&
    python3 -c 'import sys; sys.exit(0 if sys.version_info >= (3, 8) else 1)' >/dev/null 2>&1; then
    PY=python3; PY_PREFIX=
    return 0
  fi
  if command -v python >/dev/null 2>&1 &&
    python -c 'import sys; sys.exit(0 if sys.version_info >= (3, 8) else 1)' >/dev/null 2>&1; then
    PY=python; PY_PREFIX=
    return 0
  fi
  if command -v py >/dev/null 2>&1 &&
    py -3 -c 'import sys; sys.exit(0 if sys.version_info >= (3, 8) else 1)' >/dev/null 2>&1; then
    PY=py; PY_PREFIX=-3
    return 0
  fi
  return 1
}

run_py() {
  if [ -n "${PY_PREFIX:-}" ]; then
    "$PY" "$PY_PREFIX" "$@"
  else
    "$PY" "$@"
  fi
}

run_prepare() {
  if command -v node >/dev/null 2>&1 &&
    node -e "process.exit(Number(process.versions.node.split('.')[0]) >= 12 ? 0 : 1)" >/dev/null 2>&1; then
    node "$DIR/bin/prepare_trial.js" --quiet >/dev/null
    return 0
  fi
  if find_python; then
    run_py -I -B "$DIR/bin/prepare_trial.py" --quiet >/dev/null
    return 0
  fi
  printf '%s\n' \
    "amazon-skills-pack: Node.js 12+ or Python 3.8+ not found." \
    "  Install Node.js 12+ (recommended) or Python 3.8+ (Windows: use bot\\make-bot-message.cmd)." \
    "  未找到 Node.js 12+ 或 Python 3.8+；请安装 Node.js 12+（推荐）或 Python 3.8+（Windows 请用 bot\\make-bot-message.cmd）。" >&2
  exit 127
}

case "$MODE" in
  start|liuwen)
    run_prepare
    cat "$DIR/bot/bot-message-${MODE}.txt"
    ;;
  s2)
    if [ "$#" -lt 4 ]; then
      echo "usage: $0 s2 <project> <run-dir> <store-dir>" >&2
      exit 2
    fi
    run_prepare
    if ! find_python; then
      printf '%s\n' \
        "amazon-skills-pack: the s2 command needs the Python 3.8+ CLI (amazon-skills-cli select)." \
        "  Install Python 3.8+ or run the read-only MCP server with Node.js (mcp/server.js)." \
        "  s2 子命令需要 Python 3.8+ 的 CLI（amazon-skills-cli select）；请安装 Python，或使用 Node 版只读 MCP。" >&2
      exit 127
    fi
    run_py -I -B "$DIR/bin/amazon-skills-cli" select gou131-history-sif-s2 \
      --project "$2" --run-dir "$3" --store-dir "$4" >/dev/null
    cat "$4/projects/$2/handoff/bot-message.txt"
    ;;
  *)
    echo "usage: $0 [start|liuwen|s2 <project> <run-dir> <store-dir>]" >&2
    exit 2
    ;;
esac
