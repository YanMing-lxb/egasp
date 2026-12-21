Option Explicit

' Code-behind for frmEGASPQuery, the visual formula builder.
' The source is deliberately pure ASCII: localized panel copy is generated
' from egasp._panel_text into EGASP_PanelText and the contract module carries
' ChrW$ tables, so CP936 and CP1252 hosts show the same text.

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
Private mCodes(0 To EGASP_PROPERTY_COUNT - 1) As String
Private mZh(0 To EGASP_PROPERTY_COUNT - 1) As String
Private mEn(0 To EGASP_PROPERTY_COUNT - 1) As String
Private mGroupKeys() As String
Private mCustomNames() As String
Private mCustomCodes() As String
Private mCustomCount As Long
Private mCurrentGroupKey As String
Private mBatchWritten As Long
Private mBatchSkipped As Long
Private mBatchFailed As Long
Private mBatchOverflow As Boolean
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
Private mPropCards(0 To EGASP_PROPERTY_COUNT - 1) As Object
Private mPropChecks(0 To EGASP_PROPERTY_COUNT - 1) As Object
Private mPropNames(0 To EGASP_PROPERTY_COUNT - 1) As Object
Private mPropCodeLabels(0 To EGASP_PROPERTY_COUNT - 1) As Object
Private mRefsBound As Boolean
Private mCardState(0 To EGASP_PROPERTY_COUNT - 1) As Long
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
Private Const LAYOUT_GAP As Single = 4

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

Private Function L(ByVal key As String) As String
    If mChinese Then
        L = EGASP_TextZh(key)
    Else
        L = EGASP_TextEn(key)
    End If
End Function

Private Sub InitProperties()
    ' Property codes, names, units and ids all come from EGASP_Contract.
    Dim index As Long
    Dim code As String
    For index = 0 To EGASP_PROPERTY_COUNT - 1
        code = EGASP_PropertyCode(index)
        mCodes(index) = code
        mZh(index) = EGASP_PropertyNameZh(code)
        mEn(index) = EGASP_PropertyNameEn(code)
    Next index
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
    If EGASP_PropertyKind(mCodes(index)) = "fraction" Then
        unitText = L("dimensionless")
    Else
        unitText = DisplayUnit(mCodes(index))
    End If
    PropCodeLabel = mCodes(index) & " " & EGASP_W(&H00B7) & " " & unitText
End Function

Private Sub BindControlRefs()
    Dim index As Long
    For index = 0 To EGASP_PROPERTY_COUNT - 1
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
    For index = 0 To EGASP_PROPERTY_COUNT - 1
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
    For index = 0 To EGASP_PROPERTY_COUNT - 1
        If IsSelected(index) Then count = count + 1
    Next index
    SelectedCount = count
End Function

Private Function FirstSelectedIndex() As Long
    Dim index As Long
    FirstSelectedIndex = -1
    For index = 0 To EGASP_PROPERTY_COUNT - 1
        If IsSelected(index) Then
            FirstSelectedIndex = index
            Exit Function
        End If
    Next index
End Function

Private Function SelectedCodesString() As String
    Dim index As Long
    Dim output As String
    For index = 0 To EGASP_PROPERTY_COUNT - 1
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
    ElseIf text = "F" Or text = EGASP_W(&HB0) & "F" Then
        CurrentUnit = "F"
    Else
        CurrentUnit = "C"
    End If
End Function

Private Function UnitSystemCode(ByVal text As String) As String
    UnitSystemCode = EGASP_UnitSystemCode(text)
End Function

Private Function UnitSystemFromIndex(ByVal index As Long) As String
    UnitSystemFromIndex = EGASP_UnitSystemCodeByIndex(index)
End Function

Private Function UnitSystemIndex() As Long
    UnitSystemIndex = EGASP_UnitSystemIndex(mUnitSystem)
End Function

Private Function UnitSystemLabel(ByVal index As Long) As String
    Dim code As String
    code = EGASP_UnitSystemCodeByIndex(index)
    If mChinese Then
        UnitSystemLabel = EGASP_UnitSystemNameZh(code)
    Else
        UnitSystemLabel = EGASP_UnitSystemNameEn(code)
    End If
End Function

