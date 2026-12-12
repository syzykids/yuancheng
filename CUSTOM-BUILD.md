# TeleDesk 定制被控端 — 构建与升级手册

本仓库是 rustdesk/rustdesk 的 fork，定制目标：**纯被控端**，连接自建服务器
`zykcloud.synology.me`，被控端点击「接受」即可连接（不输密码、无白名单），
界面精简到只显示本机 ID 和就绪状态。双内核整合在一个包里：
Win7/Win8/32 位走 32 位 Sciter 内核，Win10/Win11 64 位走 64 位 Flutter 内核。
交付物为整合安装包 `TeleDeskSetup.exe` 和单文件免安装版
`TeleDeskPortable.exe`，发布在 Release `custom-<版本>`。

2026-12-12 起产品改名 **TeleDesk**（无连字符），三层全改：Release 文件名/快捷方式/注册表、
显示名（窗口标题/任务栏预览/托盘）、内部标识（APP_NAME/配置目录/服务名/IPC，补丁 U6 在
`patches/apply_custom.py`）。已部署机器装新版后 ID 会变、配置重置，旧配置留在
`%APPDATA%\RustDesk` 不再使用。包内内核名为 `TeleDeskWin10x64.exe` / `TeleDeskWin7x86.exe`。

## 定制内容都在哪

| 文件 | 作用 |
|---|---|
| `.github/workflows/build-custom.yml` | 全量构建：官方 flutter-build.yml 的 Windows 双 job 拼装 + NSIS 打包 job |
| `.github/workflows/build-installer-only.yml` | 只重新打包（下载 Release 里的双内核 → rcedit 换图标 → NSIS 打安装包+免安装版），不重编内核 |
| `patches/apply_custom.py` | 全部源码补丁，checkout 后、编译前运行；**补丁找不到目标代码就让构建失败**（fail-loud，不会静默失效） |
| `patches/logo.png` | 界面 Logo（512×512），构建时复制为 `flutter/assets/icon.png` |
| `nsis/app.ico` | 软件图标（多尺寸 16/24/32/48/64/128/256，32 位 RGBA 透明），图标的唯一源头 |
| `nsis/custom-client.nsi` | 整合安装包脚本 |
| `nsis/portable.nsi` | 免安装版脚本（首次释放 TeleDeskData 文件夹，之后直接启动） |
| `nsis/launcher.nsi` | 引导程序：按系统选内核（64 位且 ≥Win10 用 Flutter，否则 Sciter） |

补丁清单（apply_custom.py 内）：
- 服务器地址与公钥锁定为 Secrets 值（`RENDEZVOUS_SERVERS` / `RS_PUB_KEY`）
- `is_incoming_only()`、`is_disable_settings()` 强制 true（纯被控、无设置入口）
- `approve_mode()` 默认锁定 Click（点击接受）
- U1 隐藏顶部标签栏、设置页永不打开；U2 界面 Logo 换自定义图；
  U3 去掉 ID 旁三个点按钮；U4 去掉安装/更新提示卡
- S3/S4 Sciter 等价处理：去菜单按钮、去安装提示
- U5 源码层图标四处替换（见下「图标四层」）

Secrets（仓库 Settings → Secrets → Actions，只存名称于此，值不入仓库）：
`RENDEZVOUS_SERVER`、`RS_PUB_KEY`。换服务器时改这两个 Secret 即可，不用改代码。

## 图标四层（2026-12-12 查清，勿只改一层）

1. **外层 exe 文件图标**：便携打包模板的图标，源头 `res/icon.ico`。
   打包时 rcedit 再换一次 `nsis/app.ico` 作双保险。
2. **任务栏/预览/窗口图标**：真正运行的是内层 Flutter runner exe，
   图标编译自 `flutter/windows/runner/resources/app_icon.ico`（IDI_APP_ICON=101）；
   运行时还优先读 `data/flutter_assets/assets/icon.ico`（存在时）。
   只 rcedit 外层 exe 管不到这一层——这是 2026-12-12 任务栏仍是原生蓝环的根因。
3. **界面内 Logo**：`flutter/assets/icon.png`。
4. **托盘图标**：优先读 `data/flutter_assets/assets/icon.png`，
   回退到编译进二进制的 `res/tray-icon.ico`（Sciter 版无 flutter_assets，走回退）。

U5 补丁把 `nsis/app.ico` 复制到 `flutter/assets/icon.ico`、
`flutter/windows/runner/resources/app_icon.ico`、`res/icon.ico`、`res/tray-icon.ico`，
四层从源头统一。换图标时只需替换 `nsis/app.ico`（和 `patches/logo.png`），重编即可。

## 升级流程（跟上游新版）

