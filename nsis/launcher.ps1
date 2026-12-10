# ============================================================
# RustDesk 双内核智能引导脚本
# ============================================================
# 功能：检测系统版本与位数，自动选择对应内核运行
# 逻辑：
#   - Win7/Win8 或 32位系统 → 运行 core_win7_x86.exe（Sciter 内核）
#   - Win10/Win11 64位系统   → 运行 core_win10_x64.exe（Flutter 内核）
# ============================================================

$ErrorActionPreference = "SilentlyContinue"
$kernelDir = Split-Path -Parent $MyInvocation.MyCommand.Path

# --- 检测系统版本 ---
$osInfo = Get-CimInstance Win32_OperatingSystem
$osName = $osInfo.Caption
$osVersion = [Version]$osInfo.Version
$is64Bit = [Environment]::Is64BitOperatingSystem

# --- 判断系统类型 ---
# Win10/11 64位 → Flutter 内核
# 其他（Win7/Win8/32位）→ Sciter 内核
$useFlutter = $false

if ($is64Bit) {
    # 64位系统，再判断是否为 Win10/11
    if ($osVersion.Major -ge 10) {
        $useFlutter = $true
    }
}

# --- 选择内核路径 ---
if ($useFlutter) {
    $kernelExe = Join-Path $kernelDir "core_win10_x64.exe"
    $kernelName = "Flutter 64位"
} else {
    $kernelExe = Join-Path $kernelDir "core_win7_x86.exe"
    $kernelName = "Sciter 32位"
}

# --- 检查内核文件是否存在 ---
if (-not (Test-Path $kernelExe)) {
    # 如果对应的内核不存在，尝试用另一个
    $fallback = Join-Path $kernelDir "core_win7_x86.exe"
    if (Test-Path $fallback) {
        $kernelExe = $fallback
        $kernelName = "Sciter 32位（兼容模式）"
    } else {
        $fallback2 = Join-Path $kernelDir "core_win10_x64.exe"
        if (Test-Path $fallback2) {
            $kernelExe = $fallback2
            $kernelName = "Flutter 64位（兼容模式）"
        } else {
            [System.Reflection.Assembly]::LoadWithPartialName("System.Windows.Forms") | Out-Null
            [System.Windows.Forms.MessageBox]::Show(
                "找不到内核文件，请确认安装完整。",
                "RustDesk 定制客户端",
                0, 16
            ) | Out-Null
            exit 1
        }
    }
}

# --- 启动内核 ---
Start-Process -FilePath $kernelExe -WorkingDirectory $kernelDir
