Option Explicit

' Code-behind for frmEGASPQuery, the visual formula builder.
' The source is deliberately pure ASCII: every localized caption is built
' with ChrW$ at run time, so CP936 and CP1252 hosts show the same text.

Private Const PROP_COUNT As Long = 9

Private mChinese As Boolean
Private mLoading As Boolean
Private mPendingPick As String
Private mCloseRequested As Boolean
Private mHomeSheet As Worksheet
Private mCodes(0 To 8) As String
Private mZh(0 To 8) As String
Private mEn(0 To 8) As String
Private mUnits(0 To 8) As String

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
        Case "title"
            Zh = "EGASP " & W(&H7269) & W(&H6027) & W(&H67E5) & W(&H8BE2)
        Case "out"
            Zh = W(&H8F93) & W(&H51FA) & W(&H7269) & W(&H6027)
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
        Case "formula"
            Zh = W(&H516C) & W(&H5F0F) & W(&H9884) & W(&H89C8)
        Case "result"
            Zh = W(&H8BA1) & W(&H7B97) & W(&H7ED3) & W(&H679C)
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
        Case "hint"
            Zh = W(&H9009) & W(&H62E9) & W(&H7269) & W(&H6027) & W(&H4E0E) & W(&H53C2) & W(&H6570) & W(&H540E) & W(&HFF0C) & W(&H516C) & W(&H5F0F) & W(&H4F1A) & W(&H5B9E) & W(&H65F6) & W(&H751F) & W(&H6210) & W(&H3002)
        Case "range_thermal"
            Zh = W(&H4F53) & W(&H79EF) & W(&H5206) & W(&H6570) & " 0.10-0.90" & W(&HFF1B) & W(&H6E29) & W(&H5EA6) & " -35~125 " & W(&HB0) & "C" & W(&HFF1B) & W(&H5355) & W(&H4F4D) & " "
        Case "range_fb"
            Zh = W(&H6D53) & W(&H5EA6) & " 0-0.95" & W(&HFF1B) & W(&H65E0) & W(&H9700) & W(&H6E29) & W(&H5EA6) & W(&HFF1B) & W(&H5355) & W(&H4F4D) & " "
        Case "range_ratio"
            Zh = W(&H6D53) & W(&H5EA6) & " 0-0.95" & W(&HFF1B) & W(&H65E0) & W(&H9700) & W(&H6E29) & W(&H5EA6) & W(&HFF1B) & W(&H65E0) & W(&H91CF) & W(&H7EB2)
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
    End Select
End Function

Private Function En(ByVal key As String) As String
    Select Case key
        Case "title": En = "EGASP Property Query"
        Case "out": En = "Output property"
        Case "basis": En = "Concentration basis"
        Case "cellref": En = "Cell reference"
        Case "conc": En = "Concentration"
        Case "temp": En = "Temperature"
        Case "unit": En = "Temperature unit"
        Case "absolute": En = "Absolute refs $A$1"
        Case "target": En = "Target cell"
        Case "formula": En = "Formula preview"
        Case "result": En = "Result"
        Case "keepopen": En = "Keep panel open after insert"
        Case "insert": En = "Insert formula"
        Case "insertvalue": En = "Insert value only"
        Case "close": En = "Close"
        Case "pick": En = "Pick"
        Case "lang": En = W(&H4E2D) & W(&H6587)
        Case "hint": En = "Choose a property and inputs; the formula updates live."
        Case "range_thermal": En = "Volume fraction 0.10-0.90; temperature -35 to 125 C; unit "
        Case "range_fb": En = "Fraction 0-0.95; no temperature needed; unit "
        Case "range_ratio": En = "Fraction 0-0.95; no temperature needed; dimensionless"
        Case "err_num": En = "Out of range (#NUM!)"
        Case "err_value": En = "Invalid input (#VALUE!)"
        Case "err_na": En = "No data (#N/A)"
        Case "incomplete": En = "Inputs incomplete; cannot calculate."
        Case "temp_missing": En = "This property needs a temperature."
        Case "basis_invalid": En = "Basis must be vf, mf, or a valid cell reference."
        Case "no_value": En = "No valid numeric result for these inputs."
        Case "target_invalid": En = "Invalid target cell address."
        Case "inserted": En = "Formula inserted."
        Case "value_inserted": En = "Value inserted."
        Case "pick_prompt": En = "Select a cell or range"
        Case "rho": En = "Density"
        Case "cp": En = "Specific heat"
        Case "h": En = "Enthalpy"
        Case "k": En = "Thermal conductivity"
        Case "mu": En = "Viscosity"
        Case "tf": En = "Freezing point"
        Case "tb": En = "Boiling point"
        Case "mf": En = "Mass fraction"
        Case "vf": En = "Volume fraction"
    End Select
