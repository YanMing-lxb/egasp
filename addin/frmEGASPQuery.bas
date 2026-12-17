Option Explicit

' Code-behind for frmEGASPQuery, the visual formula builder.
' The source is deliberately pure ASCII: every localized caption is built
' with ChrW$ at run time, so CP936 and CP1252 hosts show the same text.

Private Const PROP_COUNT As Long = 10
Private Const GROUP_ALL As String = "#all"
Private Const GROUP_THERMAL As String = "#thermal"
Private Const GROUP_PHASE As String = "#phase"
Private Const GROUP_SINGLE As String = "#single"
Private Const CUSTOM_PREFIX As String = "u:"

Private mChinese As Boolean
Private mLoading As Boolean
Private mSyncingGroup As Boolean
Private mPendingPick As String
Private mCloseRequested As Boolean
Private mHomeSheet As Worksheet
Private mCodes(0 To 9) As String
Private mZh(0 To 9) As String
Private mEn(0 To 9) As String
Private mUnits(0 To 9) As String
Private mGroupKeys() As String
Private mCustomNames() As String
Private mCustomCodes() As String
Private mCustomCount As Long
Private mCurrentGroupKey As String
Private mBatchWritten As Long
Private mBatchSkipped As Long
Private mBatchFailed As Long
Private mLogoState As String
Private mLogoPath As String
Private mLogoErrorNumber As Long
Private mLogoErrorDescription As String
Private mInitError As String
Private mThemeError As String
Private mThemeStage As String
Private mUnitSystem As String
Private mResizableApplied As Boolean
Private mSizeRestored As Boolean
Private mResizing As Boolean
Private mRestoreWidth As Single
Private mRestoreHeight As Single
Private mSizeCacheLoaded As Boolean
Private mSavedWidth As Long
Private mSavedHeight As Long
Private mPropCards(0 To 9) As Object
Private mPropChecks(0 To 9) As Object
Private mPropNames(0 To 9) As Object
Private mPropCodeLabels(0 To 9) As Object
Private mRefsBound As Boolean
Private mCardState(0 To 9) As Long
Private mNeedPreview As Boolean
Private mOpenFresh As Boolean
Private mLastInputExpanded As Long
Private mLastLayoutWidth As Single
Private mLastLayoutHeight As Single
Private mLastLayoutLogo As String
Private mFormHwnd As LongPtr
Private mRedrawDepth As Long

Private Const MIN_FORM_WIDTH As Single = 480
Private Const MIN_FORM_HEIGHT As Single = 520
Private Const UI_SECTION As String = "QueryUI"
Private Const WM_SETREDRAW As Long = &HB

Private Const GWL_STYLE As Long = -16
Private Const WS_THICKFRAME As Long = &H40000
Private Const WS_MAXIMIZEBOX As Long = &H10000
Private Const WS_MINIMIZEBOX As Long = &H20000
Private Const SWP_NOSIZE As Long = &H1
Private Const SWP_NOMOVE As Long = &H2
Private Const SWP_NOZORDER As Long = &H4
Private Const SWP_FRAMECHANGED As Long = &H20

Private Declare PtrSafe Function GetActiveWindow Lib "user32" () As LongPtr
Private Declare PtrSafe Function FindWindowW Lib "user32" (ByVal lpClassName As LongPtr, ByVal lpWindowName As LongPtr) As LongPtr
Private Declare PtrSafe Function GetWindowLongPtrW Lib "user32" (ByVal hWnd As LongPtr, ByVal nIndex As Long) As LongPtr
Private Declare PtrSafe Function SetWindowLongPtrW Lib "user32" (ByVal hWnd As LongPtr, ByVal nIndex As Long, ByVal dwNewLong As LongPtr) As LongPtr
Private Declare PtrSafe Function SetWindowPos Lib "user32" (ByVal hWnd As LongPtr, ByVal hWndInsertAfter As LongPtr, ByVal x As Long, ByVal y As Long, ByVal cx As Long, ByVal cy As Long, ByVal uFlags As Long) As Long
Private Declare PtrSafe Function DrawMenuBar Lib "user32" (ByVal hWnd As LongPtr) As Long
Private Declare PtrSafe Function SendMessageW Lib "user32" (ByVal hWnd As LongPtr, ByVal msg As Long, ByVal wParam As LongPtr, ByVal lParam As LongPtr) As LongPtr

Private Function W(ByVal code As Long) As String
    W = ChrW$(code)
End Function

Private Function DetectChinese() As Boolean
    Dim languageId As Long
    On Error Resume Next
    languageId = Application.LanguageSettings.LanguageID(2)
    On Error GoTo 0
    If languageId = 0 Then
        DetectChinese = True
        Exit Function
    End If
    Select Case languageId
        Case 2052, 1028, 3076, 4100
            DetectChinese = True
    End Select
End Function

Private Function L(ByVal key As String) As String
    If mChinese Then
        L = Zh(key)
    Else
        L = En(key)
    End If
End Function

Private Function Zh(ByVal key As String) As String
    Select Case key
        Case "unit_system"
            Zh = W(&H5355) & W(&H4F4D) & W(&H5236)
        Case "sys_si"
            Zh = "SI (" & W(&HB0) & "C)"
        Case "sys_sik"
            Zh = "SI (K)"
        Case "sys_starccm"
            Zh = "STAR-CCM+ (" & W(&H9ED8) & W(&H8BA4) & ")"
        Case "sys_eng"
            Zh = W(&H5DE5) & W(&H7A0B) & W(&H5E38) & W(&H7528) & " (kJ, mPa" & W(&HB7) & "s)"
        Case "sys_ip"
            Zh = W(&H82F1) & W(&H5236) & " (IP)"
        Case "title"
            Zh = "EGASP " & W(&H7269) & W(&H6027) & W(&H67E5) & W(&H8BE2)
        Case "solution"
            Zh = W(&H4E59) & W(&H4E8C) & W(&H9187) & W(&H6C34) & W(&H6EB6) & W(&H6DB2)
        Case "group_card"
            Zh = W(&H7269) & W(&H6027) & W(&H4E0E) & W(&H5206) & W(&H7EC4)
        Case "input_card"
            Zh = W(&H5DE5) & W(&H51B5) & W(&H4E0E) & W(&H5199) & W(&H5165) & W(&H4F4D) & W(&H7F6E)
        Case "preview_card"
            Zh = W(&H5B9E) & W(&H65F6) & W(&H9884) & W(&H89C8)
        Case "formula_title"
            Zh = W(&H5199) & W(&H5165) & W(&H516C) & W(&H5F0F)
        Case "formula_title_batch"
            Zh = W(&H5B9E) & W(&H65F6) & W(&H7ED3) & W(&H679C) & W(&H4E0E) & W(&H516C) & W(&H5F0F)
        Case "batch_value"
            Zh = W(&H6570) & W(&H503C)
        Case "batch_adjust_hint"
            Zh = W(&H9009) & W(&H62E9) & W(&H81F3) & W(&H5C11) & " 2 " & W(&H9879) & W(&H540E) & W(&H53EF) & W(&H8C03) & W(&H6574)
        Case "basis_vf"
            Zh = "vf " & W(&H00B7) & " " & W(&H4F53) & W(&H79EF) & W(&H5206) & W(&H6570)
        Case "basis_mf"
            Zh = "mf " & W(&H00B7) & " " & W(&H8D28) & W(&H91CF) & W(&H5206) & W(&H6570)
        Case "dimensionless"
            Zh = W(&H65E0) & W(&H91CF) & W(&H7EB2)
        Case "selected_items"
            Zh = W(&H5DF2) & W(&H9009) & " %1 " & W(&H9879)
        Case "group"
            Zh = W(&H7269) & W(&H6027) & W(&H7EC4)
        Case "save_group"
            Zh = W(&H4FDD) & W(&H5B58) & W(&H4E3A) & W(&H7EC4)
        Case "delete_group"
            Zh = W(&H5220) & W(&H9664) & W(&H7EC4)
        Case "select_all"
            Zh = W(&H5168) & W(&H9009)
        Case "reset"
            Zh = W(&H91CD) & W(&H7F6E)
        Case "layout"
            Zh = W(&H6279) & W(&H91CF) & W(&H6392) & W(&H5217)
        Case "layout_vertical"
            Zh = W(&H7EB5) & W(&H5411) & W(&HFF08) & W(&H6309) & W(&H884C) & W(&HFF09)
        Case "layout_horizontal"
            Zh = W(&H6A2A) & W(&H5411) & W(&HFF08) & W(&H6309) & W(&H5217) & W(&HFF09)
        Case "include_header"
            Zh = W(&H9644) & W(&H5E26) & W(&H540D) & W(&H79F0) & W(&H4E0E) & W(&H5355) & W(&H4F4D)
        Case "group_all"
            Zh = W(&H5168) & W(&H90E8) & W(&H7269) & W(&H6027) & " 10 " & W(&H9879)
        Case "group_thermal"
            Zh = W(&H70ED) & W(&H7269) & W(&H6027) & " 6 " & W(&H9879)
        Case "group_phase"
            Zh = W(&H76F8) & W(&H53D8) & W(&H4E0E) & W(&H6D53) & W(&H5EA6) & " 4 " & W(&H9879)
        Case "group_single"
            Zh = W(&H5355) & W(&H7269) & W(&H6027)
        Case "group_none"
            Zh = W(&H8BF7) & W(&H81F3) & W(&H5C11) & W(&H52FE) & W(&H9009) & W(&H4E00) & W(&H9879) & W(&H7269) & W(&H6027)
        Case "group_single_mode"
            Zh = W(&H5DF2) & W(&H9009) & " %1 " & W(&H9879) & " " & W(&H00B7) & " " & W(&H5355) & W(&H7269) & W(&H6027)
        Case "group_batch_mode"
            Zh = W(&H5DF2) & W(&H9009) & " %1 " & W(&H9879) & " " & W(&H00B7) & " " & W(&H6279) & W(&H91CF) & W(&H6A21) & W(&H5F0F)
        Case "batch_name"
            Zh = W(&H7269) & W(&H6027) & W(&H540D)
        Case "batch_unit"
            Zh = W(&H5355) & W(&H4F4D)
        Case "items"
            Zh = W(&H9879)
        Case "group_name"
            Zh = W(&H7EC4) & W(&H540D)
        Case "group_name_prompt"
            Zh = W(&H8BF7) & W(&H8F93) & W(&H5165) & W(&H7EC4) & W(&H540D)
        Case "group_name_invalid"
            Zh = W(&H7EC4) & W(&H540D) & W(&H65E0) & W(&H6548) & W(&H6216) & W(&H4E0E) & W(&H5185) & W(&H7F6E) & W(&H7EC4) & W(&H91CD) & W(&H540D)
        Case "group_saved"
            Zh = W(&H7EC4) & W(&H5DF2) & W(&H4FDD) & W(&H5B58)
        Case "group_builtin_locked"
            Zh = W(&H5185) & W(&H7F6E) & W(&H7EC4) & W(&H4E0D) & W(&H53EF) & W(&H5220) & W(&H9664)
        Case "group_delete_confirm"
            Zh = W(&H786E) & W(&H5B9A) & W(&H5220) & W(&H9664) & W(&H8BE5) & W(&H7EC4) & W(&HFF1F)
        Case "group_deleted"
            Zh = W(&H7EC4) & W(&H5DF2) & W(&H5220) & W(&H9664)
        Case "group_not_custom"
            Zh = W(&H5F53) & W(&H524D) & W(&H4E0D) & W(&H662F) & W(&H81EA) & W(&H5B9A) & W(&H4E49) & W(&H7EC4)
        Case "batch_written"
            Zh = W(&H5DF2) & W(&H5199) & W(&H5165) & " %1 " & W(&H9879) & W(&HFF0C) & W(&H8DF3) & W(&H8FC7) & " %2 " & W(&H9879) & W(&HFF0C) & W(&H5F02) & W(&H5E38) & " %3 " & W(&H9879)
        Case "hint"
            Zh = W(&H52FE) & W(&H9009) & W(&H7269) & W(&H6027) & W(&H5E76) & W(&H586B) & W(&H5199) & W(&H5DE5) & W(&H51B5) & W(&HFF0C) & W(&H9884) & W(&H89C8) & W(&H4F1A) & W(&H5B9E) & W(&H65F6) & W(&H66F4) & W(&H65B0) & W(&H3002)
        Case "batch_hint"
            Zh = W(&H6279) & W(&H91CF) & W(&H6A21) & W(&H5F0F) & W(&HFF1A) & W(&H53EF) & W(&H4E00) & W(&H6B21) & W(&H9884) & W(&H89C8) & W(&H5E76) & W(&H5199) & W(&H5165) & W(&H6240) & W(&H9009) & W(&H7269) & W(&H6027) & W(&H3002)
        Case "single_hint"
            Zh = W(&H5355) & W(&H7269) & W(&H6027) & W(&H6A21) & W(&H5F0F) & W(&HFF1A) & W(&H516C) & W(&H5F0F) & W(&H4E0E) & W(&H7ED3) & W(&H679C) & W(&H5B9E) & W(&H65F6) & W(&H66F4) & W(&H65B0) & W(&H3002)
        Case "basis"
            Zh = W(&H6D53) & W(&H5EA6) & W(&H57FA) & W(&H51C6)
        Case "cellref"
            Zh = W(&H5355) & W(&H5143) & W(&H683C) & W(&H5F15) & W(&H7528)
        Case "conc"
            Zh = W(&H6D53) & W(&H5EA6) & W(&H503C)
        Case "temp"
            Zh = W(&H6E29) & W(&H5EA6)
        Case "unit"
            Zh = W(&H6E29) & W(&H5EA6) & W(&H5355) & W(&H4F4D)
        Case "absolute"
            Zh = W(&H7EDD) & W(&H5BF9) & W(&H5F15) & W(&H7528) & " $A$1"
        Case "target"
            Zh = W(&H76EE) & W(&H6807) & W(&H5355) & W(&H5143) & W(&H683C)
        Case "keepopen"
            Zh = W(&H63D2) & W(&H5165) & W(&H540E) & W(&H4FDD) & W(&H6301) & W(&H9762) & W(&H677F) & W(&H6253) & W(&H5F00)
        Case "insert"
            Zh = W(&H63D2) & W(&H5165) & W(&H516C) & W(&H5F0F)
        Case "insertvalue"
            Zh = W(&H4EC5) & W(&H63D2) & W(&H5165) & W(&H6570) & W(&H503C)
        Case "close"
            Zh = W(&H5173) & W(&H95ED)
        Case "pick"
            Zh = W(&H62FE) & W(&H53D6)
        Case "lang"
            Zh = "EN"
        Case "err_num"
            Zh = W(&H8D85) & W(&H51FA) & W(&H8303) & W(&H56F4) & " (#NUM!)"
        Case "err_value"
            Zh = W(&H8F93) & W(&H5165) & W(&H65E0) & W(&H6548) & " (#VALUE!)"
        Case "err_na"
            Zh = W(&H65E0) & W(&H53EF) & W(&H7528) & W(&H6570) & W(&H636E) & " (#N/A)"
        Case "incomplete"
            Zh = W(&H53C2) & W(&H6570) & W(&H4E0D) & W(&H5B8C) & W(&H6574) & W(&HFF0C) & W(&H65E0) & W(&H6CD5) & W(&H8BA1) & W(&H7B97) & W(&H3002)
        Case "temp_missing"
            Zh = W(&H8BE5) & W(&H7269) & W(&H6027) & W(&H9700) & W(&H8981) & W(&H6E29) & W(&H5EA6) & W(&H3002)
        Case "basis_invalid"
            Zh = W(&H6D53) & W(&H5EA6) & W(&H57FA) & W(&H51C6) & W(&H65E0) & W(&H6548) & W(&HFF0C) & W(&H8BF7) & W(&H8F93) & W(&H5165) & " vf" & W(&H3001) & "mf " & W(&H6216) & W(&H5355) & W(&H5143) & W(&H683C) & W(&H5F15) & W(&H7528) & W(&H3002)
        Case "no_value"
            Zh = W(&H5F53) & W(&H524D) & W(&H53C2) & W(&H6570) & W(&H65E0) & W(&H6CD5) & W(&H5F97) & W(&H5230) & W(&H6709) & W(&H6548) & W(&H6570) & W(&H503C) & W(&H3002)
        Case "target_invalid"
            Zh = W(&H76EE) & W(&H6807) & W(&H5355) & W(&H5143) & W(&H683C) & W(&H65E0) & W(&H6548) & W(&HFF0C) & W(&H8BF7) & W(&H8F93) & W(&H5165) & W(&H6709) & W(&H6548) & W(&H5730) & W(&H5740) & W(&H3002)
        Case "inserted"
            Zh = W(&H516C) & W(&H5F0F) & W(&H5DF2) & W(&H63D2) & W(&H5165) & W(&H3002)
        Case "value_inserted"
            Zh = W(&H6570) & W(&H503C) & W(&H5DF2) & W(&H63D2) & W(&H5165) & W(&H3002)
        Case "pick_prompt"
            Zh = W(&H8BF7) & W(&H9009) & W(&H62E9) & W(&H5355) & W(&H5143) & W(&H683C) & W(&H6216) & W(&H533A) & W(&H57DF)
        Case "rho"
            Zh = W(&H5BC6) & W(&H5EA6)
        Case "cp"
            Zh = W(&H6BD4) & W(&H70ED) & W(&H5BB9)
        Case "h"
            Zh = W(&H6BD4) & W(&H7113)
        Case "k"
            Zh = W(&H5BFC) & W(&H70ED) & W(&H7CFB) & W(&H6570)
        Case "mu"
            Zh = W(&H52A8) & W(&H529B) & W(&H7C98) & W(&H5EA6)
        Case "tf"
            Zh = W(&H51B0) & W(&H70B9)
        Case "tb"
            Zh = W(&H6CB8) & W(&H70B9)
        Case "mf"
            Zh = W(&H8D28) & W(&H91CF) & W(&H5206) & W(&H6570)
        Case "vf"
            Zh = W(&H4F53) & W(&H79EF) & W(&H5206) & W(&H6570)
        Case "s"
            Zh = W(&H71B5) & W(&H503C)
    End Select