Private Sub RebuildUnitSystemCombo()
    Dim selectedIndex As Long
    Dim itemIndex As Long
    Dim wasLoading As Boolean
    wasLoading = mLoading
    mLoading = True
    selectedIndex = UnitSystemIndex()
    cboUnitSys.Clear
    For itemIndex = 0 To EGASP_UNIT_SYSTEM_COUNT - 1
        cboUnitSys.AddItem UnitSystemLabel(itemIndex)
    Next itemIndex
    cboUnitSys.ListIndex = selectedIndex
    mLoading = wasLoading
End Sub

Private Function UnitSystemTempUnit() As String
    UnitSystemTempUnit = EGASP_UnitSystemTemp(mUnitSystem)
End Function

Private Function UnitSystemTempFixed() As Boolean
    UnitSystemTempFixed = EGASP_UnitSystemTempFixed(mUnitSystem)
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


Private Function DisplayUnit(ByVal code As String) As String
    DisplayUnit = EGASP_DisplayUnit(code, UnitSystemCode(mUnitSystem), CurrentUnit())
End Function

Private Function DigitsFor(ByVal code As String) As Long
    DigitsFor = EGASP_DisplayDigits(code, UnitSystemCode(mUnitSystem))
End Function

Private Function ConvertResultFromSI(ByVal code As String, ByVal value As Double) As Double
    ConvertResultFromSI = EGASP_ConvertFromSI(code, UnitSystemCode(mUnitSystem), value)
End Function

Private Function CurrentBasis() As String
    If chkCellBasis.Value = True Then
        CurrentBasis = Trim$(txtBasis.Text)
    Else
        CurrentBasis = BasisToken(cboBasis.Value)
    End If
End Function

Private Function NeedsTemperature(ByVal code As String) As Boolean
    NeedsTemperature = EGASP_NeedsTemperature(code)
End Function

Private Function NeedsUnit(ByVal code As String) As Boolean
    NeedsUnit = EGASP_NeedsUnit(code)
End Function

Private Function SelectionNeedsTemperature() As Boolean
    Dim index As Long
    For index = 0 To EGASP_PROPERTY_COUNT - 1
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
    For index = 0 To EGASP_PROPERTY_COUNT - 1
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
    btnLangText.Caption = L("lang")
    lblGroupTitle.Caption = L("group_card")
    lblGroup.Caption = L("group")
    btnSaveGroupText.Caption = L("save_group")
    btnDeleteGroupText.Caption = L("delete_group")
    btnSelectAllText.Caption = L("select_all")
    btnResetText.Caption = L("reset")
    For index = 0 To EGASP_PROPERTY_COUNT - 1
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
    btnInsertText.Caption = L("insert")
    btnInsertValueText.Caption = L("insertvalue")
    btnCloseText.Caption = L("close")
    btnPickBasisText.Caption = L("pick")
    btnPickConcText.Caption = L("pick")
    btnPickTempText.Caption = L("pick")
    btnPickTargetText.Caption = L("pick")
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
    If token = EGASP_BASIS_CODE_MF Then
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
    For index = 0 To EGASP_PROPERTY_COUNT - 1
        If IsSelected(index) Then selected = 1 Else selected = 0
        If mCardState(index) <> selected Then
            On Error Resume Next
            Set card = PropCard(index)
            Set nameLabel = mPropNames(index)
            card.BackColor = IIf(selected = 1, RGB(228, 242, 239), RGB(243, 246, 248))
            card.BorderColor = IIf(selected = 1, RGB(23, 107, 102), RGB(222, 229, 235))
            nameLabel.ForeColor = IIf(selected = 1, RGB(11, 59, 66), RGB(17, 24, 31))
            On Error GoTo 0
            mCardState(index) = selected
        End If
    Next index
End Sub

Private Sub ApplyFontToContainer(ByVal container As Object, ByVal bodyFont As String)
    Dim ctrl As Object
    Dim kind As String
    Dim name As String
    On Error Resume Next
    For Each ctrl In container.Controls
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
    Next ctrl
End Sub

Private Sub ApplyFontFamily(ByVal bodyFont As String)
    On Error Resume Next
    ApplyFontToContainer Me, bodyFont
    ApplyFontToContainer fraBanner, bodyFont
    ApplyFontToContainer fraGroup, bodyFont
    ApplyFontToContainer fraInput, bodyFont
    ApplyFontToContainer fraPreview, bodyFont
    ApplyFontToContainer fraFooter, bodyFont