End Function

Private Sub InitProperties()
    mCodes(0) = "rho": mZh(0) = Zh("rho"): mEn(0) = En("rho"): mUnits(0) = "kg/m" & W(&HB3)
    mCodes(1) = "cp": mZh(1) = Zh("cp"): mEn(1) = En("cp"): mUnits(1) = "J/(kg" & W(&HB7) & "K)"
    mCodes(2) = "h": mZh(2) = Zh("h"): mEn(2) = En("h"): mUnits(2) = "J/kg"
    mCodes(3) = "k": mZh(3) = Zh("k"): mEn(3) = En("k"): mUnits(3) = "W/(m" & W(&HB7) & "K)"
    mCodes(4) = "mu": mZh(4) = Zh("mu"): mEn(4) = En("mu"): mUnits(4) = "Pa" & W(&HB7) & "s"
    mCodes(5) = "tf": mZh(5) = Zh("tf"): mEn(5) = En("tf"): mUnits(5) = W(&HB0) & "C / K"
    mCodes(6) = "tb": mZh(6) = Zh("tb"): mEn(6) = En("tb"): mUnits(6) = W(&HB0) & "C / K"
    mCodes(7) = "mf": mZh(7) = Zh("mf"): mEn(7) = En("mf"): mUnits(7) = "-"
    mCodes(8) = "vf": mZh(8) = Zh("vf"): mEn(8) = En("vf"): mUnits(8) = "-"
End Sub

Private Function PropName(ByVal index As Long) As String
    If mChinese Then
        PropName = mZh(index)
    Else
        PropName = mEn(index)
    End If
End Function

Private Function UnitOf(ByVal index As Long) As String
    UnitOf = mUnits(index)
End Function

Private Function CodeIndex(ByVal code As String) As Long
    Dim index As Long
    For index = 0 To PROP_COUNT - 1
        If mCodes(index) = LCase$(code) Then
            CodeIndex = index
            Exit Function
        End If
    Next index
    CodeIndex = 0
End Function

Private Function CurrentCode() As String
    Dim index As Long
    index = cboOut.ListIndex
    If index < 0 Or index > PROP_COUNT - 1 Then index = 0
    CurrentCode = mCodes(index)
End Function

Private Function CurrentUnit() As String
    If UCase$(cboUnit.Value) = "K" Then
        CurrentUnit = "K"
    Else
        CurrentUnit = "C"
    End If
End Function

Private Function CurrentBasis() As String
    If chkCellBasis.Value = True Then
        CurrentBasis = Trim$(txtBasis.Text)
    Else
        CurrentBasis = Trim$(cboBasis.Value)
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

Private Sub ApplyLanguage()
    Me.Caption = L("title")
    lblTitle.Caption = L("title")
    lblOut.Caption = L("out")
    lblBasis.Caption = L("basis")
    chkCellBasis.Caption = L("cellref")
    lblConc.Caption = L("conc")
    lblTemp.Caption = L("temp")
    lblUnit.Caption = L("unit")
    chkAbsolute.Caption = L("absolute")
    lblTarget.Caption = L("target")
    lblFormula.Caption = L("formula")
    lblResult.Caption = L("result")
    chkKeepOpen.Caption = L("keepopen")
    btnInsert.Caption = L("insert")
    btnInsertValue.Caption = L("insertvalue")
    btnClose.Caption = L("close")
    btnPickBasis.Caption = L("pick")
    btnPickConc.Caption = L("pick")
    btnPickTemp.Caption = L("pick")
    btnPickTarget.Caption = L("pick")
    btnLang.Caption = L("lang")
End Sub

Private Sub FillOutputs()
    Dim wasLoading As Boolean
    Dim index As Long
    Dim selected As Long
    wasLoading = mLoading
    mLoading = True
    selected = cboOut.ListIndex
    If selected < 0 Then selected = 0
    cboOut.Clear
    For index = 0 To PROP_COUNT - 1
        cboOut.AddItem PropName(index) & " (" & mCodes(index) & ")  [" & UnitOf(index) & "]"
    Next index
    cboOut.ListIndex = selected
    mLoading = wasLoading
End Sub

Private Sub UpdateInfo()
    Dim code As String
    code = CurrentCode()
    Select Case code
        Case "tf", "tb"
            lblOutInfo.Caption = L("range_fb") & UnitOf(CodeIndex(code))
        Case "mf", "vf"
            lblOutInfo.Caption = L("range_ratio")
        Case Else
            lblOutInfo.Caption = L("range_thermal") & UnitOf(CodeIndex(code))
    End Select
