#!/bin/bash
# Read device-side diagnostics for the liuqin macOS 27.3 (mac001) tablet.
# Run this script INSIDE the booted macOS tablet (Terminal), or pipe it over SSH:
#   ssh unixnu@<tablet-ip> 'bash -s' < scripts/read-logs-mac001.sh
#
# Usage: bash read-logs-mac001.sh [--full] [-o FILE]
#   --full     include 15 minutes of kernel/WindowServer unified log instead of 3 minutes
#   -o FILE    also save output to FILE (e.g. /Volumes/share/mac001-logs.txt)
set -u

FULL=0
OUT=""
while [ $# -gt 0 ]; do
  case "$1" in
    --full) FULL=1 ;;
    -o) shift; OUT="${1:-}" ;;
    -h|--help) sed -n '2,9p' "$0"; exit 0 ;;
    *) echo "unknown argument: $1" >&2; exit 2 ;;
  esac
  shift
done
if [ -n "$OUT" ]; then
  exec > >(tee "$OUT") 2>&1
fi

section() { printf '\n===== %s =====\n' "$*"; }

section "header"
date
sw_vers 2>/dev/null || true
uname -a 2>/dev/null || true
printf 'hostname: '; hostname 2>/dev/null || true

section "boot args"
sysctl -n kern.bootargs 2>/dev/null || nvram boot-args 2>/dev/null || echo "(unavailable)"

section "LiqinTelemetry (CPU/GPU/charger/battery/display)"
ioreg -c LiqinTelemetry -r -l -w0 2>/dev/null || echo "(LiqinTelemetry not present)"

section "AppleSmartBattery"
ioreg -c AppleSmartBattery -r -l -w0 2>/dev/null | grep -E \
  'ExternalConnected|IsCharging|CurrentCapacity|Amperage|InstantAmperage|Voltage|AdapterDetails|PowerTelemetryData|BatteryData|AtCriticalLevel|TimeRemaining' \
  || echo "(AppleSmartBattery not present)"

section "disk / mounts"
df -h / /System/Volumes/Data 2>/dev/null || df -h 2>/dev/null || true
mount | head -30 2>/dev/null || true

section "NativeMetal cache + stderr log"
ls -la /private/var/tmp/NativeAdrenoMetal.cache 2>/dev/null || echo "(no NativeAdrenoMetal.cache)"
for f in /private/var/tmp/NativeAdrenoMetal.cache/runtime-stderr.log \
         /private/var/tmp/NativeAdrenoMetal.cache/NativeAdrenoMetal.log; do
  if [ -f "$f" ]; then
    echo "--- $f (tail 300) ---"
    tail -n 300 "$f"
  fi
done

section "recent panic / diagnostic reports"
ls -lt /Library/Logs/DiagnosticReports 2>/dev/null | head -15 || true

section "unified log (kernel / WindowServer / NativeAdrenoMetal)"
if [ "$FULL" = 1 ]; then LAST="15m"; else LAST="3m"; fi
if command -v log >/dev/null 2>&1; then
  log show --last "$LAST" --style compact --predicate \
    'process == "kernel" OR process == "WindowServer" OR subsystem == "org.unixnu.nativemetal" OR process == "loginwindow"' \
    2>/dev/null | tail -n 800 || echo "(log show failed; run with sudo if needed)"
else
  echo "(log command not available)"
fi

section "done"
echo "If saving from the tablet, send the output file to the host for analysis."
