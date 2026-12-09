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
    WriteRegStr SHCTX "Software\Classes\Matryoshka.Pismo\DefaultIcon" "" "$INSTDIR\[[icon]]"
    WriteRegStr SHCTX "Software\Classes\Matryoshka.Pismo\shell\open\command" "" '"$INSTDIR\Python\pythonw.exe" "$INSTDIR\Матрёшка_Офис.launch.pyw" "%1"'
    WriteRegStr SHCTX "Software\Classes\Matryoshka.Tablitsy" "" "Книга Таблиц"
    WriteRegStr SHCTX "Software\Classes\Matryoshka.Tablitsy\DefaultIcon" "" "$INSTDIR\[[icon]]"
    WriteRegStr SHCTX "Software\Classes\Matryoshka.Tablitsy\shell\open\command" "" '"$INSTDIR\Python\pythonw.exe" "$INSTDIR\Матрёшка_Офис.launch.pyw" "%1"'
    WriteRegStr SHCTX "Software\Classes\Matryoshka.Prezentacii" "" "Презентация"
    WriteRegStr SHCTX "Software\Classes\Matryoshka.Prezentacii\DefaultIcon" "" "$INSTDIR\[[icon]]"
    WriteRegStr SHCTX "Software\Classes\Matryoshka.Prezentacii\shell\open\command" "" '"$INSTDIR\Python\pythonw.exe" "$INSTDIR\Матрёшка_Офис.launch.pyw" "%1"'
    WriteRegStr SHCTX "Software\Classes\.docx" "" "Matryoshka.Pismo"
    WriteRegStr SHCTX "Software\Classes\.docm" "" "Matryoshka.Pismo"
    WriteRegStr SHCTX "Software\Classes\.doc" "" "Matryoshka.Pismo"
    WriteRegStr SHCTX "Software\Classes\.xlsx" "" "Matryoshka.Tablitsy"
    WriteRegStr SHCTX "Software\Classes\.xlsm" "" "Matryoshka.Tablitsy"
    WriteRegStr SHCTX "Software\Classes\.xls" "" "Matryoshka.Tablitsy"
    WriteRegStr SHCTX "Software\Classes\.pptx" "" "Matryoshka.Prezentacii"
    WriteRegStr SHCTX "Software\Classes\.pptm" "" "Matryoshka.Prezentacii"
    WriteRegStr SHCTX "Software\Classes\.ppt" "" "Matryoshka.Prezentacii"
    System::Call 'shell32::SHChangeNotify(i 0x08000000, i 0, p 0, p 0)'
[% endblock install_shortcuts %]

[% block uninstall_shortcuts %]
    [[ super() ]]
    !macro Unassoc EXT CLS
      ReadRegStr $0 SHCTX "Software\Classes\${EXT}" ""
      StrCmp $0 "${CLS}" 0 +2
        DeleteRegKey SHCTX "Software\Classes\${EXT}"
    !macroend
    !insertmacro Unassoc ".docx" "Matryoshka.Pismo"
    !insertmacro Unassoc ".docm" "Matryoshka.Pismo"
    !insertmacro Unassoc ".doc" "Matryoshka.Pismo"
    !insertmacro Unassoc ".xlsx" "Matryoshka.Tablitsy"
    !insertmacro Unassoc ".xlsm" "Matryoshka.Tablitsy"
    !insertmacro Unassoc ".xls" "Matryoshka.Tablitsy"
    !insertmacro Unassoc ".pptx" "Matryoshka.Prezentacii"
    !insertmacro Unassoc ".pptm" "Matryoshka.Prezentacii"
    !insertmacro Unassoc ".ppt" "Matryoshka.Prezentacii"
    DeleteRegKey SHCTX "Software\Classes\Matryoshka.Pismo"
    DeleteRegKey SHCTX "Software\Classes\Matryoshka.Tablitsy"
    DeleteRegKey SHCTX "Software\Classes\Matryoshka.Prezentacii"
    System::Call 'shell32::SHChangeNotify(i 0x08000000, i 0, p 0, p 0)'
[% endblock uninstall_shortcuts %]
