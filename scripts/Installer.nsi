Unicode True
SetCompressor /SOLID lzma
!include "MUI2.nsh"
!include "nsDialogs.nsh"
!include "LogicLib.nsh"

!define APP_NAME "Desktop Intervention"
!define REG_KEY "Software\Microsoft\Windows\CurrentVersion\Uninstall\desktop-intervention"

Name "${APP_NAME} ${APP_VERSION}"
OutFile "${OUTPUT_DIR}\desktop-intervention-setup.exe"
InstallDir "$LOCALAPPDATA\Programs\desktop-intervention"
InstallDirRegKey HKCU "${REG_KEY}" "InstallLocation"
RequestExecutionLevel user
ShowInstDetails show
ShowUninstDetails show

Var NegativeScreenPath
Var PathControl
Var Dialog
Var PreviousVersion

!insertmacro MUI_PAGE_WELCOME
Page custom BackendPage BackendPageLeave
!insertmacro MUI_PAGE_INSTFILES
!insertmacro MUI_PAGE_FINISH
!insertmacro MUI_UNPAGE_CONFIRM
!insertmacro MUI_UNPAGE_INSTFILES
!insertmacro MUI_LANGUAGE "English"

Function .onInit
    ClearErrors
    CreateDirectory "$INSTDIR\tools"
    ${If} ${Errors}
        MessageBox MB_ICONSTOP "Cannot create the default tools folder:$\r$\n$INSTDIR\tools" /SD IDOK
        Abort
    ${EndIf}
FunctionEnd

Function OpenToolsFolder
    ExecShell "open" "$INSTDIR\tools"
FunctionEnd

Function BrowseNegativeScreen
    ${NSD_GetText} $PathControl $NegativeScreenPath
    nsDialogs::SelectFileDialog open "$NegativeScreenPath" "Executables (*.exe)|*.exe"
    Pop $0
    ${If} $0 != ""
    ${AndIf} $0 != "error"
        ${NSD_SetText} $PathControl $0
    ${EndIf}
FunctionEnd

Function BackendPage
    IfFileExists "$INSTDIR\config.json" ExistingConfig
    ${If} $NegativeScreenPath == ""
        StrCpy $NegativeScreenPath "$INSTDIR\tools\NegativeScreen.exe"
    ${EndIf}
ExistingConfig:
    nsDialogs::Create 1018
    Pop $Dialog
    ${If} $Dialog == error
        Abort
    ${EndIf}
    ${NSD_CreateLabel} 0 0 100% 40u "The default tools folder has been created. Put NegativeScreen.exe there, or browse to your existing copy. On upgrade, a blank path keeps your previous setting."
    Pop $0
    ${NSD_CreateText} 0 45u 78% 13u "$NegativeScreenPath"
    Pop $PathControl
    ${NSD_CreateButton} 80% 45u 20% 13u "Browse..."
    Pop $0
    ${NSD_OnClick} $0 BrowseNegativeScreen
    ${NSD_CreateButton} 0 68u 100% 15u "Open default tools folder"
    Pop $0
    ${NSD_OnClick} $0 OpenToolsFolder
    nsDialogs::Show
FunctionEnd

Function BackendPageLeave
    ${NSD_GetText} $PathControl $NegativeScreenPath
    ${If} $NegativeScreenPath != ""
        IfFileExists "$NegativeScreenPath" +3
        MessageBox MB_ICONEXCLAMATION "NegativeScreen.exe was not found. Put it in the default tools folder or browse to its actual location, then click Next again."
        Abort
    ${EndIf}
FunctionEnd

Section "Desktop Intervention (required)" Main
    SectionIn RO
    ReadRegStr $PreviousVersion HKCU "${REG_KEY}" "DisplayVersion"
    IfFileExists "$INSTDIR\Background.ps1" 0 NoPreviousTask
    nsExec::ExecToLog '"$SYSDIR\WindowsPowerShell\v1.0\powershell.exe" -NoProfile -NonInteractive -ExecutionPolicy Bypass -File "$INSTDIR\Background.ps1" -Operation Remove'
    Pop $0
    ${If} $0 != 0
        MessageBox MB_ICONSTOP "Unable to stop the installed background task. Setup will not overwrite running files."
        Abort
    ${EndIf}
NoPreviousTask:
    SetOutPath "$INSTDIR"
    IfFileExists "$INSTDIR\_internal\*.*" 0 ExtractRuntime
    ClearErrors
    RMDir /r "$INSTDIR\_internal"
    ${If} ${Errors}
        MessageBox MB_ICONSTOP "Unable to replace the old runtime. Close Desktop Intervention and its MCP clients, then run setup again." /SD IDOK
        Abort
    ${EndIf}
