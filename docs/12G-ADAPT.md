# 12 GiB 机型单独适配（未验证）

> **状态：未验证。** 当前仓库的默认配置、镜像、`verify-hfs-mac001.py` 断言和实机结果全部只针对 **8 GiB**。
> 12 GiB 机型不能直接使用 8 GiB 的 `owned_memory_size` / `--liuqin-8g` / `phys_base` / `window-end`；必须单独建分支/变体并在 12 GiB 实机上验证。

本文给出适配步骤和已知的 12 GiB 内存事实；**所有地址/区间在写死前必须先用实机 DTB/ADT 和 `fastboot getvar` 复核**。

## 1. 不要破坏 8 GiB 基线

- 建议在 Git 中保留 8 GiB 基线（tag/branch `8g-verified`），12 GiB 放在独立分支（如 `12g-wip`）或通过 `RAM_VARIANT=12g` 开关切换。
- 不要在未验证前把 12 GiB 参数合并进默认 `device/board.toml`。
- 所有 12 GiB 产物仍建议使用 `mac001` + 变体后缀（例如 `*-12g.img` / `*-12g.simg`），避免覆盖 8 GiB 镜像。

## 2. 先确认真实 12 GiB 硬件/内存事实

12 GiB 上游 iPadOS 记录（见 `device/porting.toml` 的 `memory` 条目和 `refs/ASGPIPO-liuqin-ipados27`）给出的高 DRAM 拆分是：

```text
高 DRAM 总范围：0x800000000 .. 0xA80000000  (10 GiB)
  DRAM High Low:      0x800000000 .. 0x830000000   768 MiB
  HYP Reserved:       0x830000000 .. 0x840000000   256 MiB
  DRAM High Outside:  0x840000000 .. 0x8E7E00000   2686 MiB
  Window Split Guard: 0x8E7E00000 .. 0x8E8000000   2 MiB
  DRAM High Main:     0x8E8000000 .. 0xA80000000   6 GiB managed + 384 MiB UEFI headroom
```

说明：以上是**上游 12 GiB UEFI/iPadOS 基线**的拆分，不是本仓库已实机验证的 macOS shim 布局。开始前必须：

1. 在 12 GiB 平板上确认 `fastboot getvar all`（product=liuqin、socid、分区大小、当前 slot）。
2. 从该机自己的 stock boot.img / ABL DTB 或 12 GiB `uel`/ADT 中确认 `memory` 节点和 `/chosen/darwinboot-memory-size`、ABL reservations。
3. 确认低端媒体窗口（`0xfc000000` 附近）和所有 SMMU 外设窗口仍在 DRAM 分类范围内。
4. **确认 GPT 分区 `hfs` 的 LBA**：8 GiB 测试机是 `first_lba=53343227, last_lba=61731834`；12 GiB 机型通常是 512 GB SKU，GPT 末尾布局可能不同。必须在 12 GiB 机器上只读检查 GPT（例如 Linux 下 `sgdisk -p`/`gdisk -l` 或从设备分区表读取，切勿写 `userdata`），把实际 `hfs` 的 first/last LBA 填进 `device/board.toml` 和校验脚本。若 12 GiB 机器上没有 `hfs` 分区，先由机主在备份/确认后自行创建专用 32 GiB 分区；**不要动 `userdata`**。

## 3. 目标内存布局（基于 12 GiB 基线的候选值）

当前 8 GiB 已验证布局（供对照）：

| 项目 | 8 GiB（已验证） |
| --- | --- |
| `phys_base` | `0x840000000` |
| `virt_base` | `0xfffffff004000000` |
| `owned_memory_size` | `0x13fe00000`（5118 MiB） |
| `window_end` | `0x97ff00000`（顶部 1 MiB 保留） |
| `dram-base` / `dram-size` | `0x80000000` / `0xa00000000` |
| `darwinboot-memory-outside` | 1 段：`0x800000000 + 0x30000000`（768 MiB） |
| 可用总计 | 5886 MiB |

12 GiB 候选目标（**需实机确认后再写入**）：

- `virt_base` 仍为 `0xfffffff004000000`（64 MiB 对齐）；`phys_base` 必须 **32 MiB 对齐**且与 `virt_base` 模 32 MiB 同余（`virt_base % 32 MiB == 0`，所以 `phys_base` 必须 32 MiB 对齐）。
- 按上游 12 GiB 记录，`DRAM High Main` 从 `0x8E8000000` 开始（恰好 32 MiB 对齐），managed 6 GiB 窗口为 `0x8E8000000 .. 0xA68000000`，顶部 384 MiB 留给 UEFI/固件（shim 路线是否需要保留/能否接管这 384 MiB 需实测）。
- 候选 `owned_memory_size = 0x180000000`（6 GiB），`phys_base = 0x8E8000000`，`window_end = 0xA80000000`（或按 1 MiB 顶部保留规则调整，验证 `phys_base + mem_size` 不超过 `window_end` 且不踩 ABL reservation）。
- `darwinboot-memory-outside` 若 XNU/核心支持多段（最高 64 段），建议加入：
  - `0x800000000 + 0x30000000`（768 MiB low）
  - `0x840000000 + 0xA7E00000`（2686 MiB high outside）
  - 加上 6 GiB managed，总共约 **9598 MiB ≈ 9.37 GiB**（与 12 GiB iPadOS 记录一致）；若核心当前只支持单段/不支持多段，先做移植/验证，不要伪造成功。
- `dram-base`/`dram-size` 必须覆盖低端 `0xfc000000` 和整个高 bank：例如覆盖 `0x80000000 .. 0xA90000000`（即 `dram-base=0x80000000`, `dram-size=0xA1000000` 的等价范围，具体以 `mkpayload_v3.py` 断言和实际检查为准）。

