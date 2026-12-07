; NSIS Installer & Uninstaller script for SKI App (SK Image App)
!include "MUI2.nsh"

!define APP_NAME "SKI App"
!define APP_SUBTITLE "SK Image App"
!define APP_EXE "SKIApp.exe"
!define APP_VERSION "1.0.0"
!define APP_PUBLISHER "SKI App"
!define UNINSTALL_REG "Software\Microsoft\Windows\CurrentVersion\Uninstall\SKIApp"

Name "${APP_NAME} ${APP_VERSION}"
OutFile "..\dist\SKIApp_Setup.exe"
SetCompressor /SOLID lzma
InstallDir "$PROGRAMFILES64\SKI App"
InstallDirRegKey HKLM "Software\SKIApp" "InstallDir"
RequestExecutionLevel admin
Unicode True

!define MUI_ICON "..\assets\branding\app_icon.ico"
!define MUI_UNICON "..\assets\branding\app_icon.ico"
!define MUI_ABORTWARNING

!insertmacro MUI_PAGE_WELCOME
!insertmacro MUI_PAGE_LICENSE "..\LICENSE_NOTICES.md"
!insertmacro MUI_PAGE_DIRECTORY
!insertmacro MUI_PAGE_COMPONENTS
!insertmacro MUI_PAGE_INSTFILES

!define MUI_FINISHPAGE_RUN "$INSTDIR\${APP_EXE}"
!insertmacro MUI_PAGE_FINISH

!insertmacro MUI_UNPAGE_CONFIRM
!insertmacro MUI_UNPAGE_INSTFILES

!insertmacro MUI_LANGUAGE "English"

Section "SKI App Core (Required)" SecCore
    SectionIn RO
    SetOutPath "$INSTDIR"
    File /r "..\dist\SKIApp\*.*"

    WriteRegStr HKLM "Software\SKIApp" "InstallDir" "$INSTDIR"
    WriteRegStr HKLM "${UNINSTALL_REG}" "DisplayName" "${APP_NAME} (${APP_SUBTITLE})"
    WriteRegStr HKLM "${UNINSTALL_REG}" "DisplayVersion" "${APP_VERSION}"
    WriteRegStr HKLM "${UNINSTALL_REG}" "Publisher" "${APP_PUBLISHER}"
    WriteRegStr HKLM "${UNINSTALL_REG}" "DisplayIcon" "$INSTDIR\${APP_EXE}"
    WriteRegStr HKLM "${UNINSTALL_REG}" "UninstallString" '"$INSTDIR\Uninstall.exe"'
    WriteRegDWORD HKLM "${UNINSTALL_REG}" "NoModify" 1
    WriteRegDWORD HKLM "${UNINSTALL_REG}" "NoRepair" 1

    WriteUninstaller "$INSTDIR\Uninstall.exe"

    CreateDirectory "$SMPROGRAMS\${APP_NAME}"
    CreateShortCut "$SMPROGRAMS\${APP_NAME}\${APP_NAME}.lnk" "$INSTDIR\${APP_EXE}" "" "$INSTDIR\${APP_EXE}" 0
    CreateShortCut "$SMPROGRAMS\${APP_NAME}\Uninstall ${APP_NAME}.lnk" "$INSTDIR\Uninstall.exe"
SectionEnd

Section "Desktop Shortcut" SecDesktop
    CreateShortCut "$DESKTOP\${APP_NAME}.lnk" "$INSTDIR\${APP_EXE}" "" "$INSTDIR\${APP_EXE}" 0
SectionEnd

Section "Register Image File Associations" SecAssoc
    WriteRegStr HKCU "Software\Classes\Applications\SKIApp.exe\shell\open\command" "" '"$INSTDIR\${APP_EXE}" "%1"'
    WriteRegStr HKCU "Software\Classes\Applications\SKIApp.exe\DefaultIcon" "" "$INSTDIR\${APP_EXE},0"
    WriteRegStr HKCU "Software\SKIApp\Capabilities" "ApplicationName" "${APP_NAME}"
    WriteRegStr HKCU "Software\SKIApp\Capabilities" "ApplicationDescription" "${APP_SUBTITLE} - High-Quality Image Viewer"
    WriteRegStr HKCU "Software\RegisteredApplications" "${APP_NAME}" "Software\SKIApp\Capabilities"
SectionEnd

Section "Uninstall"
    Delete "$DESKTOP\${APP_NAME}.lnk"
    RMDir /r "$SMPROGRAMS\${APP_NAME}"
    RMDir /r "$INSTDIR"

    DeleteRegKey HKLM "${UNINSTALL_REG}"
    DeleteRegKey HKLM "Software\SKIApp"
SectionEnd
