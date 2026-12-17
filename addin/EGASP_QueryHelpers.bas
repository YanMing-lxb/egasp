Option Private Module

' Internal helpers for the visual formula builder. Option Private Module
' keeps every procedure here out of the worksheet function AutoComplete
' list and out of the Alt+F8 macro list; the procedures stay reachable
' from EGASP_Native and frmEGASPQuery inside this project.

Private Function UiChinese() As Boolean
    Dim languageId As Long
    On Error Resume Next
    languageId = Application.LanguageSettings.LanguageID(2)
    On Error GoTo 0
    If languageId = 0 Then
        UiChinese = True
        Exit Function
    End If
    Select Case languageId
        Case 2052, 1028, 3076, 4100
            UiChinese = True
    End Select
End Function

Private Function W(ByVal code As Long) As String
    W = ChrW$(code)
End Function

Public Function PanelText(ByVal key As String) As String
    If UiChinese() Then
        Select Case key
            Case "no_workbook"
                PanelText = W(&H8BF7) & W(&H5148) & W(&H6253) & W(&H5F00) & W(&H4E00) & W(&H4E2A) & W(&H5DE5) & W(&H4F5C) & W(&H7C3F) & W(&H3002)
            Case "no_sheet"
                PanelText = W(&H8BF7) & W(&H5148) & W(&H6FC0) & W(&H6D3B) & W(&H4E00) & W(&H4E2A) & W(&H5DE5) & W(&H4F5C) & W(&H8868) & W(&H3002)
            Case "protected"
                PanelText = W(&H5F53) & W(&H524D) & W(&H5DE5) & W(&H4F5C) & W(&H8868) & W(&H53D7) & W(&H4FDD) & W(&H62A4) & W(&HFF0C) & W(&H65E0) & W(&H6CD5) & W(&H63D2) & W(&H5165) & W(&H516C) & W(&H5F0F) & W(&H3002)
            Case "panel_error"
                PanelText = W(&H65E0) & W(&H6CD5) & W(&H6253) & W(&H5F00) & W(&H7269) & W(&H6027) & W(&H67E5) & W(&H8BE2) & W(&H9762) & W(&H677F) & W(&H3002)
        End Select
    Else
        Select Case key
            Case "no_workbook": PanelText = "Open a workbook first."
            Case "no_sheet": PanelText = "Activate a worksheet first."
            Case "protected": PanelText = "The active sheet is protected; cannot insert a formula."
            Case "panel_error": PanelText = "Could not open the property query panel."
        End Select
    End If
End Function

Private Function CleanArg(ByVal text As String) As String
    Dim value As String
    value = Trim$(text)
    If Left$(value, 1) = "=" Then value = Trim$(Mid$(value, 2))
    CleanArg = value
End Function

Public Function EGASP_CanonicalProperty(ByVal text As String) As String
    Select Case LCase$(CleanArg(text))
        Case "rho", "density": EGASP_CanonicalProperty = "rho"
        Case "cp", "specific_heat": EGASP_CanonicalProperty = "cp"
        Case "h", "enthalpy": EGASP_CanonicalProperty = "h"
        Case "k", "thermal_conductivity": EGASP_CanonicalProperty = "k"
        Case "mu", "viscosity": EGASP_CanonicalProperty = "mu"
        Case "s", "entropy": EGASP_CanonicalProperty = "s"
        Case "tf", "freezing", "freezing_point": EGASP_CanonicalProperty = "tf"
        Case "tb", "boiling", "boiling_point": EGASP_CanonicalProperty = "tb"
        Case "mf", "wm", "mass", "mass_fraction", "mass_concentration": EGASP_CanonicalProperty = "mf"
        Case "vf", "vol", "phi", "volume", "volume_fraction", "volume_concentration": EGASP_CanonicalProperty = "vf"
    End Select
End Function

Public Function EGASP_CanonicalBasis(ByVal text As String) As String
    Select Case LCase$(CleanArg(text))
        Case "vf", "volume", "v": EGASP_CanonicalBasis = "vf"
        Case "mf", "mass", "m": EGASP_CanonicalBasis = "mf"
    End Select
End Function

Public Function EGASP_IsReference(ByVal text As String) As Boolean
    Dim value As String
    Dim sheetPart As String
    Dim cellPart As String
    Dim bang As Long
    Dim index As Long
    Dim character As String
    Dim sawLetter As Boolean
    Dim sawDigit As Boolean
    value = CleanArg(text)
    If Len(value) = 0 Then Exit Function
    For index = 1 To Len(value)
        If Mid$(value, index, 1) = "!" Then bang = index
    Next index
    If bang > 0 Then
        sheetPart = Left$(value, bang - 1)
        cellPart = Mid$(value, bang + 1)
        If sheetPart = "" Or cellPart = "" Then Exit Function
        If Left$(sheetPart, 1) = "'" Then
            If Len(sheetPart) < 2 Then Exit Function
            If Right$(sheetPart, 1) <> "'" Then Exit Function
            sheetPart = Mid$(sheetPart, 2, Len(sheetPart) - 2)
        End If
        If sheetPart = "" Then Exit Function
        value = cellPart
    End If
    For index = 1 To Len(value)
        character = Mid$(value, index, 1)
        Select Case character
            Case "$", ":"
            Case "A" To "Z", "a" To "z"
                sawLetter = True
            Case "0" To "9"
                sawDigit = True
            Case Else
                Exit Function
        End Select
    Next index
    EGASP_IsReference = sawLetter And sawDigit
End Function

Public Function EGASP_NormalizeNumber(ByVal text As String) As String
    Dim value As String
    Dim isPercent As Boolean
    Dim number As Double
    Dim output As String
    Dim index As Long
    Dim character As String
    Dim digits As Long
    Dim dotPosition As Long
    value = CleanArg(text)
    If value = "" Then Exit Function
    If Right$(value, 1) = "%" Then
        isPercent = True
        value = Trim$(Left$(value, Len(value) - 1))
    End If
    If value = "" Then Exit Function
    ' Accept a plain decimal literal only: "." is always the separator, so
    ' the result does not depend on the Windows regional settings.
    For index = 1 To Len(value)
        character = Mid$(value, index, 1)
        Select Case character
            Case "0" To "9"
                digits = digits + 1
            Case "."
                If dotPosition > 0 Then Exit Function
                dotPosition = index
            Case "+", "-"
                If index > 1 Then Exit Function
            Case Else
                Exit Function
        End Select
    Next index
    If digits = 0 Then Exit Function
    number = Val(value)
    If isPercent Then number = number / 100
    output = Trim$(Str$(number))
    If Left$(output, 1) = "." Then output = "0" & output
    If Left$(output, 2) = "-." Then output = "-0" & Mid$(output, 2)
    EGASP_NormalizeNumber = output