End Function

Private Function En(ByVal key As String) As String
    Select Case key
        Case "unit_system": En = "Units"
        Case "sys_si": En = "SI (" & W(&HB0) & "C)"
        Case "sys_sik": En = "SI (K)"
        Case "sys_starccm": En = "STAR-CCM+ (Default)"
        Case "sys_eng": En = "Engineering (kJ, mPa" & W(&HB7) & "s)"
        Case "sys_ip": En = "Imperial (IP)"
        Case "title": En = "EGASP Property Query"
        Case "solution": En = "Ethylene glycol solution"
        Case "group_card": En = "Properties & groups"
        Case "input_card": En = "Conditions & target"
        Case "preview_card": En = "Live preview"
        Case "formula_title": En = "Write formula"
        Case "formula_title_batch": En = "Live results & formulas"
        Case "batch_value": En = "Value"
        Case "batch_adjust_hint": En = "Select 2 or more to adjust"
        Case "basis_vf": En = "vf " & W(&H00B7) & " Volume fraction"
        Case "basis_mf": En = "mf " & W(&H00B7) & " Mass fraction"
        Case "dimensionless": En = "unitless"
        Case "selected_items": En = "%1 selected"
        Case "group": En = "Group"
        Case "save_group": En = "Save"
        Case "delete_group": En = "Delete"
        Case "select_all": En = "All"
        Case "reset": En = "Reset"
        Case "layout": En = "Batch layout"
        Case "layout_vertical": En = "Vertical (by row)"
        Case "layout_horizontal": En = "Horizontal (by column)"
        Case "include_header": En = "Names & units"
        Case "group_all": En = "All 10"
        Case "group_thermal": En = "Thermal 6"
        Case "group_phase": En = "Phase & conc. 4"
        Case "group_single": En = "Single property"
        Case "group_none": En = "Select at least one property."
        Case "group_single_mode": En = "%1 selected " & W(&H00B7) & " single"
        Case "group_batch_mode": En = "%1 selected " & W(&H00B7) & " batch"
        Case "batch_name": En = "Property"
        Case "batch_unit": En = "Unit"
        Case "items": En = "items"
        Case "group_name": En = "Group name"
        Case "group_name_prompt": En = "Enter a group name"
        Case "group_name_invalid": En = "Invalid name or clashes with a built-in group."
        Case "group_saved": En = "Group saved."
        Case "group_builtin_locked": En = "Built-in groups cannot be deleted."
        Case "group_delete_confirm": En = "Delete this group?"
        Case "group_deleted": En = "Group deleted."
        Case "group_not_custom": En = "The current group is not a custom group."
        Case "batch_written": En = "Wrote %1, skipped %2, errors %3."
        Case "hint": En = "Tick properties and fill in the conditions; the preview updates live."
        Case "batch_hint": En = "Batch mode: preview and write all selected properties at once."
        Case "single_hint": En = "Single-property mode: formula and result update live."
        Case "basis": En = "Basis"
        Case "cellref": En = "Cell ref"
        Case "conc": En = "Conc."
        Case "temp": En = "Temp."
        Case "unit": En = "Unit"
        Case "absolute": En = "Absolute $A$1"
        Case "target": En = "Target"
        Case "keepopen": En = "Keep open"
        Case "insert": En = "Insert formula"
        Case "insertvalue": En = "Insert values"
        Case "close": En = "Close"
        Case "pick": En = "Pick"
        Case "lang": En = W(&H4E2D) & W(&H6587)
        Case "err_num": En = "Out of range (#NUM!)"
        Case "err_value": En = "Invalid input (#VALUE!)"
        Case "err_na": En = "No data (#N/A)"
        Case "incomplete": En = "Inputs incomplete; cannot calculate."
        Case "temp_missing": En = "This property needs a temperature."
        Case "basis_invalid": En = "Basis must be vf, mf, or a valid cell reference."
        Case "no_value": En = "No valid numeric result for these inputs."
        Case "target_invalid": En = "Invalid target cell address."
        Case "inserted": En = "Inserted."
        Case "value_inserted": En = "Value inserted."
        Case "pick_prompt": En = "Select a cell or range"
        Case "rho": En = "Density"
        Case "cp": En = "Specific heat"
        Case "h": En = "Enthalpy"
        Case "k": En = "Thermal cond."
        Case "mu": En = "Viscosity"
        Case "tf": En = "Freezing point"
        Case "tb": En = "Boiling point"
        Case "mf": En = "Mass fraction"
        Case "vf": En = "Volume fraction"
        Case "s": En = "Entropy"
    End Select
End Function

Private Sub InitProperties()
    ' 2 columns x 5 rows: each row pairs semantically related properties.
    mCodes(0) = "rho": mZh(0) = Zh("rho"): mEn(0) = En("rho"): mUnits(0) = "kg/m" & W(&HB3)
    mCodes(1) = "cp": mZh(1) = Zh("cp"): mEn(1) = En("cp"): mUnits(1) = "J/(kg" & W(&HB7) & "K)"
    mCodes(2) = "k": mZh(2) = Zh("k"): mEn(2) = En("k"): mUnits(2) = "W/(m" & W(&HB7) & "K)"
    mCodes(3) = "mu": mZh(3) = Zh("mu"): mEn(3) = En("mu"): mUnits(3) = "Pa" & W(&HB7) & "s"
    mCodes(4) = "h": mZh(4) = Zh("h"): mEn(4) = En("h"): mUnits(4) = "J/kg"
    mCodes(5) = "s": mZh(5) = Zh("s"): mEn(5) = En("s"): mUnits(5) = "J/(kg" & W(&HB7) & "K)"
    mCodes(6) = "tf": mZh(6) = Zh("tf"): mEn(6) = En("tf"): mUnits(6) = W(&HB0) & "C / K"
    mCodes(7) = "tb": mZh(7) = Zh("tb"): mEn(7) = En("tb"): mUnits(7) = W(&HB0) & "C / K"
    mCodes(8) = "vf": mZh(8) = Zh("vf"): mEn(8) = En("vf"): mUnits(8) = "-"
    mCodes(9) = "mf": mZh(9) = Zh("mf"): mEn(9) = En("mf"): mUnits(9) = "-"
End Sub

Private Function PropName(ByVal index As Long) As String
    If mChinese Then
        PropName = mZh(index)
    Else
        PropName = mEn(index)
    End If
End Function

Private Function PropLabel(ByVal index As Long) As String
    PropLabel = PropName(index) & " (" & mCodes(index) & ") " & DisplayUnit(mCodes(index))
End Function

Private Function PropCodeLabel(ByVal index As Long) As String
    Dim unitText As String
    If mCodes(index) = "mf" Or mCodes(index) = "vf" Then
        unitText = L("dimensionless")
    Else
        unitText = DisplayUnit(mCodes(index))
    End If
    PropCodeLabel = mCodes(index) & " " & W(&H00B7) & " " & unitText
End Function

Private Sub BindControlRefs()
    Dim index As Long
    For index = 0 To PROP_COUNT - 1
        Set mPropCards(index) = fraGroup.Controls("lblPropCard" & CStr(index))
        Set mPropChecks(index) = fraGroup.Controls("chkProp" & CStr(index))
        Set mPropNames(index) = fraGroup.Controls("lblPropName" & CStr(index))
        Set mPropCodeLabels(index) = fraGroup.Controls("lblPropCode" & CStr(index))
        mCardState(index) = 0
    Next index
    mRefsBound = True
End Sub

Private Function PropCard(ByVal index As Long) As Object
    If Not mRefsBound Then BindControlRefs
    Set PropCard = mPropCards(index)
End Function

Private Function PropNameLabel(ByVal index As Long) As Object
    If Not mRefsBound Then BindControlRefs
    Set PropNameLabel = mPropNames(index)
End Function

Private Function PropCodeLabelControl(ByVal index As Long) As Object
    If Not mRefsBound Then BindControlRefs
    Set PropCodeLabelControl = mPropCodeLabels(index)
End Function

Private Function UnitOf(ByVal index As Long) As String
    UnitOf = DisplayUnit(mCodes(index))
End Function

Private Function CodeIndexOf(ByVal code As String) As Long
    Dim index As Long
    CodeIndexOf = -1
    For index = 0 To PROP_COUNT - 1
        If mCodes(index) = LCase$(Trim$(code)) Then
            CodeIndexOf = index
            Exit Function
        End If
    Next index
End Function

Private Function PropCheckBox(ByVal index As Long) As Object
    If Not mRefsBound Then BindControlRefs
    Set PropCheckBox = mPropChecks(index)
End Function

Private Function IsSelected(ByVal index As Long) As Boolean
    IsSelected = (PropCheckBox(index).Value = True)
End Function

Private Function SelectedCount() As Long
    Dim index As Long
    Dim count As Long
    For index = 0 To PROP_COUNT - 1
        If IsSelected(index) Then count = count + 1
    Next index
    SelectedCount = count
End Function

Private Function FirstSelectedIndex() As Long
    Dim index As Long
    FirstSelectedIndex = -1
    For index = 0 To PROP_COUNT - 1
        If IsSelected(index) Then
            FirstSelectedIndex = index
            Exit Function
        End If
    Next index
End Function

Private Function SelectedCodesString() As String
    Dim index As Long
    Dim output As String
    For index = 0 To PROP_COUNT - 1
        If IsSelected(index) Then
            If output <> "" Then output = output & ","
            output = output & mCodes(index)
        End If
    Next index
    SelectedCodesString = output
End Function

Private Function CurrentCode() As String
    Dim index As Long
    index = FirstSelectedIndex()
    If index < 0 Then index = 0
    CurrentCode = mCodes(index)
End Function

Private Function CurrentUnit() As String
    Dim text As String
    text = UCase$(Trim$(cboUnit.Value))
    If text = "K" Then
        CurrentUnit = "K"
    ElseIf text = "F" Or text = W(&HB0) & "F" Then
        CurrentUnit = "F"
    Else
        CurrentUnit = "C"
    End If
End Function

Private Function UnitSystemCode(ByVal text As String) As String
    Select Case UCase$(Trim$(text))
        Case "SI_K": UnitSystemCode = "SI_K"
        Case "STARCCM": UnitSystemCode = "STARCCM"
        Case "ENG": UnitSystemCode = "ENG"
        Case "IP": UnitSystemCode = "IP"
        Case Else: UnitSystemCode = "SI"
    End Select
End Function

Private Function UnitSystemFromIndex(ByVal index As Long) As String
    Select Case index
        Case 1: UnitSystemFromIndex = "SI_K"
        Case 2: UnitSystemFromIndex = "STARCCM"
        Case 3: UnitSystemFromIndex = "ENG"
        Case 4: UnitSystemFromIndex = "IP"
        Case Else: UnitSystemFromIndex = "SI"
    End Select
End Function

Private Function UnitSystemIndex() As Long
    Select Case UnitSystemCode(mUnitSystem)
        Case "SI_K": UnitSystemIndex = 1
        Case "STARCCM": UnitSystemIndex = 2
        Case "ENG": UnitSystemIndex = 3
        Case "IP": UnitSystemIndex = 4
        Case Else: UnitSystemIndex = 0
    End Select
End Function

Private Function UnitSystemLabel(ByVal index As Long) As String
    Select Case index
        Case 1: UnitSystemLabel = L("sys_sik")
        Case 2: UnitSystemLabel = L("sys_starccm")
        Case 3: UnitSystemLabel = L("sys_eng")
        Case 4: UnitSystemLabel = L("sys_ip")
        Case Else: UnitSystemLabel = L("sys_si")
    End Select
End Function

Private Sub RebuildUnitSystemCombo()
    Dim index As Long
    Dim wasLoading As Boolean
    wasLoading = mLoading
    mLoading = True
    index = UnitSystemIndex()
    cboUnitSys.Clear
    cboUnitSys.AddItem UnitSystemLabel(0)
    cboUnitSys.AddItem UnitSystemLabel(1)
    cboUnitSys.AddItem UnitSystemLabel(2)
    cboUnitSys.AddItem UnitSystemLabel(3)
    cboUnitSys.AddItem UnitSystemLabel(4)
    cboUnitSys.ListIndex = index
    mLoading = wasLoading
End Sub

Private Function UnitSystemTempUnit() As String
    Select Case UnitSystemCode(mUnitSystem)
        Case "SI_K", "STARCCM": UnitSystemTempUnit = "K"
        Case "IP": UnitSystemTempUnit = "F"
        Case Else: UnitSystemTempUnit = "C"
    End Select
End Function

Private Function UnitSystemTempFixed() As Boolean
    Select Case UnitSystemCode(mUnitSystem)
        Case "SI_K", "STARCCM", "IP": UnitSystemTempFixed = True
    End Select
End Function

Private Function TempFromCelsius(ByVal value As Double, ByVal unit As String) As Double
    Select Case unit
        Case "K": TempFromCelsius = value + 273.15
        Case "F": TempFromCelsius = value * 9 / 5 + 32
        Case Else: TempFromCelsius = value
    End Select
End Function

Private Function TempToCelsius(ByVal value As Double, ByVal unit As String) As Double
    Select Case unit
        Case "K": TempToCelsius = value - 273.15
        Case "F": TempToCelsius = (value - 32) * 5 / 9
        Case Else: TempToCelsius = value
    End Select
End Function

Private Function FormatTemp(ByVal value As Double) As String
    If Abs(value - Int(value)) < 0.0000001 Then
        FormatTemp = CStr(CLng(value))
    Else
        FormatTemp = Replace(CStr(value), ",", ".")
    End If
End Function

Private Function TextNumber(ByVal text As String, ByRef value As Variant) As Boolean
    Dim normalized As String
    normalized = EGASP_NormalizeNumber(Trim$(text))
    If normalized = "" Then Exit Function
    value = Val(normalized)
    TextNumber = True
End Function

Private Sub ApplyUnitSystem(ByVal code As String, ByVal convertTemp As Boolean)
    Dim oldUnit As String
    Dim newUnit As String
    Dim number As Variant
    Dim wasLoading As Boolean
    wasLoading = mLoading
    mLoading = True
    oldUnit = CurrentUnit()
    mUnitSystem = UnitSystemCode(code)
    RebuildUnitSystemCombo
    newUnit = UnitSystemTempUnit()
    If convertTemp And TextNumber(txtTemp.Text, number) Then
        txtTemp.Text = FormatTemp(TempFromCelsius(TempToCelsius(CDbl(number), oldUnit), newUnit))
    End If
    SetUnitCombo newUnit
    mLoading = wasLoading
    BeginUiUpdate
    UpdateControls
    RefreshPreview
    EndUiUpdate
End Sub

Public Sub SetUnitSystemForTest(ByVal code As String)
    mLoading = False
    ApplyUnitSystem code, True
End Sub

Public Function UnitSystemForTest() As String
    UnitSystemForTest = UnitSystemCode(mUnitSystem) & "|" & cboUnitSys.Value & "|" & CurrentUnit() & "|" & UnitOf(0) & "|" & UnitOf(1) & "|" & UnitOf(4) & "|" & UnitOf(7) & "|" & UnitOf(9)
End Function

Private Function DisplayUnit(ByVal code As String) As String
    Select Case LCase$(code)
        Case "mf", "vf": DisplayUnit = "-"
        Case "tf", "tb"
            Select Case CurrentUnit()
                Case "K": DisplayUnit = "K"
                Case "F": DisplayUnit = W(&HB0) & "F"
                Case Else: DisplayUnit = W(&HB0) & "C"
            End Select
        Case Else
            Select Case UnitSystemCode(mUnitSystem)
                Case "ENG"
                    Select Case LCase$(code)
                        Case "cp": DisplayUnit = "kJ/(kg" & W(&HB7) & "K)"
                        Case "h": DisplayUnit = "kJ/kg"
                        Case "s": DisplayUnit = "kJ/(kg" & W(&HB7) & "K)"
                        Case "mu": DisplayUnit = "mPa" & W(&HB7) & "s"
                        Case "rho": DisplayUnit = "kg/m" & W(&HB3)
                        Case "k": DisplayUnit = "W/(m" & W(&HB7) & "K)"
                    End Select
                Case "IP"
                    Select Case LCase$(code)
                        Case "rho": DisplayUnit = "lb/ft" & W(&HB3)
                        Case "cp": DisplayUnit = "BTU/(lb" & W(&HB7) & W(&HB0) & "F)"
                        Case "s": DisplayUnit = "BTU/(lb" & W(&HB7) & W(&HB0) & "F)"
                        Case "h": DisplayUnit = "BTU/lb"
                        Case "k": DisplayUnit = "BTU/(h" & W(&HB7) & "ft" & W(&HB7) & W(&HB0) & "F)"
                        Case "mu": DisplayUnit = "cP"
                    End Select
                Case Else
                    Select Case LCase$(code)
                        Case "rho": DisplayUnit = "kg/m" & W(&HB3)
                        Case "cp": DisplayUnit = "J/(kg" & W(&HB7) & "K)"
                        Case "h": DisplayUnit = "J/kg"
                        Case "s": DisplayUnit = "J/(kg" & W(&HB7) & "K)"
                        Case "k": DisplayUnit = "W/(m" & W(&HB7) & "K)"
                        Case "mu": DisplayUnit = "Pa" & W(&HB7) & "s"
                    End Select
            End Select
    End Select
End Function

Private Function DigitsFor(ByVal code As String) As Long
    Select Case LCase$(code)
        Case "rho": DigitsFor = 2
        Case "cp"
            Select Case UnitSystemCode(mUnitSystem)
                Case "ENG": DigitsFor = 3
                Case "IP": DigitsFor = 4
                Case Else: DigitsFor = 1
            End Select
        Case "h", "s"
            Select Case UnitSystemCode(mUnitSystem)
                Case "ENG": DigitsFor = 3
                Case "IP": DigitsFor = 2
                Case Else: DigitsFor = 0
            End Select
        Case "k": DigitsFor = 4
        Case "mu"
            Select Case UnitSystemCode(mUnitSystem)
                Case "ENG", "IP": DigitsFor = 3
                Case Else: DigitsFor = 6
            End Select
        Case "tf", "tb": DigitsFor = 2
        Case Else: DigitsFor = 4
    End Select
End Function

