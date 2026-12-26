#!/bin/bash
# Kept as a convenience wrapper: repack the already-built payload into the main shim boot image.
set -euo pipefail
exec bash "$(dirname "$0")/build-payload-variant-mac001.sh" main