End Function

Public Function EGASP_BuildFormula(ByVal hOut As String, ByVal basis As String, ByVal conc As String, ByVal temp As String, ByVal unit As String) As String
    Dim code As String
    Dim basisText As String
    Dim basisCode As String
    Dim concText As String
    Dim tempText As String
    Dim tempArg As String
    Dim unitText As String
    Dim tempIsF As Boolean
    Dim native As String
    code = EGASP_CanonicalProperty(hOut)
    If code = "" Then Exit Function
    basisText = CleanArg(basis)
    basisCode = EGASP_CanonicalBasis(basisText)
    If basisCode <> "" Then
        basisText = """" & basisCode & """"
    ElseIf basisText = "" Then
        Exit Function
    ElseIf Not EGASP_IsReference(basisText) Then
        Exit Function
    End If
    concText = CleanArg(conc)
    If concText = "" Then Exit Function
    If EGASP_NormalizeNumber(concText) <> "" Then
        concText = EGASP_NormalizeNumber(concText)
    ElseIf Not EGASP_IsReference(concText) Then
        Exit Function
    End If
    tempText = CleanArg(temp)
    If tempText <> "" Then
        If EGASP_NormalizeNumber(tempText) <> "" Then
            tempText = EGASP_NormalizeNumber(tempText)
        ElseIf Not EGASP_IsReference(tempText) Then
            Exit Function
        End If
    End If
    unitText = UCase$(CleanArg(unit))
    tempIsF = (unitText = "F")
    If unitText <> "K" Then unitText = "C"
    If tempIsF And tempText <> "" Then
        tempArg = "(" & tempText & "-32)*5/9"
    Else
        tempArg = tempText
    End If
    Select Case code
        Case "tf", "tb"
            If unitText = "K" Then
                native = "=EGASP(""" & code & """," & basisText & "," & concText & ",,""K"")"
            Else
                native = "=EGASP(""" & code & """," & basisText & "," & concText & ")"
            End If
        Case "mf", "vf"
            native = "=EGASP(""" & code & """," & basisText & "," & concText & ")"
        Case Else
            ' The six thermal properties cannot be evaluated without a temperature.
            If tempArg = "" Then Exit Function
            If unitText = "K" Then
                native = "=EGASP(""" & code & """," & basisText & "," & concText & "," & tempArg & ",""K"")"
            Else
                native = "=EGASP(""" & code & """," & basisText & "," & concText & "," & tempArg & ")"
            End If
    End Select
    If (code = "tf" Or code = "tb") And tempIsF Then
        native = native & "*9/5+32"
    End If
    EGASP_BuildFormula = native
End Function

Public Function EGASP_BuildFormulaWithSystem(ByVal hOut As String, ByVal basis As String, ByVal conc As String, ByVal temp As String, ByVal unit As String, ByVal unitSystem As String) As String
    Dim code As String
    Dim basisText As String
    Dim basisCode As String
    Dim concText As String
    Dim tempText As String
    Dim tempArg As String
    Dim unitText As String
    Dim system As String
    Dim native As String
    Dim tempIsF As Boolean
    code = EGASP_CanonicalProperty(hOut)
    If code = "" Then Exit Function
    basisText = CleanArg(basis)
    basisCode = EGASP_CanonicalBasis(basisText)
    If basisCode <> "" Then
        basisText = """" & basisCode & """"
    ElseIf basisText = "" Then
        Exit Function
    ElseIf Not EGASP_IsReference(basisText) Then
        Exit Function
    End If
    concText = CleanArg(conc)
    If concText = "" Then Exit Function
    If EGASP_NormalizeNumber(concText) <> "" Then
        concText = EGASP_NormalizeNumber(concText)
    ElseIf Not EGASP_IsReference(concText) Then
        Exit Function
    End If
    system = UCase$(Trim$(unitSystem))
    If system = "" Then system = "SI"
    unitText = UCase$(CleanArg(unit))
    tempIsF = (unitText = "F")
    If unitText <> "K" Then unitText = "C"
    If system = "SI_K" Or system = "STARCCM" Then
        unitText = "K"
        tempIsF = False
    End If
    If system = "IP" Then
        unitText = "C"
        tempIsF = True
    End If
    tempText = CleanArg(temp)
    If system = "IP" Then
        If tempText <> "" Then
            If EGASP_NormalizeNumber(tempText) <> "" Then
                tempText = EGASP_NormalizeNumber(tempText)
            ElseIf Not EGASP_IsReference(tempText) Then
                Exit Function
            End If
            tempArg = "(" & tempText & "-32)*5/9"
        End If
    Else
        If tempText <> "" Then
            If EGASP_NormalizeNumber(tempText) <> "" Then
                tempText = EGASP_NormalizeNumber(tempText)
            ElseIf Not EGASP_IsReference(tempText) Then
                Exit Function
            End If
        End If
        If tempIsF And tempText <> "" Then
            tempArg = "(" & tempText & "-32)*5/9"
        Else
            tempArg = tempText
        End If
    End If
    Select Case code
        Case "tf", "tb"
            If unitText = "K" Then
                native = "=EGASP(""" & code & """," & basisText & "," & concText & ",,""K"")"
            Else
                native = "=EGASP(""" & code & """," & basisText & "," & concText & ")"
            End If
        Case "mf", "vf"
            native = "=EGASP(""" & code & """," & basisText & "," & concText & ")"
        Case Else
            If tempArg = "" Then Exit Function
            If unitText = "K" Then
                native = "=EGASP(""" & code & """," & basisText & "," & concText & "," & tempArg & ",""K"")"
            Else
                native = "=EGASP(""" & code & """," & basisText & "," & concText & "," & tempArg & ")"
            End If
    End Select
    Select Case system
        Case "ENG"
            Select Case code
                Case "cp", "h", "s": native = native & "/1000"
                Case "mu": native = native & "*1000"
            End Select
        Case "IP"
            Select Case code
                Case "rho": native = native & "*0.0624279606"
                Case "cp": native = native & "/4186.8"
                Case "s": native = native & "/4186.8"
                Case "h": native = native & "/2326"
                Case "k": native = native & "*0.5777893165"
                Case "mu": native = native & "*1000"
            End Select
    End Select
    If (code = "tf" Or code = "tb") And tempIsF Then
        native = native & "*9/5+32"
    End If
    EGASP_BuildFormulaWithSystem = native
End Function

Private Function SplitArguments(ByVal text As String) As String()
    Dim parts() As String
    Dim buffer As String
    Dim index As Long
    Dim character As String
    Dim inQuote As Boolean
    Dim count As Long
    ReDim parts(0 To 7)
    For index = 1 To Len(text)
        character = Mid$(text, index, 1)
        If character = """" Then
            inQuote = Not inQuote
            buffer = buffer & character
        ElseIf character = "," And Not inQuote Then
            If count > UBound(parts) Then ReDim Preserve parts(0 To UBound(parts) * 2 + 1)
            parts(count) = Trim$(buffer)
            count = count + 1
            buffer = ""
        Else
            buffer = buffer & character
        End If
    Next index
    If count > UBound(parts) Then ReDim Preserve parts(0 To count)
    parts(count) = Trim$(buffer)
    ReDim Preserve parts(0 To count)
    SplitArguments = parts