Private Function ConvertResultFromSI(ByVal code As String, ByVal value As Double) As Double
    Select Case UnitSystemCode(mUnitSystem)
        Case "ENG"
            Select Case LCase$(code)
                Case "cp", "h", "s": ConvertResultFromSI = value / 1000
                Case "mu": ConvertResultFromSI = value * 1000
                Case Else: ConvertResultFromSI = value
            End Select
        Case "IP"
            Select Case LCase$(code)
                Case "rho": ConvertResultFromSI = value * 0.0624279606
                Case "cp": ConvertResultFromSI = value / 4186.8
                Case "s": ConvertResultFromSI = value / 4186.8
                Case "h": ConvertResultFromSI = value / 2326
                Case "k": ConvertResultFromSI = value * 0.5777893165
                Case "mu": ConvertResultFromSI = value * 1000
                Case "tf", "tb": ConvertResultFromSI = value * 9 / 5 + 32
                Case Else: ConvertResultFromSI = value
            End Select
        Case Else
            ConvertResultFromSI = value
    End Select
End Function

Private Function CurrentBasis() As String
    If chkCellBasis.Value = True Then
        CurrentBasis = Trim$(txtBasis.Text)
    Else
        CurrentBasis = BasisToken(cboBasis.Value)
    End If
End Function

Private Function NeedsTemperature(ByVal code As String) As Boolean
    Select Case code
        Case "tf", "tb", "mf", "vf"
            NeedsTemperature = False
        Case Else
            NeedsTemperature = True
    End Select
End Function

Private Function NeedsUnit(ByVal code As String) As Boolean
    Select Case code
        Case "mf", "vf"
            NeedsUnit = False
        Case Else
            NeedsUnit = True
    End Select
End Function

Private Function SelectionNeedsTemperature() As Boolean
    Dim index As Long
    For index = 0 To PROP_COUNT - 1
        If IsSelected(index) Then
            If NeedsTemperature(mCodes(index)) Then
                SelectionNeedsTemperature = True
                Exit Function
            End If
        End If
    Next index
End Function

Private Function SelectionNeedsUnit() As Boolean
    Dim index As Long
    For index = 0 To PROP_COUNT - 1
        If IsSelected(index) Then
            If NeedsUnit(mCodes(index)) Then
                SelectionNeedsUnit = True
                Exit Function
            End If
        End If
    Next index
End Function

Private Sub ApplyLanguage()
    Dim index As Long
    Me.Caption = L("title")
    lblBrand.Caption = L("solution")
    lblUnitSys.Caption = L("unit_system")
    btnLang.Caption = L("lang")
    lblGroupTitle.Caption = L("group_card")
    lblGroup.Caption = L("group")
    btnSaveGroup.Caption = L("save_group")
    btnDeleteGroup.Caption = L("delete_group")
    btnSelectAll.Caption = L("select_all")
    btnReset.Caption = L("reset")
    For index = 0 To PROP_COUNT - 1
        PropCheckBox(index).Caption = ""
        PropNameLabel(index).Caption = PropName(index)
        PropCodeLabelControl(index).Caption = PropCodeLabel(index)
    Next index
    lblInputTitle.Caption = L("input_card")
    lblBasis.Caption = L("basis")
    chkCellBasis.Caption = L("cellref")
    lblConc.Caption = L("conc")
    lblTemp.Caption = L("temp")
    chkAbsolute.Caption = L("absolute")
    lblTarget.Caption = L("target")
    lblPreviewTitle.Caption = L("preview_card")
    lblLayout.Caption = L("layout")
    chkIncludeHeader.Caption = L("include_header")
    lblBatchHint.Caption = L("batch_adjust_hint")
    chkKeepOpen.Caption = L("keepopen")
    btnInsert.Caption = L("insert")
    btnInsertValue.Caption = L("insertvalue")
    btnClose.Caption = L("close")
    btnPickBasis.Caption = L("pick")
    btnPickConc.Caption = L("pick")
    btnPickTemp.Caption = L("pick")
    btnPickTarget.Caption = L("pick")
    RebuildBasisCombo
    RebuildUnitSystemCombo
    ApplyLayoutItems
    RebuildGroupCombo
    UpdateGroupHint
End Sub

Private Sub ApplyLayoutItems()
    Dim layoutIndex As Long
    layoutIndex = cboLayout.ListIndex
    If layoutIndex < 0 Then layoutIndex = 0
    cboLayout.Clear
    cboLayout.AddItem L("layout_vertical")
    cboLayout.AddItem L("layout_horizontal")
    cboLayout.ListIndex = layoutIndex
End Sub

Private Function BasisToken(ByVal text As String) As String
    Dim token As String
    Dim spaceAt As Long
    token = Trim$(text)
    spaceAt = InStr(token, " ")
    If spaceAt > 0 Then token = Left$(token, spaceAt - 1)
    BasisToken = EGASP_CanonicalBasis(token)
End Function

Private Sub SetBasisCombo(ByVal token As String)
    Dim index As Long
    For index = 0 To cboBasis.ListCount - 1
        If BasisToken(cboBasis.List(index)) = LCase$(token) Then
            cboBasis.ListIndex = index
            Exit Sub
        End If
    Next index
    cboBasis.ListIndex = 0
End Sub

Private Sub RebuildBasisCombo()
    Dim token As String
    token = BasisToken(cboBasis.Value)
    cboBasis.Clear
    cboBasis.AddItem L("basis_vf")
    cboBasis.AddItem L("basis_mf")
    If token = "mf" Then
        cboBasis.ListIndex = 1
    Else
        cboBasis.ListIndex = 0
    End If
End Sub

Private Sub SetUnitCombo(ByVal unit As String)
    Select Case UCase$(Trim$(unit))
        Case "K": cboUnit.ListIndex = 1
        Case "F": cboUnit.ListIndex = 2
        Case Else: cboUnit.ListIndex = 0
    End Select
End Sub

Private Sub StyleCard(ByVal card As Object, ByVal backColor As Long, ByVal borderColor As Long)
    On Error Resume Next
    card.Caption = ""
    card.BackColor = backColor
    card.BorderStyle = 1
    card.BorderColor = borderColor
    card.SpecialEffect = 0
    On Error GoTo 0
End Sub

Private Sub StyleLabel(ByVal ctrl As Object, ByVal fontName As String, ByVal size As Single, ByVal bold As Boolean, ByVal color As Long)
    On Error Resume Next
    ctrl.BackStyle = 0
    ctrl.ForeColor = color
    ctrl.Font.Name = fontName
    ctrl.Font.Size = size
    ctrl.Font.Weight = IIf(bold, 700, 400)
    On Error GoTo 0
End Sub

Private Sub StyleButton(ByVal ctrl As Object, ByVal fontName As String, ByVal size As Single, ByVal bold As Boolean, ByVal backColor As Long, ByVal foreColor As Long, ByVal borderColor As Long)
    On Error Resume Next
    ctrl.BackColor = backColor
    ctrl.ForeColor = foreColor
    ctrl.Font.Name = fontName
    ctrl.Font.Size = size
    ctrl.Font.Weight = IIf(bold, 700, 400)
    If borderColor >= 0 Then
        ctrl.BorderStyle = 1
        ctrl.BorderColor = borderColor
    Else
        ctrl.BorderStyle = 0
    End If
    On Error GoTo 0
End Sub

Private Sub StyleCheck(ByVal ctrl As Object, ByVal fontName As String, ByVal size As Single)
    On Error Resume Next
    ctrl.BackStyle = 0
    ctrl.ForeColor = RGB(17, 24, 31)
    ctrl.Font.Name = fontName
    ctrl.Font.Size = size
    ctrl.Font.Weight = 400
    On Error GoTo 0
End Sub

Private Sub StyleInput(ByVal ctrl As Object, ByVal fontName As String, ByVal size As Single)
    On Error Resume Next
    ctrl.SpecialEffect = 0
    ctrl.BorderStyle = 1
    ctrl.BorderColor = RGB(200, 209, 218)
    ctrl.BackColor = vbWhite
    ctrl.ForeColor = RGB(17, 24, 31)
    ctrl.Font.Name = fontName
    ctrl.Font.Size = size
    ctrl.Font.Weight = 400
    On Error GoTo 0
End Sub

Private Sub ThemeCheck(ByVal stage As String)
    If Err.Number <> 0 Then
        If mThemeError = "" Then
            mThemeError = stage & "|" & CStr(Err.Number) & "|" & Err.Description
        End If
        Err.Clear
    End If
End Sub

Private Sub UpdatePropertyCards()
    Dim index As Long
    Dim selected As Long
    Dim card As Object
    Dim nameLabel As Object
    For index = 0 To PROP_COUNT - 1
        If IsSelected(index) Then selected = 1 Else selected = 0
        If mCardState(index) <> selected Then
            On Error Resume Next
            Set card = PropCard(index)
            Set nameLabel = mPropNames(index)
            card.BackColor = IIf(selected = 1, RGB(232, 243, 241), vbWhite)
            card.BorderColor = IIf(selected = 1, RGB(122, 181, 173), RGB(200, 209, 218))
            nameLabel.ForeColor = IIf(selected = 1, RGB(11, 59, 66), RGB(17, 24, 31))
            On Error GoTo 0
            mCardState(index) = selected
        End If
    Next index
End Sub

Private Sub ApplyFontFamily(ByVal bodyFont As String)
    Dim container As Object
    Dim ctrl As Object
    Dim kind As String
    Dim name As String
    On Error Resume Next
    For Each container In Array(Me, fraBanner, fraGroup, fraInput, fraPreview, fraFooter)
        For Each ctrl In container.Controls
            If InContainer(ctrl, container) Then
                kind = TypeName(ctrl)
                If kind = "Label" Or kind = "CommandButton" Or kind = "TextBox" Or kind = "ComboBox" Or kind = "CheckBox" Then
                    name = CStr(ctrl.Name)
                    If name <> "lblHeaderLine" And name <> "lblDivider" And name <> "lblBatchSep" Then
                        If name = "txtPreview" Then
                            ctrl.Font.Name = "Consolas"
                        Else
                            ctrl.Font.Name = bodyFont
                        End If
                    End If
                End If
            End If
        Next ctrl
    Next container
End Sub

Private Sub ApplyTheme()
    ' Static colors, borders, sizes and bold weights are baked into the form
    ' designer. Only host-language and runtime-dependent properties are
    ' touched here, avoiding a full theme rewrite on every open.
    Dim bodyFont As String
    Dim index As Long
    Dim container As Object
    Dim ctrl As Object
    Dim kind As String
    Dim name As String
    On Error Resume Next
    bodyFont = IIf(mChinese, "Microsoft YaHei UI", "Segoe UI")
    mThemeError = ""
    Me.BackColor = RGB(245, 246, 248)
    lblHeaderLine.BackStyle = 1
    lblDivider.BackStyle = 1
    lblBatchSep.BackStyle = 1
    lblBrand.TextAlign = 1
    lblGroupHint.TextAlign = 3
    lblResultValue.TextAlign = 1
    lblResultValue.ForeColor = RGB(11, 59, 66)
    lblResultUnit.TextAlign = 1
    For index = 0 To PROP_COUNT - 1
        PropCard(index).BackStyle = 1
        PropCard(index).ZOrder 1
    Next index
    For Each container In Array(Me, fraBanner, fraGroup, fraInput, fraPreview, fraFooter)
        For Each ctrl In container.Controls
            If InContainer(ctrl, container) Then
                kind = TypeName(ctrl)
                name = CStr(ctrl.Name)
                If kind = "Label" Then
                    If Not IsCardBackdrop(name) And name <> "lblHeaderLine" _
                        And name <> "lblDivider" And name <> "lblBatchSep" Then
                        ctrl.BackStyle = 0
                    End If
                ElseIf kind = "CheckBox" Then
                    ctrl.BackStyle = 0
                End If
            End If
        Next ctrl
    Next container
    ApplyFontFamily bodyFont
    UpdatePropertyCards
End Sub

Private Sub UpdateGroupHint()
    Dim count As Long
    count = SelectedCount()
    If count = 0 Then
        lblGroupHint.Caption = L("group_none")
    ElseIf count = 1 Then
        lblGroupHint.Caption = Replace(L("group_single_mode"), "%1", CStr(count))
    Else
        lblGroupHint.Caption = Replace(L("group_batch_mode"), "%1", CStr(count))
    End If
End Sub

Private Sub UpdateControls()
    Dim needTemp As Boolean
    Dim needUnit As Boolean
    Dim batch As Boolean
    Dim useCell As Boolean
    needTemp = SelectionNeedsTemperature()
    needUnit = SelectionNeedsUnit()
    batch = (SelectedCount() >= 2)
    txtTemp.Enabled = needTemp
    btnPickTemp.Enabled = needTemp
    cboUnit.Enabled = needUnit And Not UnitSystemTempFixed()
    useCell = (chkCellBasis.Value = True)
    cboBasis.Enabled = Not useCell
    txtBasis.Enabled = useCell
    btnPickBasis.Enabled = useCell
    cboLayout.Enabled = batch
    chkIncludeHeader.Enabled = batch
    LayoutInputRows
    UpdatePropertyCards
    UpdateBatchHintText
End Sub

Private Sub LayoutInputRows()
    Dim rowTop As Single
    Dim rowStep As Single
    Dim expanded As Boolean
    Dim stateValue As Long
    expanded = (chkCellBasis.Value = True)
    If expanded Then stateValue = 1 Else stateValue = 0
    If mLastInputExpanded = stateValue Then Exit Sub
    mLastInputExpanded = stateValue
    txtBasis.Visible = expanded
    btnPickBasis.Visible = expanded
    lblBasis.Left = 6
    lblBasis.Width = 46
    lblBasis.Top = 23
    lblBasis.Height = 16
    cboBasis.Top = 20
    cboBasis.Height = 20
    chkCellBasis.Top = 20
    chkCellBasis.Height = 20
    txtBasis.Top = 60
    txtBasis.Height = 20
    btnPickBasis.Top = 60
    btnPickBasis.Height = 20
    If expanded Then
        rowTop = 100
        rowStep = 40
    Else
        rowTop = 63
        rowStep = 52
    End If
    lblConc.Left = 6
    lblConc.Width = 46
    lblConc.Top = rowTop + 4
    lblConc.Height = 16
    txtConc.Top = rowTop
    txtConc.Height = 20
    btnPickConc.Top = rowTop
    btnPickConc.Height = 20
    lblTemp.Left = 6
    lblTemp.Width = 46
    lblTemp.Top = rowTop + rowStep + 4
    lblTemp.Height = 16
    txtTemp.Top = rowTop + rowStep
    txtTemp.Height = 20
    cboUnit.Top = rowTop + rowStep
    cboUnit.Height = 20
    btnPickTemp.Top = rowTop + rowStep
    btnPickTemp.Height = 20
    lblTarget.Left = 6
    lblTarget.Width = 46
    lblTarget.Top = rowTop + rowStep * 2 + 4
    lblTarget.Height = 16
    txtTarget.Top = rowTop + rowStep * 2
    txtTarget.Height = 20
    btnPickTarget.Top = rowTop + rowStep * 2
    btnPickTarget.Height = 20
    chkAbsolute.Top = rowTop + rowStep * 3
    chkAbsolute.Height = 18
End Sub

Private Sub UpdateBatchHintText()
    If SelectedCount() >= 2 Then
        lblBatchHint.Caption = L("batch_hint")
    Else
        lblBatchHint.Caption = L("batch_adjust_hint")
    End If
    lblBatchHint.ForeColor = RGB(52, 61, 71)
End Sub

Private Sub Hint(ByVal message As String, ByVal isError As Boolean)
    lblBatchHint.Caption = message
    If isError Then
        lblBatchHint.ForeColor = RGB(192, 0, 0)
    Else
        lblBatchHint.ForeColor = RGB(52, 61, 71)
    End If
End Sub

Private Function BuildFormulaFor(ByVal code As String) As String
    Dim basis As String
    basis = CurrentBasis()
    If basis = "" Then Exit Function
    If EGASP_CanonicalBasis(basis) = "" And Not EGASP_IsReference(basis) Then Exit Function
    BuildFormulaFor = EGASP_BuildFormulaWithSystem(code, basis, txtConc.Text, txtTemp.Text, CurrentUnit(), mUnitSystem)
End Function

Private Function BuildCurrentFormula() As String
    BuildCurrentFormula = BuildFormulaFor(CurrentCode())
End Function

Private Function ResolveNumber(ByVal text As String, ByRef value As Variant) As Boolean
    Dim raw As String
    Dim normalized As String
    raw = Trim$(text)
    If raw = "" Then Exit Function
    normalized = EGASP_NormalizeNumber(raw)
    If normalized <> "" Then
        ' Val always reads "." as the decimal separator, unlike CDbl.
        value = Val(normalized)
        ResolveNumber = True
        Exit Function
    End If
    If EGASP_IsReference(raw) Then
        On Error Resume Next
        value = Range(raw).Value
        If Err.Number = 0 Then
            If IsNumeric(value) Then ResolveNumber = True
        End If
        Err.Clear
        On Error GoTo 0
    End If
End Function

Private Function ResolveBasis(ByRef ok As Boolean) As String
    Dim raw As String
    Dim value As Variant
    Dim canonical As String
    ok = False
    raw = Trim$(CurrentBasis())
    canonical = EGASP_CanonicalBasis(raw)
    If canonical <> "" Then
        ok = True
        ResolveBasis = canonical
        Exit Function
    End If
    If EGASP_IsReference(raw) Then
        On Error Resume Next
        value = Range(raw).Value
        If Err.Number = 0 Then
            canonical = EGASP_CanonicalBasis(CStr(value))
            If canonical <> "" Then
                ok = True
                ResolveBasis = canonical
            End If
        End If
        Err.Clear
        On Error GoTo 0
    End If
End Function

