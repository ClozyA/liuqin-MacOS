# 小米平板 6 Pro（liuqin）只读硬件检查 v0.1.0

**这是在电脑上运行的信息采集工具，不是系统、启动镜像或刷机包。** 它能检查：在 12 GB + 512 GB 这类机器上，Android 是否能看见专用的 32 GiB `hfs` 分区，系统报告的范围是否合理。它不连接互联网、不重启、不解锁，无需 root，不读取任何分区内容，也不会创建或修改分区。只在电脑上新建一个 JSON 文件。

## Windows 用法

1. 电脑需要 Python 3.9+ 和 Android SDK Platform-Tools（含 `adb.exe`）。只接这一台已授权 USB 调试的平板，保持**正常 Android 开机**，不要进入 fastboot。
2. 解压整个 ZIP。在含 `collect.py` 的目录打开 PowerShell，执行：

   ```powershell
   py -3 .\collect.py --adb 'C:\Android\platform-tools\adb.exe' --output .\liuqin-info.json
   ```

   把 ADB 路径换成你电脑上的实际位置。如果 ADB 已在 PATH，可以省略 `--adb` 参数。macOS 和 Linux 用 `python3` 代替 `py -3`。没有设备、没有 USB 调试授权或有多个 USB 设备时工具停止，不会自动选择设备。
3. 离线复核已有报告（不调用 ADB，也不写文件）：

   ```powershell
   py -3 .\collect.py --check .\liuqin-info.json
   ```

## 结果怎么读

- 工具记录型号、Linux 可见的 `MemTotal`、Android 报告的 bootloader 锁状态/slot，以及 LUN 0 可见分区的范围和逻辑块大小。只保留 `hfs` 和 `userdata` 的名称；其他分区名在平板上就会被匿名化为 `other`。不请求序列号、IMEI、分区 UUID 或个人文件。**不会自动上传报告**。
- `HFS metadata matches` 表示在 Android 报告的范围中找到了唯一的 `hfs`：LUN 0 容量落在与 512 GB SKU 相符的保守范围，分区正好 32 GiB，没有发现分区重叠。显示的 LBA 是 **4096 字节、首尾均包含**；JSON 中的 `start512` / `size512` 固定以 512 字节为单位。**退出码 0 只代表这项主机元数据检查通过。**
- `hfs not found` 表示当前可见的元数据没找到这个分区；`cannot identify LUN 0` 表示信息不足，不能判断（JSON 的 `disk` 为 `null`）。这些情况退出码为 2，不代表应该创建分区。若分区名/权限信息不完整，工具也会拒绝给出结论；不要为了它提权、临时启动其他镜像或移动 `userdata`。
- 它不读取原始 GPT，不能验证 GPT 校验和，也无法证明 Android 看到的是完整分区表。Linux 的 `MemTotal` 不含部分保留内存，不能当作已验证 12 GiB 物理内存或启动时可用地址的证明。即使 BL 已解、分区大小正确，也不说明镜像可以启动或可安全刷入。实机 ABL/shim 的内存保留和面板仍需单独验证，下载的 stock DTB 或其他启动链记录不能替代。
- 如需协助判断，可以先只发控制台最后一行；不用公开完整设备信息。

## 自测（无需平板）

```powershell
py -3 -m unittest discover -s . -v
```

测试数据为虚构布局，不是你的设备参数，也不是实机启动测试。实际 shell 的集成测试仅在有 sh 的 POSIX 主机执行。