End Function

Private Function Unquote(ByVal text As String) As String
    Dim value As String
    value = Trim$(text)
    If Len(value) >= 2 Then
        If Left$(value, 1) = """" And Right$(value, 1) = """" Then
            value = Mid$(value, 2, Len(value) - 2)
            value = Replace(value, """""", """")
        End If
    End If
    Unquote = value
End Function

Public Function EGASP_ParseFormula(ByVal formula As String, ByRef hOut As String, ByRef basis As String, ByRef conc As String, ByRef temp As String, ByRef unit As String, Optional ByRef unitSystem As String = "") As Boolean
    Dim value As String
    Dim inner As String
    Dim parts() As String
    Dim openPosition As Long
    Dim parsedBasis As String
    Dim wrappers As Variant
    Dim index As Long
    Dim tempInner As String
    Dim wrapper As String
    Dim detectedSystem As String
    Dim tempInF As Boolean
    wrappers = Array("*9/5+32", "*0.0624279606", "*0.5777893165", "/4186.8", "/2326", "*1000", "/1000")
    hOut = ""
    basis = ""
    conc = ""
    temp = ""
    unit = "C"
    unitSystem = ""
    value = Trim$(formula)
    If Left$(value, 1) = "=" Then value = Trim$(Mid$(value, 2))
    For index = LBound(wrappers) To UBound(wrappers)
        If Len(value) > Len(wrappers(index)) Then
            If Right$(value, Len(wrappers(index))) = wrappers(index) Then
                wrapper = CStr(wrappers(index))
                value = Trim$(Left$(value, Len(value) - Len(wrappers(index))))
                Exit For
            End If
        End If
    Next index
    If UCase$(Left$(value, 5)) <> "EGASP" Then Exit Function
    openPosition = InStr(1, value, "(", vbBinaryCompare)
    If openPosition = 0 Then Exit Function
    If Right$(value, 1) <> ")" Then Exit Function
    inner = Mid$(value, openPosition + 1, Len(value) - openPosition - 1)
    parts = SplitArguments(inner)
    If UBound(parts) < 2 Then Exit Function
    hOut = EGASP_CanonicalProperty(Unquote(parts(0)))
    parsedBasis = Unquote(parts(1))
    basis = EGASP_CanonicalBasis(parsedBasis)
    If basis = "" Then basis = parsedBasis
    If basis = "" Then basis = "vf"
    conc = Unquote(parts(2))
    If UBound(parts) >= 3 Then temp = Unquote(parts(3))
    If Left$(temp, 1) = "(" And Right$(temp, 5) = ")*5/9" Then
        tempInner = Mid$(temp, 2, Len(temp) - 6)
        If Right$(tempInner, 3) = "-32" Then
            temp = Left$(tempInner, Len(tempInner) - 3)
            tempInF = True
        End If
    End If
    If UBound(parts) >= 4 Then
        unit = UCase$(Unquote(parts(4)))
        If unit = "" Then unit = "C"
    End If
    If wrapper <> "" Then
        Select Case wrapper
            Case "*9/5+32", "*0.0624279606", "*0.5777893165", "/4186.8", "/2326"
                detectedSystem = "IP"
            Case "*1000", "/1000"
                If detectedSystem <> "IP" Then
                    If wrapper = "*1000" And tempInF Then
                        detectedSystem = "IP"
                    Else
                        detectedSystem = "ENG"
                    End If
                End If
        End Select
    End If
    If hOut = "" Or conc = "" Then Exit Function
    If tempInF And UBound(parts) < 4 And detectedSystem <> "IP" Then unit = "F"
    unitSystem = detectedSystem
    EGASP_ParseFormula = True
End Function

Public Function EGASP_ParseFormulaReport(ByVal formula As String) As String
    Dim hOut As String
    Dim basis As String
    Dim conc As String
    Dim temp As String
    Dim unit As String
    Dim unitSystem As String
    If EGASP_ParseFormula(formula, hOut, basis, conc, temp, unit, unitSystem) Then
        EGASP_ParseFormulaReport = "OK|" & hOut & "|" & basis & "|" & conc & "|" & temp & "|" & unit & "|" & unitSystem
    Else
        EGASP_ParseFormulaReport = "FAIL"
    End If
End Function

' COM-testable wrappers. MSForms methods on a UserForm are not reachable
' through Application.Run, so the automation tests drive the loaded form
' through these module-level entry points instead.

Public Function EGASP_BatchPreviewForTest(ByVal codes As String, ByVal basis As String, ByVal conc As String, ByVal temp As String, ByVal unit As String) As String
    Dim selected As Boolean
    On Error GoTo Failed
    Load frmEGASPQuery
    selected = frmEGASPQuery.SelectPropertiesForTest(codes)
    frmEGASPQuery.SetParametersForTest basis, conc, temp, unit
    EGASP_BatchPreviewForTest = "OK|" & CStr(selected) & "|" & frmEGASPQuery.BatchPreviewForTest()
    Unload frmEGASPQuery
    Exit Function
Failed:
    On Error Resume Next
    Unload frmEGASPQuery
    EGASP_BatchPreviewForTest = "ERROR|" & CStr(Err.Number) & "|" & Err.Description
End Function

Public Function EGASP_BatchInsertForTest(ByVal codes As String, ByVal basis As String, ByVal conc As String, ByVal temp As String, ByVal unit As String, ByVal valuesOnly As Boolean, ByVal vertical As Boolean, ByVal header As Boolean, ByVal target As String) As String
    Dim selected As Boolean
    Dim inserted As Boolean
    On Error GoTo Failed
    Load frmEGASPQuery
    selected = frmEGASPQuery.SelectPropertiesForTest(codes)
    frmEGASPQuery.SetParametersForTest basis, conc, temp, unit
    inserted = frmEGASPQuery.InsertBatchForTest(valuesOnly, vertical, header, target)
    EGASP_BatchInsertForTest = "OK|" & CStr(selected) & "|" & CStr(inserted) & "|" & frmEGASPQuery.BatchStatsForTest()
    Unload frmEGASPQuery
    Exit Function
Failed:
    On Error Resume Next
    Unload frmEGASPQuery
    EGASP_BatchInsertForTest = "ERROR|" & CStr(Err.Number) & "|" & Err.Description
End Function

Public Function EGASP_GroupPersistSave(ByVal groupName As String, ByVal codes As String) As String
    Dim selected As Boolean
    Dim saved As Boolean
    On Error GoTo Failed
    Load frmEGASPQuery
    selected = frmEGASPQuery.SelectPropertiesForTest(codes)
    saved = frmEGASPQuery.SaveGroupForTest(groupName)
    EGASP_GroupPersistSave = "OK|" & CStr(selected) & "|" & CStr(saved)
    Unload frmEGASPQuery
    Exit Function
Failed:
    On Error Resume Next
    Unload frmEGASPQuery
    EGASP_GroupPersistSave = "ERROR|" & CStr(Err.Number) & "|" & Err.Description
End Function

Public Function EGASP_GroupPersistRead(ByVal groupName As String) As String
    Dim hasGroup As Boolean
    Dim applied As Boolean
    Dim codes As String
    On Error GoTo Failed
    Load frmEGASPQuery
    hasGroup = frmEGASPQuery.HasGroupForTest(groupName)
    applied = frmEGASPQuery.ApplyGroupForTest(groupName)
    codes = frmEGASPQuery.SelectedCodesForTest()
    EGASP_GroupPersistRead = "OK|" & CStr(hasGroup) & "|" & CStr(applied) & "|" & codes
    Unload frmEGASPQuery
    Exit Function
Failed:
    On Error Resume Next
    Unload frmEGASPQuery
    EGASP_GroupPersistRead = "ERROR|" & CStr(Err.Number) & "|" & Err.Description
End Function

Public Function EGASP_GroupPersistDelete(ByVal groupName As String) As String
    Dim deleted As Boolean
    Dim remains As Boolean
    On Error GoTo Failed
    Load frmEGASPQuery
    deleted = frmEGASPQuery.DeleteGroupForTest(groupName)
    remains = frmEGASPQuery.HasGroupForTest(groupName)
    EGASP_GroupPersistDelete = "OK|" & CStr(deleted) & "|" & CStr(remains)
    Unload frmEGASPQuery
    Exit Function
Failed:
    On Error Resume Next
    Unload frmEGASPQuery
    EGASP_GroupPersistDelete = "ERROR|" & CStr(Err.Number) & "|" & Err.Description
End Function

Public Function EGASP_GroupKeyForTest(ByVal key As String) As String
    Dim applied As Boolean
    On Error GoTo Failed
    Load frmEGASPQuery
    applied = frmEGASPQuery.ApplyGroupKeyForTest(key)
    EGASP_GroupKeyForTest = "OK|" & CStr(applied) & "|" & frmEGASPQuery.SelectedCodesForTest()
    Unload frmEGASPQuery
    Exit Function
Failed:
    On Error Resume Next
    Unload frmEGASPQuery
    EGASP_GroupKeyForTest = "ERROR|" & CStr(Err.Number) & "|" & Err.Description
End Function

Public Function EGASP_InputStateForTest(ByVal codes As String, ByVal basis As String, ByVal conc As String, ByVal temp As String, ByVal unit As String) As String
    On Error GoTo Failed
    Load frmEGASPQuery
    frmEGASPQuery.SelectPropertiesForTest codes
    frmEGASPQuery.SetParametersForTest basis, conc, temp, unit
    EGASP_InputStateForTest = "OK|" & frmEGASPQuery.InputStateForTest()
    Unload frmEGASPQuery
    Exit Function
Failed:
    On Error Resume Next
    Unload frmEGASPQuery
    EGASP_InputStateForTest = "ERROR|" & CStr(Err.Number) & "|" & Err.Description
End Function

Public Function EGASP_ToggleForTest(ByVal codes As String, ByVal index As Long, ByVal value As Boolean, ByVal basis As String) As String
    On Error GoTo Failed
    Load frmEGASPQuery
    frmEGASPQuery.SelectPropertiesForTest codes
    frmEGASPQuery.SetParametersForTest basis, "0.5", "25", "C"
    EGASP_ToggleForTest = "OK|" & frmEGASPQuery.TogglePropertyForTest(index, value)
    Unload frmEGASPQuery
    Exit Function
Failed:
    On Error Resume Next
    Unload frmEGASPQuery
    EGASP_ToggleForTest = "ERROR|" & CStr(Err.Number) & "|" & Err.Description
End Function

Public Function EGASP_SingleSelectForTest(ByVal index As Long, ByVal basis As String) As String
    On Error GoTo Failed
    Load frmEGASPQuery
    frmEGASPQuery.SetParametersForTest basis, "0.5", "25", "C"
    EGASP_SingleSelectForTest = "OK|" & frmEGASPQuery.SingleSelectForTest(index)
    Unload frmEGASPQuery
    Exit Function
Failed:
    On Error Resume Next
    Unload frmEGASPQuery
    EGASP_SingleSelectForTest = "ERROR|" & CStr(Err.Number) & "|" & Err.Description
End Function

Public Function EGASP_SinglePreviewForTest(ByVal code As String, ByVal basis As String, ByVal conc As String, ByVal temp As String, ByVal unit As String) As String
    On Error GoTo Failed
    Load frmEGASPQuery
    frmEGASPQuery.SetInputsForTest code, basis, conc, temp, unit
    EGASP_SinglePreviewForTest = "OK|" & frmEGASPQuery.BuildFormulaFromInputs() & "|" & frmEGASPQuery.ResultFromInputs() & "|" & frmEGASPQuery.ResultUnitFromInputs()
    Unload frmEGASPQuery
    Set frmEGASPQuery = Nothing
    Exit Function
Failed:
    On Error Resume Next
    Unload frmEGASPQuery
    EGASP_SinglePreviewForTest = "ERROR|" & CStr(Err.Number) & "|" & Err.Description
End Function

Public Function EGASP_LanguageForTest() As String
    Dim first As String
    Dim second As String
    On Error GoTo Failed
    Load frmEGASPQuery
    first = frmEGASPQuery.LanguageForTest()
    frmEGASPQuery.ToggleLanguageForTest
    second = frmEGASPQuery.LanguageForTest()
    frmEGASPQuery.ToggleLanguageForTest
    EGASP_LanguageForTest = "OK|" & first & "|" & second
    Unload frmEGASPQuery
    Exit Function
Failed:
    On Error Resume Next
    Unload frmEGASPQuery
    EGASP_LanguageForTest = "ERROR|" & CStr(Err.Number) & "|" & Err.Description
End Function

Public Function EGASP_GroupSelectionForTest(ByVal codes As String) As String
    On Error GoTo Failed
    Load frmEGASPQuery
    frmEGASPQuery.SelectPropertiesForTest codes
    EGASP_GroupSelectionForTest = "OK|" & frmEGASPQuery.GroupSelectionForTest()
    Unload frmEGASPQuery
    Exit Function
Failed:
    On Error Resume Next
    Unload frmEGASPQuery
    EGASP_GroupSelectionForTest = "ERROR|" & CStr(Err.Number) & "|" & Err.Description
End Function

Public Function EGASP_GroupComboForTest(ByVal groupName As String, ByVal codes As String) As String
    On Error GoTo Failed
    Load frmEGASPQuery
    frmEGASPQuery.SelectPropertiesForTest codes
    frmEGASPQuery.SaveGroupForTest groupName
    EGASP_GroupComboForTest = "OK|" & frmEGASPQuery.GroupComboForTest()
    frmEGASPQuery.DeleteGroupForTest groupName
    Unload frmEGASPQuery
    Exit Function
Failed:
    On Error Resume Next
    Unload frmEGASPQuery
    EGASP_GroupComboForTest = "ERROR|" & CStr(Err.Number) & "|" & Err.Description
End Function

Public Function EGASP_ThemeForTest() As String
    On Error GoTo Failed
    Load frmEGASPQuery
    EGASP_ThemeForTest = "OK|" & frmEGASPQuery.ThemeForTest()
    Unload frmEGASPQuery
    Exit Function
Failed:
    On Error Resume Next
    Unload frmEGASPQuery
    EGASP_ThemeForTest = "ERROR|" & CStr(Err.Number) & "|" & Err.Description
End Function

Public Function EGASP_ThemeErrorForTest() As String
    On Error GoTo Failed
    Load frmEGASPQuery
    EGASP_ThemeErrorForTest = "OK|" & frmEGASPQuery.ThemeErrorForTest()
    Unload frmEGASPQuery
    Exit Function
Failed:
    On Error Resume Next
    Unload frmEGASPQuery
    EGASP_ThemeErrorForTest = "ERROR|" & CStr(Err.Number) & "|" & Err.Description
End Function

Public Function EGASP_InitErrorForTest() As String
    On Error GoTo Failed
    Load frmEGASPQuery
    EGASP_InitErrorForTest = "OK|" & frmEGASPQuery.InitErrorForTest()
    Unload frmEGASPQuery
    Exit Function
Failed:
    On Error Resume Next
    Unload frmEGASPQuery
    EGASP_InitErrorForTest = "ERROR|" & CStr(Err.Number) & "|" & Err.Description
End Function

Public Function EGASP_LogoForTest(Optional ByVal externalPath As String = "") As String
    Dim defaultState As String
    Dim fallbackState As String
    Dim restoredState As String
    On Error GoTo Failed
    Load frmEGASPQuery
    defaultState = frmEGASPQuery.LogoForTest()
    fallbackState = frmEGASPQuery.LogoFromPathForTest("Z:\EGASP-missing\egasp-logo.bmp")
    If externalPath = "" Then externalPath = ThisWorkbook.Path & "\egasp-logo.bmp"
    restoredState = frmEGASPQuery.LogoFromPathForTest(externalPath)
    EGASP_LogoForTest = "OK|" & defaultState & "|" & fallbackState & "|" & restoredState
    Unload frmEGASPQuery
    Exit Function
Failed:
    On Error Resume Next
    Unload frmEGASPQuery
    EGASP_LogoForTest = "ERROR|" & CStr(Err.Number) & "|" & Err.Description
End Function

Public Function EGASP_InputLayoutForTest() As String
    Dim collapsed As String
    Dim expanded As String
    On Error GoTo Failed
    Load frmEGASPQuery
    frmEGASPQuery.SetInputsForTest "rho", "vf", "0.5", "25", "C"
    collapsed = frmEGASPQuery.InputLayoutForTest()
    frmEGASPQuery.SetParametersForTest "$B$1", "0.5", "25", "C"
    expanded = frmEGASPQuery.InputLayoutForTest()
    EGASP_InputLayoutForTest = "OK|" & collapsed & "|" & expanded
    Unload frmEGASPQuery
    Exit Function
Failed:
    On Error Resume Next
    Unload frmEGASPQuery
    EGASP_InputLayoutForTest = "ERROR|" & CStr(Err.Number) & "|" & Err.Description
End Function

Public Function EGASP_BasisRowForTest() As String
    Dim first As String
    Dim second As String
    On Error GoTo Failed
    Load frmEGASPQuery
    first = frmEGASPQuery.BasisRowForTest()
    frmEGASPQuery.ToggleLanguageForTest
    second = frmEGASPQuery.BasisRowForTest()
    frmEGASPQuery.ToggleLanguageForTest
    EGASP_BasisRowForTest = "OK|" & first & "|" & second
    Unload frmEGASPQuery
    Exit Function
Failed:
    On Error Resume Next
    Unload frmEGASPQuery
    EGASP_BasisRowForTest = "ERROR|" & CStr(Err.Number) & "|" & Err.Description
End Function

Public Function EGASP_CardStateForTest() As String
    On Error GoTo Failed
    Load frmEGASPQuery
    frmEGASPQuery.SetInputsForTest "rho", "vf", "0.5", "25", "C"
    EGASP_CardStateForTest = "OK|" & frmEGASPQuery.CardStateForTest(0) & "|" & frmEGASPQuery.CardStateForTest(1)
    Unload frmEGASPQuery
    Exit Function
Failed:
    On Error Resume Next
    Unload frmEGASPQuery
    EGASP_CardStateForTest = "ERROR|" & CStr(Err.Number) & "|" & Err.Description
End Function

Public Function EGASP_BasisComboForTest() As String
    Dim first As String
    Dim second As String
    On Error GoTo Failed
    Load frmEGASPQuery
    first = frmEGASPQuery.BasisComboForTest()
    frmEGASPQuery.ToggleLanguageForTest
    second = frmEGASPQuery.BasisComboForTest()
    frmEGASPQuery.ToggleLanguageForTest
    EGASP_BasisComboForTest = "OK|" & first & "|" & second
    Unload frmEGASPQuery
    Exit Function
Failed:
    On Error Resume Next
    Unload frmEGASPQuery
    EGASP_BasisComboForTest = "ERROR|" & CStr(Err.Number) & "|" & Err.Description
End Function

Public Function EGASP_BatchHeadersForTest() As String
    Dim first As String
    Dim second As String
    On Error GoTo Failed
    Load frmEGASPQuery
    first = frmEGASPQuery.BatchHeadersForTest()
    frmEGASPQuery.ToggleLanguageForTest
    second = frmEGASPQuery.BatchHeadersForTest()
    frmEGASPQuery.ToggleLanguageForTest
    EGASP_BatchHeadersForTest = "OK|" & first & "|" & second
    Unload frmEGASPQuery
    Exit Function
Failed:
    On Error Resume Next
    Unload frmEGASPQuery
    EGASP_BatchHeadersForTest = "ERROR|" & CStr(Err.Number) & "|" & Err.Description
End Function

Public Function EGASP_TabOrderForTest() As String
    On Error GoTo Failed
    Load frmEGASPQuery
    EGASP_TabOrderForTest = "OK|" & frmEGASPQuery.TabOrderForTest()
    Unload frmEGASPQuery
    Exit Function
Failed:
    On Error Resume Next
    Unload frmEGASPQuery
    EGASP_TabOrderForTest = "ERROR|" & CStr(Err.Number) & "|" & Err.Description
End Function

Public Function EGASP_UnitSystemPreviewForTest(ByVal unitSystem As String, ByVal code As String, ByVal basis As String, ByVal conc As String, ByVal temp As String, ByVal unit As String) As String
    Dim actualUnit As String
    On Error GoTo Failed
    Load frmEGASPQuery
    frmEGASPQuery.SetUnitSystemForTest unitSystem
    actualUnit = unit
    Select Case UCase$(unitSystem)
        Case "SI_K", "STARCCM": actualUnit = "K"
        Case "IP": actualUnit = "F"
    End Select
    frmEGASPQuery.SetInputsForTest code, basis, conc, temp, actualUnit
    EGASP_UnitSystemPreviewForTest = "OK|" & frmEGASPQuery.BuildFormulaFromInputs() & "|" & frmEGASPQuery.ResultFromInputs() & "|" & frmEGASPQuery.ResultUnitFromInputs()
    Unload frmEGASPQuery
    Exit Function
Failed:
    On Error Resume Next
    Unload frmEGASPQuery
    EGASP_UnitSystemPreviewForTest = "ERROR|" & CStr(Err.Number) & "|" & Err.Description
End Function

Public Function EGASP_UnitSystemInfoForTest(ByVal unitSystem As String) As String
    On Error GoTo Failed
    Load frmEGASPQuery
    frmEGASPQuery.SetUnitSystemForTest unitSystem
    EGASP_UnitSystemInfoForTest = "OK|" & frmEGASPQuery.UnitSystemForTest()
    Unload frmEGASPQuery
    Exit Function
Failed:
    On Error Resume Next
    Unload frmEGASPQuery
    EGASP_UnitSystemInfoForTest = "ERROR|" & CStr(Err.Number) & "|" & Err.Description
End Function

Public Function EGASP_UnitSystemTempForTest(ByVal baseSystem As String, ByVal targetSystem As String, ByVal tempText As String) As String
    Dim baseUnit As String
    On Error GoTo Failed
    Load frmEGASPQuery
    frmEGASPQuery.SetUnitSystemForTest baseSystem
    Select Case UCase$(baseSystem)
        Case "SI_K", "STARCCM": baseUnit = "K"
        Case "IP": baseUnit = "F"
        Case Else: baseUnit = "C"
    End Select
    frmEGASPQuery.SetInputsForTest "rho", "vf", "0.5", tempText, baseUnit
    frmEGASPQuery.SetUnitSystemForTest targetSystem
    EGASP_UnitSystemTempForTest = "OK|" & frmEGASPQuery.InputValueForTest("temp")
    Unload frmEGASPQuery
    Exit Function
Failed:
    On Error Resume Next
    Unload frmEGASPQuery
    EGASP_UnitSystemTempForTest = "ERROR|" & CStr(Err.Number) & "|" & Err.Description
End Function

Public Function EGASP_BatchUnitHeadersForTest(ByVal unitSystem As String) As String
    Dim first As String
    Dim second As String
    On Error GoTo Failed
    Load frmEGASPQuery
    frmEGASPQuery.SetUnitSystemForTest unitSystem
    first = frmEGASPQuery.BatchUnitHeadersForTest()
    frmEGASPQuery.ToggleLanguageForTest
    second = frmEGASPQuery.BatchUnitHeadersForTest()
    frmEGASPQuery.ToggleLanguageForTest
    EGASP_BatchUnitHeadersForTest = "OK|" & first & "|" & second
    Unload frmEGASPQuery
    Exit Function
Failed:
    On Error Resume Next
    Unload frmEGASPQuery
    EGASP_BatchUnitHeadersForTest = "ERROR|" & CStr(Err.Number) & "|" & Err.Description
End Function

Public Function EGASP_UnitSystemLabelsForTest() As String
    Dim first As String
    Dim second As String
    On Error GoTo Failed
    Load frmEGASPQuery
    first = frmEGASPQuery.UnitSystemLabelsForTest()
    frmEGASPQuery.ToggleLanguageForTest
    second = frmEGASPQuery.UnitSystemLabelsForTest()
    frmEGASPQuery.ToggleLanguageForTest
    EGASP_UnitSystemLabelsForTest = "OK|" & first & "|" & second
    Unload frmEGASPQuery
    Exit Function
Failed:
    On Error Resume Next
    Unload frmEGASPQuery
    EGASP_UnitSystemLabelsForTest = "ERROR|" & CStr(Err.Number) & "|" & Err.Description
End Function

Public Function EGASP_LayoutAuditForTest(ByVal widthValue As Single, ByVal heightValue As Single, ByVal expanded As Boolean, ByVal chinese As Boolean, ByVal unitSystem As String) As String
    On Error GoTo Failed
    Load frmEGASPQuery
    frmEGASPQuery.SetChineseForTest chinese
    frmEGASPQuery.SetUnitSystemForTest unitSystem
    frmEGASPQuery.SetCellBasisForTest expanded
    frmEGASPQuery.SetWindowSizeForTest widthValue, heightValue
    EGASP_LayoutAuditForTest = frmEGASPQuery.LayoutAuditForTest()
    Unload frmEGASPQuery
    Exit Function
Failed:
    On Error Resume Next
    Unload frmEGASPQuery
    EGASP_LayoutAuditForTest = "ERROR|" & CStr(Err.Number) & "|" & Err.Description
End Function

Public Function EGASP_SaveWindowSizeForTest(ByVal widthValue As Single, ByVal heightValue As Single) As String
    On Error GoTo Failed
    Load frmEGASPQuery
    frmEGASPQuery.SetWindowSizeForTest widthValue, heightValue
    frmEGASPQuery.SaveWindowSizeForTest
    EGASP_SaveWindowSizeForTest = "OK|" & frmEGASPQuery.WindowSizeForTest()
    Unload frmEGASPQuery
    Exit Function
Failed:
    On Error Resume Next
    Unload frmEGASPQuery
    EGASP_SaveWindowSizeForTest = "ERROR|" & CStr(Err.Number) & "|" & Err.Description
End Function

Public Function EGASP_WindowSizeForTest() As String
    On Error GoTo Failed
    Load frmEGASPQuery
    EGASP_WindowSizeForTest = "OK|" & frmEGASPQuery.WindowSizeForTest()
    Unload frmEGASPQuery
    Exit Function
Failed:
    On Error Resume Next
    Unload frmEGASPQuery
    EGASP_WindowSizeForTest = "ERROR|" & CStr(Err.Number) & "|" & Err.Description
End Function

Public Function EGASP_ResetWindowSizeForTest() As String
    On Error Resume Next
    DeleteSetting "EGASP", "QueryUI", "width_v3"
    DeleteSetting "EGASP", "QueryUI", "height_v3"
    DeleteSetting "EGASP", "QueryUI", "width_v2"
    DeleteSetting "EGASP", "QueryUI", "height_v2"
    DeleteSetting "EGASP", "QueryUI", "width"
    DeleteSetting "EGASP", "QueryUI", "height"
    Err.Clear
    EGASP_ResetWindowSizeForTest = "OK"
End Function

Public Function EGASP_ColorDetailForTest() As String
    On Error GoTo Failed
    Load frmEGASPQuery
    frmEGASPQuery.SelectPropertiesForTest "rho"
    EGASP_ColorDetailForTest = "OK|" & frmEGASPQuery.ColorDetailForTest()
    Unload frmEGASPQuery
    Exit Function
Failed:
    On Error Resume Next
    Unload frmEGASPQuery
    EGASP_ColorDetailForTest = "ERROR|" & CStr(Err.Number) & "|" & Err.Description
End Function

Public Function EGASP_StyleAuditForTest() As String
    On Error GoTo Failed
    Load frmEGASPQuery
    EGASP_StyleAuditForTest = "OK|" & frmEGASPQuery.StyleAuditForTest()
    Unload frmEGASPQuery
    Exit Function
Failed:
    On Error Resume Next
    Unload frmEGASPQuery
    EGASP_StyleAuditForTest = "ERROR|" & CStr(Err.Number) & "|" & Err.Description
End Function

Public Function EGASP_StyleDetailForTest() As String
    On Error GoTo Failed
    Load frmEGASPQuery
    EGASP_StyleDetailForTest = "OK|" & frmEGASPQuery.StyleDetailForTest()
    Unload frmEGASPQuery
    Exit Function
Failed:
    On Error Resume Next
    Unload frmEGASPQuery
    EGASP_StyleDetailForTest = "ERROR|" & CStr(Err.Number) & "|" & Err.Description
End Function

Public Function EGASP_GeometryForTest(ByVal widthValue As Single, ByVal heightValue As Single, ByVal expanded As Boolean) As String
    On Error GoTo Failed
    Load frmEGASPQuery
    frmEGASPQuery.SetCellBasisForTest expanded
    frmEGASPQuery.SetWindowSizeForTest widthValue, heightValue
    EGASP_GeometryForTest = "OK|" & frmEGASPQuery.GeometryForTest()
    Unload frmEGASPQuery
    Exit Function
Failed:
    On Error Resume Next
    Unload frmEGASPQuery
    EGASP_GeometryForTest = "ERROR|" & CStr(Err.Number) & "|" & Err.Description
End Function

Public Function EGASP_TextFitForTest(ByVal widthValue As Single, ByVal heightValue As Single, ByVal expanded As Boolean, ByVal chinese As Boolean, ByVal unitSystem As String, Optional ByVal codes As String = "") As String
    On Error GoTo Failed
    Load frmEGASPQuery
    frmEGASPQuery.SetChineseForTest chinese
    frmEGASPQuery.SetUnitSystemForTest unitSystem
    frmEGASPQuery.SetCellBasisForTest expanded
    If Len(codes) > 0 Then frmEGASPQuery.SelectPropertiesForTest codes
    frmEGASPQuery.SetWindowSizeForTest widthValue, heightValue
    EGASP_TextFitForTest = "OK|" & frmEGASPQuery.TextFitForTest()
    Unload frmEGASPQuery
    Exit Function
Failed:
    On Error Resume Next
    Unload frmEGASPQuery
    EGASP_TextFitForTest = "ERROR|" & CStr(Err.Number) & "|" & Err.Description
End Function

Private Function SelfTestResultLine() As String
    Dim value As String
    Dim unit As String
    value = frmEGASPQuery.ResultFromInputs()
    unit = frmEGASPQuery.ResultUnitFromInputs()
    If unit <> "" Then value = value & " " & unit
    SelfTestResultLine = value
End Function

Public Function EGASP_QueryPanelSelfTest() As String
    Dim book As Workbook
    Dim extra As Worksheet
    Dim report As String
    On Error GoTo Failed
    Set book = Application.Workbooks.Add
    book.Worksheets(1).Range("B1").Value = "vf"
    book.Worksheets(1).Range("B2").Value = 0.5
    book.Worksheets(1).Range("A5").Value = 25
    Load frmEGASPQuery

    frmEGASPQuery.SetInputsForTest "rho", "vf", "0.5", "25", "C"
    report = "OK" & vbLf & frmEGASPQuery.BuildFormulaFromInputs() & vbLf & SelfTestResultLine()
    frmEGASPQuery.SetInputsForTest "rho", "$B$1", "$B$2", "A5", "C"
    report = report & vbLf & frmEGASPQuery.BuildFormulaFromInputs() & vbLf & SelfTestResultLine()
    frmEGASPQuery.SetInputsForTest "tb", "vf", "0.5", "", "K"
    report = report & vbLf & frmEGASPQuery.BuildFormulaFromInputs() & vbLf & SelfTestResultLine()
    frmEGASPQuery.SetInputsForTest "h", "vf", "0.5", "25", "C"
    report = report & vbLf & frmEGASPQuery.BuildFormulaFromInputs() & vbLf & SelfTestResultLine()
    frmEGASPQuery.SetInputsForTest "s", "vf", "0.5", "25", "C"
    report = report & vbLf & frmEGASPQuery.BuildFormulaFromInputs() & vbLf & SelfTestResultLine()
    frmEGASPQuery.SetInputsForTest "rho", "vf", "0.5", "", "C"
    report = report & vbLf & frmEGASPQuery.BuildFormulaFromInputs() & vbLf & SelfTestResultLine()

    frmEGASPQuery.SetInputsForTest "rho", "vf", "0.5", "25", "C"
    frmEGASPQuery.SetAbsoluteForTest True
    frmEGASPQuery.ApplyPickedRange "conc", book.Worksheets(1).Range("B2")
    report = report & vbLf & frmEGASPQuery.InputValueForTest("conc")
    frmEGASPQuery.SetAbsoluteForTest False
    frmEGASPQuery.ApplyPickedRange "temp", book.Worksheets(1).Range("A5")
    report = report & vbLf & frmEGASPQuery.InputValueForTest("temp")
    Set extra = book.Worksheets.Add
    extra.Name = "Pick Sheet"
    extra.Range("B2").Value = 0.5
    frmEGASPQuery.SetAbsoluteForTest True
    frmEGASPQuery.ApplyPickedRange "conc", extra.Range("B2")
    report = report & vbLf & frmEGASPQuery.InputValueForTest("conc")

    frmEGASPQuery.SetInputsForTest "rho", "vf", "0.5", "25", "C"
    frmEGASPQuery.ApplyPickedRange "target", book.Worksheets(1).Range("D1")
    report = report & vbLf & CStr(frmEGASPQuery.InsertFormulaForTest())
    Application.CalculateFull
    report = report & vbLf & book.Worksheets(1).Range("D1").Formula
    report = report & vbLf & Format$(book.Worksheets(1).Range("D1").Value, "0.00")
    frmEGASPQuery.SetInputsForTest "rho", "vf", "0.5", "", "C"
    frmEGASPQuery.ApplyPickedRange "target", book.Worksheets(1).Range("D2")
    report = report & vbLf & CStr(frmEGASPQuery.InsertFormulaForTest())
    report = report & vbLf & book.Worksheets(1).Range("D2").Formula

    report = report & vbLf & EGASP_BuildFormula("density", "volume", "50%", "25", "C")
    report = report & vbLf & EGASP_BuildFormula("rho", "vf", "0.5", "", "C")
    report = report & vbLf & EGASP_ParseFormulaReport("=EGASP(""enthalpy"",,0.5,25)")
    report = report & vbLf & EGASP_ParseFormulaReport("=EGASP(""s"",""vf"",0.5,25)")
    report = report & vbLf & EGASP_ParseFormulaReport("=EGASP(""rho"",""vf"",0.5,(77-32)*5/9)*0.0624279606")
    report = report & vbLf & EGASP_ParseFormulaReport("=EGASP(""cp"",""vf"",0.5,25)/1000")

    Unload frmEGASPQuery
    book.Close False
    EGASP_QueryPanelSelfTest = report
    Exit Function
Failed:
    On Error Resume Next
    Unload frmEGASPQuery
    If Not book Is Nothing Then book.Close False
    EGASP_QueryPanelSelfTest = "ERROR|" & CStr(Err.Number) & "|" & Err.Description
End Function