End Sub

Private Sub UpdateControls()
    Dim code As String
    Dim useCell As Boolean
    code = CurrentCode()
    txtTemp.Enabled = NeedsTemperature(code)
    btnPickTemp.Enabled = NeedsTemperature(code)
    cboUnit.Enabled = NeedsUnit(code)
    useCell = (chkCellBasis.Value = True)
    cboBasis.Enabled = Not useCell
    txtBasis.Enabled = useCell
    btnPickBasis.Enabled = useCell
End Sub

Private Sub Hint(ByVal message As String, ByVal isError As Boolean)
    lblHint.Caption = message
    If isError Then
        lblHint.ForeColor = RGB(192, 0, 0)
    Else
        lblHint.ForeColor = RGB(64, 64, 64)
    End If
End Sub

Private Function BuildCurrentFormula() As String
    Dim basis As String
    basis = CurrentBasis()
    If basis = "" Then Exit Function
    BuildCurrentFormula = EGASP_BuildFormula(CurrentCode(), basis, txtConc.Text, txtTemp.Text, CurrentUnit())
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

Private Function ComputePreview(ByRef state As String) As Variant
    Dim code As String
    Dim basis As String
    Dim concValue As Variant
    Dim tempValue As Variant
    Dim ok As Boolean
    state = "incomplete"
    code = CurrentCode()
    basis = ResolveBasis(ok)
    If Not ok Then
        state = "basis"
        Exit Function
    End If
    If Not ResolveNumber(txtConc.Text, concValue) Then Exit Function
    If NeedsTemperature(code) Then
        If Trim$(txtTemp.Text) = "" Then
            state = "temp"
            Exit Function
        End If
        If Not ResolveNumber(txtTemp.Text, tempValue) Then Exit Function
    Else
        tempValue = Empty
    End If
    state = "ok"
    ComputePreview = EGASP(code, basis, concValue, tempValue, CurrentUnit())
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

Private Function FormatResult(ByVal value As Double, ByVal code As String) As String
    Dim digits As Long
    Select Case code
        Case "rho": digits = 2
        Case "cp": digits = 1
        Case "h": digits = 0
        Case "k": digits = 4
        Case "mu": digits = 6
        Case "tf", "tb": digits = 2
        Case "mf", "vf": digits = 4
        Case Else: digits = 4
    End Select
    If digits = 0 Then
        FormatResult = Format$(value, "0") & " " & ResultUnit(code)
    Else
        FormatResult = Format$(value, "0." & String$(digits, "0")) & " " & ResultUnit(code)
    End If
End Function

Private Function ResultUnit(ByVal code As String) As String
    Select Case code
        Case "tf", "tb"
            If CurrentUnit() = "K" Then
                ResultUnit = "K"
            Else
                ResultUnit = W(&HB0) & "C"
            End If
        Case Else
            ResultUnit = UnitOf(CodeIndex(code))
    End Select
End Function

Private Sub RefreshPreview()
    Dim formula As String
    Dim state As String
    Dim result As Variant
    If mLoading Then Exit Sub
    formula = BuildCurrentFormula()
    txtFormula.Text = formula
    result = ComputePreview(state)
    Select Case state
        Case "basis"
            lblResultValue.Caption = "-"
            Hint L("basis_invalid"), True
        Case "temp"
            lblResultValue.Caption = "-"
            Hint L("temp_missing"), True
        Case "ok"
            If IsError(result) Then
                lblResultValue.Caption = ErrorText(result)
                Hint ErrorText(result), True
            Else
                lblResultValue.Caption = FormatResult(CDbl(result), CurrentCode())
                Hint L("hint"), False
            End If
        Case Else
            lblResultValue.Caption = "-"
            Hint L("incomplete"), True
    End Select
End Sub

Private Sub LoadFromActiveCell()
    Dim formula As String
    Dim hOut As String
    Dim basis As String
    Dim conc As String
    Dim temp As String
    Dim unit As String
    Dim basisCode As String
    Dim index As Long
    Dim wasLoading As Boolean
    On Error Resume Next
    formula = ActiveCell.Formula
    On Error GoTo 0
    If formula = "" Then Exit Sub
    If Not EGASP_ParseFormula(formula, hOut, basis, conc, temp, unit) Then Exit Sub
    wasLoading = mLoading
    mLoading = True
    For index = 0 To PROP_COUNT - 1
        If mCodes(index) = LCase$(hOut) Then cboOut.ListIndex = index
    Next index
    basisCode = EGASP_CanonicalBasis(basis)
    If basisCode <> "" Then
        chkCellBasis.Value = False
        cboBasis.Value = basisCode
        txtBasis.Text = ""
    Else
        chkCellBasis.Value = True
        txtBasis.Text = basis
    End If
    txtConc.Text = conc
    txtTemp.Text = temp
    If UCase$(unit) = "K" Then
        cboUnit.Value = "K"
    Else
        cboUnit.Value = "C"
    End If
    mLoading = wasLoading
    UpdateInfo
    UpdateControls