Private Function ComputePreviewFor(ByVal code As String, ByRef state As String) As Variant
    Dim basis As String
    Dim concValue As Variant
    Dim tempValue As Variant
    Dim tempUnit As String
    Dim result As Variant
    Dim ok As Boolean
    state = "incomplete"
    basis = ResolveBasis(ok)
    If Not ok Then
        state = "basis"
        Exit Function
    End If
    If Not ResolveNumber(txtConc.Text, concValue) Then Exit Function
    tempUnit = CurrentUnit()
    If UnitSystemCode(mUnitSystem) = "IP" Or tempUnit = "F" Then tempUnit = "C"
    If NeedsTemperature(code) Then
        If Trim$(txtTemp.Text) = "" Then
            state = "temp"
            Exit Function
        End If
        If Not ResolveNumber(txtTemp.Text, tempValue) Then Exit Function
        If CurrentUnit() = "F" Then
            tempValue = TempToCelsius(CDbl(tempValue), "F")
        End If
    Else
        tempValue = Empty
    End If
    state = "ok"
    result = EGASP(code, basis, concValue, tempValue, tempUnit)
    If IsError(result) Then
        ComputePreviewFor = result
    ElseIf (code = "tf" Or code = "tb") And CurrentUnit() = "F" And UnitSystemCode(mUnitSystem) <> "IP" Then
        ComputePreviewFor = TempFromCelsius(CDbl(result), "F")
    Else
        ComputePreviewFor = ConvertResultFromSI(code, CDbl(result))
    End If
End Function

Private Function ComputePreview(ByRef state As String) As Variant
    ComputePreview = ComputePreviewFor(CurrentCode(), state)
End Function

Private Function ErrorText(ByVal value As Variant) As String
    If value = CVErr(xlErrNum) Then
        ErrorText = L("err_num")
    ElseIf value = CVErr(xlErrNA) Then
        ErrorText = L("err_na")
    Else
        ErrorText = L("err_value")
    End If
End Function

Private Function FormatNumberOnly(ByVal value As Double, ByVal code As String) As String
    Dim digits As Long
    digits = DigitsFor(code)
    If digits = 0 Then
        FormatNumberOnly = Format$(value, "0")
    Else
        FormatNumberOnly = Format$(value, "0." & String$(digits, "0"))
    End If
End Function

Private Function FormatResult(ByVal value As Double, ByVal code As String) As String
    FormatResult = FormatNumberOnly(value, code) & " " & ResultUnit(code)
End Function

Private Function ResultUnit(ByVal code As String) As String
    ResultUnit = DisplayUnit(code)
End Function

Private Sub RefreshPreview()
    If mLoading Then Exit Sub
    mNeedPreview = False
    UpdatePropertyCards
    If SelectedCount() = 0 Then
        txtPreview.Text = L("group_none")
        lblPreviewName.Caption = ""
        lblFormulaTitle.Caption = L("formula_title")
        lblResultValue.Font.Size = 9
        lblResultValue.Caption = "-"
        lblResultUnit.Caption = ""
        UpdateGroupHint
        UpdateBatchHintText
        Exit Sub
    End If
    If SelectedCount() = 1 Then
        RefreshSinglePreview
    Else
        RefreshBatchPreview
    End If
    UpdateGroupHint
    UpdateBatchHintText
End Sub

Private Sub RefreshSinglePreview()
    Dim formula As String
    Dim state As String
    Dim result As Variant
    Dim propertyIndex As Long
    formula = BuildCurrentFormula()
    txtPreview.Text = formula
    propertyIndex = CodeIndexOf(CurrentCode())
    If propertyIndex >= 0 Then
        lblPreviewName.Caption = PropName(propertyIndex)
    Else
        lblPreviewName.Caption = ""
    End If
    lblFormulaTitle.Caption = L("formula_title")
    result = ComputePreview(state)
    lblResultValue.Font.Size = 20
    lblResultUnit.Caption = ""
    Select Case state
        Case "basis"
            lblResultValue.Font.Size = 9
            lblResultValue.Caption = L("basis_invalid")
        Case "temp"
            lblResultValue.Font.Size = 9
            lblResultValue.Caption = L("temp_missing")
        Case "ok"
            If IsError(result) Then
                lblResultValue.Font.Size = 9
                lblResultValue.Caption = ErrorText(result)
            Else
                lblResultValue.Caption = FormatNumberOnly(CDbl(result), CurrentCode())
                lblResultUnit.Caption = ResultUnit(CurrentCode())
            End If
        Case Else
            lblResultValue.Font.Size = 9
            lblResultValue.Caption = L("incomplete")
    End Select
End Sub

Private Sub RefreshBatchPreview()
    Dim index As Long
    Dim lineCount As Long
    Dim lines() As String
    Dim code As String
    Dim formula As String
    Dim state As String
    Dim result As Variant
    Dim line As String
    Dim itemCount As Long
    itemCount = SelectedCount()
    ReDim lines(0 To itemCount - 1)
    lineCount = 0
    For index = 0 To PROP_COUNT - 1
        If IsSelected(index) Then
            code = mCodes(index)
            formula = BuildFormulaFor(code)
            result = ComputePreviewFor(code, state)
            line = PropName(index) & " (" & code & ")"
            Select Case state
                Case "basis"
                    line = line & ": " & L("basis_invalid")
                Case "temp"
                    line = line & ": " & L("temp_missing")
                Case "ok"
                    If IsError(result) Then
                        line = line & ": " & ErrorText(result)
                    Else
                        line = line & ": " & FormatResult(CDbl(result), code)
                    End If
                    If formula <> "" Then line = line & "    " & formula
                Case Else
                    line = line & ": " & L("incomplete")
            End Select
            lines(lineCount) = line
            lineCount = lineCount + 1
        End If
    Next index
    txtPreview.Text = Join(lines, vbCrLf)
    lblPreviewName.Caption = Replace(L("selected_items"), "%1", CStr(itemCount))
    lblFormulaTitle.Caption = L("formula_title_batch")
    lblResultValue.Font.Size = 20
    lblResultValue.Caption = CStr(itemCount)
    lblResultUnit.Caption = L("items")
End Sub

Private Sub SetAllSelected(ByVal value As Boolean)
    Dim index As Long
    For index = 0 To PROP_COUNT - 1
        PropCheckBox(index).Value = value
    Next index
End Sub

Private Sub SetSelectionCodes(ByVal codes As String)
    Dim parts() As String
    Dim index As Long
    Dim token As String
    Dim propertyIndex As Long
    SetAllSelected False
    If Trim$(codes) = "" Then Exit Sub
    parts = Split(codes, ",")
    For index = 0 To UBound(parts)
        token = Trim$(parts(index))
        If token <> "" Then
            If IsNumeric(token) Then
                propertyIndex = CLng(token)
                If propertyIndex >= 0 And propertyIndex <= PROP_COUNT - 1 Then
                    PropCheckBox(propertyIndex).Value = True
                End If
            Else
                propertyIndex = CodeIndexOf(token)
                If propertyIndex >= 0 Then PropCheckBox(propertyIndex).Value = True
            End If
        End If
    Next index
End Sub

Private Function MatchSelectionKey() As String
    Dim codes As String
    Dim index As Long
    codes = SelectedCodesString()
    If codes = "rho,cp,k,mu,h,s,tf,tb,vf,mf" Then
        MatchSelectionKey = GROUP_ALL
        Exit Function
    End If
    If codes = "rho,cp,k,mu,h,s" Then
        MatchSelectionKey = GROUP_THERMAL
        Exit Function
    End If
    If codes = "tf,tb,vf,mf" Then
        MatchSelectionKey = GROUP_PHASE
        Exit Function
    End If
    For index = 0 To mCustomCount - 1
        If mCustomCodes(index) = codes Then
            MatchSelectionKey = CUSTOM_PREFIX & mCustomNames(index)
            Exit Function
        End If
    Next index
End Function

Private Function GroupKeyIndex(ByVal key As String) As Long
    Dim index As Long
    GroupKeyIndex = -1
    For index = 0 To UBound(mGroupKeys)
        If StrComp(mGroupKeys(index), key, vbBinaryCompare) = 0 Then
            GroupKeyIndex = index
            Exit Function
        End If
    Next index
End Function

Private Sub RebuildGroupCombo()
    Dim index As Long
    Dim key As String
    Dim found As Long
    key = mCurrentGroupKey
    mSyncingGroup = True
    cboGroup.Clear
    ReDim mGroupKeys(0 To 3 + mCustomCount)
    mGroupKeys(0) = GROUP_SINGLE
    cboGroup.AddItem L("group_single")
    mGroupKeys(1) = GROUP_THERMAL
    cboGroup.AddItem L("group_thermal")
    mGroupKeys(2) = GROUP_PHASE
    cboGroup.AddItem L("group_phase")
    mGroupKeys(3) = GROUP_ALL
    cboGroup.AddItem L("group_all")
    For index = 0 To mCustomCount - 1
        mGroupKeys(4 + index) = CUSTOM_PREFIX & mCustomNames(index)
        cboGroup.AddItem mCustomNames(index)
    Next index
    found = GroupKeyIndex(key)
    If found >= 0 Then
        cboGroup.ListIndex = found
    Else
        cboGroup.ListIndex = -1
    End If
    mSyncingGroup = False
End Sub

Private Sub SyncGroupSelection()
    Dim count As Long
    Dim key As String
    Dim found As Long
    count = SelectedCount()
    If count = 0 Then
        key = ""
    ElseIf count = 1 Then
        key = GROUP_SINGLE
    Else
        key = MatchSelectionKey()
    End If
    mCurrentGroupKey = key
    mSyncingGroup = True
    If key = "" Then
        cboGroup.ListIndex = -1
    Else
        found = GroupKeyIndex(key)
        If found >= 0 Then
            cboGroup.ListIndex = found
        Else
            cboGroup.ListIndex = -1
        End If
    End If
    mSyncingGroup = False
    UpdateGroupHint
End Sub

Private Sub ApplyGroup(ByVal key As String)
    Dim onlyIndex As Long
    Dim customIndex As Long
    Dim found As Long
    If key = "" Then Exit Sub
    BeginUiUpdate
    mSyncingGroup = True
    Select Case key
        Case GROUP_ALL
            SetAllSelected True
        Case GROUP_THERMAL
            SetSelectionCodes "rho,cp,k,mu,h,s"
        Case GROUP_PHASE
            SetSelectionCodes "tf,tb,vf,mf"
        Case GROUP_SINGLE
            If SelectedCount() <> 1 Then
                onlyIndex = FirstSelectedIndex()
                If onlyIndex < 0 Then onlyIndex = 0
                SetSelectionCodes mCodes(onlyIndex)
            End If
        Case Else
            customIndex = FindCustomGroup(Mid$(key, 3))
            If customIndex >= 0 Then SetSelectionCodes mCustomCodes(customIndex)
    End Select
    mCurrentGroupKey = key
    found = GroupKeyIndex(key)
    If found >= 0 Then cboGroup.ListIndex = found
    mSyncingGroup = False
    UpdateControls
    RefreshPreview
    EndUiUpdate
End Sub

Private Function EncodeText(ByVal text As String) As String
    Dim index As Long
    Dim code As Long
    Dim output As String
    For index = 1 To Len(text)
        code = AscW(Mid$(text, index, 1)) And &HFFFF&
        output = output & Right$("0000" & Hex$(code), 4)
    Next index
    EncodeText = output
End Function

Private Function DecodeText(ByVal text As String) As String
    Dim index As Long
    Dim code As Long
    Dim output As String
    If Len(text) = 0 Then Exit Function
    If Len(text) Mod 4 <> 0 Then Exit Function
    On Error GoTo Failed
    For index = 1 To Len(text) Step 4
        code = CLng("&H" & Mid$(text, index, 4))
        output = output & ChrW$(code)
    Next index
    DecodeText = output
    Exit Function
Failed:
    DecodeText = ""
End Function

Private Function FindCustomGroup(ByVal groupName As String) As Long
    Dim index As Long
    FindCustomGroup = -1
    For index = 0 To mCustomCount - 1
        If StrComp(mCustomNames(index), Trim$(groupName), vbTextCompare) = 0 Then
            FindCustomGroup = index
            Exit Function
        End If
    Next index
End Function

Private Function IsBuiltinLabel(ByVal groupName As String) As Boolean
    If StrComp(groupName, Zh("group_all"), vbTextCompare) = 0 Then IsBuiltinLabel = True
    If StrComp(groupName, En("group_all"), vbTextCompare) = 0 Then IsBuiltinLabel = True
    If StrComp(groupName, Zh("group_thermal"), vbTextCompare) = 0 Then IsBuiltinLabel = True
    If StrComp(groupName, En("group_thermal"), vbTextCompare) = 0 Then IsBuiltinLabel = True
    If StrComp(groupName, Zh("group_phase"), vbTextCompare) = 0 Then IsBuiltinLabel = True
    If StrComp(groupName, En("group_phase"), vbTextCompare) = 0 Then IsBuiltinLabel = True
    If StrComp(groupName, Zh("group_single"), vbTextCompare) = 0 Then IsBuiltinLabel = True
    If StrComp(groupName, En("group_single"), vbTextCompare) = 0 Then IsBuiltinLabel = True
End Function

Private Sub LoadCustomGroups()
    Dim total As Long
    Dim index As Long
    Dim groupName As String
    Dim codes As String
    Dim blob As String
    Dim body As String
    Dim entries() As String
    Dim entry As String
    Dim splitAt As Long
    mCustomCount = 0
    ReDim mCustomNames(0 To 0)
    ReDim mCustomCodes(0 To 0)
    On Error Resume Next
    blob = GetSetting("EGASP", "QueryGroups", "blob", "")
    If Left$(blob, 2) = "1|" Then
        body = Mid$(blob, 3)
        If Len(body) > 0 Then
            entries = Split(body, ";")
            For index = 0 To UBound(entries)
                If mCustomCount >= 64 Then Exit For
                entry = entries(index)
                splitAt = InStr(entry, "=")
                If splitAt > 1 Then
                    groupName = DecodeText(Left$(entry, splitAt - 1))
                    codes = Mid$(entry, splitAt + 1)
                    If groupName <> "" And codes <> "" Then
                        ReDim Preserve mCustomNames(0 To mCustomCount)
                        ReDim Preserve mCustomCodes(0 To mCustomCount)
                        mCustomNames(mCustomCount) = groupName
                        mCustomCodes(mCustomCount) = codes
                        mCustomCount = mCustomCount + 1
                    End If
                End If
            Next index
        End If
    Else
        ' Legacy layout fallback: read per-index keys once and migrate on next save.
        total = CLng(Val(GetSetting("EGASP", "QueryGroups", "count", "0")))
        If total < 0 Then total = 0
        If total > 64 Then total = 64
        For index = 0 To total - 1
            groupName = DecodeText(GetSetting("EGASP", "QueryGroups", "name" & CStr(index), ""))
            codes = GetSetting("EGASP", "QueryGroups", "codes" & CStr(index), "")
            If groupName <> "" And codes <> "" Then
                ReDim Preserve mCustomNames(0 To mCustomCount)
                ReDim Preserve mCustomCodes(0 To mCustomCount)
                mCustomNames(mCustomCount) = groupName
                mCustomCodes(mCustomCount) = codes
                mCustomCount = mCustomCount + 1
            End If
        Next index
    End If
    On Error GoTo 0
End Sub

Private Sub PersistCustomGroups()
    Dim index As Long
    Dim blob As String
    On Error Resume Next
    blob = "1|"
    For index = 0 To mCustomCount - 1
        If index > 0 Then blob = blob & ";"
        blob = blob & EncodeText(mCustomNames(index)) & "=" & mCustomCodes(index)
    Next index
    SaveSetting "EGASP", "QueryGroups", "blob", blob
    On Error GoTo 0
End Sub

Private Function SaveCurrentGroup(ByVal groupName As String) As Boolean
    Dim name As String
    Dim codes As String
    Dim index As Long
    name = Trim$(groupName)
    If name = "" Then Exit Function
    If Len(name) > 40 Then Exit Function
    If Left$(name, 1) = "#" Then Exit Function
    If IsBuiltinLabel(name) Then Exit Function
    If SelectedCount() = 0 Then Exit Function
    codes = SelectedCodesString()
    index = FindCustomGroup(name)
    If index < 0 Then
        index = mCustomCount
        ReDim Preserve mCustomNames(0 To index)
        ReDim Preserve mCustomCodes(0 To index)
        mCustomNames(index) = name
        mCustomCount = mCustomCount + 1
    Else
        mCustomNames(index) = name
    End If
    mCustomCodes(index) = codes
    PersistCustomGroups
    mCurrentGroupKey = CUSTOM_PREFIX & mCustomNames(index)
    RebuildGroupCombo
    SaveCurrentGroup = True
End Function

Private Function DeleteGroupByName(ByVal groupName As String) As Boolean
    Dim index As Long
    Dim shift As Long
    index = FindCustomGroup(groupName)
    If index < 0 Then Exit Function
    For shift = index To mCustomCount - 2
        mCustomNames(shift) = mCustomNames(shift + 1)
        mCustomCodes(shift) = mCustomCodes(shift + 1)
    Next shift
    mCustomCount = mCustomCount - 1
    If mCustomCount = 0 Then
        ReDim mCustomNames(0 To 0)
        ReDim mCustomCodes(0 To 0)
    Else
        ReDim Preserve mCustomNames(0 To mCustomCount - 1)
        ReDim Preserve mCustomCodes(0 To mCustomCount - 1)
    End If
    PersistCustomGroups
    If StrComp(mCurrentGroupKey, CUSTOM_PREFIX & groupName, vbTextCompare) = 0 Then
        mCurrentGroupKey = ""
    End If
    RebuildGroupCombo
    DeleteGroupByName = True
End Function

Private Sub LoadFromActiveCell()
    Dim formula As String
    Dim hOut As String
    Dim basis As String
    Dim conc As String
    Dim temp As String
    Dim unit As String
    Dim unitSystem As String
    Dim basisCode As String
    Dim index As Long
    Dim wasLoading As Boolean
    On Error Resume Next
    formula = ActiveCell.Formula
    On Error GoTo 0
    If formula = "" Then Exit Sub
    If Not EGASP_ParseFormula(formula, hOut, basis, conc, temp, unit, unitSystem) Then Exit Sub
    wasLoading = mLoading
    mLoading = True
    If unitSystem <> "" Then
        mUnitSystem = UnitSystemCode(unitSystem)
        RebuildUnitSystemCombo
        If UnitSystemCode(mUnitSystem) = "IP" Then unit = "F"
    End If
    For index = 0 To PROP_COUNT - 1
        PropCheckBox(index).Value = (mCodes(index) = LCase$(hOut))
    Next index
    basisCode = EGASP_CanonicalBasis(basis)
    If basisCode <> "" Then
        chkCellBasis.Value = False
        SetBasisCombo basisCode
        txtBasis.Text = ""
    Else
        chkCellBasis.Value = True
        txtBasis.Text = basis
    End If
    txtConc.Text = conc
    txtTemp.Text = temp
    SetUnitCombo unit
    mLoading = wasLoading
