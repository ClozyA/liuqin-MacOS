# mac001 从零构建（8 GiB 已验证基线）

本文对应 **Xiaomi Pad 6 Pro 8 GiB** + GPT 分区 `hfs`（32 GiB）的已验证路线。
**12 GiB 机型不要直接照本文构建**，请看 [`12G-ADAPT.md`](12G-ADAPT.md)。

> 所有命令在仓库根目录执行；工具路径由 `env.sh` 自动定位，不依赖 iPadOS 仓库。

## 1. 主机依赖

按 [`EXTERNAL-DEPS.md`](EXTERNAL-DEPS.md) 安装 Xcode 26.6、Homebrew 工具、Rust llvm-tools、`ipsw` 等，然后：

```sh
source ./env.sh
bash scripts/check-deps-mac001.sh
```

当前验证过的宿主是 macOS 26.7.3（x86_64 VM）+ Xcode 26.6 + Python 3.12。

## 2. 准备 UniXNU 核心/feeds/IPSW

```sh
source ./env.sh
cd core/UniXNU
./unixnu defconfig liuqin_macos27_defconfig -D ../device
./unixnu fetch                 # 拉取 UniXNU feeds（XNU/libplatform/edk2/corecrypto 等）
./unixnu ipsw fetch            # 下载/校验/解压 26C5035r IPSW 到 out/ipsw/26C5035r
./unixnu tree                  # 组装 out/liuqin/macos-27.3-26C5035r/liuqin_macos27/tree
cd ../..
```

- `./unixnu fetch` 需要网络；慢或受限时按 `EXTERNAL-DEPS.md` 预先准备 `out/feeds/`。
- IPSW URL 在 `core/UniXNU/profiles/os/macos-27.3-26C5035r/profile.toml`；解压后应有 `kernelcache.decompressed`。
- 如果只想用本地 IPSW，可把 IPSW 放到 `core/UniXNU/unixnu.local.toml` 指定的本地路径（参考 `unixnu.example.toml` / `unixnu ipsw` 帮助）。

## 3. 生成 14 GiB Data seed（必须 sudo）

macOS Data 模板保留所有者，`make-macos-data-seed.py` 需要 root：

```sh
bash scripts/make-data-seed-mac001.sh
```

该脚本生成 `core/UniXNU/build/ram-data-14g.dbr`（约 19 MiB 压缩 packed ramdisk，逻辑 14 GiB；测试用户 `unixnu`，密码 `liuqin-mac001-test`，自动登录，跳过 Setup Assistant，UUID 与 `CONFIG_XNU_OWNER_DATA_VOLUME_UUID` 一致）。**生成后不要随意覆盖/删除**，否则已初始化的 `hfs` Data overlay 会与种子 UUID 不匹配。

## 4. 构建全部镜像

```sh
bash scripts/build-all-mac001.sh
```

脚本按顺序执行：

1. 若 `out/.../runtime/desktop-addon.bin` 尚不存在，先跑一次默认 runtime 的 kernel 构建（生成 `runtime/request.json` 和原版 addon/trust 基础）；
2. 运行 `migration/scripts/build-native-metal-plugin.py`，首次会自动拉取固定 Mesa commit、应用记录补丁、构建 arm64e/宿主编译器归档与 `NativeAdrenoMetal.bundle`；
3. 运行 `scripts/native-runtime-mac001.py --wireless`，把 NativeMetal 插件、音频 HAL、Wi‑Fi 工具/固件和蓝牙运行时打进自定义 `desktop-addon.bin` + `owner-trust.bundle`；
4. 带 `--data-ramdisk core/UniXNU/build/ram-data-14g.dbr --owner-trust-cache migration/build/runtime-wifi/owner-trust.bundle --gpu-addon migration/build/runtime-wifi/desktop-addon.bin` 重编内核；
5. 若根镜像不存在，运行 `./unixnu build userdata -D ../device` 并转换为 `images/hfs-root-liuqin-mac001.simg`；
6. 分别构建普通 payload 和 `--kernel-arg data-reset=1` 的 init payload，并打包成 `images/shim-boot-liuqin-mac001.img` / `images/shim-boot-liuqin-mac001-hfs-init.img`；
7. 运行 `scripts/verify-hfs-mac001.py`（主机结构校验）和 `scripts/make-release-mac001.py`（生成 `releases/liuqin-mac001.tar.xz`）。

只改内核参数/设备包、不重编 Metal 时可复用已有 runtime：

```sh
SKIP_METAL=1 bash scripts/build-all-mac001.sh
```

### 手动等价命令

```sh
source ./env.sh
T="$CORE/out/liuqin/macos-27.3-26C5035r/liuqin_macos27/tree"
python3 migration/scripts/build-native-metal-plugin.py \
  --source migration/drivers/NativeMetal --target macos27 \
  --work migration/build/native-metal-v2-work --no-seed-cache \
  --mesa-arm64e "$T/build/mesa-tu-macos27" \
  --mesa-src "$T/.cache/mesa-work" \
  --mesa-host "$T/build/mesa-compiler-host"
python3 scripts/native-runtime-mac001.py --wireless

cd core/UniXNU
runtime="$LIUQIN_MAC/migration/build/runtime-wifi"
common=(-D ../device --data-ramdisk build/ram-data-14g.dbr \
  --owner-trust-cache "$runtime/owner-trust.bundle" \
  --gpu-addon "$runtime/desktop-addon.bin")
./unixnu build kernel "${common[@]}"
for variant in main init; do
  extra=(); [ "$variant" = init ] && extra=(--kernel-arg data-reset=1)
  ./unixnu build payload "${common[@]}" --unique-chip-id 0x4c51000000000001 "${extra[@]}"
  bash "$LIUQIN_MAC/scripts/build-payload-variant-mac001.sh" "$variant"
done
cd "$LIUQIN_MAC"
python3 scripts/verify-hfs-mac001.py
python3 scripts/make-release-mac001.py
```