End Sub

Private Sub ApplyThemeToContainer(ByVal container As Object)
    Dim ctrl As Object
    Dim kind As String
    Dim name As String
    On Error Resume Next
    For Each ctrl In container.Controls
        kind = TypeName(ctrl)
        name = CStr(ctrl.Name)
        If kind = "Label" Then
            If Left$(name, 3) = "btn" Then
                If Right$(name, 4) = "Text" Then
                    ctrl.BackStyle = 0
                    ctrl.TextAlign = 2
                End If
            ElseIf Not IsCardBackdrop(name) And name <> "lblHeaderLine" _
                And name <> "lblDivider" And name <> "lblBatchSep" Then
                ctrl.BackStyle = 0
            End If
        ElseIf kind = "CheckBox" Then
            ctrl.BackStyle = 0
        End If
    Next ctrl
End Sub

Private Sub ApplyTheme()
    ' Static colors, borders, sizes and bold weights are baked into the form
    ' designer. Only host-language and runtime-dependent properties are
    ' touched here, avoiding a full theme rewrite on every open.
    Dim bodyFont As String
    Dim index As Long
    On Error Resume Next
    bodyFont = IIf(mChinese, "Microsoft YaHei UI", "Segoe UI")
    mThemeError = ""
    Me.BackColor = RGB(236, 240, 243)
    lblHeaderLine.BackStyle = 1
    lblDivider.BackStyle = 1
    lblBatchSep.BackStyle = 1
    lblBrand.TextAlign = 1
    lblGroupHint.TextAlign = 3
    lblResultValue.TextAlign = 1
    lblResultValue.ForeColor = RGB(11, 59, 66)
    lblResultUnit.TextAlign = 1
    For index = 0 To EGASP_PROPERTY_COUNT - 1
        PropCard(index).BackStyle = 1
        PropCard(index).ZOrder 1
    Next index
    ApplyThemeToContainer Me
    ApplyThemeToContainer fraBanner
    ApplyThemeToContainer fraGroup
    ApplyThemeToContainer fraInput
    ApplyThemeToContainer fraPreview
    ApplyThemeToContainer fraFooter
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
    SetButtonEnabled btnPickTemp, btnPickTempText, needTemp
    cboUnit.Enabled = needUnit And Not UnitSystemTempFixed()
    useCell = (chkCellBasis.Value = True)
    cboBasis.Enabled = Not useCell
    txtBasis.Enabled = useCell
    SetButtonEnabled btnPickBasis, btnPickBasisText, useCell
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
    btnPickBasisText.Visible = expanded
    cboBasis.Visible = Not expanded
    If expanded Then
        rowTop = 100
        rowStep = 40
    Else
        rowTop = 70
        rowStep = 50
    End If
    lblConc.Top = rowTop + 2
    txtConc.Top = rowTop
    btnPickConc.Top = rowTop
    lblTemp.Top = rowTop + rowStep + 2
    txtTemp.Top = rowTop + rowStep
    cboUnit.Top = rowTop + rowStep
    btnPickTemp.Top = rowTop + rowStep
    lblTarget.Top = rowTop + rowStep * 2 + 2
    txtTarget.Top = rowTop + rowStep * 2
    btnPickTarget.Top = rowTop + rowStep * 2
    chkAbsolute.Top = rowTop + rowStep * 3
    SyncButtonLabels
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
    ElseIf EGASP_PropertyKind(code) = "phase" And CurrentUnit() = "F" And UnitSystemCode(mUnitSystem) <> "IP" Then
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
    For index = 0 To EGASP_PROPERTY_COUNT - 1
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
    For index = 0 To EGASP_PROPERTY_COUNT - 1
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
                If propertyIndex >= 0 And propertyIndex <= EGASP_PROPERTY_COUNT - 1 Then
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
    If codes = EGASP_GroupCodes(GROUP_ALL) Then
        MatchSelectionKey = GROUP_ALL
        Exit Function
    End If
    If codes = EGASP_GroupCodes(GROUP_THERMAL) Then
        MatchSelectionKey = GROUP_THERMAL
        Exit Function
    End If
    If codes = EGASP_GroupCodes(GROUP_PHASE) Then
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
            SetSelectionCodes EGASP_GroupCodes(GROUP_THERMAL)
        Case GROUP_PHASE
            SetSelectionCodes EGASP_GroupCodes(GROUP_PHASE)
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
    If StrComp(groupName, EGASP_TextZh("group_all"), vbTextCompare) = 0 Then IsBuiltinLabel = True
    If StrComp(groupName, EGASP_TextEn("group_all"), vbTextCompare) = 0 Then IsBuiltinLabel = True
    If StrComp(groupName, EGASP_TextZh("group_thermal"), vbTextCompare) = 0 Then IsBuiltinLabel = True
    If StrComp(groupName, EGASP_TextEn("group_thermal"), vbTextCompare) = 0 Then IsBuiltinLabel = True
    If StrComp(groupName, EGASP_TextZh("group_phase"), vbTextCompare) = 0 Then IsBuiltinLabel = True
    If StrComp(groupName, EGASP_TextEn("group_phase"), vbTextCompare) = 0 Then IsBuiltinLabel = True
    If StrComp(groupName, EGASP_TextZh("group_single"), vbTextCompare) = 0 Then IsBuiltinLabel = True
    If StrComp(groupName, EGASP_TextEn("group_single"), vbTextCompare) = 0 Then IsBuiltinLabel = True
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
    For index = 0 To EGASP_PROPERTY_COUNT - 1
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
        lblBrand.Left = BrandLeft()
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
        lblBrand.Left = BrandLeft()
    Else
        mLogoState = "fallback"
        On Error Resume Next
        Set imgLogo.Picture = Nothing
        On Error GoTo 0
        imgLogo.Visible = False
        lblBrand.Left = BrandLeft()
    End If
    ApplyLogo = mLogoState
