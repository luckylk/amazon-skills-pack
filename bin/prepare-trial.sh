#!/bin/sh
# Prepare trial helper files. Prefers Node.js (no Python needed); falls back to Python 3.8+.
set -eu
case "$0" in
  */*) SELF_DIR=${0%/*} ;;
  *) SELF_DIR=. ;;
esac
DIR=$(CDPATH= cd -- "$SELF_DIR/.." && pwd)
if command -v node >/dev/null 2>&1 &&
  node -e "process.exit(Number(process.versions.node.split('.')[0]) >= 12 ? 0 : 1)" >/dev/null 2>&1; then
  exec node "$DIR/bin/prepare_trial.js" "$@"
fi
if command -v python3 >/dev/null 2>&1 &&
  python3 -c 'import sys; sys.exit(0 if sys.version_info >= (3, 8) else 1)' >/dev/null 2>&1; then
  exec python3 -I -B "$DIR/bin/prepare_trial.py" "$@"
fi
if command -v python >/dev/null 2>&1 &&
  python -c 'import sys; sys.exit(0 if sys.version_info >= (3, 8) else 1)' >/dev/null 2>&1; then
  exec python -I -B "$DIR/bin/prepare_trial.py" "$@"
fi
printf '%s\n' \
  "amazon-skills-pack: Node.js 12+ or Python 3.8+ not found (tried node, python3, python)." \
  "  Install Node.js 12+ (recommended) or Python 3.8+, then retry. On Windows use bin\\prepare-trial.cmd." \
  "  未找到 Node.js 12+ 或 Python 3.8+（已尝试 node、python3、python）。请安装 Node.js 12+（推荐）或 Python 3.8+ 后重试；Windows 请使用 bin\\prepare-trial.cmd。" >&2
exit 127
