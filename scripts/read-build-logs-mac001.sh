#!/bin/bash
# Summarize or tail host-side build logs from the workspace.
# Usage:
#   bash scripts/read-build-logs-mac001.sh list          # newest logs with sizes
#   bash scripts/read-build-logs-mac001.sh errors        # grep build errors/warnings across recent logs
#   bash scripts/read-build-logs-mac001.sh tail [FILE]   # tail newest log or FILE
set -euo pipefail
source "$(dirname "$0")/../env.sh"
LOGS="$LIUQIN_MAC/logs"
mkdir -p "$LOGS"
cmd="${1:-list}"
shift || true
case "$cmd" in
  list)
    ls -lt "$LOGS" | head -40
    ;;
  errors)
    for pat in 'error:' 'fatal error:' 'FAILED' 'Traceback' 'panic' 'undefined symbol' 'ld: error'; do
      echo "===== $pat ====="
      grep -n -I -E "$pat" "$LOGS"/*.log 2>/dev/null | tail -25 || true
    done
    ;;
  tail)
    if [ $# -gt 0 ]; then f="$1"; else f="$(ls -t "$LOGS"/*.log 2>/dev/null | head -1)"; fi
    [ -n "$f" ] || { echo "no logs found"; exit 1; }
    echo "== $f =="
    tail -n 200 "$f"
    ;;
  *)
    echo "usage: $0 list|errors|tail [FILE]" >&2
    exit 2
    ;;
esac