End Function

Private Function LogoHandle() As Long
    On Error Resume Next
    LogoHandle = 0
    If Not imgLogo.Picture Is Nothing Then LogoHandle = imgLogo.Picture.Handle
    On Error GoTo 0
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
    cboGroup.TabIndex = 0
    For index = 0 To EGASP_PROPERTY_COUNT - 1
        PropCard(index).TabIndex = 5 + index
        PropCheckBox(index).TabIndex = 0
    Next index
    cboBasis.TabIndex = 0
    chkCellBasis.TabIndex = 1
    txtBasis.TabIndex = 2
    txtConc.TabIndex = 4
    txtTemp.TabIndex = 6
    cboUnit.TabIndex = 7
    txtTarget.TabIndex = 9
    chkAbsolute.TabIndex = 11
    cboLayout.TabIndex = 0
    chkIncludeHeader.TabIndex = 1
    chkKeepOpen.TabIndex = 0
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
    Dim groupWidth As Single
    Dim inputWidth As Single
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
    ' Fixed positions and sizes come from the designer; only stretch-dependent
    ' geometry is computed here.
    contentWidth = widthValue - fraGroup.Left * 2
    groupWidth = Int((contentWidth - LAYOUT_GAP) * 0.55)
    inputWidth = contentWidth - LAYOUT_GAP - groupWidth
    LayoutBanner widthValue
    LayoutGroup groupWidth
    LayoutInput groupWidth, inputWidth
    LayoutPreview widthValue, heightValue
    LayoutFooter widthValue, heightValue
    LayoutInputRows
    SyncButtonLabels
End Sub

Private Function BrandLeft() As Single
    If mLogoState = "fallback" Then
        BrandLeft = 8
    Else
        BrandLeft = 58
    End If
End Function

Private Sub LayoutBanner(ByVal widthValue As Single)
    Dim brandLeft As Single
    fraBanner.Width = widthValue
    lblHeaderLine.Width = widthValue
    btnLang.Left = widthValue - 8 - btnLang.Width
    cboUnitSys.Left = btnLang.Left - 8 - cboUnitSys.Width
    lblUnitSys.Left = cboUnitSys.Left - 6 - lblUnitSys.Width
    brandLeft = BrandLeft()
    lblBrand.Left = brandLeft
    lblBrand.Width = lblUnitSys.Left - brandLeft - 8
End Sub

