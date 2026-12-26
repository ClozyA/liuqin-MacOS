# 推送到 GitHub

`/Volumes/share/liuqin-mac001.tar.xz`（以及本地 `releases/liuqin-mac001.tar.xz`）包含本仓库的**完整可移植源码、脚本、文档、外部依赖说明、8G/12G 分离文档和 `firmware/liuqin-abl.dtb`**，不包含 IPSW、Data seed、构建产物、Mesa/feeds 缓存、`images/`、`logs/` 或参考 clone。

该 tar 包**包含一个根 `.git` 目录**（`--with-git` 生成，默认分支 `main`，已有初始提交），解压后可直接推送：

```sh
mkdir -p ~/liuqin-macos27-src && tar -xJf /Volumes/share/liuqin-mac001.tar.xz -C ~/liuqin-macos27-src
cd ~/liuqin-macos27-src
git status
git log --oneline -1

# 在 GitHub 上创建空仓库后：
git remote add origin git@github.com:<your-account>/<repo>.git
git push -u origin main
```

如果你不想带 `.git`，可在仓库根目录重新生成纯源码包：

```sh
python3 scripts/make-release-mac001.py -o releases/liuqin-mac001-src.tar.xz
```

## GitHub 仓库建议设置

- 不要上传 `core/UniXNU/out/`、`images/`、`logs/`、`releases/`、`migration/build/`、`migration/.cache/`、`refs/`（`.gitignore` 已排除）。
- 不要上传 Apple IPSW / kernelcache / trust cache / Data seed / 设备专有固件 / Wi‑Fi 固件。
- 建议在仓库 About 中写明：**8 GiB verified; 12 GiB requires separate adaptation (docs/12G-ADAPT.md)**；**only writes GPT `hfs`, never `userdata`**。
- 接手 AI/开发者请先读 `AGENTS.md` 和 `docs/EXTERNAL-DEPS.md`。
