Option Explicit

Private Declare PtrSafe Function LoadLibraryExW Lib "kernel32" (ByVal name As LongPtr, ByVal reserved As LongPtr, ByVal flags As Long) As LongPtr
Private Declare PtrSafe Function GetModuleHandleW Lib "kernel32" (ByVal name As LongPtr) As LongPtr
Private Declare PtrSafe Function GetModuleFileNameW Lib "kernel32" (ByVal handle As LongPtr, ByVal name As LongPtr, ByVal capacity As Long) As Long
Private Declare PtrSafe Function egasp_abi_version Lib "egasp_bridge.dll" () As Long
Private Declare PtrSafe Function egasp_eval Lib "egasp_bridge.dll" (ByVal prop As Long, ByVal concType As Long, ByVal fraction As Double, ByVal tempC As Double, ByRef result As Double) As Long

Private Const LOAD_FLAGS As Long = &H900
Private mReady As Boolean
Private mBridgePath As String
Private mError As String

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
    Dim pythonName As String
    Dim pythonPath As String
    Dim handle As LongPtr
    Dim status As Long

    mBridgePath = ThisWorkbook.Path & "\egasp_bridge.dll"
    pythonName = "python315.dll"
    pythonPath = ThisWorkbook.Path & "\" & pythonName
    handle = GetModuleHandleW(StrPtr(pythonName))
    If handle <> 0 Then
        If Not ModuleMatches(handle, pythonPath) Then
            mError = "A different python315.dll is already loaded"
            Exit Function
        End If
    End If

    handle = GetModuleHandleW(StrPtr("egasp_bridge.dll"))
    If handle = 0 Then handle = LoadLibraryExW(StrPtr(mBridgePath), 0, LOAD_FLAGS)
    If handle = 0 Then
        status = Err.LastDllError
        mError = "Cannot load bridge or its dependencies (Windows error " & status & ")"
        Exit Function
    End If
    If Not ModuleMatches(handle, mBridgePath) Then
        mError = "A different egasp_bridge.dll is already loaded"
        Exit Function
    End If
    If egasp_abi_version() <> 1 Then
        mError = "Python initialization failed or ABI version is incompatible"
        Exit Function
    End If
    handle = GetModuleHandleW(StrPtr(pythonName))
    If handle = 0 Then
        mError = "Cannot identify the Python runtime"
        Exit Function
    End If
    If Not ModuleMatches(handle, pythonPath) Then
        mError = "Bridge loaded Python from another directory"
        Exit Function
    End If
    mError = vbNullString
    mReady = True
    EnsureBridge = True
#Else
    mError = "EGASP requires an x64 spreadsheet host"
#End If
    Exit Function
Failed:
    mError = Err.Description
End Function

Private Function QueryProperty(ByVal prop As Long, ByVal concType As String, ByVal concValue As Double, ByVal temp As Double) As Variant
    On Error GoTo Failed
    Dim number As Long
    Dim value As Double
    Select Case LCase$(concType)
        Case "", "v", "volume": number = 1
        Case "m", "mass": number = 2
        Case Else
            QueryProperty = CVErr(xlErrValue)
            Exit Function
    End Select
    If Not EnsureBridge() Then GoTo Failed
    Select Case egasp_eval(prop, number, concValue, temp, value)
        Case 1: QueryProperty = value
        Case 3: QueryProperty = CVErr(xlErrNum)
        Case 4: QueryProperty = CVErr(xlErrNA)
        Case Else: QueryProperty = CVErr(xlErrValue)
    End Select
    Exit Function
Failed:
    QueryProperty = CVErr(xlErrValue)
End Function

Public Function EG_PROPERTY(ByVal propType As String, ByVal concType As String, ByVal concValue As Double, ByVal temp As Double) As Variant
    Dim prop As Long
    Select Case LCase$(propType)
        Case "rho", "density": prop = 1
        Case "cp", "specific_heat": prop = 2
        Case "h", "enthalpy": prop = 3
        Case "k", "thermal_conductivity": prop = 4
        Case "mu", "viscosity": prop = 5
        Case "freezing", "freezing_point": prop = 6
        Case "boiling", "boiling_point": prop = 7
        Case "mass", "mass_concentration": prop = 8
        Case "volume", "volume_concentration": prop = 9
        Case Else
            EG_PROPERTY = CVErr(xlErrValue)
            Exit Function
    End Select
    EG_PROPERTY = QueryProperty(prop, concType, concValue, temp)