Private Sub LayoutGroup(ByVal groupWidth As Single)
    Dim cardWidth As Single
    Dim cardGap As Single
    Dim cardX As Single
    Dim column As Long
    Dim row As Long
    Dim index As Long
    Dim card As Object
    fraGroup.Width = groupWidth
    lblGroupHint.Left = groupWidth - 8 - lblGroupHint.Width
    btnReset.Left = groupWidth - 7 - btnReset.Width
    btnSelectAll.Left = btnReset.Left - 2 - btnSelectAll.Width
    btnDeleteGroup.Left = btnSelectAll.Left - 2 - btnDeleteGroup.Width
    btnSaveGroup.Left = btnDeleteGroup.Left - 2 - btnSaveGroup.Width
    cboGroup.Width = btnSaveGroup.Left - 4 - cboGroup.Left
    cardGap = EGASP_CARD_GAP
    cardWidth = Int((groupWidth - EGASP_CARD_PADDING - cardGap) / EGASP_CARD_COLUMNS)
    For column = 0 To EGASP_CARD_COLUMNS - 1
        For row = 0 To EGASP_CARD_ROWS - 1
            If row * EGASP_CARD_COLUMNS + column < EGASP_PROPERTY_COUNT Then
                Set card = PropCard(row * EGASP_CARD_COLUMNS + column)
                card.Left = EGASP_CARD_LEFT + column * (cardWidth + cardGap)
                card.Width = cardWidth
            End If
        Next row
    Next column
    For index = 0 To EGASP_PROPERTY_COUNT - 1
        Set card = mPropCards(index)
        cardX = card.Left
        Set card = mPropChecks(index)
        card.Left = cardX + EGASP_CARD_CHECK_INSET
        Set card = mPropNames(index)
        card.Left = cardX + EGASP_CARD_TEXT_INSET
        card.Width = cardWidth - EGASP_CARD_TEXT_INSET - EGASP_CARD_TEXT_PAD
        Set card = mPropCodeLabels(index)
        card.Left = cardX + EGASP_CARD_TEXT_INSET
        card.Width = cardWidth - EGASP_CARD_TEXT_INSET - EGASP_CARD_TEXT_PAD
    Next index
End Sub

Private Sub LayoutInput(ByVal groupWidth As Single, ByVal inputWidth As Single)
    fraInput.Left = fraGroup.Left + groupWidth + LAYOUT_GAP
    fraInput.Width = inputWidth
    chkCellBasis.Left = inputWidth - 8 - chkCellBasis.Width
    cboBasis.Width = chkCellBasis.Left - 6 - cboBasis.Left
    btnPickBasis.Left = inputWidth - 8 - btnPickBasis.Width
    txtBasis.Width = btnPickBasis.Left - 4 - txtBasis.Left
    btnPickConc.Left = inputWidth - 8 - btnPickConc.Width
    txtConc.Width = btnPickConc.Left - 4 - txtConc.Left
    btnPickTemp.Left = inputWidth - 8 - btnPickTemp.Width
    cboUnit.Left = btnPickTemp.Left - 4 - cboUnit.Width
    txtTemp.Width = cboUnit.Left - 4 - txtTemp.Left
    btnPickTarget.Left = inputWidth - 8 - btnPickTarget.Width
    txtTarget.Width = btnPickTarget.Left - 4 - txtTarget.Left
    chkAbsolute.Width = inputWidth - chkAbsolute.Left - 8
End Sub

Private Sub LayoutPreview(ByVal widthValue As Single, ByVal heightValue As Single)
    Dim previewHeight As Single
    Dim previewWidth As Single
    Dim dividerLeft As Single
    Dim batchTop As Single
    previewHeight = heightValue - fraFooter.Height - fraPreview.Top - 4
    If previewHeight < 78 Then previewHeight = 78
    previewWidth = widthValue - fraGroup.Left * 2
    fraPreview.Width = previewWidth
    fraPreview.Height = previewHeight
    lblBatchSep.Top = previewHeight - 32
    dividerLeft = Int(previewWidth * 0.37)
    If dividerLeft < 190 Then dividerLeft = 190
    lblPreviewName.Width = dividerLeft - 86
    lblResultValue.Top = 18 + Int((lblBatchSep.Top - 4 - 18 - 28) / 2 + 0.5)
    lblResultUnit.Top = lblResultValue.Top + 8
    lblResultUnit.Width = dividerLeft - 128
    lblDivider.Left = dividerLeft
    lblDivider.Height = lblBatchSep.Top - 4 - lblDivider.Top
    lblFormulaTitle.Left = dividerLeft + 8
    lblFormulaTitle.Width = previewWidth - lblFormulaTitle.Left - 8
    txtPreview.Left = dividerLeft + 8
    txtPreview.Width = previewWidth - txtPreview.Left - 8
    txtPreview.Height = lblBatchSep.Top - 4 - txtPreview.Top
    lblBatchSep.Width = previewWidth - 16
    batchTop = previewHeight - 28
    lblLayout.Top = batchTop + 3
    cboLayout.Top = batchTop
    chkIncludeHeader.Left = cboLayout.Left + cboLayout.Width + 6
    chkIncludeHeader.Top = batchTop
    lblBatchHint.Left = chkIncludeHeader.Left + chkIncludeHeader.Width + 8
    lblBatchHint.Top = batchTop + 3
    lblBatchHint.Width = previewWidth - lblBatchHint.Left - 8
