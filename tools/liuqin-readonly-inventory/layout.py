"""Validate the geometry visible in Linux sysfs. No device or raw disk access."""
import json
import re

U64 = (1 << 64) - 1
GIB = 1 << 30


def require(condition, message):
    if not condition:
        raise ValueError(message)


def integer(value, field, minimum=0, maximum=U64):
    if isinstance(value, str) and re.fullmatch(r"0|[1-9][0-9]{0,19}", value):
        value = int(value)
    require(type(value) is int and minimum <= value <= maximum, "invalid " + field)
    return value


def read_report(path):
    def unique(pairs):
        d = {}
        for key, value in pairs:
            require(key not in d, "duplicate JSON property")
            d[key] = value
        return d
    require(path.is_file() and path.stat().st_size <= 512*1024, "missing or oversized JSON file")
    with path.open("r", encoding="utf-8-sig") as f:
        return json.load(f, object_pairs_hook=unique)


def storage(report):
    require(isinstance(report, dict) and report.get("schema") == "liuqin-storage-v1" and
            report.get("product") == "liuqin", "wrong report schema or product")
    disk = report.get("disk")
    require(isinstance(disk, dict), "cannot identify LUN 0 from readable sysfs metadata")
    require(integer(disk.get("lun"), "LUN") == 0, "not LUN 0")
    require(integer(disk.get("logical_bytes"), "logical bytes") == 4096,
            "requires 4096-byte logical blocks")
    sectors = integer(disk.get("sectors512"), "disk size", 1, U64 // 512)
    # Marketing capacity applies to the package, not exactly to LUN 0.
    require(sectors % 8 == 0 and 400_000_000_000 <= sectors*512 <= 550_000_000_000,
            "LUN capacity inconsistent with the 512 GB retail SKU")
    parts = disk.get("partitions")
    require(isinstance(parts, list) and 0 < len(parts) <= 128, "invalid visible partition list")
    spans = []
    for p in parts:
        require(isinstance(p, dict), "invalid partition entry")
        name = p.get("name")
        require(isinstance(name, str) and
                (name in ("hfs","userdata") or re.fullmatch(r"other-[1-9][0-9]{0,2}", name)),
                "unrecognized or missing partition label class")
        start = integer(p.get("start512"), "partition start", 1, sectors)
        size = integer(p.get("size512"), "partition size", 1, sectors)
        require(start % 8 == size % 8 == 0 and size <= sectors - start,
                "partition unaligned or beyond end of LUN")
        spans.append((start, start + size, name))
    spans.sort()
    require(all(a[1] <= b[0] for a, b in zip(spans, spans[1:])), "overlapping visible partitions")
    require(len({s[2] for s in spans}) == len(spans), "duplicate partition label")
    require(any(n == "userdata" for _, _, n in spans), "userdata not accounted for on this LUN")
    h = [(s//8, e//8-1) for s, e, n in spans if n == "hfs"]
    require(len(h) == 1, "dedicated partition named exactly hfs not found")
    first, last = h[0]
    require((last-first+1)*4096 == 32*GIB, "hfs is not exactly 32 GiB")
    # Do not assume a GPT entry array length or infer its CRC from sysfs.
    require(first > 1 and last < sectors//8-1, "hfs intersects a GPT header")
    return first, last