ExtractRuntime:
    SetOverwrite on
    ClearErrors
    File /r "${PAYLOAD}\*"
    ${If} ${Errors}
        MessageBox MB_ICONSTOP "Close Desktop Intervention and MCP clients, then run setup again."
        Abort
    ${EndIf}

    ${If} $NegativeScreenPath == ""
        nsExec::ExecToLog '"$INSTDIR\desktop-intervention.exe" initialize'
        Pop $0
    ${Else}
        nsExec::ExecToLog '"$INSTDIR\desktop-intervention.exe" initialize --negative-screen "$NegativeScreenPath"'
        Pop $0
    ${EndIf}
    ${If} $0 != 0
        MessageBox MB_ICONSTOP "Local configuration initialization failed."
        Abort
    ${EndIf}

    CreateDirectory "$SMPROGRAMS\Desktop Intervention"
    CreateShortCut "$SMPROGRAMS\Desktop Intervention\Edit configuration.lnk" "$WINDIR\notepad.exe" '"$INSTDIR\config.json"'
    WriteUninstaller "$INSTDIR\Uninstall.exe"
    WriteRegStr HKCU "${REG_KEY}" "DisplayName" "${APP_NAME}"
    WriteRegStr HKCU "${REG_KEY}" "DisplayVersion" "${APP_VERSION}"
    WriteRegStr HKCU "${REG_KEY}" "InstallLocation" "$INSTDIR"
    WriteRegStr HKCU "${REG_KEY}" "UninstallString" '"$INSTDIR\Uninstall.exe"'
    WriteRegStr HKCU "${REG_KEY}" "DisplayIcon" "$INSTDIR\desktop-intervention.exe"
    WriteRegDWORD HKCU "${REG_KEY}" "NoModify" 1
    WriteRegDWORD HKCU "${REG_KEY}" "NoRepair" 1
    nsExec::ExecToLog '"$SYSDIR\WindowsPowerShell\v1.0\powershell.exe" -NoProfile -NonInteractive -ExecutionPolicy Bypass -File "$INSTDIR\Background.ps1" -Operation Install'
    Pop $0
    ${If} $0 != 0
        MessageBox MB_ICONSTOP "Automatic startup failed. Check the NegativeScreen executable and configuration."
        Abort
    ${EndIf}

    nsExec::ExecToLog '"$INSTDIR\desktop-intervention.exe" cleanup-legacy-clients --previous-version="$PreviousVersion"'
    Pop $0
    ${If} $0 != 0
        DetailPrint "Some legacy MCP registrations could not be removed. See mcp-registration.log. REST and HTTP MCP are running."
    ${EndIf}
SectionEnd

Section Uninstall
    nsExec::ExecToLog '"$SYSDIR\WindowsPowerShell\v1.0\powershell.exe" -NoProfile -NonInteractive -ExecutionPolicy Bypass -File "$INSTDIR\Background.ps1" -Operation Remove'
    Pop $0
    ${If} $0 != 0
        MessageBox MB_ICONSTOP "Unable to stop the background task safely."
        Abort
    ${EndIf}
    nsExec::ExecToLog '"$INSTDIR\desktop-intervention.exe" deinitialize'
    Pop $0
    ${If} $0 != 0
        MessageBox MB_ICONSTOP "Unable to restore the external configuration safely."
        Abort
    ${EndIf}
    nsExec::ExecToLog '"$INSTDIR\desktop-intervention.exe" unregister-clients'
    Pop $0
    ${If} $0 != 0
        DetailPrint "Some client registrations could not be removed. See mcp-registration.log."
    ${EndIf}
    ClearErrors
    Delete "$INSTDIR\desktop-intervention.exe"
    ${If} ${Errors}
        MessageBox MB_ICONSTOP "Close Desktop Intervention and its MCP clients, then retry."
        Abort
    ${EndIf}
    Delete "$INSTDIR\desktop-intervention-background.exe"
    RMDir /r "$INSTDIR\_internal"
    Delete "$INSTDIR\Background.ps1"
    Delete "$INSTDIR\stop.request"
    Delete "$INSTDIR\api-token.txt"
    Delete "$INSTDIR\install.config.json"
    Delete "$INSTDIR\config.example.json"
    Delete "$INSTDIR\LICENSE"
    Delete "$INSTDIR\Uninstall.exe"
    RMDir /r "$SMPROGRAMS\Desktop Intervention"
    DeleteRegKey HKCU "${REG_KEY}"
    RMDir "$INSTDIR"
SectionEnd