End Sub

Private Sub LayoutFooter(ByVal widthValue As Single, ByVal heightValue As Single)
    fraFooter.Top = heightValue - fraFooter.Height
    fraFooter.Width = widthValue
    btnInsert.Left = widthValue - 8 - btnInsert.Width
    btnInsertValue.Left = btnInsert.Left - 6 - btnInsertValue.Width
    btnClose.Left = btnInsertValue.Left - 6 - btnClose.Width
    chkKeepOpen.Width = btnClose.Left - 8 - 8
End Sub

Private Sub SyncButtonPair(ByVal btn As Object, ByVal textCtrl As Object)
    ' The label layer takes its height (BUTTON_TEXT_HEIGHT) from the designer;
    ' only its position and width follow the backdrop label.
    On Error Resume Next
    textCtrl.Left = btn.Left
    textCtrl.Width = btn.Width
    textCtrl.Top = btn.Top + (btn.Height - textCtrl.Height) / 2
    On Error GoTo 0
End Sub

Private Sub SyncButtonLabels()
    ' Direct pairs: do not rely on Frame.Controls(name) lookup, which can
    ' silently fail on some hosts and leave button captions behind the
    ' button backdrop when the form is resized.
    SyncButtonPair btnLang, btnLangText
    SyncButtonPair btnSaveGroup, btnSaveGroupText
    SyncButtonPair btnDeleteGroup, btnDeleteGroupText
    SyncButtonPair btnSelectAll, btnSelectAllText
    SyncButtonPair btnReset, btnResetText
    SyncButtonPair btnPickBasis, btnPickBasisText
    SyncButtonPair btnPickConc, btnPickConcText
    SyncButtonPair btnPickTemp, btnPickTempText
    SyncButtonPair btnPickTarget, btnPickTargetText
    SyncButtonPair btnClose, btnCloseText
    SyncButtonPair btnInsertValue, btnInsertValueText
    SyncButtonPair btnInsert, btnInsertText
End Sub

Private Sub SetButtonEnabled(ByVal btn As Object, ByVal textCtrl As Object, ByVal isEnabled As Boolean)
    On Error Resume Next
    btn.Enabled = isEnabled
    If Not textCtrl Is Nothing Then
        textCtrl.Enabled = isEnabled
        If isEnabled Then
            textCtrl.ForeColor = btn.ForeColor
        Else
            textCtrl.ForeColor = RGB(120, 133, 147)
        End If
    End If
    On Error GoTo 0
End Sub

Private Function IsCardBackdrop(ByVal controlName As String) As Boolean
    IsCardBackdrop = (Left$(controlName, 11) = "lblPropCard")
End Function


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
    cboUnit.AddItem EGASP_W(&HB0) & "C"
    cboUnit.AddItem "K"
    cboUnit.AddItem EGASP_W(&HB0) & "F"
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
    SetSelectionCodes EGASP_GroupCodes(GROUP_SINGLE)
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
    mChinese = EGASP_UiChinese()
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
    CenterBeforeWpsAutoShow
    Exit Sub
Failed:
    ResetUiUpdate
    mInitError = CStr(Err.Number) & "|" & Err.Description
    mOpenFresh = False
    mLoading = False
End Sub

