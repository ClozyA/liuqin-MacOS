# 日志读取

## 设备端（已启动的 macOS 平板）

脚本：`scripts/read-logs-mac001.sh`（在平板 Terminal 运行）。

```sh
# 默认：最近 3 分钟 kernel/WindowServer/NativeMetal 日志 + 遥测 + 电池 + NativeMetal stderr
bash scripts/read-logs-mac001.sh

# 更长日志（15 分钟）并保存文件
bash scripts/read-logs-mac001.sh --full -o /Volumes/share/mac001-logs.txt

# 从主机通过 SSH 读取（把脚本内容喂给平板 bash）
ssh unixnu@<tablet-ip> 'bash -s' < scripts/read-logs-mac001.sh
```

脚本输出包括：

- macOS 版本、内核、启动参数（`kern.bootargs`）
- `LiqinTelemetry` 全部属性（CPU/GPU 频率、温度、充电/认证、显示等）
- `AppleSmartBattery` 关键字段
- 磁盘/挂载信息
- `/private/var/tmp/NativeAdrenoMetal.cache/` 目录与 `runtime-stderr.log`（如有）
- 最近诊断报告（panic 等）
- `log show` 的 kernel / WindowServer / `org.unixnu.nativemetal` / loginwindow 日志

单独查询（快速）：

```sh
ioreg -c LiqinTelemetry -r -l -w0 | grep '"charger-' | sort
ioreg -c LiqinTelemetry -r -l -w0 | grep -E '"(gpu-|refresh-hz|skin-temp)' | sort
ioreg -c AppleSmartBattery -r -l -w0 | grep -E 'ExternalConnected|IsCharging|CurrentCapacity|Amperage|InstantAmperage|Voltage|AdapterDetails|PowerTelemetryData'
```

> 若 `log show` 被权限拒绝，用 `sudo bash scripts/read-logs-mac001.sh --full`。

## 构建端（主机）

脚本：`scripts/read-build-logs-mac001.sh`。

```sh
bash scripts/read-build-logs-mac001.sh list       # 最近构建日志
bash scripts/read-build-logs-mac001.sh errors     # 汇总 error/fatal/FAILED/Traceback
bash scripts/read-build-logs-mac001.sh tail       # 最新日志最后 200 行
bash scripts/read-build-logs-mac001.sh tail logs/build-kernel.log
```

常用日志：

- `logs/build-kernel.log`（`build-all-mac001.sh` 生成）或 `logs/build-kernel-desk*.log`
- `logs/build-native-metal.log` / `logs/build-native-metal-desk*.log`
- `logs/runtime-wifi.log` / `logs/runtime-desk*.log`
- `logs/payload-main.log` / `logs/payload-init.log` / `logs/payload*-*.log`
- `core/UniXNU/out/.../logs/`

## 日志保存到共享目录

```sh
# 设备端（如果 /Volumes/share 已挂载）：
bash scripts/read-logs-mac001.sh --full -o /Volumes/share/mac001-logs.txt
```

不要删除 `/Volumes/share` 中已有其他文件；用独立文件名保存。
