# Liuqin 12 GB / 512 GB: baseline evaluation (research only)

Target: Xiaomi Pad 6 Pro, SM8475, 12 GB RAM, 512 GB storage. This note is a source comparison, not a supported port or bootable image. No operation in the inventory test suite flashes or modifies a device.

## Repositories and immutable revisions

- [UniXNU framework](https://github.com/UniXNU/UniXNU/tree/fed8ee0afac76b60b02ef549c244bc39ec4dc63c): current main at review time.
- [QPRS-6/liuqin-MacOS](https://github.com/QPRS-6/liuqin-MacOS/tree/c58399b7296577c1927d0ce23e5c88d6f9249955): self-contained experimental macOS 27.3 workspace, author reports operation on 8 GB. The 12 GB variant is explicitly unverified.
- [ASGPIPO device baseline](https://github.com/ASGPIPO/UniXNU-liuqin-ipados27/tree/951291c447e36bce3466ab852a4110fec68d379e): cited by QPRS as its starting device snapshot, itself a fork of menglilongxia.
- [UniXNU/liuqin-ipados27-build macOS CI](https://github.com/UniXNU/liuqin-ipados27-build/actions/runs/51928834190): a successful December 26 build on `macos27` at 165cdf89257ff24e4c605658818de8ddc34fe4ed. Artifact metadata lists boot/logs/policies, not independent evidence of desktop operation or a complete 12 GB installer.
- The [original 12 GB device record](https://github.com/menglilongxia/UniXNU-liuqin-ipados27) describes author-tested iPadOS 27.0.1 rather than macOS; it is valuable hardware evidence but does not validate the separate macOS path.

## Exact source comparison

Git index blob/mode comparison against the cited upstream device revision: 263 files on upstream versus 342 on QPRS device/; 221 unchanged, 42 changed, 79 new, 0 removed. Changed existing file diff +2,998/-509 lines. Categories include wireless, GPU, audio, display, input, CPU/power, sleep, storage and macOS integration. New files include imported headers and generated inputs, so these figures are not a measure of original lines authored by QPRS.

The vendored UniXNU core corresponds to its pinned 8542980d02b4d2cc5c32ee3542de1760b2562aac. 733 unchanged and 11 changed existing non-document paths. Of 517 new paths, 516 are under expanded upstream Git submodules; 1,566 documentation paths and 20 gitlinks are absent from the vendored tree. The 17 changed NativeMetal files are likewise based on the pinned upstream component; most GPU code is inherited.

## Decision

Use the maintained UniXNU framework and 12 GB device records as the primary research baseline; keep QPRS's experimental macOS implementation as a separate source reference. Neither baseline has demonstrated an independently verified, redistributable 12 GB macOS release. Do not conflate successful host CI, a reported 8 GB macOS desktop, and a reported 12 GB iPadOS desktop.

## Required evidence before device-specific implementation can be accepted

- Actual, read-only device model and storage metadata; identify whether a separate HFS partition exists. Android filesystem visibility does not establish GPT integrity or real startup memory ownership.
- Real hardware-specific reserved-memory layout, panel identity, and independent integrity/compatibility review. Do not change storage protection or root integrity checks to satisfy a build.
- Reproducible licensed toolchain and vendor inputs, adequate disk capacity, and separate acceptance of the ordinary build, device boot, UI, data persistence, and integrity checks. Standard GitHub-hosted runners list only 14 GB storage; actual free disk capacity must be inspected before planning any whole-image build.

The companion `tools/liuqin-readonly-inventory` is an ordinary Android metadata collector and host-only test suite. It does not implement 12 GB boot support, generate an OS image, or access private device files. Its test results must never be represented as evidence of successful macOS compilation or boot.