End Sub

Private Function ApplyLogo(ByVal path As String) As String
    Dim hasPicture As Boolean
    mLogoPath = path
    mLogoErrorNumber = 0
    mLogoErrorDescription = ""
    hasPicture = False
    On Error Resume Next
    If Not imgLogo.Picture Is Nothing Then
        hasPicture = (imgLogo.Picture.Handle <> 0)
    End If
    If Err.Number <> 0 Then
        Err.Clear
        hasPicture = False
    End If
    On Error GoTo 0
    If hasPicture Then
        ' The build embeds the BMP in the form stream, so the .xlam is self-contained.
        mLogoState = "embedded"
        mLogoPath = "(embedded)"
        mLogoErrorNumber = 0
        mLogoErrorDescription = ""
        imgLogo.Visible = True
        lblBrand.Left = 50
        ApplyLogo = mLogoState
        Exit Function
    End If
    On Error Resume Next
    Err.Clear
    If path = "" Then
        mLogoErrorNumber = 53
        mLogoErrorDescription = "Logo path is empty"
    ElseIf Len(Dir$(path)) = 0 Then
        mLogoErrorNumber = 53
        mLogoErrorDescription = "Logo file not found"
    Else
        Set imgLogo.Picture = LoadPicture(path)
        If Err.Number <> 0 Then
            mLogoErrorNumber = Err.Number
            mLogoErrorDescription = Err.Description
        End If
    End If
    Err.Clear
    On Error GoTo 0
    If mLogoErrorNumber = 0 Then
        mLogoState = "loaded"
        imgLogo.Visible = True
        lblBrand.Left = 50
    Else
        mLogoState = "fallback"
        On Error Resume Next
        Set imgLogo.Picture = Nothing
        On Error GoTo 0
        imgLogo.Visible = False
        lblBrand.Left = 10
    End If
    ApplyLogo = mLogoState
End Function

Private Function LogoHandle() As Long
    On Error Resume Next
    LogoHandle = 0
    If Not imgLogo.Picture Is Nothing Then LogoHandle = imgLogo.Picture.Handle
    On Error GoTo 0
End Function

Public Function LogoDiagForTest() As String
    LogoDiagForTest = mLogoState & "|" & mLogoPath & "|" & CStr(mLogoErrorNumber) & "|" & mLogoErrorDescription & "|" & CStr(imgLogo.Visible) & "|" & CStr(CLng(lblBrand.Left)) & "|" & CStr(LogoHandle())
End Function

Private Sub ApplyTabOrder()
    Dim index As Long
    On Error Resume Next
    fraBanner.TabIndex = 0
    fraGroup.TabIndex = 1
    fraInput.TabIndex = 2
    fraPreview.TabIndex = 3
    fraFooter.TabIndex = 4
    cboUnitSys.TabIndex = 0
    btnLang.TabIndex = 1
    cboGroup.TabIndex = 0
    btnSaveGroup.TabIndex = 1
    btnDeleteGroup.TabIndex = 2
    btnSelectAll.TabIndex = 3
    btnReset.TabIndex = 4
    For index = 0 To PROP_COUNT - 1
        PropCard(index).TabIndex = 5 + index
        PropCheckBox(index).TabIndex = 0
    Next index
    cboBasis.TabIndex = 0
    chkCellBasis.TabIndex = 1
    txtBasis.TabIndex = 2
    btnPickBasis.TabIndex = 3
    txtConc.TabIndex = 4
    btnPickConc.TabIndex = 5
    txtTemp.TabIndex = 6
    cboUnit.TabIndex = 7
    btnPickTemp.TabIndex = 8
    txtTarget.TabIndex = 9
    btnPickTarget.TabIndex = 10
    chkAbsolute.TabIndex = 11
    cboLayout.TabIndex = 0
    chkIncludeHeader.TabIndex = 1
    chkKeepOpen.TabIndex = 0
    btnClose.TabIndex = 1
    btnInsertValue.TabIndex = 2
    btnInsert.TabIndex = 3
    On Error GoTo 0
End Sub

Private Sub ApplyResizableFrame()
    Dim windowHandle As LongPtr
    Dim style As LongPtr
    If mResizableApplied Then Exit Sub
    On Error Resume Next
    windowHandle = GetActiveWindow()
    If windowHandle = 0 Then
        windowHandle = FindWindowW(StrPtr("ThunderDFrame"), StrPtr(Me.Caption))
    End If
    If windowHandle = 0 Then Exit Sub
    mFormHwnd = windowHandle
    style = GetWindowLongPtrW(windowHandle, GWL_STYLE)
    style = style Or CLngPtr(WS_THICKFRAME Or WS_MAXIMIZEBOX Or WS_MINIMIZEBOX)
    SetWindowLongPtrW windowHandle, GWL_STYLE, style
    SetWindowPos windowHandle, 0, 0, 0, 0, 0, SWP_NOMOVE Or SWP_NOSIZE Or SWP_NOZORDER Or SWP_FRAMECHANGED
    DrawMenuBar windowHandle
    If Err.Number = 0 Then mResizableApplied = True
    Err.Clear
    On Error GoTo 0
End Sub

Private Function CurrentFormWindow() As LongPtr
    On Error Resume Next
    If mFormHwnd <> 0 Then
        CurrentFormWindow = mFormHwnd
        Exit Function
    End If
    mFormHwnd = FindWindowW(StrPtr("ThunderDFrame"), StrPtr(Me.Caption))
    CurrentFormWindow = mFormHwnd
End Function

Private Sub BeginUiUpdate()
    Dim h As LongPtr
    If mRedrawDepth > 0 Then
        mRedrawDepth = mRedrawDepth + 1
        Exit Sub
    End If
    mRedrawDepth = 1
    On Error Resume Next
    h = CurrentFormWindow()
    If h <> 0 Then SendMessageW h, WM_SETREDRAW, 0, 0
End Sub

Private Sub EndUiUpdate()
    Dim h As LongPtr
    If mRedrawDepth > 1 Then
        mRedrawDepth = mRedrawDepth - 1
        Exit Sub
    End If
    If mRedrawDepth = 0 Then Exit Sub
    mRedrawDepth = 0
    On Error Resume Next
    h = CurrentFormWindow()
    If h <> 0 Then SendMessageW h, WM_SETREDRAW, 1, 0
    If Me.Visible Then Me.Repaint
End Sub

Private Sub ResetUiUpdate()
    Dim h As LongPtr
    If mRedrawDepth = 0 Then Exit Sub
    mRedrawDepth = 0
    On Error Resume Next
    h = CurrentFormWindow()
    If h <> 0 Then SendMessageW h, WM_SETREDRAW, 1, 0
End Sub

Private Function MaxWindowWidth() As Single
    Dim value As Single
    value = 0
    On Error Resume Next
    value = Application.Width - 20
    On Error GoTo 0
    If value <= MIN_FORM_WIDTH Then value = 4000
    MaxWindowWidth = value
End Function

Private Function MaxWindowHeight() As Single
    Dim value As Single
    value = 0
    On Error Resume Next
    value = Application.Height - 20
    On Error GoTo 0
    If value <= MIN_FORM_HEIGHT Then value = 3000
    MaxWindowHeight = value
End Function

Private Sub ReadWindowSize()
    If mSizeCacheLoaded Then Exit Sub
    mSizeCacheLoaded = True
    On Error Resume Next
    mRestoreWidth = Val(GetSetting("EGASP", UI_SECTION, "width_v3", "0"))
    mRestoreHeight = Val(GetSetting("EGASP", UI_SECTION, "height_v3", "0"))
    Err.Clear
    On Error GoTo 0
    mSavedWidth = CLng(mRestoreWidth)
    mSavedHeight = CLng(mRestoreHeight)
End Sub

Private Sub RestoreWindowSize()
    Dim widthValue As Single
    Dim heightValue As Single
    If mSizeRestored Then Exit Sub
    mSizeRestored = True
    widthValue = mRestoreWidth
    heightValue = mRestoreHeight
    If widthValue < MIN_FORM_WIDTH Then widthValue = MIN_FORM_WIDTH
    If heightValue < MIN_FORM_HEIGHT Then heightValue = MIN_FORM_HEIGHT
    If widthValue > MaxWindowWidth() Then widthValue = MaxWindowWidth()
    If heightValue > MaxWindowHeight() Then heightValue = MaxWindowHeight()
    On Error Resume Next
    Me.Width = widthValue
    Me.Height = heightValue
    Err.Clear
    On Error GoTo 0
End Sub

Private Sub SaveWindowSize()
    Dim widthNow As Long
    Dim heightNow As Long
    On Error Resume Next
    widthNow = CLng(Me.Width)
    heightNow = CLng(Me.Height)
    If widthNow = mSavedWidth And heightNow = mSavedHeight Then Exit Sub
    SaveSetting "EGASP", UI_SECTION, "width_v3", CStr(widthNow)
    SaveSetting "EGASP", UI_SECTION, "height_v3", CStr(heightNow)
    If Err.Number = 0 Then
        mSavedWidth = widthNow
        mSavedHeight = heightNow
        mRestoreWidth = widthNow
        mRestoreHeight = heightNow
    End If
    Err.Clear
    On Error GoTo 0
End Sub

Private Sub UserForm_Activate()
    On Error Resume Next
    ApplyResizableFrame
    RestoreWindowSize
    BeginUiUpdate
    ApplyLayout
    EndUiUpdate
    If mNeedPreview Then
        mNeedPreview = False
        If Me.Visible Then Me.Repaint
        DoEvents
        RefreshPreview
    End If
    On Error GoTo 0
End Sub

Private Sub UserForm_Resize()
    On Error Resume Next
    If mResizing Then Exit Sub
    If mLoading Then Exit Sub
    If Me.Width < MIN_FORM_WIDTH Or Me.Height < MIN_FORM_HEIGHT Then
        mResizing = True
        If Me.Width < MIN_FORM_WIDTH Then Me.Width = MIN_FORM_WIDTH
        If Me.Height < MIN_FORM_HEIGHT Then Me.Height = MIN_FORM_HEIGHT
        mResizing = False
    End If
    BeginUiUpdate
    ApplyLayout
    EndUiUpdate
    On Error GoTo 0
End Sub

Private Sub ApplyLayout()
    Dim widthValue As Single
    Dim heightValue As Single
    Dim contentWidth As Single
    Dim gap As Single
    Dim margin As Single
    Dim groupWidth As Single
    Dim inputWidth As Single
    Dim cardWidth As Single
    Dim cardGap As Single
    Dim column As Long
    Dim row As Long
    Dim previewTop As Single
    Dim footerTop As Single
    Dim footerHeight As Single
    Dim previewHeight As Single
    Dim previewWidth As Single
    Dim dividerLeft As Single
    Dim batchTop As Single
    Dim brandLeft As Single
    Dim controlLeft As Single
    Dim card As Object
    Dim cardCheck As Object
    Dim cardX As Single
    Dim cardY As Single
    widthValue = Me.InsideWidth
    heightValue = Me.InsideHeight
    If widthValue < 100 Or heightValue < 100 Then Exit Sub
    If mLastLayoutWidth = widthValue And mLastLayoutHeight = heightValue Then
        If mLastLayoutLogo = mLogoState Then
            LayoutInputRows
            Exit Sub
        End If
    End If
    mLastLayoutWidth = widthValue
    mLastLayoutHeight = heightValue
    mLastLayoutLogo = mLogoState
    margin = 4
    gap = 4
    contentWidth = widthValue - margin * 2
    groupWidth = Int((contentWidth - gap) * 0.55)
    inputWidth = contentWidth - gap - groupWidth
    previewTop = 314
    footerHeight = 44
    footerTop = heightValue - footerHeight
    previewHeight = footerTop - previewTop - 4
    If previewHeight < 78 Then previewHeight = 78
    previewWidth = contentWidth
    controlLeft = 52

    fraBanner.Left = 0
    fraBanner.Top = 0
    fraBanner.Width = widthValue
    fraBanner.Height = 44
    lblHeaderLine.Left = 0
    lblHeaderLine.Top = 43
    lblHeaderLine.Width = widthValue
    lblHeaderLine.Height = 1

    imgLogo.Left = 10
    imgLogo.Top = 3
    imgLogo.Width = 32
    imgLogo.Height = 32
    btnLang.Width = 42
    btnLang.Height = 20
    btnLang.Top = 9
    btnLang.Left = widthValue - 8 - btnLang.Width
    cboUnitSys.Width = 114
    cboUnitSys.Height = 20
    cboUnitSys.Top = 9
    cboUnitSys.Left = btnLang.Left - 8 - cboUnitSys.Width
    lblUnitSys.Width = 48
    lblUnitSys.Height = 16
    lblUnitSys.Top = 11
    lblUnitSys.Left = cboUnitSys.Left - 6 - lblUnitSys.Width
    brandLeft = 50
    If mLogoState = "fallback" Then brandLeft = 10
    lblBrand.Left = brandLeft
    lblBrand.Top = 10
    lblBrand.Width = lblUnitSys.Left - brandLeft - 8
    lblBrand.Height = 18

    fraGroup.Left = margin
    fraGroup.Top = 50
    fraGroup.Width = groupWidth
    fraGroup.Height = 260
    fraInput.Left = margin + groupWidth + gap
    fraInput.Top = 50
    fraInput.Width = inputWidth
    fraInput.Height = 260

    lblGroupTitle.Left = 6
    lblGroupTitle.Top = 4
    lblGroupTitle.Width = 100
    lblGroupTitle.Height = 14
    lblGroupHint.Width = 112
    lblGroupHint.Left = groupWidth - 8 - lblGroupHint.Width
    lblGroupHint.Top = 5
    lblGroupHint.Height = 14
    lblGroup.Left = 6
    lblGroup.Width = 28
    lblGroup.Top = 23
    lblGroup.Height = 16
    cboGroup.Left = 36
    cboGroup.Top = 20
    cboGroup.Height = 20
    btnSaveGroup.Width = 40
    btnDeleteGroup.Width = 28
    btnSelectAll.Width = 24
    btnReset.Width = 24
    btnReset.Left = groupWidth - 7 - btnReset.Width
    btnSelectAll.Left = btnReset.Left - 2 - btnSelectAll.Width
    btnDeleteGroup.Left = btnSelectAll.Left - 2 - btnDeleteGroup.Width
    btnSaveGroup.Left = btnDeleteGroup.Left - 2 - btnSaveGroup.Width
    cboGroup.Width = btnSaveGroup.Left - 3 - cboGroup.Left
    btnSaveGroup.Top = 20
    btnDeleteGroup.Top = 20
    btnSelectAll.Top = 20
    btnReset.Top = 20
    btnSaveGroup.Height = 20
    btnDeleteGroup.Height = 20
    btnSelectAll.Height = 20
    btnReset.Height = 20

    cardGap = 4
    cardWidth = Int((groupWidth - 8 - cardGap) / 2)
    For column = 0 To 1
        For row = 0 To 4
            If row * 2 + column < PROP_COUNT Then
                Set card = PropCard(row * 2 + column)
                card.Left = 4 + column * (cardWidth + cardGap)
                card.Top = 54 + row * 40
                card.Width = cardWidth
                card.Height = 32
            End If
        Next row
    Next column
    For column = 0 To PROP_COUNT - 1
        Set card = mPropCards(column)
        Set cardCheck = mPropChecks(column)
        cardX = card.Left
        cardY = card.Top
        cardCheck.Left = cardX + 3
        cardCheck.Top = cardY + 9
        cardCheck.Width = 14
        cardCheck.Height = 14
        Set card = mPropNames(column)
        card.Left = cardX + 20
        card.Top = cardY + 1
        card.Width = cardWidth - 24
        card.Height = 14
        Set card = mPropCodeLabels(column)
        card.Left = cardX + 20
        card.Top = cardY + 16
        card.Width = cardWidth - 24
        card.Height = 13
    Next column

    lblInputTitle.Left = 6
    lblInputTitle.Top = 4
    lblInputTitle.Width = 200
    lblInputTitle.Height = 14
    lblBasis.Width = 46
    lblConc.Width = 46
    lblTemp.Width = 46
    lblTarget.Width = 46

    btnPickBasis.Width = 38
    btnPickConc.Width = 38
    btnPickTemp.Width = 38
    btnPickTarget.Width = 38
    chkCellBasis.Width = 68
    chkCellBasis.Left = inputWidth - 8 - chkCellBasis.Width
    cboBasis.Left = controlLeft
    cboBasis.Width = chkCellBasis.Left - 6 - cboBasis.Left
    txtBasis.Left = controlLeft
    btnPickBasis.Left = inputWidth - 8 - btnPickBasis.Width
    txtBasis.Width = btnPickBasis.Left - 4 - txtBasis.Left
    txtConc.Left = controlLeft
    btnPickConc.Left = inputWidth - 8 - btnPickConc.Width
    txtConc.Width = btnPickConc.Left - 4 - txtConc.Left
    txtTemp.Left = controlLeft
    btnPickTemp.Left = inputWidth - 8 - btnPickTemp.Width
    cboUnit.Left = btnPickTemp.Left - 4 - cboUnit.Width
    txtTemp.Width = cboUnit.Left - 4 - txtTemp.Left
    txtTarget.Left = controlLeft
    btnPickTarget.Left = inputWidth - 8 - btnPickTarget.Width
    txtTarget.Width = btnPickTarget.Left - 4 - txtTarget.Left
    chkAbsolute.Left = controlLeft
    chkAbsolute.Width = inputWidth - controlLeft - 8

    fraPreview.Left = margin
    fraPreview.Top = previewTop
    fraPreview.Width = previewWidth
    fraPreview.Height = previewHeight
    lblBatchSep.Top = previewHeight - 32
    dividerLeft = Int(previewWidth * 0.37)
    If dividerLeft < 190 Then dividerLeft = 190
    lblPreviewTitle.Left = 8
    lblPreviewTitle.Top = 3
    lblPreviewTitle.Width = 70
    lblPreviewTitle.Height = 14
    lblPreviewName.Left = 80
    lblPreviewName.Top = 3
    lblPreviewName.Width = dividerLeft - 86
    lblPreviewName.Height = 14
    lblResultValue.Left = 8
    lblResultValue.Top = 18 + Int((lblBatchSep.Top - 4 - 18 - 28) / 2 + 0.5)
    lblResultValue.Width = 110
    lblResultValue.Height = 28
    lblResultUnit.Left = 122
    lblResultUnit.Top = lblResultValue.Top + 8
    lblResultUnit.Width = dividerLeft - 128
    lblResultUnit.Height = 16
    lblDivider.Left = dividerLeft
    lblDivider.Top = 18
    lblDivider.Width = 1
    lblDivider.Height = lblBatchSep.Top - 4 - lblDivider.Top
    lblFormulaTitle.Left = dividerLeft + 8
    lblFormulaTitle.Top = 3
    lblFormulaTitle.Width = previewWidth - lblFormulaTitle.Left - 8
    lblFormulaTitle.Height = 14
    txtPreview.Left = dividerLeft + 8
    txtPreview.Top = 18
    txtPreview.Width = previewWidth - txtPreview.Left - 8
    txtPreview.Height = lblBatchSep.Top - 4 - txtPreview.Top
    batchTop = previewHeight - 28
    lblBatchSep.Left = 8
    lblBatchSep.Width = previewWidth - 16
    lblBatchSep.Height = 1
    lblLayout.Left = 8
    lblLayout.Top = batchTop + 3
    lblLayout.Width = 50
    lblLayout.Height = 14
    cboLayout.Left = 62
    cboLayout.Top = batchTop
    cboLayout.Width = 110
    cboLayout.Height = 20
    chkIncludeHeader.Left = cboLayout.Left + cboLayout.Width + 6
    chkIncludeHeader.Top = batchTop
    chkIncludeHeader.Width = 88
    chkIncludeHeader.Height = 20
    lblBatchHint.Left = chkIncludeHeader.Left + chkIncludeHeader.Width + 8
    lblBatchHint.Top = batchTop + 3
    lblBatchHint.Width = previewWidth - lblBatchHint.Left - 8
    lblBatchHint.Height = 14

    fraFooter.Left = 0
    fraFooter.Top = footerTop
    fraFooter.Width = widthValue
    fraFooter.Height = footerHeight
    btnClose.Width = 58
    btnInsertValue.Width = 86
    btnInsert.Width = 88
    btnClose.Height = 24
    btnInsertValue.Height = 24
    btnInsert.Height = 24
    btnClose.Top = 10
    btnInsertValue.Top = 10
    btnInsert.Top = 10
    btnInsert.Left = widthValue - 8 - btnInsert.Width
    btnInsertValue.Left = btnInsert.Left - 5 - btnInsertValue.Width
    btnClose.Left = btnInsertValue.Left - 5 - btnClose.Width
    chkKeepOpen.Left = 8
    chkKeepOpen.Top = 13
    chkKeepOpen.Height = 18
    chkKeepOpen.Width = btnClose.Left - 8 - 8
    LayoutInputRows
