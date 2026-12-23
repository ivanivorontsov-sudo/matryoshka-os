[% extends "pyapp_msvcrt.nsi" %]

[% block modernui %]
!include "MUI2.nsh"
!define MUI_ABORTWARNING
!define MUI_ICON "[[icon]]"
!define MUI_UNICON "[[icon]]"
!insertmacro MUI_PAGE_WELCOME
[% if license_file %]
!insertmacro MUI_PAGE_LICENSE [[license_file]]
[% endif %]
!insertmacro MULTIUSER_PAGE_INSTALLMODE
!insertmacro MUI_PAGE_DIRECTORY
!insertmacro MUI_PAGE_INSTFILES
!insertmacro MUI_PAGE_FINISH
!insertmacro MUI_LANGUAGE "Russian"
[% endblock modernui %]

[% block install_shortcuts %]
    [[ super() ]]
    WriteRegStr SHCTX "Software\Classes\Matryoshka.Pismo" "" "Документ Письма"
    WriteRegStr SHCTX "Software\Classes\Matryoshka.Pismo\DefaultIcon" "" "$INSTDIR\[[icon]],0"
    WriteRegStr SHCTX "Software\Classes\Matryoshka.Pismo\Application" "ApplicationName" "Матрёшка Офис — Письмо"
    WriteRegStr SHCTX "Software\Classes\Matryoshka.Pismo\Application" "ApplicationIcon" "$INSTDIR\[[icon]],0"
    WriteRegStr SHCTX "Software\Classes\Matryoshka.Pismo\shell\open\command" "" '"$INSTDIR\bin\matryoshka-pismo.exe" "%1"'

    WriteRegStr SHCTX "Software\Classes\Matryoshka.Tablitsy" "" "Книга Таблиц"
    WriteRegStr SHCTX "Software\Classes\Matryoshka.Tablitsy\DefaultIcon" "" "$INSTDIR\[[icon]],0"
    WriteRegStr SHCTX "Software\Classes\Matryoshka.Tablitsy\Application" "ApplicationName" "Матрёшка Офис — Таблицы"
    WriteRegStr SHCTX "Software\Classes\Matryoshka.Tablitsy\Application" "ApplicationIcon" "$INSTDIR\[[icon]],0"
    WriteRegStr SHCTX "Software\Classes\Matryoshka.Tablitsy\shell\open\command" "" '"$INSTDIR\bin\matryoshka-tablitsy.exe" "%1"'

    WriteRegStr SHCTX "Software\Classes\Matryoshka.Prezentacii" "" "Презентация"
    WriteRegStr SHCTX "Software\Classes\Matryoshka.Prezentacii\DefaultIcon" "" "$INSTDIR\[[icon]],0"
    WriteRegStr SHCTX "Software\Classes\Matryoshka.Prezentacii\Application" "ApplicationName" "Матрёшка Офис — Презентации"
    WriteRegStr SHCTX "Software\Classes\Matryoshka.Prezentacii\Application" "ApplicationIcon" "$INSTDIR\[[icon]],0"
    WriteRegStr SHCTX "Software\Classes\Matryoshka.Prezentacii\shell\open\command" "" '"$INSTDIR\bin\matryoshka-prezentacii.exe" "%1"'

    WriteRegStr SHCTX "Software\Classes\Applications\matryoshka-office.exe" "FriendlyAppName" "Матрёшка Офис"
    WriteRegStr SHCTX "Software\Classes\Applications\matryoshka-office.exe\DefaultIcon" "" "$INSTDIR\[[icon]],0"
    WriteRegStr SHCTX "Software\Classes\Applications\matryoshka-office.exe\shell\open\command" "" '"$INSTDIR\bin\matryoshka-office.exe" "%1"'
    WriteRegStr SHCTX "Software\Classes\Applications\matryoshka-pismo.exe" "FriendlyAppName" "Письмо (Матрёшка Офис)"
    WriteRegStr SHCTX "Software\Classes\Applications\matryoshka-pismo.exe\DefaultIcon" "" "$INSTDIR\[[icon]],0"
    WriteRegStr SHCTX "Software\Classes\Applications\matryoshka-pismo.exe\shell\open\command" "" '"$INSTDIR\bin\matryoshka-pismo.exe" "%1"'
    WriteRegStr SHCTX "Software\Classes\Applications\matryoshka-tablitsy.exe" "FriendlyAppName" "Таблицы (Матрёшка Офис)"
    WriteRegStr SHCTX "Software\Classes\Applications\matryoshka-tablitsy.exe\DefaultIcon" "" "$INSTDIR\[[icon]],0"
    WriteRegStr SHCTX "Software\Classes\Applications\matryoshka-tablitsy.exe\shell\open\command" "" '"$INSTDIR\bin\matryoshka-tablitsy.exe" "%1"'
    WriteRegStr SHCTX "Software\Classes\Applications\matryoshka-prezentacii.exe" "FriendlyAppName" "Презентации (Матрёшка Офис)"
    WriteRegStr SHCTX "Software\Classes\Applications\matryoshka-prezentacii.exe\DefaultIcon" "" "$INSTDIR\[[icon]],0"
    WriteRegStr SHCTX "Software\Classes\Applications\matryoshka-prezentacii.exe\shell\open\command" "" '"$INSTDIR\bin\matryoshka-prezentacii.exe" "%1"'

    !macro RegExt EXT PROGID
      WriteRegStr SHCTX "Software\Classes\${EXT}\OpenWithProgids" "${PROGID}" ""
      WriteRegStr SHCTX "Software\Matryoshka\Office\Capabilities\FileAssociations" "${EXT}" "${PROGID}"
    !macroend

    WriteRegStr SHCTX "Software\Matryoshka\Office\Capabilities" "ApplicationName" "Матрёшка Офис"
    WriteRegStr SHCTX "Software\Matryoshka\Office\Capabilities" "ApplicationDescription" "Офисный пакет ОС «Матрёшка»: Письмо, Таблицы и Презентации"
    WriteRegStr SHCTX "Software\Matryoshka\Office\Capabilities" "ApplicationIcon" "$INSTDIR\[[icon]],0"

    !insertmacro RegExt ".docx" "Matryoshka.Pismo"
    !insertmacro RegExt ".docm" "Matryoshka.Pismo"
    !insertmacro RegExt ".dotx" "Matryoshka.Pismo"
    !insertmacro RegExt ".doc" "Matryoshka.Pismo"
    !insertmacro RegExt ".odt" "Matryoshka.Pismo"
    !insertmacro RegExt ".rtf" "Matryoshka.Pismo"
    !insertmacro RegExt ".xlsx" "Matryoshka.Tablitsy"
    !insertmacro RegExt ".xlsm" "Matryoshka.Tablitsy"
    !insertmacro RegExt ".xls" "Matryoshka.Tablitsy"
    !insertmacro RegExt ".ods" "Matryoshka.Tablitsy"
    !insertmacro RegExt ".csv" "Matryoshka.Tablitsy"
    !insertmacro RegExt ".pptx" "Matryoshka.Prezentacii"
    !insertmacro RegExt ".pptm" "Matryoshka.Prezentacii"
    !insertmacro RegExt ".ppt" "Matryoshka.Prezentacii"
    !insertmacro RegExt ".odp" "Matryoshka.Prezentacii"

    WriteRegStr SHCTX "Software\RegisteredApplications" "Матрёшка Офис" "Software\Matryoshka\Office\Capabilities"
    System::Call 'shell32::SHChangeNotify(i 0x08000000, i 0, p 0, p 0)'
