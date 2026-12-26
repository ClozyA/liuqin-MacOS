# mac001 NativeMetal V2

Use a separate `migration/` export of UniXNU `62815157e9bd44a910fa8c727ad0f631d834796f`.
Under its `drivers/`, check out NativeMetal `7b8620cbd28a257d87d67d1ce3298dd4ad7f8911`,
Adreno740 `0bd6c5e4528833401bd635224862c3f111587866` and GopFramebuffer
`53f49cd506aa8e07adcfda22a620a2c70671e5b6`. Apply `patches/NativeMetal-730v3.patch`
from the NativeMetal checkout. These are userspace build inputs. The kernel retains
the board's A730 CP, firmware, hybrid-page mapping and ABI v2 provider.

After building the base desktop runtime with the original pinned core, run
`bash scripts/build-native-mac001.sh`. Use **both** `migration/build/runtime/desktop-addon.bin`
and `migration/build/runtime/owner-trust.bundle` as absolute `--gpu-addon` and
`--owner-trust-cache` arguments for kernel and payload builds. Keep the same Data seed.
The repacker replaces the GPU bundle and preserves the other desktop resources.
The chip ID is `0x07030002` (Mesa FD725). Do not install A740 shader cache seeds.
