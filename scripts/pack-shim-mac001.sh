#!/bin/bash
# Pack a LIUQIN03 payload (or any shim payload) into an Android boot v2 image with the liuqin shim.
set -euo pipefail
source "$(dirname "$0")/../env.sh"
PAYLOAD="${1:?usage: pack-shim-mac001.sh PAYLOAD [OUTPUT_IMG]}"
OUT="${2:-$LIUQIN_MAC/images/shim-boot-liuqin-mac001.img}"
DTB="${DTB:-$LIUQIN_MAC/firmware/liuqin-abl.dtb}"
[ -f "$PAYLOAD" ] || { echo "missing payload: $PAYLOAD" >&2; exit 1; }
[ -f "$DTB" ] || { echo "missing ABL DTB: $DTB" >&2; exit 1; }
cd "$LIUQIN_MAC/shim"
LLD="$LLD" DTB="$DTB" SHIM_QUIET=1 bash build.sh "$PAYLOAD"
mkdir -p "$(dirname "$OUT")"
cp out/shim-boot.img "$OUT"
ls -lh "$OUT"