> 注意：这些数字只是**候选**。例如 6 GiB 窗口顶部是否需保留 1 MiB、是否可用满 6 GiB、ABL 是否对 12 GiB 高 bank 另有保留，必须通过实机 ADT/console 日志确认。

## 4. 需要修改的文件

| 文件 | 8 GiB 现状 | 12 GiB 需要做的 |
| --- | --- | --- |
| `device/board.toml` | `[payload.adt] owned_memory_size = "0x13fe00000"`，注释 8 GiB | 新增 12G 变体（或独立分支）设置 12 GiB 的 `owned_memory_size`；`[userdata]` 的 `hfs` LBA 按 12G 实际 GPT 修改；`kernel_args` 的 `ufsroot=hfs` 按实际分区名修改 |
| `shim-tools/mkpayload_v3.py` | `--liuqin-8g` 断言 `phys_base==0x840000000`、`mem_size==0x13fe00000`、`dram-base==0x80000000`，追加 1 段 outside；默认 `--window-end=0x97ff00000` | 增加 `--liuqin-12g`（不要改 `--liuqin-8g` 语义）：断言 12G 的 `phys_base`/`mem_size`/`dram-base`，追加对应的多段 `darwinboot-memory-outside`；默认 `window_end` 按 12G 调整 |
| `scripts/build-payload-variant-mac001.sh` | `DRAM_ARGS=(--dram-base 0x80000000 --dram-size 0xa00000000 --liuqin-8g)` | 按 `RAM_VARIANT=12g` 选择 12G 的 `DRAM_ARGS`（`--liuqin-12g`、对应 `--dram-size`），8G 默认路径保持不变 |
| `scripts/verify-hfs-mac001.py` | 硬编码 `5886 MiB`、`mem_size==0x13fe00000`、`phys_base==0x840000000`、outside 单段 `0x800000000..0x830000000`、`dram-size==0xa00000000` | 参数化/新增 12G 断言：12G 的 owned/window/outside 段、总可用内存、`dram-base/size`、`HFS_FIRST/HFS_LAST`、`ufsroot` |
| `scripts/make-hfs-simg-mac001.py` / `unixnu userdata` 报告 | 读 `userdata-root.json` 生成 sparse 和 `fastboot flash hfs` 报告 | 核对 12G `hfs` 的 `partition_bytes` 是否覆盖根镜像；报告中的分区名/LBA 必须与 `board.toml` 一致 |
| `device/firmware/.../MemoryMapLib/MemoryMapLib.c` | 8 GiB UEFI 内存表 | 仅 UEFI 路线使用；shim 路线不需要，但可作为 12G 内存范围的对照参考（12G 上游 UEFI map 见 `refs/`/上游 uefi-sheng 的 12G 目标） |
| `docs/BUILD-mac001.md` / `docs/HFS-TEST-mac001.md` / `README.md` | 8 GiB 命令 | 添加 12G 构建/刷机/验证命令，并明确 12G 未验证状态 |

另外确认 `core/UniXNU` 中的 XNU outside-memory adoption 补丁是否支持 **多段** `darwinboot-memory-outside`。8 GiB 只用了一段（768 MiB）；12 GiB 要用 2 段（768 + 2686 MiB）。如果需要，先从此前的 iPadOS 12G 基线移植对应 XNU 补丁/ADT 支持，并用主机检查验证，不要直接假设可用。

## 5. 构建与主机检查

1. 在 12 GiB 分支/变体改完上述文件后，先运行主机检查（需先把 12G 断言实现好）：

```sh
source ./env.sh
python3 scripts/verify-hfs-mac001.py
```

2. 构建 12G 镜像（示例，实际命令以你加入的 `RAM_VARIANT=12g` 开关为准）：

```sh
RAM_VARIANT=12g bash scripts/build-all-mac001.sh
```

3. 确认产物文件名的 12G 后缀/目录与 8G 隔离，避免覆盖 `/Volumes/share/shim-boot-liuqin-mac001.img`。

## 6. 实机验证（12 GiB 机主执行）

> 仅操作 12G 机器上确认过的目标分区（默认约定 `hfs`），**先备份/确认该分区，不允许碰 `userdata`、`boot`、GPT**。

```sh
fastboot getvar partition-size:hfs          # 12G 机器上确认分区大小
fastboot flash hfs <12g-root-image>.simg
fastboot boot  <12g-shim-init>.img          # 首次初始化 Data overlay
fastboot boot  <12g-shim-main>.img
```

进入系统后用设备日志脚本确认：

```sh
bash scripts/read-logs-mac001.sh -o /Volumes/share/mac001-12g-logs.txt
sysctl -n hw.memsize                 # 应为 12 GiB 级物理内存（XNU 可见值以内存映射为准）
vm_stat | head -20
ioreg -c LiqinTelemetry -r -l -w0 | grep -E '"(gpu-|.*mem)' | head -40
```

并通过串口/屏幕日志/dmesg 检查：

- `[memory outside]`（若内核打印）是否看到 768 MiB + 2686 MiB 两段被 adoption 且没有被保留区重叠；
- 是否出现 SMMU/内存访问 fault、panic、显存/音频 DMA 异常；
- 运行 10–30 分钟桌面、Wi‑Fi、音频、触摸、GPU 2D 负载，确认无内存踩踏；
- 验证 Data overlay 在 `hfs` 内持久化，重启后仍在；
- 验证 8 GiB 镜像不受 12G 改动影响。

任何 12G 实机结果都必须带日志/截图证据记录到 `docs/STATUS.md`；未通过的步骤不能标记为“已验证”。
