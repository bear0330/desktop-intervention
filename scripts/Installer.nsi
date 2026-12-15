Unicode True
SetCompressor /SOLID lzma
!include "MUI2.nsh"
!include "nsDialogs.nsh"
!include "LogicLib.nsh"

!define APP_NAME "Desktop Intervention"
!define REG_KEY "Software\Microsoft\Windows\CurrentVersion\Uninstall\desktop-intervention"

Name "${APP_NAME}"
OutFile "${OUTPUT_DIR}\desktop-intervention-setup.exe"
InstallDir "$LOCALAPPDATA\Programs\desktop-intervention"
InstallDirRegKey HKCU "${REG_KEY}" "InstallLocation"
RequestExecutionLevel user
ShowInstDetails show
ShowUninstDetails show

Var NegativeScreenPath
Var PathControl
Var Dialog

!insertmacro MUI_PAGE_WELCOME
!insertmacro MUI_PAGE_DIRECTORY
Page custom BackendPage BackendPageLeave
!insertmacro MUI_PAGE_COMPONENTS
!insertmacro MUI_PAGE_INSTFILES
!insertmacro MUI_PAGE_FINISH
!insertmacro MUI_UNPAGE_CONFIRM
!insertmacro MUI_UNPAGE_INSTFILES
!insertmacro MUI_LANGUAGE "English"

Function BrowseNegativeScreen
    nsDialogs::SelectFileDialog open "$NegativeScreenPath" "Executables (*.exe)|*.exe"
    Pop $0
    ${If} $0 != ""
    ${AndIf} $0 != "error"
        ${NSD_SetText} $PathControl $0
    ${EndIf}
FunctionEnd

Function BackendPage
    nsDialogs::Create 1018
    Pop $Dialog
    ${If} $Dialog == error
        Abort
    ${EndIf}
    ${NSD_CreateLabel} 0 0 100% 35u "Select your existing NegativeScreen.exe, or leave blank to preserve the current setting / use the default tools directory. EnableApi=true and ActiveOnStartup=false must be set in NegativeScreen."
    Pop $0
    ${NSD_CreateText} 0 45u 78% 13u "$NegativeScreenPath"
    Pop $PathControl
    ${NSD_CreateButton} 80% 45u 20% 13u "Browse..."
    Pop $0
    ${NSD_OnClick} $0 BrowseNegativeScreen
    nsDialogs::Show
FunctionEnd

Function BackendPageLeave
    ${NSD_GetText} $PathControl $NegativeScreenPath
    ${If} $NegativeScreenPath != ""
        IfFileExists "$NegativeScreenPath" +3
        MessageBox MB_ICONEXCLAMATION "Select an existing NegativeScreen executable."
        Abort
    ${EndIf}
FunctionEnd

Section "Desktop Intervention (required)" Main
    SectionIn RO
    SetOutPath "$INSTDIR"
    ClearErrors
    File /r "${PAYLOAD}\*"
    ${If} ${Errors}
        MessageBox MB_ICONSTOP "Close Desktop Intervention and MCP clients, then run setup again."
        Abort
    ${EndIf}

    ${If} $NegativeScreenPath == ""
        ExecWait '"$INSTDIR\desktop-intervention.exe" initialize' $0
    ${Else}
        ExecWait '"$INSTDIR\desktop-intervention.exe" initialize --negative-screen "$NegativeScreenPath"' $0
    ${EndIf}
    ${If} $0 != 0
        MessageBox MB_ICONSTOP "Local configuration initialization failed."
        Abort
    ${EndIf}

    CreateDirectory "$SMPROGRAMS\Desktop Intervention"
    CreateShortCut "$SMPROGRAMS\Desktop Intervention\Start API.lnk" "$INSTDIR\desktop-intervention.exe" "api"
    CreateShortCut "$SMPROGRAMS\Desktop Intervention\Edit configuration.lnk" "$WINDIR\notepad.exe" '"$INSTDIR\config.json"'
    CreateShortCut "$SMPROGRAMS\Desktop Intervention\Register MCP.lnk" "$INSTDIR\desktop-intervention.exe" "install --target all"
    CreateShortCut "$SMPROGRAMS\Desktop Intervention\Remove MCP registration.lnk" "$INSTDIR\desktop-intervention.exe" "uninstall --target all"
    WriteUninstaller "$INSTDIR\Uninstall.exe"
    WriteRegStr HKCU "${REG_KEY}" "DisplayName" "${APP_NAME}"
    WriteRegStr HKCU "${REG_KEY}" "DisplayVersion" "${APP_VERSION}"
    WriteRegStr HKCU "${REG_KEY}" "InstallLocation" "$INSTDIR"
    WriteRegStr HKCU "${REG_KEY}" "UninstallString" '"$INSTDIR\Uninstall.exe"'
    WriteRegStr HKCU "${REG_KEY}" "DisplayIcon" "$INSTDIR\desktop-intervention.exe"
    WriteRegDWORD HKCU "${REG_KEY}" "NoModify" 1
    WriteRegDWORD HKCU "${REG_KEY}" "NoRepair" 1
SectionEnd

Section /o "Register MCP with detected AI clients" RegisterMCP
    ExecWait '"$INSTDIR\desktop-intervention.exe" install --target all' $0
    ${If} $0 != 0
        MessageBox MB_ICONEXCLAMATION "MCP registration failed. Use Register MCP from the Start menu to retry."
    ${EndIf}
SectionEnd

Section Uninstall
    MessageBox MB_YESNO|MB_ICONQUESTION "Remove Desktop Intervention MCP registration from detected AI clients?" /SD IDNO IDNO SkipRegistration
    ExecWait '"$INSTDIR\desktop-intervention.exe" uninstall --target all' $0
    ${If} $0 != 0
        MessageBox MB_ICONSTOP "MCP removal failed. Close your AI clients and retry."
        Abort
    ${EndIf}
SkipRegistration:
    ClearErrors
    Delete "$INSTDIR\desktop-intervention.exe"
    ${If} ${Errors}
        MessageBox MB_ICONSTOP "Close Desktop Intervention and its MCP clients, then retry."
        Abort
    ${EndIf}
    RMDir /r "$INSTDIR\_internal"
    Delete "$INSTDIR\api-token.txt"
    Delete "$INSTDIR\install.config.json"
    Delete "$INSTDIR\config.example.json"
    Delete "$INSTDIR\LICENSE"
    Delete "$INSTDIR\Uninstall.exe"
    RMDir /r "$SMPROGRAMS\Desktop Intervention"
    DeleteRegKey HKCU "${REG_KEY}"
    RMDir "$INSTDIR"
SectionEnd