## 5. 产物

| 产物 | 说明 |
| --- | --- |
| `images/shim-boot-liuqin-mac001.img` | 正常持久化启动（`data-persist=2`，`data-reset` 不带） |
| `images/shim-boot-liuqin-mac001-hfs-init.img` | 首次初始化 Data overlay（带 `data-reset=1`，会重置 `hfs` 内 Data） |
| `images/hfs-root-liuqin-mac001.simg` | 16.27 GiB SHNGROOT 根镜像的 Android sparse 版本 |
| `images/hfs-root-liuqin-mac001.simg.json` | 根镜像报告（分区/容量/命令） |
| `releases/liuqin-mac001.tar.xz` | 源码发布包（不含 Apple 二进制/构建缓存） |
| `core/UniXNU/out/liuqin/macos-27.3-26C5035r/liuqin_macos27/userdata/userdata-root.img` | 未 sparse 的 SHNGROOT 原始根镜像 |

## 6. 分区目标与写入位置

### 默认：GPT 分区 `hfs`

```toml
# device/board.toml
[userdata]
partition = "hfs"        # 仅写入该 GPT 分区
first_lba = 53343227
last_lba  = 61731834     # LUN 0, 4096 B LBA -> 32 GiB
lba_bytes = 4096
```

同时 `kernel_args` 中有 **`ufsroot=hfs`**，内核 `ShengUfs` 只访问名为 `hfs` 的分区；`data-persist=2` 把持久化修改写入该分区尾部 overlay。Android `userdata` 不在任何窗口内。

实机命令：

```sh
fastboot getvar partition-size:hfs         # 期望 34359738368
fastboot flash hfs images/hfs-root-liuqin-mac001.simg
fastboot boot images/shim-boot-liuqin-mac001-hfs-init.img   # 首次
fastboot boot images/shim-boot-liuqin-mac001.img            # 之后
```

### 如果你的目标不是 `hfs`

默认镜像的 GPT LBA 和 `ufsroot=hfs` 是写死的。换分区时必须同步修改以下所有位置，否则内核找不到数据或会写错分区：

1. `device/board.toml` 的 `[userdata]`：`partition`、`first_lba`、`last_lba`（以及 `data_gib`，确保 Data overlay/根镜像不超过分区）；
2. `device/board.toml` 的 `kernel_args`：把 `ufsroot=hfs` 改成目标 GPT 分区名（最长 31 字节、精确匹配）；
3. `scripts/verify-hfs-mac001.py`：`HFS_FIRST`、`HFS_LAST`、`ufsroot=hfs` 断言和打印；
4. `scripts/make-hfs-simg-mac001.py` / 根镜像报告：核对 `userdata-root.json` 的 `partition_bytes`/`flash_command`；
5. 文档与刷机命令中的 `hfs` 全部替换成目标分区名。

修改后先运行 `python3 scripts/verify-hfs-mac001.py`，用 `grep` 确认 `partition`、`ufsroot` 与 `fastboot flash <partition>` 三者一致。**永远不要把根镜像刷到 Android `userdata`。**

## 7. 8 GiB 内存布局（已验证，不要随意改）

- 物理 8 GiB，可用 **5886 MiB ≈ 5.75 GiB**：
  - kernel-owned 窗口 5118 MiB：`phys_base=0x840000000`，`owned_memory_size=0x13fe00000`，结束 `0x97fe00000`；
  - outside 窗口 768 MiB：`0x800000000..0x830000000`（避开 HYP 等）。
- 不可用部分：PIL 450 MiB、MTE 512 MiB、TZApps 116 MiB、HYP 256 MiB、顶部保留等，属固件/hypervisor 固定预留；换 UEFI 启动也不能回收。
- `virt_base=0xfffffff004000000`（64 MiB 对齐），`phys_base` 32 MiB 对齐，且二者模 32 MiB 同余（16K XNU `start.s` 的 V=P/KVA 要求）。
- LIUQIN03 payload：`--liuqin-8g` 会校验上述 8 GiB 布局并写入 `darwinboot-memory-outside`；`--dram-base 0x80000000 --dram-size 0xa00000000` 必须覆盖低端媒体窗口 `0xfc000000` 和高 bank。

12 GiB 的内存参数不同，见 [`12G-ADAPT.md`](12G-ADAPT.md)。

## 8. 主机侧检查与日志

```sh
python3 scripts/verify-hfs-mac001.py       # 根镜像/ADT/cmdline/payload/内存布局
bash scripts/read-build-logs-mac001.sh list
bash scripts/read-build-logs-mac001.sh errors
```

设备端日志读取见 [`read-logs.md`](read-logs.md)。

## 9. 实机验证清单

- [ ] `fastboot boot` 后 shim 显示 `PAYLOAD LIUQIN03 macOS 27.3`、`PHYSBASE 840000000`、`PHYSSIZE ...`、`JUMP ...`
- [ ] 进入桌面，菜单栏/触摸/声音/亮度正常
- [ ] `ioreg -c LiqinTelemetry -r -l -w0` 能看到遥测
- [ ] `ioreg -c AppleSmartBattery -r -l -w0` 能看到电池
- [ ] 重启后 Data 持久化仍在（普通镜像）
- [ ] 不要刷 `boot` / 不要碰 `userdata` / 不要改 GPT