Private Sub CenterBeforeWpsAutoShow()
    ' WPS displays a UserForm as soon as Load returns, before modal Show applies
    ' StartUpPosition. Pre-position it at the window center so the first frame
    ' does not flash at the top-left. Microsoft Excel keeps CenterOwner.
    On Error Resume Next
    If InStr(1, Application.Path, "Kingsoft", vbTextCompare) > 0 Then
        Dim formW As Single, formH As Single
        formW = Me.Width
        formH = Me.Height
        Me.StartUpPosition = 0
        Me.Left = Application.Left + (Application.Width - formW) / 2
        Me.Top = Application.Top + (Application.Height - formH) / 2
    End If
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
    If mChinese <> EGASP_UiChinese() Then
        mChinese = EGASP_UiChinese()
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
        If EGASP_PropertyKind(code) = "fraction" And chkCellBasis.Value <> True Then
            If BasisToken(cboBasis.Value) = code Then
                If EGASP_CanonicalBasis(code) = EGASP_BASIS_CODE_VF Then
                    SetBasisCombo EGASP_BASIS_CODE_MF
                Else
                    SetBasisCombo EGASP_BASIS_CODE_VF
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
    SetSelectionCodes EGASP_GroupCodes(GROUP_SINGLE)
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
    ReDim indices(0 To EGASP_PROPERTY_COUNT - 1)
    count = 0
    For index = 0 To EGASP_PROPERTY_COUNT - 1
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
    Dim neededRows As Long
    Dim neededColumns As Long
    written = 0
    skipped = 0
    failed = 0
    mBatchOverflow = False
    CollectSelected indices, count
    If count < 2 Then Exit Function
    Set start = ResolveTarget()
    If start Is Nothing Then Exit Function
    Set start = start.Cells(1, 1)
    vertical = (cboLayout.ListIndex <> 1)
    header = (chkIncludeHeader.Value = True)
    If vertical Then
        neededRows = count + IIf(header, 1, 0)
        neededColumns = IIf(header, 3, 1)
    Else
        neededRows = IIf(header, 2, 1)
        neededColumns = count
    End If
    If start.Row + neededRows - 1 > start.Worksheet.Rows.Count Or start.Column + neededColumns - 1 > start.Worksheet.Columns.Count Then
        mBatchWritten = 0
        mBatchSkipped = count
        mBatchFailed = 0
        mBatchOverflow = True
        InsertBatch = False
        Exit Function
    End If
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
    If mBatchOverflow Then
        BatchFailureHint = L("target_invalid")
    ElseIf SelectionNeedsTemperature() And Trim$(txtTemp.Text) = "" Then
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

Private Sub HandleShortcutKey(ByVal KeyCode As MSForms.ReturnInteger, ByVal Shift As Integer)
    If KeyCode = vbKeyEscape Then
        KeyCode = 0
        btnClose_Click
    ElseIf KeyCode = vbKeyReturn And Shift = 0 Then
        KeyCode = 0
        btnInsert_Click
    End If
End Sub

Private Sub txtBasis_KeyDown(ByVal KeyCode As MSForms.ReturnInteger, ByVal Shift As Integer)
    HandleShortcutKey KeyCode, Shift
End Sub

Private Sub txtConc_KeyDown(ByVal KeyCode As MSForms.ReturnInteger, ByVal Shift As Integer)
    HandleShortcutKey KeyCode, Shift
End Sub

Private Sub txtTemp_KeyDown(ByVal KeyCode As MSForms.ReturnInteger, ByVal Shift As Integer)
    HandleShortcutKey KeyCode, Shift
End Sub

Private Sub txtTarget_KeyDown(ByVal KeyCode As MSForms.ReturnInteger, ByVal Shift As Integer)
    HandleShortcutKey KeyCode, Shift
End Sub

Private Sub cboUnitSys_KeyDown(ByVal KeyCode As MSForms.ReturnInteger, ByVal Shift As Integer)
    HandleShortcutKey KeyCode, Shift
End Sub

Private Sub cboGroup_KeyDown(ByVal KeyCode As MSForms.ReturnInteger, ByVal Shift As Integer)
    HandleShortcutKey KeyCode, Shift
End Sub

Private Sub cboBasis_KeyDown(ByVal KeyCode As MSForms.ReturnInteger, ByVal Shift As Integer)
    HandleShortcutKey KeyCode, Shift
End Sub

Private Sub chkCellBasis_KeyDown(ByVal KeyCode As MSForms.ReturnInteger, ByVal Shift As Integer)
    HandleShortcutKey KeyCode, Shift
End Sub

