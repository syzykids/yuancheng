; ============================================================
; NSIS 32位智能引导壳 — RustDesk 双内核安装包
; ============================================================
; 功能：打包 32位Sciter + 64位Flutter 双内核，生成智能引导安装包
; 引导逻辑：检测系统版本与位数，自动选择对应内核运行
; 编译：makensis custom-client.nsi
; ============================================================

; ---- 基本配置 ----
Unicode True
InstallDir "$LOCALAPPDATA\RustDeskCustom"
RequestExecutionLevel user
OutFile "dist\RustDeskCustom-Setup.exe"
Name "RustDesk 定制客户端"
InstallDirRegKey HKCU "Software\RustDeskCustom" "InstallDir"

; ---- 包含文件 ----
!include "MUI2.nsh"
!include "x64.nsh"
!include "WordFunc.nsh"
!include "LogicLib.nsh"

; ---- MUI 界面 ----
!define MUI_ABORTWARNING
!define MUI_ICON "app.ico"
!define MUI_UNICON "app.ico"

!define MUI_FINISHPAGE_RUN
!define MUI_FINISHPAGE_RUN_TEXT "安装完成后立即运行 RustDesk"
!define MUI_FINISHPAGE_RUN_FUNCTION LaunchApp

!insertmacro MUI_PAGE_WELCOME
!insertmacro MUI_PAGE_DIRECTORY
!insertmacro MUI_PAGE_COMPONENTS
!insertmacro MUI_PAGE_INSTFILES
!insertmacro MUI_PAGE_FINISH
!insertmacro MUI_UNPAGE_CONFIRM
!insertmacro MUI_UNPAGE_INSTFILES

!insertmacro MUI_LANGUAGE "SimpChinese"

; ---- 变量 ----
Var KernelDir

Function LaunchApp
  Exec '"$WINDIR\System32\WindowsPowerShell\v1.0\powershell.exe" -ExecutionPolicy Bypass -WindowStyle Hidden -File "$INSTDIR\kernels\launcher.ps1"'
FunctionEnd

; ============================================================
; 安装段
; ============================================================
Section "RustDesk 双内核" SecCore
  SectionIn RO

  ; 创建安装目录
  SetOutPath "$INSTDIR"
  StrCpy $KernelDir "$INSTDIR\kernels"

  ; 创建内核子目录
  CreateDirectory "$KernelDir"

  ; --- 释放 32位 Sciter 内核（Win7/Win8/32位系统）---
  SetOutPath "$KernelDir"
  File "core_win7_x86.exe"

  ; --- 释放 64位 Flutter 内核（Win10/Win11 64位系统）---
  File "core_win10_x64.exe"

  ; --- 释放智能引导脚本 ---
  File "launcher.ps1"
  File "app.ico"

  ; --- 生成智能引导器（32位 exe，兼容 Win7）---
  ; 使用 NSIS 内置功能生成 launcher.exe
  ; launcher.exe 检测系统版本后静默调用 PowerShell 脚本
  WriteUninstaller "$INSTDIR\uninstall.exe"

  ; --- 创建桌面快捷方式 ---
  CreateShortcut "$DESKTOP\RustDesk.lnk" \
    "$WINDIR\System32\WindowsPowerShell\v1.0\powershell.exe" \
    "-ExecutionPolicy Bypass -WindowStyle Hidden -File `"$KernelDir\launcher.ps1`"" \
    "$KernelDir\app.ico" 0 SW_SHOWNORMAL
  ; --- 创建开始菜单快捷方式 ---
  CreateDirectory "$SMPROGRAMS\RustDeskCustom"
  CreateShortcut "$SMPROGRAMS\RustDeskCustom\RustDesk.lnk" \
    "$WINDIR\System32\WindowsPowerShell\v1.0\powershell.exe" \
    "-ExecutionPolicy Bypass -WindowStyle Hidden -File `"$KernelDir\launcher.ps1`"" \
    "$KernelDir\app.ico" 0 SW_SHOWNORMAL
  CreateShortcut "$SMPROGRAMS\RustDeskCustom\卸载.lnk" \
    "$INSTDIR\uninstall.exe"

  ; --- 注册表记录安装信息 ---
  WriteRegStr HKCU "Software\RustDeskCustom" "InstallDir" "$INSTDIR"
  WriteRegStr HKCU "Software\RustDeskCustom" "Version" "1.5.5-custom"

SectionEnd

; ============================================================
; 卸载段
; ============================================================
Section "Uninstall"
  Delete "$INSTDIR\kernels\core_win7_x86.exe"
  Delete "$INSTDIR\kernels\core_win10_x64.exe"
  Delete "$INSTDIR\kernels\launcher.ps1"
  Delete "$INSTDIR\kernels\app.ico"
  Delete "$INSTDIR\uninstall.exe"
  RMDir "$INSTDIR\kernels"
  RMDir "$INSTDIR"

  Delete "$DESKTOP\RustDesk.lnk"
  Delete "$SMPROGRAMS\RustDeskCustom\RustDesk.lnk"
  Delete "$SMPROGRAMS\RustDeskCustom\卸载.lnk"
  RMDir "$SMPROGRAMS\RustDeskCustom"

  DeleteRegKey HKCU "Software\RustDeskCustom"
SectionEnd
