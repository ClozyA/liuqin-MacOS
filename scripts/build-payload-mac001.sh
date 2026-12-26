#!/bin/bash
# Kept as a convenience wrapper: build the full mac001 image set (see scripts/build-all-mac001.sh).
set -euo pipefail
exec bash "$(dirname "$0")/build-all-mac001.sh" "$@"