1. **同步上游**：把 fork 的 master 同步到 rustdesk/rustdesk 的目标版本/tag。
   注意不要覆盖本仓库新增文件（workflows、patches/、nsis/、本手册）。
2. **改版本号**（以 1.5.5 → 新版本为例，逐处改）：
   - `.github/workflows/build-custom.yml`：`TAG_NAME: custom-1.5.5`、`VERSION: 1.5.5`，
     以及 NSIS job 里下载内核的文件名 `TeleDesk1.5.5x86_64.exe` / `TeleDesk1.5.5x86sciter.exe`
   - `.github/workflows/build-installer-only.yml`：同样的下载 tag 与文件名
   - `nsis/custom-client.nsi`：注册表 Version 字符串 `1.5.5-custom`
   - 如上游提高了 Flutter 版本要求，同步改 `FLUTTER_VERSION`（当前 3.24.5）
3. **引擎哈希**：build-custom.yml 的 Replace engine 步骤写死了
   `windows-x64-release.zip` 的 SHA-256（rustdesk/engine 的 main release 是原地覆盖更新的）。
   若该步报 SHA-256 mismatch，先确认新引擎与目标版本匹配，再更新哈希值。
4. **触发全量构建**：Actions → Build Custom RustDesk Client → Run workflow（master）。
   约 50 分钟。补丁若因上游改代码对不上，会在 Apply custom patches 步骤明确失败，
   按报错改 apply_custom.py 的锚点，不要绕过。
5. **重新打包**：双内核发布到新 Release 后，触发 Build NSIS Installer Only，
   下载两个 artifact，把 `TeleDeskSetup.exe`、`TeleDeskPortable.exe`
   上传到 Release（替换同名旧文件），直链验 HTTP 200 且大小与 asset 一致。
   注意直链可能短暂命中 CDN 旧缓存，大小对不上先等几分钟复查。
6. **验收清单**（Windows 实机）：安装包/免安装版图标、桌面快捷方式图标、
   任务栏与预览图标、托盘图标均为自定义图标；界面只显示 ID 与就绪状态、
   无设置入口、无安装提示；能连上自建服务器；控制端连接时被控端弹窗点击接受；
   Win7（含 64 位）自动走 Sciter 内核、Win10/11 64 位走 Flutter 内核。
   免安装版升级时先删旧 TeleDeskData 文件夹再运行，否则沿用旧内核。
   资源管理器里图标显示旧图多半是 Windows 图标缓存（改文件夹名或清 IconCache.db 验证），
   但任务栏图标若旧则是真问题，按「图标四层」排查。

## 踩过的坑（勿重蹈）

- **GitHub windows-2022 运行机镜像移除了 Git Bash 的 unzip**（2026-12-12）：
  Sciter 打包步骤已改用 python zipfile 解压；Flutter job 在 Install flutter 前
  有 unzip shim 步骤（python zipfile 顶替，带自检）。这两处修复已在 build-custom.yml 里，
  升级同步上游 workflow 时不要弄丢。
- **重跑失败 job 用的是原提交代码**：改完 workflow 必须新触发，不能 rerun 旧 run。
- **判断构建成功要查 artifact 是否齐全**：上传步骤对缺文件只 warning，job 绿不等于产物齐。
- **NSIS CreateShortcut 参数**：末尾可选参数（图标/显示模式）写法极易被 makensis 拒绝，
  快捷方式改指带图标的 launcher.exe 绕开；.nsi/.ps1 必须带 UTF-8 BOM，否则中文乱码。
- **rcedit 只换图标组、留孤儿图资源**：源码层换图标（U5）后无此问题；
  若只靠 rcedit，exe 里会残留未被引用的旧图标图片。
- **PowerShell 步骤里原生命令失败不抛错**：rcedit 等命令失败可能被吞，
  关键步骤要查退出码或验产物。
- 凭证（GitHub 密码/token）不要发进聊天或写进仓库；构建只需 Secrets 里的服务器与公钥。

## 给 AI 助理的升级指令模板

将来升级时，对助理说一句即可（把版本号换成目标版本）：

> 升级 TeleDesk 定制客户端到 <新版本>，按仓库 syzykids/yuancheng 里
> CUSTOM-BUILD.md 的流程做：同步上游、改版本号、触发全量构建、
> 重新打包并把安装包和免安装版换到 Release，验完直链把链接发我。
> 构建进度每约 15 分钟或有变化时报一次，卡住就说卡在哪一步。

只换图标/界面不动版本时：

> 按 CUSTOM-BUILD.md 换 TeleDesk 定制客户端的图标（图我发你），
> 生成多尺寸 ico 后重编双内核、重新打包换 Release，验直链发我。
