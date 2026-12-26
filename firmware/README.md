# firmware/

- `liuqin-abl.dtb` — ABL boot DTB for Xiaomi Pad 6 Pro (liuqin / SM8475), extracted from the stock boot image previously kept outside this repository. The shim build (`shim/build.sh`, called by `scripts/pack-shim-mac001.sh`) embeds it in the Android boot v2 image. It is a device firmware input, not an Apple binary.
- Proprietary runtime firmware (ADSP/GPU/WCN6855/etc.) is **not** stored in Git; the build reads the device's own firmware partition at runtime or uses the files documented in `device/proprietary-files.txt` / `docs/EXTERNAL-DEPS.md`.

To override the DTB path for an experiment:

```bash
DTB=/path/to/stock-boot-unpacked/dtb bash scripts/pack-shim-mac001.sh ...
```
