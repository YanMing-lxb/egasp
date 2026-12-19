Option Explicit

Private Declare PtrSafe Function LoadLibraryExW Lib "kernel32" (ByVal name As LongPtr, ByVal reserved As LongPtr, ByVal flags As Long) As LongPtr
Private Declare PtrSafe Function GetModuleHandleW Lib "kernel32" (ByVal name As LongPtr) As LongPtr
Private Declare PtrSafe Function GetModuleFileNameW Lib "kernel32" (ByVal handle As LongPtr, ByVal name As LongPtr, ByVal capacity As Long) As Long
Private Declare PtrSafe Function ShellExecuteW Lib "shell32" (ByVal window As LongPtr, ByVal operation As LongPtr, ByVal file As LongPtr, ByVal parameters As LongPtr, ByVal directory As LongPtr, ByVal showWindow As Long) As LongPtr
Private Declare PtrSafe Function egasp_abi_version Lib "egasp_bridge.dll" () As Long
Private Declare PtrSafe Function egasp_query Lib "egasp_bridge.dll" (ByVal prop As Long, ByVal basis As Long, ByVal fraction As Double, ByVal temperature As Double, ByVal unit As Long, ByRef result As Double) As Long

Private Const LOAD_FLAGS As Long = &H900
Private Const BRIDGE_ABI As Long = 3
Private Const HELP_FILE As String = "EGASP-Spreadsheet-Help.html"
Private Const FALLBACK_HELP_DIR As String = "\Programs\EGASP\"
Private mReady As Boolean

Private Function ModuleMatches(ByVal handle As LongPtr, ByVal expected As String) As Boolean
    Dim path As String
    Dim length As Long
    path = String$(32768, vbNullChar)
    length = GetModuleFileNameW(handle, StrPtr(path), Len(path))
    If length > 0 And length < Len(path) Then
        ModuleMatches = (StrComp(Left$(path, length), expected, vbTextCompare) = 0)
    End If
End Function

Private Function EnsureBridge() As Boolean
    On Error GoTo Failed
    If mReady Then
        EnsureBridge = True
        Exit Function
    End If
#If Win64 Then
    Dim bridgePath As String
    Dim pythonName As String
    Dim pythonPath As String
    Dim handle As LongPtr

    bridgePath = ThisWorkbook.Path & "\egasp_bridge.dll"
    pythonName = "__EGASP_PYTHON_DLL__"
    pythonPath = ThisWorkbook.Path & "\" & pythonName
    handle = GetModuleHandleW(StrPtr(pythonName))
    If handle <> 0 Then
        If Not ModuleMatches(handle, pythonPath) Then Exit Function
    End If

    handle = GetModuleHandleW(StrPtr("egasp_bridge.dll"))
    If handle = 0 Then handle = LoadLibraryExW(StrPtr(bridgePath), 0, LOAD_FLAGS)
    If handle = 0 Then Exit Function
    If Not ModuleMatches(handle, bridgePath) Then Exit Function
    If egasp_abi_version() <> BRIDGE_ABI Then Exit Function
    handle = GetModuleHandleW(StrPtr(pythonName))
    If handle = 0 Then Exit Function
    If Not ModuleMatches(handle, pythonPath) Then Exit Function
    mReady = True
    EnsureBridge = True
#End If
    Exit Function
Failed:
    EnsureBridge = False
End Function

Private Function IsFiniteDouble(ByVal value As Double) As Boolean
    On Error GoTo NotFinite
    ' NaN fails value = value; +/-Inf is outside the finite Double range.
    IsFiniteDouble = (value = value) And (Abs(value) <= 1.79769313486231E+308)
    Exit Function
NotFinite:
    IsFiniteDouble = False
End Function

Private Function ResolveHelpPath() As String
    Dim candidate As String
    candidate = ThisWorkbook.Path & "\" & HELP_FILE
    If Dir(candidate) <> "" Then
        ResolveHelpPath = candidate
        Exit Function
    End If
    candidate = Environ("LOCALAPPDATA") & FALLBACK_HELP_DIR & HELP_FILE
    If Dir(candidate) <> "" Then ResolveHelpPath = candidate
End Function