[% endblock install_shortcuts %]

[% block uninstall_shortcuts %]
    [[ super() ]]
    !macro UnregExt EXT PROGID
      DeleteRegValue SHCTX "Software\Classes\${EXT}\OpenWithProgids" "${PROGID}"
      ReadRegStr $0 SHCTX "Software\Classes\${EXT}" ""
      StrCmp $0 "${PROGID}" 0 +2
        DeleteRegValue SHCTX "Software\Classes\${EXT}" ""
    !macroend
    !insertmacro UnregExt ".docx" "Matryoshka.Pismo"
    !insertmacro UnregExt ".docm" "Matryoshka.Pismo"
    !insertmacro UnregExt ".dotx" "Matryoshka.Pismo"
    !insertmacro UnregExt ".doc" "Matryoshka.Pismo"
    !insertmacro UnregExt ".odt" "Matryoshka.Pismo"
    !insertmacro UnregExt ".rtf" "Matryoshka.Pismo"
    !insertmacro UnregExt ".xlsx" "Matryoshka.Tablitsy"
    !insertmacro UnregExt ".xlsm" "Matryoshka.Tablitsy"
    !insertmacro UnregExt ".xls" "Matryoshka.Tablitsy"
    !insertmacro UnregExt ".ods" "Matryoshka.Tablitsy"
    !insertmacro UnregExt ".csv" "Matryoshka.Tablitsy"
    !insertmacro UnregExt ".pptx" "Matryoshka.Prezentacii"
    !insertmacro UnregExt ".pptm" "Matryoshka.Prezentacii"
    !insertmacro UnregExt ".ppt" "Matryoshka.Prezentacii"
    !insertmacro UnregExt ".odp" "Matryoshka.Prezentacii"
    DeleteRegValue SHCTX "Software\RegisteredApplications" "Матрёшка Офис"
    DeleteRegKey SHCTX "Software\Matryoshka\Office\Capabilities"
    DeleteRegKey /ifempty SHCTX "Software\Matryoshka\Office"
    DeleteRegKey /ifempty SHCTX "Software\Matryoshka"
    DeleteRegKey SHCTX "Software\Classes\Matryoshka.Pismo"
    DeleteRegKey SHCTX "Software\Classes\Matryoshka.Tablitsy"
    DeleteRegKey SHCTX "Software\Classes\Matryoshka.Prezentacii"
    DeleteRegKey SHCTX "Software\Classes\Applications\matryoshka-office.exe"
    DeleteRegKey SHCTX "Software\Classes\Applications\matryoshka-pismo.exe"
    DeleteRegKey SHCTX "Software\Classes\Applications\matryoshka-tablitsy.exe"
    DeleteRegKey SHCTX "Software\Classes\Applications\matryoshka-prezentacii.exe"
    System::Call 'shell32::SHChangeNotify(i 0x08000000, i 0, p 0, p 0)'
[% endblock uninstall_shortcuts %]