End Sub

Private Function RectsOverlap(ByVal a As Object, ByVal b As Object) As Boolean
    If a.Width <= 1 Or a.Height <= 1 Or b.Width <= 1 Or b.Height <= 1 Then Exit Function
    RectsOverlap = (a.Left < b.Left + b.Width) And (b.Left < a.Left + a.Width) _
        And (a.Top < b.Top + b.Height) And (b.Top < a.Top + a.Height)
End Function

Private Function InContainer(ByVal ctrl As Object, ByVal parent As Object) As Boolean
    On Error Resume Next
    InContainer = (ctrl.Parent Is parent)
    Err.Clear
    On Error GoTo 0
End Function

Private Function IsCardBackdrop(ByVal controlName As String) As Boolean
    IsCardBackdrop = (Left$(controlName, 11) = "lblPropCard")
End Function

Private Function AuditContainer(ByVal parent As Object, ByVal prefix As String, ByRef checkedCount As Long) As String
    Dim index As Long
    Dim other As Long
    Dim first As Object
    Dim second As Object
    Dim issues As String
    Dim controlName As String
    Dim directCount As Long
    For index = 0 To parent.Controls.Count - 1
        Set first = parent.Controls(index)
        If InContainer(first, parent) Then
            directCount = directCount + 1
            checkedCount = checkedCount + 1
            controlName = CStr(first.Name)
            If first.Visible Then
                If first.Left < -0.5 Or first.Top < -0.5 Then
                    issues = issues & "|" & prefix & controlName & ":negative"
                End If
                If first.Left + first.Width > parent.InsideWidth + 0.5 Then
                    issues = issues & "|" & prefix & controlName & ":right"
                End If
                If first.Top + first.Height > parent.InsideHeight + 0.5 Then
                    issues = issues & "|" & prefix & controlName & ":bottom"
                End If
            End If
            If first.Visible Then
                For other = index + 1 To parent.Controls.Count - 1
                    Set second = parent.Controls(other)
                    If InContainer(second, parent) And second.Visible Then
                        If controlName <> "lblHeaderLine" And CStr(second.Name) <> "lblHeaderLine" _
                            And controlName <> "lblDivider" And CStr(second.Name) <> "lblDivider" _
                            And controlName <> "lblBatchSep" And CStr(second.Name) <> "lblBatchSep" _
                            And Not IsCardBackdrop(controlName) And Not IsCardBackdrop(CStr(second.Name)) Then
                            If RectsOverlap(first, second) Then
                                issues = issues & "|" & prefix & controlName & "~" & CStr(second.Name)
                            End If
                        End If
                    End If
                Next other
            End If
        End If
    Next index
    If directCount = 0 Then issues = issues & "|" & prefix & ":empty"
    For index = 0 To parent.Controls.Count - 1
        Set first = parent.Controls(index)
        If InContainer(first, parent) And TypeName(first) = "Frame" Then
            issues = issues & AuditContainer(first, prefix & CStr(first.Name) & "/", checkedCount)
        End If
    Next index
    AuditContainer = issues
End Function

Public Function LayoutAuditForTest() As String
    Dim issues As String
    Dim checkedCount As Long
    ApplyLayout
    issues = AuditContainer(Me, "", checkedCount)
    If checkedCount < 40 Then issues = issues & "|audit:empty"
    If lblBrand.Width < 120 Then issues = issues & "|lblBrand:width"
    If chkCellBasis.Width < 68 Then issues = issues & "|chkCellBasis:width"
    If lblResultUnit.Width < 60 Then issues = issues & "|lblResultUnit:width"
    If PropCodeLabelControl(0).Width < 64 Then issues = issues & "|lblPropCode0:width"
    If issues = "" Then
        LayoutAuditForTest = "OK|" & CStr(checkedCount)
    Else
        LayoutAuditForTest = "FAIL" & issues
    End If
End Function

Public Sub SetWindowSizeForTest(ByVal widthValue As Single, ByVal heightValue As Single)
    mResizing = True
    On Error Resume Next
    Me.Width = widthValue
    Me.Height = heightValue
    Err.Clear
    On Error GoTo 0
    mResizing = False
    ApplyLayout
End Sub

Public Function WindowSizeForTest() As String
    WindowSizeForTest = CStr(CLng(Me.Width)) & "|" & CStr(CLng(Me.Height))
End Function

Public Sub SetCellBasisForTest(ByVal value As Boolean)
    mLoading = True
    chkCellBasis.Value = value
    mLoading = False
    UpdateControls
    RefreshPreview
End Sub

Public Function UnitSystemLabelsForTest() As String
    Dim index As Long
    Dim output As String
    For index = 0 To cboUnitSys.ListCount - 1
        If output <> "" Then output = output & "|"
        output = output & cboUnitSys.List(index)
    Next index
    UnitSystemLabelsForTest = output
End Function

Public Sub SaveWindowSizeForTest()
    SaveWindowSize
End Sub

Public Sub SetChineseForTest(ByVal chinese As Boolean)
    If mChinese = chinese Then Exit Sub
    mChinese = chinese
    ApplyLanguage
    ApplyTheme
    UpdateControls
    RefreshPreview
End Sub

Private Sub ConfigureRuntime()
    On Error Resume Next
    cboGroup.Style = 2
    cboBasis.Style = 2
    cboUnit.Style = 2
    cboUnitSys.Style = 2
    cboLayout.Style = 2
    txtPreview.MultiLine = True
    txtPreview.ScrollBars = 2
    txtPreview.Locked = True
    txtPreview.TabStop = False
    btnInsert.Default = True
    btnClose.Cancel = True
    chkCellBasis.WordWrap = False
    On Error GoTo 0
    ApplyTheme
    mLogoState = ApplyLogo(ThisWorkbook.Path & "\egasp-logo.bmp")
End Sub

Private Sub ResetDefaultInputs()
    On Error Resume Next
    Set mHomeSheet = ActiveSheet
    Err.Clear
    On Error GoTo 0
    cboUnit.Clear
    cboUnit.AddItem W(&HB0) & "C"
    cboUnit.AddItem "K"
    cboUnit.AddItem W(&HB0) & "F"
    cboUnit.ListIndex = 0
    chkAbsolute.Value = True
    chkCellBasis.Value = False
    chkKeepOpen.Value = False
    chkIncludeHeader.Value = True
    txtBasis.Text = ""
    txtConc.Text = "0.5"
    txtTemp.Text = "25"
    On Error Resume Next
    txtTarget.Text = ActiveCell.Address
    Err.Clear
    On Error GoTo 0
    If txtTarget.Text = "" Then txtTarget.Text = "$A$1"
    SetSelectionCodes "rho"
    mCurrentGroupKey = GROUP_SINGLE
    LoadFromActiveCell
    SyncGroupSelection
    UpdateControls
End Sub

Private Sub UserForm_Initialize()
    On Error GoTo Failed
    mLoading = True
    mPendingPick = ""
    mCloseRequested = False
    mSyncingGroup = False
    mCustomCount = 0
    mBatchWritten = 0
    mBatchSkipped = 0
    mBatchFailed = 0
    mInitError = ""
    mThemeError = ""
    mCurrentGroupKey = ""
    mResizableApplied = False
    mSizeRestored = False
    mSizeCacheLoaded = False
    mSavedWidth = -1
    mSavedHeight = -1
    mNeedPreview = False
    mOpenFresh = False
    mLastInputExpanded = -1
    mLastLayoutWidth = -1
    mLastLayoutHeight = -1
    mLastLayoutLogo = ""
    mFormHwnd = 0
    mRedrawDepth = 0
    mUnitSystem = "SI"
    mChinese = DetectChinese()
    BindControlRefs
    InitProperties
    LoadCustomGroups
    Me.Caption = L("title")
    BeginUiUpdate
    ConfigureRuntime
    ApplyLanguage
    ResetDefaultInputs
    ReadWindowSize
    RestoreWindowSize
    ApplyLayout
    EndUiUpdate
    mLoading = False
    mNeedPreview = True
    mOpenFresh = True
    Exit Sub
Failed:
    ResetUiUpdate
    mInitError = CStr(Err.Number) & "|" & Err.Description
    mOpenFresh = False
    mLoading = False
End Sub

Public Sub PrepareForOpen()
    ' Lightweight state reset when the persistent panel is opened again: skip
    ' UserForm_Initialize, theme rebuild and group list rebuild, restore the
    ' default inputs and read any formula from the active cell.
    On Error GoTo Failed
    If mOpenFresh Then
        mOpenFresh = False
        mCloseRequested = False
        mPendingPick = ""
        Exit Sub
    End If
    mLoading = True
    mPendingPick = ""
    mCloseRequested = False
    mSyncingGroup = False
    mInitError = ""
    mThemeError = ""
    mBatchWritten = 0
    mBatchSkipped = 0
    mBatchFailed = 0
    mUnitSystem = "SI"
    If mChinese <> DetectChinese() Then
        mChinese = DetectChinese()
        ApplyLanguage
        ApplyTheme
    Else
        On Error Resume Next
        cboUnitSys.ListIndex = 0
        Err.Clear
        On Error GoTo Failed
    End If
    ResetDefaultInputs
    mLoading = False
    mNeedPreview = True
    Exit Sub
Failed:
    mInitError = CStr(Err.Number) & "|" & Err.Description
    mLoading = False
End Sub

Public Function InitErrorForTest() As String
    InitErrorForTest = mInitError
End Function

Private Sub btnLang_Click()
    mChinese = Not mChinese
    BeginUiUpdate
    ApplyLanguage
    ApplyFontFamily IIf(mChinese, "Microsoft YaHei UI", "Segoe UI")
    UpdateControls
    RefreshPreview
    EndUiUpdate
End Sub

Private Sub PropertyToggled()
    Dim code As String
    If mLoading Then Exit Sub
    BeginUiUpdate
    If SelectedCount() = 1 Then
        code = CurrentCode()
        If (code = "vf" Or code = "mf") And chkCellBasis.Value <> True Then
            If BasisToken(cboBasis.Value) = code Then
                If code = "vf" Then
                    SetBasisCombo "mf"
                Else
                    SetBasisCombo "vf"
                End If
            End If
        End If
    End If
    SyncGroupSelection
    UpdateControls
    RefreshPreview
    EndUiUpdate
End Sub

Private Sub chkProp0_Click()
    PropertyToggled
End Sub

Private Sub chkProp1_Click()
    PropertyToggled
End Sub

Private Sub chkProp2_Click()
    PropertyToggled
End Sub

Private Sub chkProp3_Click()
    PropertyToggled
End Sub

Private Sub chkProp4_Click()
    PropertyToggled
End Sub

Private Sub chkProp5_Click()
    PropertyToggled
End Sub

Private Sub chkProp6_Click()
    PropertyToggled
End Sub

Private Sub chkProp7_Click()
    PropertyToggled
End Sub

Private Sub chkProp8_Click()
    PropertyToggled
End Sub

Private Sub chkProp9_Click()
    PropertyToggled
End Sub

Private Sub TogglePropertyCard(ByVal index As Long)
    If mLoading Then Exit Sub
    PropCheckBox(index).Value = Not PropCheckBox(index).Value
    PropertyToggled
End Sub

Private Sub lblPropCard0_Click()
    TogglePropertyCard 0
End Sub

Private Sub lblPropName0_Click()
    TogglePropertyCard 0
End Sub

Private Sub lblPropCode0_Click()
    TogglePropertyCard 0
End Sub

Private Sub lblPropCard1_Click()
    TogglePropertyCard 1
End Sub

Private Sub lblPropName1_Click()
    TogglePropertyCard 1
End Sub

Private Sub lblPropCode1_Click()
    TogglePropertyCard 1
End Sub

Private Sub lblPropCard2_Click()
    TogglePropertyCard 2
End Sub

Private Sub lblPropName2_Click()
    TogglePropertyCard 2
End Sub

Private Sub lblPropCode2_Click()
    TogglePropertyCard 2
End Sub

Private Sub lblPropCard3_Click()
    TogglePropertyCard 3
End Sub

Private Sub lblPropName3_Click()
    TogglePropertyCard 3
End Sub

Private Sub lblPropCode3_Click()
    TogglePropertyCard 3
End Sub

Private Sub lblPropCard4_Click()
    TogglePropertyCard 4
End Sub

Private Sub lblPropName4_Click()
    TogglePropertyCard 4
End Sub

Private Sub lblPropCode4_Click()
    TogglePropertyCard 4
End Sub

Private Sub lblPropCard5_Click()
    TogglePropertyCard 5
End Sub

Private Sub lblPropName5_Click()
    TogglePropertyCard 5
End Sub

Private Sub lblPropCode5_Click()
    TogglePropertyCard 5
End Sub

Private Sub lblPropCard6_Click()
    TogglePropertyCard 6
End Sub

Private Sub lblPropName6_Click()
    TogglePropertyCard 6
End Sub

Private Sub lblPropCode6_Click()
    TogglePropertyCard 6
End Sub

Private Sub lblPropCard7_Click()
    TogglePropertyCard 7
End Sub

Private Sub lblPropName7_Click()
    TogglePropertyCard 7
End Sub

Private Sub lblPropCode7_Click()
    TogglePropertyCard 7
End Sub

Private Sub lblPropCard8_Click()
    TogglePropertyCard 8
End Sub

Private Sub lblPropName8_Click()
    TogglePropertyCard 8
End Sub

Private Sub lblPropCode8_Click()
    TogglePropertyCard 8
End Sub

Private Sub lblPropCard9_Click()
    TogglePropertyCard 9
End Sub

Private Sub lblPropName9_Click()
    TogglePropertyCard 9
End Sub

Private Sub lblPropCode9_Click()
    TogglePropertyCard 9
End Sub

Private Sub cboGroup_Change()
    If mLoading Or mSyncingGroup Then Exit Sub
    If cboGroup.ListIndex < 0 Then Exit Sub
    ApplyGroup mGroupKeys(cboGroup.ListIndex)
End Sub

Private Sub btnSelectAll_Click()
    BeginUiUpdate
    mLoading = True
    SetAllSelected True
    mLoading = False
    SyncGroupSelection
    UpdateControls
    RefreshPreview
    EndUiUpdate
End Sub

Private Sub btnReset_Click()
    BeginUiUpdate
    mLoading = True
    SetSelectionCodes "rho"
    mLoading = False
    SyncGroupSelection
    UpdateControls
    RefreshPreview
    EndUiUpdate
End Sub

Private Sub btnSaveGroup_Click()
    Dim groupName As String
    If SelectedCount() = 0 Then
        Hint L("group_none"), True
        Exit Sub
    End If
    groupName = Trim$(InputBox(L("group_name_prompt"), L("group_name")))
    If groupName = "" Then Exit Sub
    If SaveCurrentGroup(groupName) Then
        Hint L("group_saved"), False
    Else
        Hint L("group_name_invalid"), True
    End If
End Sub