Private Sub cboUnit_KeyDown(ByVal KeyCode As MSForms.ReturnInteger, ByVal Shift As Integer)
    HandleShortcutKey KeyCode, Shift
End Sub

Private Sub chkAbsolute_KeyDown(ByVal KeyCode As MSForms.ReturnInteger, ByVal Shift As Integer)
    HandleShortcutKey KeyCode, Shift
End Sub

Private Sub cboLayout_KeyDown(ByVal KeyCode As MSForms.ReturnInteger, ByVal Shift As Integer)
    HandleShortcutKey KeyCode, Shift
End Sub

Private Sub chkIncludeHeader_KeyDown(ByVal KeyCode As MSForms.ReturnInteger, ByVal Shift As Integer)
    HandleShortcutKey KeyCode, Shift
End Sub

Private Sub chkKeepOpen_KeyDown(ByVal KeyCode As MSForms.ReturnInteger, ByVal Shift As Integer)
    HandleShortcutKey KeyCode, Shift
End Sub

Private Sub chkProp0_KeyDown(ByVal KeyCode As MSForms.ReturnInteger, ByVal Shift As Integer)
    HandleShortcutKey KeyCode, Shift
End Sub

Private Sub chkProp1_KeyDown(ByVal KeyCode As MSForms.ReturnInteger, ByVal Shift As Integer)
    HandleShortcutKey KeyCode, Shift
End Sub

Private Sub chkProp2_KeyDown(ByVal KeyCode As MSForms.ReturnInteger, ByVal Shift As Integer)
    HandleShortcutKey KeyCode, Shift
End Sub

Private Sub chkProp3_KeyDown(ByVal KeyCode As MSForms.ReturnInteger, ByVal Shift As Integer)
    HandleShortcutKey KeyCode, Shift
End Sub

Private Sub chkProp4_KeyDown(ByVal KeyCode As MSForms.ReturnInteger, ByVal Shift As Integer)
    HandleShortcutKey KeyCode, Shift
End Sub

Private Sub chkProp5_KeyDown(ByVal KeyCode As MSForms.ReturnInteger, ByVal Shift As Integer)
    HandleShortcutKey KeyCode, Shift
End Sub

Private Sub chkProp6_KeyDown(ByVal KeyCode As MSForms.ReturnInteger, ByVal Shift As Integer)
    HandleShortcutKey KeyCode, Shift
End Sub

Private Sub chkProp7_KeyDown(ByVal KeyCode As MSForms.ReturnInteger, ByVal Shift As Integer)
    HandleShortcutKey KeyCode, Shift
End Sub

Private Sub chkProp8_KeyDown(ByVal KeyCode As MSForms.ReturnInteger, ByVal Shift As Integer)
    HandleShortcutKey KeyCode, Shift
End Sub

Private Sub chkProp9_KeyDown(ByVal KeyCode As MSForms.ReturnInteger, ByVal Shift As Integer)
    HandleShortcutKey KeyCode, Shift
End Sub

Private Sub btnLangText_Click()
    btnLang_Click
End Sub

Private Sub btnSelectAllText_Click()
    btnSelectAll_Click
End Sub

Private Sub btnResetText_Click()
    btnReset_Click
End Sub

Private Sub btnSaveGroupText_Click()
    btnSaveGroup_Click
End Sub

Private Sub btnDeleteGroupText_Click()
    btnDeleteGroup_Click
End Sub

Private Sub btnPickBasisText_Click()
    btnPickBasis_Click
End Sub

Private Sub btnPickConcText_Click()
    btnPickConc_Click
End Sub

Private Sub btnPickTempText_Click()
    btnPickTemp_Click
End Sub

Private Sub btnPickTargetText_Click()
    btnPickTarget_Click
End Sub

Private Sub btnInsertText_Click()
    btnInsert_Click
End Sub

Private Sub btnInsertValueText_Click()
    btnInsertValue_Click
End Sub

Private Sub btnCloseText_Click()
    btnClose_Click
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


Public Function BuildFormulaFromInputs() As String
    BuildFormulaFromInputs = BuildCurrentFormula()
End Function

Public Function ResultFromInputs() As String
    ResultFromInputs = lblResultValue.Caption
End Function

Public Function ResultUnitFromInputs() As String
    ResultUnitFromInputs = lblResultUnit.Caption
End Function
