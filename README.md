# RustDesk 定制客户端 — 双内核智能版

> 服务器：`zykcloud.synology.me` ｜ 审批模式：点击接受 ｜ 白名单：不设 ｜ 兼容：Win7~Win11

---

## 文件清单

```
rustdesk-custom-client/
├── .github/workflows/
│   └── build-custom.yml          # GitHub Actions 双内核编译工作流
├── patches/
│   ├── config.rs.patch           # 补丁：锁定点击接受 + 不设白名单
│   ├── desktop_home_page.dart.patch  # 补丁：Flutter 界面隐藏按钮
│   └── index.html.patch         # 补丁：Sciter 界面隐藏元素
├── nsis/
│   ├── custom-client.nsi         # NSIS 安装包脚本（32位引导壳）
│   └── launcher.ps1             # 智能引导脚本（检测系统选内核）
└── README.md                    # 本文件
```

---

## 操作步骤

### 第一步：Fork RustDesk 仓库

1. 打开 `https://github.com/rustdesk/rustdesk`
2. 点击右上角 **Fork**（建议取消勾选 `Copy the master branch only`）

### 第二步：上传工作流文件

1. 进入你 fork 的仓库
2. 创建目录 `.github/workflows/`
3. 将 `build-custom.yml` 上传到此目录

### 第三步：配置加密变量（Secrets）

进入仓库 **Settings → Secrets and variables → Actions**，添加：

| 变量名 | 值 |
|:---|:---|
| `RENDEZVOUS_SERVER` | `zykcloud.synology.me` |
| `RS_PUB_KEY` | `ndw9I8Qz+EAtp22qTPx9mxWl5PyQXjTNVAgml4V7WYE=` |

### 第四步：上传 NSIS 脚本

将 `nsis/` 目录下的两个文件上传到仓库根目录（或任意路径，工作流会自动检出）。

### 第五步：触发编译

1. 进入仓库 **Actions** 页面
2. 选择 **Build Custom RustDesk Client** 工作流
3. 点击 **Run workflow**
4. 版本 Tag 填写 `1.4.6`（或你需要的版本）
5. 点击绿色 **Run workflow** 按钮开始构建

### 第六步：下载产物

构建完成后（约 20-35 分钟），在页面底部 **Artifacts** 下载：

| 产物名 | 内容 |
|:---|:---|
| `rustdesk-sciter-x86` | 32位 Sciter 内核（Win7 兼容） |
| `rustdesk-flutter-x64` | 64位 Flutter 内核（Win10/11） |
| `rustdesk-custom-installer` | NSIS 智能安装包（双内核合一） |

> 推荐直接下载 `rustdesk-custom-installer`，安装后自动适配系统。

---

## 定制效果

- **审批模式**：控制端发起连接时，被控端弹窗点击「接受」即可建立远控，无需输入密码
- **白名单**：不设白名单，任何控制端均可发起连接（靠点击接受保护安全）
- **界面精简**：隐藏右侧控制面板、安装按钮、设置入口，仅显示本机 ID 和就绪状态
- **系统兼容**：
  - Win7/Win8/32位系统 → 自动使用 32位 Sciter 内核
  - Win10/Win11 64位 → 自动使用 64位 Flutter 内核（高分屏清晰）

---

## 安全说明

- 服务器地址和公钥直接编入机器码，本地无配置文件、无启动参数
- 服务端启动时加 `-k _` 参数，强制验证公钥，防白嫖
- 若公钥泄露：删除服务端 `id_ed25519` 文件并重启容器，旧版客户端瞬间作废
- 任何方案联网后均可通过 `netstat -ano` 看到服务器 IP；如需隐藏源站 IP，在服务端前加一层端口转发中转机

---

## 常见问题

**Q: 编译报错怎么办？**
A: 检查 Secrets 是否配置正确，版本 Tag 是否存在。可在 Actions 页面查看日志定位错误。

**Q: Win7 上打开白屏？**
A: 确认使用的是 32位 Sciter 内核版本；Ghost Win7 可能缺运行库，随包附带 `VC_redist.x86.exe`。

**Q: 想锁定特定控制端？**
A: 编辑 `patches/config.rs.patch`，将 `whitelist` 改为你的控制端 9 位 ID，多个用英文逗号分隔。