Public Function EGASP(ByVal hOut As String, Optional ByVal basis As Variant, Optional ByVal conc As Variant, Optional ByVal temp As Variant, Optional ByVal unit As String = "C") As Variant
    On Error GoTo Failed
    Dim prop As Long
    Dim basisCode As Long
    Dim unitCode As Long
    Dim temperature As Double
    Dim fraction As Double
    Dim value As Double

    Select Case LCase$(hOut)
        Case "rho", "density": prop = 1
        Case "cp", "specific_heat": prop = 2
        Case "h", "enthalpy": prop = 3
        Case "k", "thermal_conductivity": prop = 4
        Case "mu", "viscosity": prop = 5
        Case "s", "entropy": prop = 10
        Case "tf", "freezing", "freezing_point": prop = 6
        Case "tb", "boiling", "boiling_point": prop = 7
        Case "mf", "wm", "mass", "mass_fraction", "mass_concentration": prop = 8
        Case "vf", "vol", "phi", "volume", "volume_fraction", "volume_concentration": prop = 9
        Case Else: GoTo Failed
    End Select

    If IsMissing(basis) Or IsEmpty(basis) Or Len(Trim$(CStr(basis))) = 0 Then
        basisCode = 1
    Else
        Select Case LCase$(CStr(basis))
            Case "vf", "volume", "v": basisCode = 1
            Case "mf", "mass", "m": basisCode = 2
            Case Else: GoTo Failed
        End Select
    End If

    Select Case UCase$(unit)
        Case "C": unitCode = 1
        Case "K": unitCode = 2
        Case Else: GoTo Failed
    End Select

    If IsMissing(conc) Or IsEmpty(conc) Or Not IsNumeric(conc) Then GoTo Failed
    fraction = CDbl(conc)
    If Not IsFiniteDouble(fraction) Then GoTo Failed

    If IsMissing(temp) Or IsEmpty(temp) Then
        temperature = 25
        If unitCode = 2 Then temperature = 298.15
    Else
        If Not IsNumeric(temp) Then GoTo Failed
        temperature = CDbl(temp)
        If Not IsFiniteDouble(temperature) Then GoTo Failed
    End If

    If Not EnsureBridge() Then GoTo Failed
    Select Case egasp_query(prop, basisCode, fraction, temperature, unitCode, value)
        Case 1: EGASP = value
        Case 3: EGASP = CVErr(xlErrNum)
        Case 4: EGASP = CVErr(xlErrNA)
        Case Else: GoTo Failed
    End Select
    Exit Function
Failed:
    EGASP = CVErr(xlErrValue)
End Function

Public Sub EGASP_HelpRibbon(ByVal control As Object)
    Dim helpPath As String
    helpPath = ResolveHelpPath()
    If Len(helpPath) = 0 Then
        MsgBox "EGASP help file is missing. Please rerun the installer to repair the EGASP add-in.", vbExclamation, "EGASP"
        Exit Sub
    End If
    If ShellExecuteW(0, StrPtr("open"), StrPtr(helpPath), 0, 0, 1) <= 32 Then
        MsgBox "Could not open the EGASP spreadsheet help:" & vbCrLf & helpPath, vbExclamation, "EGASP"
    End If
End Sub

' ---------------------------------------------------------------------------
' Ribbon entry point for the visual formula builder. The panel runs an
' external state loop so a pick button can hide it, collect a Range with
' Application.InputBox, and return without re-entering the modal dialog.
' ---------------------------------------------------------------------------

Public Sub EGASP_OpenQueryPanel(ByVal control As Object)
    On Error GoTo Failed
    If ActiveWorkbook Is Nothing Then
        MsgBox PanelText("no_workbook"), vbExclamation, "EGASP"
        Exit Sub
    End If
    If ActiveSheet Is Nothing Then
        MsgBox PanelText("no_sheet"), vbExclamation, "EGASP"
        Exit Sub
    End If
    If Not (TypeOf ActiveSheet Is Worksheet) Then
        MsgBox PanelText("no_sheet"), vbExclamation, "EGASP"
        Exit Sub
    End If
    If ActiveSheet.ProtectContents Then
        MsgBox PanelText("protected"), vbExclamation, "EGASP"
        Exit Sub
    End If
    Load frmEGASPQuery
    ' WPS shows a UserForm as soon as it is loaded (Visible=True); a later modal
    ' Show then fails with error 400. Hide it first so Show works on both hosts.
    If frmEGASPQuery.Visible Then frmEGASPQuery.Hide
    frmEGASPQuery.PrepareForOpen
    Do
        frmEGASPQuery.Show
        If frmEGASPQuery.CloseRequested Then Exit Do
        If Not frmEGASPQuery.HasPendingPick Then Exit Do
        frmEGASPQuery.ExecutePendingPick
    Loop
    ' Keep the panel loaded so the next open only resets its state and
    ' skips UserForm_Initialize, theme setup and registry parsing.
    Exit Sub
Failed:
    On Error Resume Next
    Unload frmEGASPQuery
    MsgBox PanelText("panel_error"), vbExclamation, "EGASP"
End Sub