Private Sub btnDeleteGroup_Click()
    Dim groupName As String
    If mCurrentGroupKey = "" Then
        Hint L("group_not_custom"), True
        Exit Sub
    End If
    If Left$(mCurrentGroupKey, 2) <> CUSTOM_PREFIX Then
        Hint L("group_builtin_locked"), True
        Exit Sub
    End If
    groupName = Mid$(mCurrentGroupKey, 3)
    If MsgBox(L("group_delete_confirm"), vbQuestion + vbYesNo, "EGASP") <> vbYes Then Exit Sub
    If DeleteGroupByName(groupName) Then
        Hint L("group_deleted"), False
        SyncGroupSelection
    Else
        Hint L("group_not_custom"), True
    End If
End Sub

Private Sub cboUnitSys_Change()
    On Error Resume Next
    If mLoading Then Exit Sub
    ApplyUnitSystem UnitSystemFromIndex(cboUnitSys.ListIndex), True
End Sub

Private Sub cboBasis_Change()
    RefreshPreview
End Sub

Private Sub chkCellBasis_Change()
    If mLoading Then Exit Sub
    BeginUiUpdate
    UpdateControls
    RefreshPreview
    EndUiUpdate
End Sub

Private Sub txtBasis_Change()
    RefreshPreview
End Sub

Private Sub txtConc_Change()
    RefreshPreview
End Sub

Private Sub txtTemp_Change()
    RefreshPreview
End Sub

Private Sub cboUnit_Change()
    RefreshPreview
End Sub

' Pick buttons only record the field and hide the form. EGASP_OpenQueryPanel
' runs the Show -> InputBox -> Show loop, so the modal dialog is never
' re-entered from inside its own event handler.
Private Sub btnPickBasis_Click()
    mPendingPick = "basis"
    Me.Hide
End Sub

Private Sub btnPickConc_Click()
    mPendingPick = "conc"
    Me.Hide
End Sub

Private Sub btnPickTemp_Click()
    mPendingPick = "temp"
    Me.Hide
End Sub

Private Sub btnPickTarget_Click()
    mPendingPick = "target"
    Me.Hide
End Sub

Private Function ResolveTarget() As Range
    Dim address As String
    address = Trim$(txtTarget.Text)
    If address = "" Then address = "$A$1"
    On Error Resume Next
    Set ResolveTarget = Range(address)
    If ResolveTarget Is Nothing Then
        MsgBox L("target_invalid"), vbExclamation, "EGASP"
    End If
    On Error GoTo 0
End Function

Private Function InsertFormula() As Boolean
    Dim formula As String
    Dim target As Range
    If SelectedCount() = 0 Then
        Hint L("group_none"), True
        Exit Function
    End If
    formula = BuildCurrentFormula()
    If formula = "" Then
        If NeedsTemperature(CurrentCode()) And Trim$(txtTemp.Text) = "" Then
            Hint L("temp_missing"), True
        Else
            Hint L("incomplete"), True
        End If
        Exit Function
    End If
    Set target = ResolveTarget()
    If target Is Nothing Then Exit Function
    On Error GoTo Failed
    target.Formula = formula
    InsertFormula = True
    Exit Function
Failed:
    Hint L("target_invalid"), True
End Function

Private Sub CollectSelected(ByRef indices() As Long, ByRef count As Long)
    Dim index As Long
    ReDim indices(0 To PROP_COUNT - 1)
    count = 0
    For index = 0 To PROP_COUNT - 1
        If IsSelected(index) Then
            indices(count) = index
            count = count + 1
        End If
    Next index
End Sub

Private Function WriteFormulaCell(ByVal cell As Range, ByVal payload As Variant) As String
    If IsEmpty(payload) Then
        WriteFormulaCell = "skip"
        Exit Function
    End If
    On Error Resume Next
    Err.Clear
    cell.Formula = CStr(payload)
    If Err.Number <> 0 Then
        Err.Clear
        WriteFormulaCell = "fail"
    Else
        WriteFormulaCell = "ok"
    End If
    On Error GoTo 0
End Function

Private Function WriteValueCell(ByVal cell As Range, ByVal payload As Variant) As String
    If IsEmpty(payload) Then
        WriteValueCell = "skip"
        Exit Function
    End If
    On Error Resume Next
    Err.Clear
    cell.Value = payload
    If Err.Number <> 0 Then
        Err.Clear
        WriteValueCell = "fail"
    ElseIf IsError(payload) Then
        WriteValueCell = "fail"
    Else
        WriteValueCell = "ok"
    End If
    On Error GoTo 0
End Function

Private Sub CountOutcome(ByVal outcome As String, ByRef written As Long, ByRef skipped As Long, ByRef failed As Long)
    Select Case outcome
        Case "ok": written = written + 1
        Case "skip": skipped = skipped + 1
        Case "fail": failed = failed + 1
    End Select
End Sub

Private Sub WriteTextCell(ByVal cell As Range, ByVal text As String)
    On Error Resume Next
    cell.Value = text
    Err.Clear
    On Error GoTo 0
End Sub

Private Function InsertBatch(ByVal valuesOnly As Boolean) As Boolean
    Dim indices() As Long
    Dim count As Long
    Dim start As Range
    Dim vertical As Boolean
    Dim header As Boolean
    Dim index As Long
    Dim code As String
    Dim state As String
    Dim result As Variant
    Dim payload As Variant
    Dim rowIndex As Long
    Dim colIndex As Long
    Dim written As Long
    Dim skipped As Long
    Dim failed As Long
    Dim outcome As String
    written = 0
    skipped = 0
    failed = 0
    CollectSelected indices, count
    If count < 2 Then Exit Function
    Set start = ResolveTarget()
    If start Is Nothing Then Exit Function
    Set start = start.Cells(1, 1)
    vertical = (cboLayout.ListIndex <> 1)
    header = (chkIncludeHeader.Value = True)
    If header And vertical Then
        WriteTextCell start, L("batch_name")
        WriteTextCell start.Offset(0, 1), L("batch_value")
        WriteTextCell start.Offset(0, 2), L("batch_unit")
    End If
    For index = 0 To count - 1
        code = mCodes(indices(index))
        result = ComputePreviewFor(code, state)
        payload = Empty
        If valuesOnly Then
            If state = "ok" Then
                If IsError(result) Then
                    payload = result
                Else
                    payload = CDbl(result)
                End If
            End If
        Else
            payload = BuildFormulaFor(code)
            If payload = "" Then payload = Empty
        End If
        If vertical Then
            If header Then
                rowIndex = 1 + index
                colIndex = 1
                WriteTextCell start.Offset(rowIndex, 0), PropName(indices(index))
                WriteTextCell start.Offset(rowIndex, 2), ResultUnit(code)
            Else
                rowIndex = index
                colIndex = 0
            End If
            If valuesOnly Then
                outcome = WriteValueCell(start.Offset(rowIndex, colIndex), payload)
            Else
                outcome = WriteFormulaCell(start.Offset(rowIndex, colIndex), payload)
            End If
            CountOutcome outcome, written, skipped, failed
        Else
            If header Then
                WriteTextCell start.Offset(0, index), PropName(indices(index)) & " (" & ResultUnit(code) & ")"
                rowIndex = 1
            Else
                rowIndex = 0
            End If
            If valuesOnly Then
                outcome = WriteValueCell(start.Offset(rowIndex, index), payload)
            Else
                outcome = WriteFormulaCell(start.Offset(rowIndex, index), payload)
            End If
            CountOutcome outcome, written, skipped, failed
        End If
    Next index
    mBatchWritten = written
    mBatchSkipped = skipped
    mBatchFailed = failed
    InsertBatch = (written + failed > 0)
End Function

Private Function BatchResultHint() As String
    Dim text As String
    text = L("batch_written")
    text = Replace(text, "%1", CStr(mBatchWritten))
    text = Replace(text, "%2", CStr(mBatchSkipped))
    text = Replace(text, "%3", CStr(mBatchFailed))
    BatchResultHint = text
End Function

Private Function BatchFailureHint() As String
    If SelectionNeedsTemperature() And Trim$(txtTemp.Text) = "" Then
        BatchFailureHint = L("temp_missing")
    Else
        BatchFailureHint = L("no_value")
    End If
End Function

Private Sub btnInsert_Click()
    If SelectedCount() = 0 Then
        Hint L("group_none"), True
        Exit Sub
    End If
    If SelectedCount() >= 2 Then
        If InsertBatch(False) Then
            If mBatchSkipped + mBatchFailed > 0 Then
                Hint BatchResultHint(), True
            Else
                Hint L("inserted"), False
            End If
            If chkKeepOpen.Value <> True And mBatchSkipped + mBatchFailed = 0 Then RequestClose
        Else
            Hint BatchFailureHint(), True
        End If
        Exit Sub
    End If
    If InsertFormula() Then
        If chkKeepOpen.Value = True Then
            Hint L("inserted"), False
        Else
            RequestClose
        End If
    End If
End Sub

Private Sub btnInsertValue_Click()
    Dim state As String
    Dim result As Variant
    Dim target As Range
    If SelectedCount() = 0 Then
        Hint L("group_none"), True
        Exit Sub
    End If
    If SelectedCount() >= 2 Then
        If InsertBatch(True) Then
            If mBatchSkipped + mBatchFailed > 0 Then
                Hint BatchResultHint(), True
            Else
                Hint L("value_inserted"), False
            End If
            If chkKeepOpen.Value <> True And mBatchSkipped + mBatchFailed = 0 Then RequestClose
        Else
            Hint BatchFailureHint(), True
        End If
        Exit Sub
    End If
    result = ComputePreview(state)
    If state <> "ok" Then
        Hint L("no_value"), True
        Exit Sub
    End If
    If IsError(result) Then
        Hint ErrorText(result), True
        Exit Sub
    End If
    Set target = ResolveTarget()
    If target Is Nothing Then Exit Sub
    On Error GoTo Failed
    target.Value = CDbl(result)
    If chkKeepOpen.Value = True Then
        Hint L("value_inserted"), False
    Else
        RequestClose
    End If
    Exit Sub
Failed:
    Hint L("target_invalid"), True
End Sub

Private Sub btnClose_Click()
    RequestClose
End Sub

Private Sub RequestClose()
    SaveWindowSize
    mCloseRequested = True
    Me.Hide
End Sub

Private Sub UserForm_QueryClose(Cancel As Integer, CloseMode As Integer)
    If CloseMode = 0 Then
        Cancel = True
        RequestClose
    End If
End Sub

Private Sub UserForm_Terminate()
    Set mHomeSheet = Nothing
End Sub

Public Function HasPendingPick() As Boolean
    HasPendingPick = (mPendingPick <> "")
End Function

Public Function CloseRequested() As Boolean
    CloseRequested = mCloseRequested
End Function

Public Sub ExecutePendingPick()
    Dim fieldName As String
    Dim picked As Range
    fieldName = mPendingPick
    mPendingPick = ""
    On Error Resume Next
    Set picked = Application.InputBox(Prompt:=L("pick_prompt"), Title:=L("title"), Type:=8)
    On Error GoTo 0
    If picked Is Nothing Then Exit Sub
    ApplyPickedRange fieldName, picked
End Sub

Public Sub ApplyPickedRange(ByVal fieldName As String, ByVal pickedRange As Range)
    Dim reference As String
    Dim useAbsolute As Boolean
    Dim sheetName As String
    If pickedRange Is Nothing Then Exit Sub
    BeginUiUpdate
    useAbsolute = (chkAbsolute.Value = True)
    reference = pickedRange.Address(External:=False, RowAbsolute:=useAbsolute, ColumnAbsolute:=useAbsolute)
    If Not mHomeSheet Is Nothing Then
        If Not pickedRange.Worksheet Is mHomeSheet Then
            sheetName = pickedRange.Worksheet.Name
            If InStr(sheetName, " ") > 0 Or InStr(sheetName, "'") > 0 Then
                sheetName = "'" & Replace(sheetName, "'", "''") & "'"
            End If
            reference = sheetName & "!" & reference
        End If
    End If
    Select Case LCase$(fieldName)
        Case "basis"
            chkCellBasis.Value = True
            txtBasis.Text = reference
        Case "conc"
            txtConc.Text = reference
        Case "temp"
            txtTemp.Text = reference
        Case "target"
            txtTarget.Text = reference
    End Select
    If Not mHomeSheet Is Nothing Then
        On Error Resume Next
        mHomeSheet.Activate
        On Error GoTo 0
    End If
    EndUiUpdate
End Sub

Public Function InputValueForTest(ByVal fieldName As String) As String
    Select Case LCase$(fieldName)
        Case "basis": InputValueForTest = txtBasis.Text
        Case "conc": InputValueForTest = txtConc.Text
        Case "temp": InputValueForTest = txtTemp.Text
        Case "target": InputValueForTest = txtTarget.Text
    End Select
End Function

Public Sub SetAbsoluteForTest(ByVal value As Boolean)
    chkAbsolute.Value = value
End Sub

' Public hooks used by EGASP_QueryPanelSelfTest and COM automation.
Public Function InsertFormulaForTest() As Boolean
    InsertFormulaForTest = InsertFormula()
End Function

Public Function BuildFormulaFromInputs() As String
    BuildFormulaFromInputs = BuildCurrentFormula()
End Function

Public Function ResultFromInputs() As String
    ResultFromInputs = lblResultValue.Caption
End Function

Public Function ResultUnitFromInputs() As String
    ResultUnitFromInputs = lblResultUnit.Caption
End Function

Public Function SelectPropertiesForTest(ByVal codes As String) As Boolean
    mLoading = True
    SetSelectionCodes codes
    mLoading = False
    SyncGroupSelection
    UpdateControls
    RefreshPreview
    SelectPropertiesForTest = (SelectedCount() > 0)
End Function

Public Function SelectedCodesForTest() As String
    SelectedCodesForTest = SelectedCodesString()
End Function

Public Sub SetParametersForTest(ByVal basis As String, ByVal conc As String, ByVal temp As String, ByVal unit As String)
    Dim canonicalBasis As String
    mLoading = True
    canonicalBasis = EGASP_CanonicalBasis(basis)
    If canonicalBasis <> "" Then
        chkCellBasis.Value = False
        SetBasisCombo canonicalBasis
        txtBasis.Text = ""
    Else
        chkCellBasis.Value = True
        txtBasis.Text = basis
    End If
    txtConc.Text = conc
    txtTemp.Text = temp
    SetUnitCombo unit
    mLoading = False
    UpdateControls
    RefreshPreview
End Sub

Public Sub SetInputsForTest(ByVal code As String, ByVal basis As String, ByVal conc As String, ByVal temp As String, ByVal unit As String)
    mLoading = True
    If Trim$(code) <> "" Then SetSelectionCodes code
    mLoading = False
    SetParametersForTest basis, conc, temp, unit
End Sub

Public Function BatchPreviewForTest() As String
    BatchPreviewForTest = txtPreview.Text
End Function

Public Function InsertBatchForTest(ByVal valuesOnly As Boolean, ByVal vertical As Boolean, ByVal header As Boolean, ByVal target As String) As Boolean
    mLoading = True
    cboLayout.ListIndex = IIf(vertical, 0, 1)
    chkIncludeHeader.Value = header
    txtTarget.Text = target
    mLoading = False
    InsertBatchForTest = InsertBatch(valuesOnly)
End Function

Public Function BatchStatsForTest() As String
    BatchStatsForTest = CStr(mBatchWritten) & "|" & CStr(mBatchSkipped) & "|" & CStr(mBatchFailed)
End Function

Public Function SaveGroupForTest(ByVal groupName As String) As Boolean
    SaveGroupForTest = SaveCurrentGroup(groupName)
End Function

Public Function DeleteGroupForTest(ByVal groupName As String) As Boolean
    DeleteGroupForTest = DeleteGroupByName(groupName)
End Function

Public Function HasGroupForTest(ByVal groupName As String) As Boolean
    HasGroupForTest = (FindCustomGroup(groupName) >= 0)
End Function

Public Function ApplyGroupForTest(ByVal groupName As String) As Boolean
    Dim index As Long
    index = FindCustomGroup(groupName)
    If index < 0 Then Exit Function
    ApplyGroup CUSTOM_PREFIX & groupName
    ApplyGroupForTest = True
End Function

Public Function ApplyGroupKeyForTest(ByVal key As String) As Boolean
    ApplyGroup key
    ApplyGroupKeyForTest = (SelectedCount() > 0)
End Function

Public Function InputStateForTest() As String
    InputStateForTest = CStr(txtTemp.Enabled) & "|" & CStr(cboUnit.Enabled) & "|" & CStr(cboLayout.Enabled) & "|" & CStr(chkIncludeHeader.Enabled) & "|" & CStr(cboLayout.ListIndex) & "|" & CStr(chkIncludeHeader.Value)
End Function

Public Function TogglePropertyForTest(ByVal index As Long, ByVal value As Boolean) As String
    mLoading = True
    PropCheckBox(index).Value = value
    mLoading = False
    PropertyToggled
    TogglePropertyForTest = SelectedCodesForTest() & "|" & BasisToken(cboBasis.Value)
End Function

Public Function SingleSelectForTest(ByVal index As Long) As String
    mLoading = True
    SetAllSelected False
    If index >= 0 And index <= PROP_COUNT - 1 Then PropCheckBox(index).Value = True
    mLoading = False
    PropertyToggled
    SingleSelectForTest = SelectedCodesForTest() & "|" & BasisToken(cboBasis.Value)
End Function

Private Function MeasureLabelWidth(ByVal ctrl As Object) As Single
    Dim originalWidth As Single
    Dim originalHeight As Single
    Dim originalAutoSize As Boolean
    Dim originalWordWrap As Boolean
    originalWidth = ctrl.Width
    originalHeight = ctrl.Height
    originalAutoSize = ctrl.AutoSize
    originalWordWrap = ctrl.WordWrap
    ctrl.WordWrap = False
    ctrl.AutoSize = True
    MeasureLabelWidth = ctrl.Width
    ctrl.AutoSize = originalAutoSize
    ctrl.WordWrap = originalWordWrap
    ctrl.Width = originalWidth
    ctrl.Height = originalHeight
End Function

