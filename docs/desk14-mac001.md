# desk14 实机验证

桌面逻辑尺寸 2880×1800，GOP 物理尺寸 1800×2880。逻辑像素 `(x,y)` 写入物理 `(1799-y,x)`；触控在归一化后交换两轴并翻转新 Y。早期引导仍使用固件方向。

WindowServer 中的 NativeMetal 通过 GOP hand-off 请求画面。计算着色器将 RGBA16F 或 BGRA8 写入旋转后的 BGRX8 缓冲。此路径仍有一次 GPU 读写，不是 DPU 直接扫描 IOSurface。源画面在 GPU 完成前不提前归还。未接入或报告错误时，内核使用相同方向的分块 CPU 转换。

检查连续操作时的 SHLOG001 v5：

- `[scanout]` 的 `offered` 和 `completed` 应持续增加。`failed`、`abandoned` 分别统计失败和客户端退出时未完成的交接。全零表示未发生交接。
- `[display]` 的 CPU 计数可包含 WindowServer 初始化前的帧，应比较桌面操作期间的增量。
- `[clock]` 中 `epoch` 为 Unix 时间，按平板时区换算。`ticks` 和 `hz` 用于识别时钟校准导致的跳变。
- 花屏或冻结时记录系统时间、当前应用、触摸及音量键响应、重启前等待时长。结合 `[progress]`、`[fence]` 与 UFS 队列判断停顿位置。
