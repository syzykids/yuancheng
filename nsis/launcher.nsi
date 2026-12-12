; Silent kernel launcher: detects OS, starts the right kernel.
; Its own file icon (app.ico) is what shortcuts display.
Unicode True
SilentInstall silent
AutoCloseWindow true
RequestExecutionLevel user
Icon "app.ico"
OutFile "launcher.exe"

!include "x64.nsh"
!include "WinVer.nsh"
!include "LogicLib.nsh"

Section
  ${If} ${RunningX64}
  ${AndIf} ${AtLeastWin10}
    Exec '"$EXEDIR\TeleDeskWin10x64.exe"'
  ${Else}
    Exec '"$EXEDIR\TeleDeskWin7x86.exe"'
  ${EndIf}
SectionEnd