End Function

Public Function EG_RHO(ByVal concType As String, ByVal concValue As Double, ByVal temp As Double) As Variant
    EG_RHO = QueryProperty(1, concType, concValue, temp)
End Function

Public Function EG_CP(ByVal concType As String, ByVal concValue As Double, ByVal temp As Double) As Variant
    EG_CP = QueryProperty(2, concType, concValue, temp)
End Function

Public Function EG_K(ByVal concType As String, ByVal concValue As Double, ByVal temp As Double) As Variant
    EG_K = QueryProperty(4, concType, concValue, temp)
End Function

Public Function EG_MU(ByVal concType As String, ByVal concValue As Double, ByVal temp As Double) As Variant
    EG_MU = QueryProperty(5, concType, concValue, temp)
End Function

Public Function EG_TF(ByVal concType As String, ByVal concValue As Double) As Variant
    EG_TF = QueryProperty(6, concType, concValue, 25)
End Function

Public Function EG_TB(ByVal concType As String, ByVal concValue As Double) As Variant
    EG_TB = QueryProperty(7, concType, concValue, 25)
End Function

Public Function EG_MASS(ByVal concType As String, ByVal concValue As Double, ByVal temp As Double) As Variant
    EG_MASS = QueryProperty(8, concType, concValue, temp)
End Function

Public Function EG_VOL(ByVal concType As String, ByVal concValue As Double, ByVal temp As Double) As Variant
    EG_VOL = QueryProperty(9, concType, concValue, temp)
End Function

Public Function EG_CACHE_STATUS() As String
    EG_CACHE_STATUS = "VBA result cache disabled (0 entries)"
End Function

Public Function EG_CLEAR_CACHE() As String
    EG_CLEAR_CACHE = EG_CACHE_STATUS()
End Function

Public Function EG_TOGGLE_CACHE(ByVal enabled As Boolean) As String
    EG_TOGGLE_CACHE = EG_CACHE_STATUS()
End Function

Public Function EG_INITIALIZE() As String
    Dim result As Variant
    result = EG_RHO("volume", 0.5, 25)
    If IsError(result) Then
        EG_INITIALIZE = "EGASP " & EGASP_BUILD_VERSION & ": " & mError & " [" & mBridgePath & "]"
    Else
        EG_INITIALIZE = "EGASP " & EGASP_BUILD_VERSION & " x64 / ABI 1 / CPython 3.15.2: " & result & " kg/m3 [" & mBridgePath & "]"
    End If
End Function

Public Sub EGASP_DiagnosticRibbon(ByVal control As Object)
    MsgBox EG_INITIALIZE(), vbInformation, "EGASP"
End Sub

Public Function EGASP_RepairLegacyLinks() As Long
    Dim target As Workbook
    Dim links As Variant
    Dim link As Variant
    Dim path As String
    Dim name As String
    Set target = Application.ActiveWorkbook
    If target Is Nothing Then Exit Function
    If target Is ThisWorkbook Then Exit Function
    links = target.LinkSources(xlExcelLinks)
    If Not IsArray(links) Then Exit Function

    For Each link In links
        path = Replace(CStr(link), "/", "\")
        name = LCase$(Mid$(path, InStrRev(path, "\") + 1))
        If name = "egasp addin.xlam" Or name = "egasp.xlam" Then
            If StrComp(path, ThisWorkbook.FullName, vbTextCompare) <> 0 Then
                target.ChangeLink CStr(link), ThisWorkbook.FullName, xlLinkTypeExcelLinks
                EGASP_RepairLegacyLinks = EGASP_RepairLegacyLinks + 1
            End If
        End If
    Next link
End Function

Public Sub EGASP_RepairLinksRibbon(ByVal control As Object)
    On Error GoTo Failed
    MsgBox "EGASP links updated: " & EGASP_RepairLegacyLinks() & ". Save the workbook to keep the changes.", vbInformation, "EGASP"
    Exit Sub
Failed:
    MsgBox Err.Description, vbExclamation, "EGASP"
End Sub