Private Function MeasureButtonWidth(ByVal ctrl As Object) As Single
    Dim originalWidth As Single
    Dim originalHeight As Single
    Dim originalAutoSize As Boolean
    Dim originalWordWrap As Boolean
    Dim hasWordWrap As Boolean
    originalWidth = ctrl.Width
    originalHeight = ctrl.Height
    originalAutoSize = ctrl.AutoSize
    On Error Resume Next
    originalWordWrap = ctrl.WordWrap
    hasWordWrap = (Err.Number = 0)
    Err.Clear
    If hasWordWrap Then ctrl.WordWrap = False
    On Error GoTo 0
    ctrl.AutoSize = True
    MeasureButtonWidth = ctrl.Width
    ctrl.AutoSize = originalAutoSize
    If hasWordWrap Then ctrl.WordWrap = originalWordWrap
    ctrl.Width = originalWidth
    ctrl.Height = originalHeight
End Function

Private Sub AuditTextFit(ByVal parent As Object, ByRef issues As String, ByRef checkedCount As Long)
    Dim index As Long
    Dim ctrl As Object
    Dim name As String
    Dim kind As String
    Dim originalWidth As Single
    Dim measured As Single
    For index = 0 To parent.Controls.Count - 1
        Set ctrl = parent.Controls(index)
        If InContainer(ctrl, parent) Then
            kind = TypeName(ctrl)
            name = CStr(ctrl.Name)
            If kind = "Frame" Then
                AuditTextFit ctrl, issues, checkedCount
            ElseIf kind = "Label" Then
                If name <> "lblHeaderLine" And name <> "lblDivider" And name <> "lblBatchSep" And Len(CStr(ctrl.Caption)) > 0 Then
                    checkedCount = checkedCount + 1
                    originalWidth = ctrl.Width
                    measured = MeasureLabelWidth(ctrl)
                    If measured > originalWidth + 0.5 Then
                        issues = issues & "|" & name & ":fit=" & CStr(CLng(measured * 10) / 10) & ">" & CStr(CLng(originalWidth * 10) / 10)
                    End If
                End If
            ElseIf kind = "CommandButton" Then
                checkedCount = checkedCount + 1
                originalWidth = ctrl.Width
                measured = MeasureButtonWidth(ctrl)
                If measured > originalWidth + 0.5 Then
                    issues = issues & "|" & name & ":fit=" & CStr(CLng(measured * 10) / 10) & ">" & CStr(CLng(originalWidth * 10) / 10)
                End If
            End If
        End If
    Next index
End Sub

Public Function TextFitForTest() As String
    Dim issues As String
    Dim checkedCount As Long
    ApplyLayout
    AuditTextFit Me, issues, checkedCount
    If checkedCount < 20 Then issues = issues & "|textfit:empty"
    If issues = "" Then
        TextFitForTest = "ALL_FIT|" & CStr(checkedCount)
    Else
        TextFitForTest = "FAIL" & issues
    End If
End Function

Public Function ColorDetailForTest() As String
    Dim output As String
    output = "lblBrand=" & CStr(lblBrand.ForeColor)
    output = output & "|lblGroupTitle=" & CStr(lblGroupTitle.ForeColor)
    output = output & "|lblUnitSys=" & CStr(lblUnitSys.ForeColor)
    output = output & "|lblGroupHint=" & CStr(lblGroupHint.ForeColor)
    output = output & "|lblGroup=" & CStr(lblGroup.ForeColor)
    output = output & "|lblLayout=" & CStr(lblLayout.ForeColor)
    output = output & "|lblResultValue=" & CStr(lblResultValue.ForeColor)
    output = output & "|lblResultUnit=" & CStr(lblResultUnit.ForeColor)
    output = output & "|lblPreviewName=" & CStr(lblPreviewName.ForeColor)
    output = output & "|lblFormulaTitle=" & CStr(lblFormulaTitle.ForeColor)
    output = output & "|lblPropName0=" & CStr(PropNameLabel(0).ForeColor)
    output = output & "|lblPropCode0=" & CStr(PropCodeLabelControl(0).ForeColor)
    output = output & "|lblBatchHint=" & CStr(lblBatchHint.ForeColor)
    output = output & "|txtConc=" & CStr(txtConc.ForeColor)
    output = output & "|cboBasis=" & CStr(cboBasis.ForeColor)
    output = output & "|chkProp0=" & CStr(PropCheckBox(0).ForeColor)
    output = output & "|btnSaveGroup=" & CStr(btnSaveGroup.ForeColor)
    output = output & "|btnLang=" & CStr(btnLang.ForeColor)
    output = output & "|btnClose=" & CStr(btnClose.ForeColor)
    output = output & "|btnInsert=" & CStr(btnInsert.ForeColor)
    output = output & "|fraGroupBorder=" & CStr(fraGroup.BorderColor)
    output = output & "|fraInputBorder=" & CStr(fraInput.BorderColor)
    output = output & "|fraPreviewBorder=" & CStr(fraPreview.BorderColor)
    output = output & "|propCardBorder=" & CStr(PropCard(1).BorderColor)
    output = output & "|selectedCardBorder=" & CStr(PropCard(0).BorderColor)
    output = output & "|txtConcBorder=" & CStr(txtConc.BorderColor)
    output = output & "|lblHeaderLineBack=" & CStr(lblHeaderLine.BackColor)
    output = output & "|lblDividerBack=" & CStr(lblDivider.BackColor)
    output = output & "|lblBatchSepBack=" & CStr(lblBatchSep.BackColor)
    ColorDetailForTest = output
End Function

Public Function ThemeForTest() As String
    ThemeForTest = CStr(Me.BackColor) & "|" & CStr(fraBanner.BackColor) & "|" & CStr(fraGroup.BackColor) & "|" & CStr(fraPreview.BackColor) & "|" & CStr(btnInsert.BackColor) & "|" & CStr(btnInsertValue.BackColor) & "|" & txtPreview.Font.Name & "|" & lblGroupTitle.Font.Name & "|" & PropCheckBox(0).Font.Name & "|" & CStr(imgLogo.BackColor) & "|" & CStr(imgLogo.Visible) & "|" & CStr(lblResultValue.Font.Size) & "|" & CStr(lblResultUnit.Font.Size) & "|" & CStr(txtPreview.Font.Size) & "|" & CStr(lblGroupTitle.Font.Size) & "|" & CStr(PropNameLabel(0).Font.Size) & "|" & CStr(PropCodeLabelControl(0).Font.Size) & "|" & CStr(lblResultValue.Font.Weight)
End Function

Private Function Geo(ByVal ctrl As Object) As String
    Geo = CStr(CLng(ctrl.Left)) & "," & CStr(CLng(ctrl.Top)) & "," & CStr(CLng(ctrl.Width)) & "," & CStr(CLng(ctrl.Height))
End Function

Public Function GeometryForTest() As String
    Dim output As String
    output = "imgLogo=" & Geo(imgLogo)
    output = output & "|lblBrand=" & Geo(lblBrand)
    output = output & "|lblUnitSys=" & Geo(lblUnitSys)
    output = output & "|cboUnitSys=" & Geo(cboUnitSys)
    output = output & "|btnLang=" & Geo(btnLang)
    output = output & "|fraBanner=" & Geo(fraBanner)
    output = output & "|lblHeaderLine=" & Geo(lblHeaderLine)
    output = output & "|fraGroup=" & Geo(fraGroup)
    output = output & "|fraInput=" & Geo(fraInput)
    output = output & "|lblGroupTitle=" & Geo(lblGroupTitle)
    output = output & "|lblGroupHint=" & Geo(lblGroupHint)
    output = output & "|lblGroup=" & Geo(lblGroup)
    output = output & "|cboGroup=" & Geo(cboGroup)
    output = output & "|btnSaveGroup=" & Geo(btnSaveGroup)
    output = output & "|btnDeleteGroup=" & Geo(btnDeleteGroup)
    output = output & "|btnSelectAll=" & Geo(btnSelectAll)
    output = output & "|btnReset=" & Geo(btnReset)
    output = output & "|lblInputTitle=" & Geo(lblInputTitle)
    output = output & "|lblBasis=" & Geo(lblBasis)
    output = output & "|cboBasis=" & Geo(cboBasis)
    output = output & "|chkCellBasis=" & Geo(chkCellBasis)
    output = output & "|txtBasis=" & Geo(txtBasis)
    output = output & "|btnPickBasis=" & Geo(btnPickBasis)
    output = output & "|lblConc=" & Geo(lblConc)
    output = output & "|txtConc=" & Geo(txtConc)
    output = output & "|btnPickConc=" & Geo(btnPickConc)
    output = output & "|lblTemp=" & Geo(lblTemp)
    output = output & "|txtTemp=" & Geo(txtTemp)
    output = output & "|cboUnit=" & Geo(cboUnit)
    output = output & "|btnPickTemp=" & Geo(btnPickTemp)
    output = output & "|lblTarget=" & Geo(lblTarget)
    output = output & "|txtTarget=" & Geo(txtTarget)
    output = output & "|btnPickTarget=" & Geo(btnPickTarget)
    output = output & "|chkAbsolute=" & Geo(chkAbsolute)
    output = output & "|fraPreview=" & Geo(fraPreview)
    output = output & "|lblPreviewTitle=" & Geo(lblPreviewTitle)
    output = output & "|lblPreviewName=" & Geo(lblPreviewName)
    output = output & "|lblResultValue=" & Geo(lblResultValue)
    output = output & "|lblResultUnit=" & Geo(lblResultUnit)
    output = output & "|lblDivider=" & Geo(lblDivider)
    output = output & "|lblFormulaTitle=" & Geo(lblFormulaTitle)
    output = output & "|txtPreview=" & Geo(txtPreview)
    output = output & "|lblBatchSep=" & Geo(lblBatchSep)
    output = output & "|lblLayout=" & Geo(lblLayout)
    output = output & "|cboLayout=" & Geo(cboLayout)
    output = output & "|chkIncludeHeader=" & Geo(chkIncludeHeader)
    output = output & "|lblBatchHint=" & Geo(lblBatchHint)
    output = output & "|fraFooter=" & Geo(fraFooter)
    output = output & "|chkKeepOpen=" & Geo(chkKeepOpen)
    output = output & "|btnClose=" & Geo(btnClose)
    output = output & "|btnInsertValue=" & Geo(btnInsertValue)
    output = output & "|btnInsert=" & Geo(btnInsert)
    output = output & "|fraProp0=" & Geo(PropCard(0))
    output = output & "|lblPropName0=" & Geo(PropNameLabel(0))
    output = output & "|lblPropCode0=" & Geo(PropCodeLabelControl(0))
    output = output & "|chkProp0=" & Geo(PropCheckBox(0))
    GeometryForTest = output
End Function

Private Sub AuditFonts(ByVal parent As Object, ByRef issues As String, ByRef checkedCount As Long)
    Dim index As Long
    Dim ctrl As Object
    Dim name As String
    Dim expected As Long
    For index = 0 To parent.Controls.Count - 1
        Set ctrl = parent.Controls(index)
        If InContainer(ctrl, parent) Then
            checkedCount = checkedCount + 1
            name = CStr(ctrl.Name)
            If TypeName(ctrl) = "Frame" Then
                AuditFonts ctrl, issues, checkedCount
            ElseIf TypeName(ctrl) = "Label" Or TypeName(ctrl) = "TextBox" Or TypeName(ctrl) = "ComboBox" _
                Or TypeName(ctrl) = "CheckBox" Or TypeName(ctrl) = "CommandButton" Then
                If name <> "lblHeaderLine" And name <> "lblDivider" And name <> "lblBatchSep" Then
                    expected = 400
                    If name = "lblBrand" Or name = "lblGroupTitle" Or name = "lblInputTitle" _
                        Or name = "lblPreviewTitle" Or name = "lblResultValue" Or name = "btnInsert" _
                        Or Left$(name, 11) = "lblPropName" Then
                        expected = 700
                    End If
                    On Error Resume Next
                    If ctrl.Font.Weight <> expected Then issues = issues & "|" & name & ":weight=" & CStr(ctrl.Font.Weight)
                    If Err.Number <> 0 Then issues = issues & "|" & name & ":font"
                    Err.Clear
                    On Error GoTo 0
                End If
            End If
        End If
    Next index
End Sub

Public Function StyleAuditForTest() As String
    Dim issues As String
    Dim checkedCount As Long
    AuditFonts Me, issues, checkedCount
    If checkedCount < 40 Then issues = issues & "|style:empty"
    If issues = "" Then
        StyleAuditForTest = "OK|" & CStr(checkedCount)
    Else
        StyleAuditForTest = "FAIL" & issues
    End If
End Function

Private Function FontInfo(ByVal ctrl As Object) As String
    FontInfo = CStr(ctrl.Font.Size) & "/" & CStr(ctrl.Font.Weight) & "/" & ctrl.Font.Name
End Function

Public Function StyleDetailForTest() As String
    Dim output As String
    output = "lblBrand=" & FontInfo(lblBrand)
    output = output & "|lblGroupTitle=" & FontInfo(lblGroupTitle)
    output = output & "|lblInputTitle=" & FontInfo(lblInputTitle)
    output = output & "|lblPreviewTitle=" & FontInfo(lblPreviewTitle)
    output = output & "|lblFormulaTitle=" & FontInfo(lblFormulaTitle)
    output = output & "|lblGroup=" & FontInfo(lblGroup)
    output = output & "|lblResultValue=" & FontInfo(lblResultValue)
    output = output & "|lblResultUnit=" & FontInfo(lblResultUnit)
    output = output & "|lblPropName0=" & FontInfo(PropNameLabel(0))
    output = output & "|lblPropCode0=" & FontInfo(PropCodeLabelControl(0))
    output = output & "|lblBatchHint=" & FontInfo(lblBatchHint)
    output = output & "|txtPreview=" & FontInfo(txtPreview)
    output = output & "|txtConc=" & FontInfo(txtConc)
    output = output & "|cboBasis=" & FontInfo(cboBasis)
    output = output & "|chkProp0=" & FontInfo(PropCheckBox(0))
    output = output & "|chkKeepOpen=" & FontInfo(chkKeepOpen)
    output = output & "|btnClose=" & FontInfo(btnClose)
    output = output & "|btnInsert=" & FontInfo(btnInsert)
    output = output & "|btnLang=" & FontInfo(btnLang)
    StyleDetailForTest = output
End Function

Public Function ThemeErrorForTest() As String
    ThemeErrorForTest = mThemeError
End Function

Public Function LogoForTest() As String
    LogoForTest = LogoDiagForTest()
End Function

Public Function LogoFromPathForTest(ByVal path As String) As String
    On Error Resume Next
    Set imgLogo.Picture = Nothing
    Err.Clear
    On Error GoTo 0
    mLogoState = ApplyLogo(path)
    LogoFromPathForTest = LogoDiagForTest()
End Function

Public Function InputLayoutForTest() As String
    InputLayoutForTest = CStr(txtBasis.Visible) & "|" & CStr(btnPickBasis.Visible) & "|" & CStr(CLng(txtConc.Top)) & "|" & CStr(CLng(txtTemp.Top)) & "|" & CStr(CLng(txtTarget.Top)) & "|" & CStr(CLng(chkAbsolute.Top)) & "|" & CStr(CLng(fraInput.Height)) & "|" & CStr(CLng(chkAbsolute.Top + chkAbsolute.Height))
End Function

Public Function BasisRowForTest() As String
    BasisRowForTest = CStr(CLng(cboBasis.Width)) & "|" & CStr(CLng(cboBasis.Left + cboBasis.Width)) & "|" & CStr(CLng(chkCellBasis.Left)) & "|" & CStr(CLng(chkCellBasis.Width)) & "|" & CStr(chkCellBasis.WordWrap) & "|" & chkCellBasis.Caption & "|" & CStr(chkCellBasis.Font.Size)
End Function

Public Function CardStateForTest(ByVal index As Long) As String
    CardStateForTest = CStr(PropCard(index).BackColor) & "|" & CStr(PropCard(index).BorderColor) & "|" & CStr(PropCheckBox(index).Value)
End Function

Public Function BasisComboForTest() As String
    BasisComboForTest = cboBasis.Value & "|" & BasisToken(cboBasis.Value) & "|" & CStr(cboBasis.ListIndex)
End Function

Public Function BatchHeadersForTest() As String
    BatchHeadersForTest = L("batch_name") & "|" & L("batch_value") & "|" & L("batch_unit")
End Function

Public Function BatchUnitHeadersForTest() As String
    Dim index As Long
    Dim output As String
    For index = 0 To PROP_COUNT - 1
        If output <> "" Then output = output & "|"
        output = output & ResultUnit(mCodes(index))
    Next index
    BatchUnitHeadersForTest = output
End Function

Public Function TabOrderForTest() As String
    Dim output As String
    Dim index As Long
    output = CStr(fraGroup.TabIndex) & "," & CStr(fraInput.TabIndex) & "," & CStr(fraPreview.TabIndex)
    For index = 0 To PROP_COUNT - 1
        output = output & "," & CStr(PropCard(index).TabIndex)
    Next index
    output = output & "|" & CStr(cboBasis.TabIndex) & "," & CStr(txtConc.TabIndex) & "," & CStr(txtTemp.TabIndex) & "," & CStr(txtTarget.TabIndex)
    output = output & "|" & CStr(btnClose.TabIndex) & "," & CStr(btnInsertValue.TabIndex) & "," & CStr(btnInsert.TabIndex)
    TabOrderForTest = output
End Function

Public Function GroupComboForTest() As String
    Dim index As Long
    Dim output As String
    output = CStr(cboGroup.ListCount)
    For index = 0 To cboGroup.ListCount - 1
        output = output & "|" & cboGroup.List(index)
    Next index
    GroupComboForTest = output
End Function

Public Function GroupSelectionForTest() As String
    GroupSelectionForTest = CStr(cboGroup.ListIndex) & "|" & mCurrentGroupKey
End Function

Public Sub ToggleLanguageForTest()
    btnLang_Click
End Sub

Public Function LanguageForTest() As String
    LanguageForTest = CStr(mChinese) & "|" & lblGroupTitle.Caption & "|" & PropNameLabel(0).Caption & "|" & btnInsert.Caption & "|" & lblGroupTitle.Font.Name
End Function
