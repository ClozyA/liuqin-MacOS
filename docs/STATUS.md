# liuqin macOS 27.3（mac001）状态

更新时间：2026-12-27

## 目标与约束

- 设备：Xiaomi Pad 6 Pro（liuqin，SM8475，Adreno 730）
- **8 GiB 基线已验证**；12 GiB 为独立适配分支，未验证（见 `docs/12G-ADAPT.md`）
- 系统：macOS 27.3（26C5035r），XNU 12377.121.6 + 本地补丁；16 KiB CPU 页 / 4 KiB GPU SMMU
- 启动：shim 直接拉起 XNU（LIUQIN03），只 `fastboot boot`，不刷 `boot`，不改 GPT
- **存储：只写 GPT 分区 `hfs`（32 GiB，LBA `53343227..61731834`，8G 测试机）。Android `userdata` 绝对不碰。**

## 已验证（8 GiB）

- 根镜像 `hfs` 刷写 + init/普通 shim 启动 + Data overlay 持久化
- Wi‑Fi、蓝牙、音频（4 扬/耳机）、触摸、显示/背光、GPU 写屏
- NativeMetal V2（A730 IJ_LINEAR、PSO 芯片号、VFT/函数指针、Apple 归档兼容、YCbCr GPU CSC 等）
- CPU/GPU 动态调频（GPU 220–900 MHz；desk109 CPU 交互升频）
- 充电认证：双电量计 HMAC（`gauge-verified=3`，需认证期间独占 XM 通道）+ 小米 90W 头 UVDM 握手（`adapter-id=0x7561`、`apdo-max/power-max=67`、`pd-verified=1`）。低电量实际 67W 功率待验证；81% 时 `fast-mode=0` 为高电量收流。

## 当前工作树特殊状态（为排查图标条纹）

Metal 驱动已回退到 **desk116** 状态（图标条纹仍未解决）：

- desk117 延迟 `BO_FREE`：已回退
- desk118 Buffer/Texture 按大小复用：关闭（保留精确匹配复用）
- desk120 归档目录原子快速路径/空归档早退：已回退
- desk132 YCbCr CSC 首次等待：已回退
- `gpu-dcvs-min=1`（220 MHz 空闲下限）保持已验证基线；desk137 的 `=2` 诊断值已回退

充电认证（desk129/130）及其他内核/设备包修改保留。

## 已知问题（未解决）

1. 固定系统图标/玻璃层横向条纹（菜单栏电池/Wi‑Fi、通知图标、桌面小组件小图标、System Settings 的 Weather）：截屏可见，点一下/重绘暂时恢复，过会再出现。已排除上述 Metal 回退项、desk131 关 Texture 复用、`/tmp/nm_disable_ws_apple4`，GPU 空闲下限 220 也只是相关性待验证。下一步见 `AGENTS.md` §6（Settings 进程试 `NATIVE_METAL_DISABLE_UBWC` 等）。
2. 电量计不正常。
3. Apple 互联（AirDrop/接力/Continuity）不可用：缺 AWDL 数据面与蓝牙 LE advertising/Continuity。
4. 视频编解码不正常：VPU2 硬件编解码未实现。
5. 微信提示无空间。
6. Safari/Finder 缩放为 WebKit/AppKit CPU 软件光栅化限制。
7. Edge Skia Graphite/Dawn 慢，已用关闭 Graphite 规避。
8. 睡眠后 Wi‑Fi 不发包（旧报告，未确认）。
9. 8 GiB 可用上限约 5.75 GiB（5886 MiB），不可安全扩充。
10. 12 GiB 未适配/未验证。

## 关键产物与路径

- `shim-boot-liuqin-mac001.img`：正常持久化启动
- `shim-boot-liuqin-mac001-hfs-init.img`：首次初始化（`data-reset=1`）
- `hfs-root-liuqin-mac001.simg`：根镜像 sparse
- `liuqin-mac001.tar.xz`：源码发布包
- `/Volumes/share/`：机主共享目录（只放当前镜像/tar，不删除其他旧文件）

## 测试命令（机主执行，仅 hfs）

```sh
fastboot getvar partition-size:hfs
fastboot flash hfs /Volumes/share/hfs-root-liuqin-mac001.simg
fastboot boot /Volumes/share/shim-boot-liuqin-mac001-hfs-init.img
fastboot boot /Volumes/share/shim-boot-liuqin-mac001.img
```

日志：设备端 `bash scripts/read-logs-mac001.sh --full`；主机端 `bash scripts/read-build-logs-mac001.sh errors`。
