Option Explicit

Private Declare PtrSafe Function LoadLibraryExW Lib "kernel32" (ByVal name As LongPtr, ByVal reserved As LongPtr, ByVal flags As Long) As LongPtr
Private Declare PtrSafe Function GetModuleHandleW Lib "kernel32" (ByVal name As LongPtr) As LongPtr
Private Declare PtrSafe Function GetModuleFileNameW Lib "kernel32" (ByVal handle As LongPtr, ByVal name As LongPtr, ByVal capacity As Long) As Long
Private Declare PtrSafe Function ShellExecuteW Lib "shell32" (ByVal window As LongPtr, ByVal operation As LongPtr, ByVal file As LongPtr, ByVal parameters As LongPtr, ByVal directory As LongPtr, ByVal showWindow As Long) As LongPtr
Private Declare PtrSafe Function egasp_abi_version Lib "egasp_bridge.dll" () As Long
Private Declare PtrSafe Function egasp_query Lib "egasp_bridge.dll" (ByVal prop As Long, ByVal basis As Long, ByVal fraction As Double, ByVal temperature As Double, ByVal unit As Long, ByRef result As Double) As Long

Private Const LOAD_FLAGS As Long = &H900
Private Const BRIDGE_ABI As Long = 2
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
    pythonName = "python315.dll"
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

Public Function EGASP(ByVal hOut As String, Optional ByVal basis As Variant, Optional ByVal conc As Variant, Optional ByVal temp As Variant, Optional ByVal unit As String = "C") As Variant
    On Error GoTo Failed
    Dim prop As Long
    Dim basisCode As Long
    Dim unitCode As Long
    Dim temperature As Double
    Dim value As Double
    Select Case LCase$(hOut)
        Case "rho", "density": prop = 1
        Case "cp", "specific_heat": prop = 2
        Case "h", "enthalpy": prop = 3
        Case "k", "thermal_conductivity": prop = 4
        Case "mu", "viscosity": prop = 5
        Case "tf", "freezing", "freezing_point": prop = 6
        Case "tb", "boiling", "boiling_point": prop = 7
        Case "mf", "wm", "mass", "mass_fraction", "mass_concentration": prop = 8
        Case "vf", "vol", "phi", "volume", "volume_fraction", "volume_concentration": prop = 9
        Case Else: GoTo Failed
    End Select
    If IsMissing(basis) Or IsEmpty(basis) Then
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
    If IsMissing(conc) Or IsEmpty(conc) Then GoTo Failed
    If IsMissing(temp) Or IsEmpty(temp) Then
        If prop < 6 Then GoTo Failed
        temperature = 25
        If unitCode = 2 Then temperature = 298.15
    Else
        temperature = CDbl(temp)
    End If
    If Not EnsureBridge() Then GoTo Failed
    Select Case egasp_query(prop, basisCode, CDbl(conc), temperature, unitCode, value)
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
    helpPath = ThisWorkbook.Path & "\EGASP-Spreadsheet-Help.html"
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
    Do
        frmEGASPQuery.Show
        If frmEGASPQuery.CloseRequested Then Exit Do
        If Not frmEGASPQuery.HasPendingPick Then Exit Do
        frmEGASPQuery.ExecutePendingPick
    Loop
    Unload frmEGASPQuery
    Exit Sub
Failed:
    On Error Resume Next
    Unload frmEGASPQuery
    MsgBox PanelText("panel_error"), vbExclamation, "EGASP"
End Sub