End Sub

Private Sub ConfigureRuntime()
    cboOut.Style = 2
    cboBasis.Style = 2
    cboUnit.Style = 2
    txtFormula.MultiLine = True
    txtFormula.ScrollBars = 2
    txtFormula.Locked = True
    txtFormula.TabStop = False
    btnInsert.Default = True
    btnClose.Cancel = True
    lblTitle.Font.Bold = True
    lblTitle.Font.Size = 12
    lblResultValue.Font.Bold = True
    lblHint.ForeColor = RGB(64, 64, 64)
End Sub

Private Sub UserForm_Initialize()
    mLoading = True
    mPendingPick = ""
    mCloseRequested = False
    mChinese = DetectChinese()
    On Error Resume Next
    Set mHomeSheet = ActiveSheet
    On Error GoTo 0
    ConfigureRuntime
    InitProperties
    ApplyLanguage
    FillOutputs
    cboBasis.Clear
    cboBasis.AddItem "vf"
    cboBasis.AddItem "mf"
    cboBasis.ListIndex = 0
    cboUnit.Clear
    cboUnit.AddItem "C"
    cboUnit.AddItem "K"
    cboUnit.ListIndex = 0
    chkAbsolute.Value = True
    chkCellBasis.Value = False
    chkKeepOpen.Value = False
    txtBasis.Text = ""
    txtConc.Text = "0.5"
    txtTemp.Text = "25"
    On Error Resume Next
    txtTarget.Text = ActiveCell.Address
    On Error GoTo 0
    If txtTarget.Text = "" Then txtTarget.Text = "$A$1"
    LoadFromActiveCell
    UpdateInfo
    UpdateControls
    mLoading = False
    RefreshPreview
End Sub

Private Sub btnLang_Click()
    mChinese = Not mChinese
    ApplyLanguage
    FillOutputs
    UpdateInfo
    UpdateControls
    RefreshPreview
End Sub

Private Sub cboOut_Change()
    If mLoading Then Exit Sub
    Dim code As String
    code = CurrentCode()
    If (code = "vf" Or code = "mf") And chkCellBasis.Value <> True Then
        If LCase$(cboBasis.Value) = code Then
            If code = "vf" Then
                cboBasis.Value = "mf"
            Else
                cboBasis.Value = "vf"
            End If
        End If
    End If
    UpdateInfo
    UpdateControls
    RefreshPreview
End Sub

Private Sub cboBasis_Change()
    RefreshPreview
End Sub

Private Sub chkCellBasis_Change()
    UpdateControls
    RefreshPreview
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
    UpdateInfo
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

Private Sub btnInsert_Click()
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
    mCloseRequested = True
    Me.Hide
End Sub

Private Sub UserForm_QueryClose(Cancel As Integer, CloseMode As Integer)
    If CloseMode = 0 Then
        Cancel = True
        RequestClose
    End If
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

Public Sub SetInputsForTest(ByVal code As String, ByVal basis As String, ByVal conc As String, ByVal temp As String, ByVal unit As String)
    Dim index As Long
    Dim wasLoading As Boolean
    Dim canonicalCode As String
    Dim canonicalBasis As String
    wasLoading = mLoading
    mLoading = True
    canonicalCode = EGASP_CanonicalProperty(code)
    For index = 0 To PROP_COUNT - 1
        If mCodes(index) = canonicalCode Then cboOut.ListIndex = index
    Next index
    canonicalBasis = EGASP_CanonicalBasis(basis)
    If canonicalBasis <> "" Then
        chkCellBasis.Value = False
        cboBasis.Value = canonicalBasis
        txtBasis.Text = ""
    Else
        chkCellBasis.Value = True
        txtBasis.Text = basis
    End If
    txtConc.Text = conc
    txtTemp.Text = temp
    If UCase$(unit) = "K" Then
        cboUnit.Value = "K"
    Else
        cboUnit.Value = "C"
    End If
    UpdateInfo
    UpdateControls
    mLoading = wasLoading
    RefreshPreview
End Sub
