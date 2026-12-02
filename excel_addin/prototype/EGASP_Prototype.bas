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

Public Function EG_RHO(ByVal concType As String, ByVal concValue As Double, ByVal temp As Double) As Variant
    On Error GoTo Failed
    Dim number As Long
    Dim value As Double
    Select Case LCase$(concType)
        Case "", "v", "volume": number = 1
        Case "m", "mass": number = 2
        Case Else
            EG_RHO = CVErr(xlErrValue)
            Exit Function
    End Select
    If Not EnsureBridge() Then GoTo Failed
    Select Case egasp_eval(1, number, concValue, temp, value)
        Case 1: EG_RHO = value
        Case 3: EG_RHO = CVErr(xlErrNum)
        Case 4: EG_RHO = CVErr(xlErrNA)
        Case Else: EG_RHO = CVErr(xlErrValue)
    End Select
    Exit Function
Failed:
    EG_RHO = CVErr(xlErrValue)
End Function

Public Function EG_INITIALIZE() As String
    Dim result As Variant
    result = EG_RHO("volume", 0.5, 25)
    If IsError(result) Then
        EG_INITIALIZE = "EGASP: " & mError & " [" & mBridgePath & "]"
    Else
        EG_INITIALIZE = "EGASP ABI 1: " & result & " kg/m3 [" & mBridgePath & "]"
    End If
End Function
