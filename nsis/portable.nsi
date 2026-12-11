; ============================================================
; RustDesk 免安装版（单文件便携版）
; 双击即运行：把双内核释放到同目录的 RustDeskData 文件夹，
; 按系统自动选内核启动。不写注册表、不建快捷方式、不留卸载项。
; ============================================================

Unicode True
Name "RustDesk 远程协助"
OutFile "dist\RustDeskCustom-Portable.exe"
RequestExecutionLevel user
AutoCloseWindow true

!include "MUI2.nsh"
!include "x64.nsh"
!include "WinVer.nsh"
!include "LogicLib.nsh"

!define MUI_ICON "app.ico"
!insertmacro MUI_PAGE_INSTFILES
!insertmacro MUI_LANGUAGE "SimpChinese"

Section "Portable"
  StrCpy $0 "$EXEDIR\RustDeskData"
  CreateDirectory "$0"
  SetOutPath "$0"

  ; 已释放过就直接启动，避免每次都重新解压
  ${If} ${FileExists} "$0\core_win10_x64.exe"
  ${AndIf} ${FileExists} "$0\core_win7_x86.exe"
    Goto launch
  ${EndIf}

  File "core_win7_x86.exe"
  File "core_win10_x64.exe"
  File "app.ico"

  launch:
  ${If} ${RunningX64}
  ${AndIf} ${AtLeastWin10}
    Exec '"$0\core_win10_x64.exe"'
  ${Else}
    Exec '"$0\core_win7_x86.exe"'
  ${EndIf}
SectionEnd
