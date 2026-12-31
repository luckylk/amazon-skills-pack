#!/usr/bin/env bash
set -euo pipefail
DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
MODE="${1:-start}"
case "$MODE" in
  start|liuwen)
    python3 -I "$DIR/bin/prepare_trial.py" --quiet >/dev/null
    cat "$DIR/bot/bot-message-${MODE}.txt"
    ;;
  s2)
    if [ "$#" -lt 4 ]; then
      echo "usage: $0 s2 <project> <run-dir> <store-dir>" >&2
      exit 2
    fi
    python3 -I "$DIR/bin/prepare_trial.py" --quiet >/dev/null
    python3 -I -B "$DIR/bin/amazon-skills-cli" select gou131-history-sif-s2 \
      --project "$2" --run-dir "$3" --store-dir "$4" >/dev/null
    cat "$4/projects/$2/handoff/bot-message.txt"
    ;;
  *)
    echo "usage: $0 [start|liuwen|s2 <project> <run-dir> <store-dir>]" >&2
    exit 2
    ;;
esac
