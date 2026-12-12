; ============================================================
; NSIS 32位智能引导壳 — TeleDesk 双内核安装包
; ============================================================
; 功能：打包 32位Sciter + 64位Flutter 双内核，生成智能引导安装包
; 引导逻辑：检测系统版本与位数，自动选择对应内核运行
; 编译：makensis custom-client.nsi
; ============================================================

; ---- 基本配置 ----
Unicode True
InstallDir "$LOCALAPPDATA\TeleDesk"
RequestExecutionLevel user
OutFile "dist\TeleDeskSetup.exe"
Name "TeleDesk 定制客户端"
InstallDirRegKey HKCU "Software\TeleDesk" "InstallDir"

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
!define MUI_FINISHPAGE_RUN_TEXT "安装完成后立即运行 TeleDesk"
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
  Exec '"$INSTDIR\kernels\launcher.exe"' 
FunctionEnd

; ============================================================
; 安装段
; ============================================================
Section "TeleDesk 双内核" SecCore
  SectionIn RO

  ; 创建安装目录
  SetOutPath "$INSTDIR"
  StrCpy $KernelDir "$INSTDIR\kernels"

  ; 创建内核子目录
  CreateDirectory "$KernelDir"

  ; --- 释放 32位 Sciter 内核（Win7/Win8/32位系统）---
  SetOutPath "$KernelDir"
  File "TeleDeskWin7x86.exe"

  ; --- 释放 64位 Flutter 内核（Win10/Win11 64位系统）---
  File "TeleDeskWin10x64.exe"

  ; --- 释放智能引导脚本 ---
  File "launcher.exe"
  File "app.ico"

  ; --- 生成智能引导器（32位 exe，兼容 Win7）---
  ; 使用 NSIS 内置功能生成 launcher.exe
  ; launcher.exe 检测系统版本后静默调用 PowerShell 脚本
  WriteUninstaller "$INSTDIR\uninstall.exe"

  ; --- 创建桌面快捷方式 ---
  CreateShortcut "$DESKTOP\TeleDesk.lnk" "$KernelDir\launcher.exe"
  ; --- 创建开始菜单快捷方式 ---
  CreateDirectory "$SMPROGRAMS\TeleDesk"
  CreateShortcut "$SMPROGRAMS\TeleDesk\TeleDesk.lnk" "$KernelDir\launcher.exe"
  CreateShortcut "$SMPROGRAMS\TeleDesk\卸载.lnk" \
    "$INSTDIR\uninstall.exe"

  ; --- 注册表记录安装信息 ---
  WriteRegStr HKCU "Software\TeleDesk" "InstallDir" "$INSTDIR"
  WriteRegStr HKCU "Software\TeleDesk" "Version" "1.5.5-custom"

SectionEnd

; ============================================================
; 卸载段
; ============================================================
Section "Uninstall"
  Delete "$INSTDIR\kernels\TeleDeskWin7x86.exe"
  Delete "$INSTDIR\kernels\TeleDeskWin10x64.exe"
  Delete "$INSTDIR\kernels\launcher.exe"
  Delete "$INSTDIR\kernels\app.ico"
  Delete "$INSTDIR\uninstall.exe"
  RMDir "$INSTDIR\kernels"
  RMDir "$INSTDIR"

  Delete "$DESKTOP\TeleDesk.lnk"
  Delete "$SMPROGRAMS\TeleDesk\TeleDesk.lnk"
  Delete "$SMPROGRAMS\TeleDesk\卸载.lnk"
  RMDir "$SMPROGRAMS\TeleDesk"

  DeleteRegKey HKCU "Software\TeleDesk"
SectionEnd
