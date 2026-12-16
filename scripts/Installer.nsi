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
Var NirCmdPath
Var AutoHotkeyPath
Var NegativeScreenControl
Var NirCmdControl
Var AutoHotkeyControl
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

!macro BrowseTool NAME CONTROL
Function Browse${NAME}
    Pop $0
    ${NSD_GetText} $${CONTROL} $1
    nsDialogs::SelectFileDialog open "$1" "Executables (*.exe)|*.exe"
    Pop $0
    ${If} $0 != ""
    ${AndIf} $0 != "error"
        ${NSD_SetText} $${CONTROL} $0
    ${EndIf}
FunctionEnd
!macroend

!insertmacro BrowseTool NegativeScreen NegativeScreenControl
!insertmacro BrowseTool NirCmd NirCmdControl
!insertmacro BrowseTool AutoHotkey AutoHotkeyControl

Function BackendPage
    nsDialogs::Create 1018
    Pop $Dialog
    ${If} $Dialog == error
        Abort
    ${EndIf}
    ${NSD_CreateLabel} 0 0 100% 24u "Setup downloads verified official tools automatically. Leave a path blank to reuse an installed tool or download it."
    Pop $0
    ${NSD_CreateLabel} 0 28u 100% 12u "NegativeScreen (optional existing executable)"
    Pop $0
    ${NSD_CreateText} 0 42u 78% 13u "$NegativeScreenPath"
    Pop $NegativeScreenControl
    ${NSD_CreateButton} 80% 42u 20% 13u "Browse..."
    Pop $0
    ${NSD_OnClick} $0 BrowseNegativeScreen
    ${NSD_CreateLabel} 0 62u 100% 12u "NirCmd (optional existing executable)"
    Pop $0
    ${NSD_CreateText} 0 76u 78% 13u "$NirCmdPath"
    Pop $NirCmdControl
    ${NSD_CreateButton} 80% 76u 20% 13u "Browse..."
    Pop $0
    ${NSD_OnClick} $0 BrowseNirCmd
    ${NSD_CreateLabel} 0 96u 100% 12u "AutoHotkey v2 (optional portable interpreter)"
    Pop $0
    ${NSD_CreateText} 0 110u 78% 13u "$AutoHotkeyPath"
    Pop $AutoHotkeyControl
    ${NSD_CreateButton} 80% 110u 20% 13u "Browse..."
    Pop $0
    ${NSD_OnClick} $0 BrowseAutoHotkey
    ${NSD_CreateButton} 0 133u 100% 15u "Open tools folder"
    Pop $0
    ${NSD_OnClick} $0 OpenToolsFolder
    nsDialogs::Show
FunctionEnd

!macro ValidateTool PATH
    ${If} $${PATH} != ""
        ${IfNot} ${FileExists} "$${PATH}"
            MessageBox MB_ICONEXCLAMATION "Selected executable was not found:$\r$\n$${PATH}"
            Abort
        ${EndIf}
    ${EndIf}
!macroend

Function BackendPageLeave
    ${NSD_GetText} $NegativeScreenControl $NegativeScreenPath
    ${NSD_GetText} $NirCmdControl $NirCmdPath
    ${NSD_GetText} $AutoHotkeyControl $AutoHotkeyPath
    !insertmacro ValidateTool NegativeScreenPath
    !insertmacro ValidateTool NirCmdPath
    !insertmacro ValidateTool AutoHotkeyPath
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

InitializeTools:
    nsExec::ExecToLog '"$INSTDIR\desktop-intervention.exe" initialize --negative-screen="$NegativeScreenPath" --nir-cmd="$NirCmdPath" --auto-hotkey="$AutoHotkeyPath"'
    Pop $0
    ${If} $0 != 0
        MessageBox MB_RETRYCANCEL|MB_ICONSTOP "Tool download or local configuration failed. Review installation details. Retry or cancel and select trusted local copies." /SD IDCANCEL IDRETRY InitializeTools
        Abort
    ${EndIf}

    CreateDirectory "$SMPROGRAMS\Desktop Intervention"
    CreateShortCut "$SMPROGRAMS\Desktop Intervention\Edit configuration.lnk" "$WINDIR\notepad.exe" '"$INSTDIR\config.json"'
    CreateShortCut "$SMPROGRAMS\Desktop Intervention\Pause all interventions.lnk" "$INSTDIR\desktop-intervention-background.exe" "pause"
    CreateShortCut "$SMPROGRAMS\Desktop Intervention\Resume interventions.lnk" "$INSTDIR\desktop-intervention-background.exe" "resume"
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
