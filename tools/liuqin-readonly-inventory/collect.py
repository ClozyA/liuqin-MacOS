#!/usr/bin/env python3
"""Read minimal Xiaomi Pad 6 Pro metadata over one authorized USB connection. No root or flash."""
import argparse
import json
from pathlib import Path
import re
import subprocess
import sys

from layout import integer, read_report, storage

# Only metadata; not one block device is opened. Custom labels are anonymized before ADB transfer.
QUERY = r"""
printf 'P\t%s\n' "$(getprop ro.product.device)"
printf 'M\t%s\n' "$(awk '/^MemTotal:/ {print $2; exit}' /proc/meminfo 2>/dev/null)"
lock=$(getprop ro.boot.flash.locked); case "$lock" in 0|1) ;; *) lock=unknown ;; esac
slot=$(getprop ro.boot.slot_suffix); case "$slot" in _a|_b) ;; *) slot=unknown ;; esac
printf 'B\t%s\t%s\n' "$lock" "$slot"
for disk in /sys/class/block/sd*; do
    [ -e "$disk" ] && [ ! -e "$disk/partition" ] || continue
    target=$(readlink -f "$disk/device") || continue
    scsi=${target##*/}; lun=${scsi##*:}
    case "$scsi" in *:*:*:*) ;; *) continue ;; esac
    [ "$lun" = 0 ] || continue
    d=${disk##*/}
    printf 'D\t%s\t%s\t%s\t%s\n' "$d" "$lun" "$(cat "$disk/queue/logical_block_size" 2>/dev/null)" "$(cat "$disk/size" 2>/dev/null)"
    for part in "$disk"/"$d"*; do
        [ -e "$part/partition" ] || continue
        name=$(sed -n 's/^PARTNAME=//p' "$part/uevent" 2>/dev/null)
        case "$name" in hfs|userdata|'') ;; *) name=other ;; esac
        printf 'E\t%s\t%s\t%s\t%s\n' "$d" "$name" "$(cat "$part/start" 2>/dev/null)" "$(cat "$part/size" 2>/dev/null)"
    done
done
"""


def parse(text):
    if len(text) > 256*1024:
        raise ValueError("too much sysfs output")
    product = ram = boot = None
    disks = {}
    for row in text.splitlines():
        c = row.split("\t")
        if len(c) == 2 and c[0] == "P" and product is None:
            if c[1] != "liuqin":
                raise ValueError("not liuqin or no product visible; no inventory written")
            product = c[1]
        elif len(c) == 2 and c[0] == "M" and ram is None:
            ram = {"linux_memtotal_kib": integer(c[1], "Linux MemTotal", 1, 32 << 20) if c[1] else None}
        elif len(c) == 3 and c[0] == "B" and boot is None:
            if c[1] not in ("0", "1", "unknown") or c[2] not in ("_a", "_b", "unknown"):
                raise ValueError("invalid diagnostic boot properties")
            boot = {"android_reported_lock": {"0":"unlocked", "1":"locked", "unknown":"unknown"}[c[1]], "slot_suffix":c[2]}
        elif len(c) == 5 and c[0] == "D" and c[1] not in disks and re.fullmatch(r"sd[a-z]+", c[1]):
            disks[c[1]] = dict(lun=integer(c[2],"LUN"), logical_bytes=integer(c[3],"logical bytes"),
                               sectors512=integer(c[4],"LUN sectors"), partitions=[])
        elif len(c) == 5 and c[0] == "E" and c[1] in disks:
            if c[2] not in ("hfs","userdata","other"):
                raise ValueError("incomplete label metadata; no reliable inventory")
            disks[c[1]]["partitions"].append(dict(name=c[2], start512=integer(c[3],"start512"),
                                                  size512=integer(c[4],"size512")))
        else:
            raise ValueError("incomplete or unsupported metadata; no reliable inventory")
    if product != "liuqin" or ram is None or boot is None:
        raise ValueError("incomplete Android device metadata")
    candidates = [d for d in disks.values() if any(p["name"] == "userdata" for p in d["partitions"])]
    disk = None
    if len(candidates) == 1:
        disk = candidates[0]
        disk["partitions"].sort(key=lambda p:p["start512"])
        for i, p in enumerate(disk["partitions"]):
            if p["name"] == "other":
                p["name"] = "other-" + str(i+1)
    return dict(schema="liuqin-storage-v1", product=product, ram=ram, boot=boot, disk=disk)


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--adb", default="adb", help="adb or path to platform-tools/adb.exe")
    p.add_argument("--output", type=Path, default=Path("liuqin-info.json"))
    p.add_argument("--check", type=Path, help="check an existing file offline without invoking adb")
    a = p.parse_args(argv)
    try:
        if a.check:
            result = read_report(a.check)
        else:
            if a.output.exists() or a.output.is_symlink():
                raise ValueError("output already exists; choose a new filename")
            # No shell=True. The constant ASCII script is supplied via stdin, also on Windows.
            proc = subprocess.run([a.adb,"-d","shell","sh","-s"], input=QUERY.encode("ascii"),
                                  capture_output=True, timeout=30)
            if proc.returncode:
                raise ValueError("ADB could not query exactly one authorized USB device")
            result = parse(proc.stdout.decode("utf-8"))
        try:
            f, l = storage(result)
            status = f"HFS metadata matches (inclusive 4 KiB LBAs): {f}..{l}. No firmware/boot verification."
            rc = 0
        except ValueError as exc:
            status, rc = f"Storage evidence missing or inconsistent: {exc}. No changes made.", 2
        if not a.check:
            with a.output.open("x", encoding="utf-8") as out:
                out.write(json.dumps(result, indent=2, ensure_ascii=True) + "\n")
        print(f"{a.check or a.output}: {status}")
        return rc
    except subprocess.TimeoutExpired:
        print("STOP: USB query timed out; no report written.", file=sys.stderr)
        return 2
    except (OSError, ValueError) as exc:
        print(f"STOP: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
