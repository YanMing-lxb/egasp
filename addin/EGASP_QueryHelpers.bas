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
    Dim index As Long
    Dim character As String
    Dim sawLetter As Boolean
    Dim sawDigit As Boolean
    value = CleanArg(text)
    If Len(value) = 0 Then Exit Function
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
    Dim unitText As String
    code = EGASP_CanonicalProperty(hOut)
    If code = "" Then Exit Function
    basisText = CleanArg(basis)
    basisCode = EGASP_CanonicalBasis(basisText)
    If basisCode <> "" Then
        basisText = """" & basisCode & """"
    ElseIf basisText = "" Then
        Exit Function
    End If
    concText = CleanArg(conc)
    If concText = "" Then Exit Function
    If EGASP_NormalizeNumber(concText) <> "" Then concText = EGASP_NormalizeNumber(concText)
    tempText = CleanArg(temp)
    If tempText <> "" Then
        If EGASP_NormalizeNumber(tempText) <> "" Then tempText = EGASP_NormalizeNumber(tempText)
    End If
    unitText = UCase$(CleanArg(unit))
    If unitText <> "K" Then unitText = "C"
    Select Case code
        Case "tf", "tb"
            If unitText = "K" Then
                EGASP_BuildFormula = "=EGASP(""" & code & """," & basisText & "," & concText & ",,""K"")"
            Else
                EGASP_BuildFormula = "=EGASP(""" & code & """," & basisText & "," & concText & ")"
            End If
        Case "mf", "vf"
            EGASP_BuildFormula = "=EGASP(""" & code & """," & basisText & "," & concText & ")"
        Case Else
            ' The five thermal properties cannot be evaluated without a temperature.
            If tempText = "" Then Exit Function
            If unitText = "K" Then
                EGASP_BuildFormula = "=EGASP(""" & code & """," & basisText & "," & concText & "," & tempText & ",""K"")"
            Else
                EGASP_BuildFormula = "=EGASP(""" & code & """," & basisText & "," & concText & "," & tempText & ")"
            End If
    End Select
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

Public Function EGASP_ParseFormula(ByVal formula As String, ByRef hOut As String, ByRef basis As String, ByRef conc As String, ByRef temp As String, ByRef unit As String) As Boolean
    Dim value As String
    Dim inner As String
    Dim parts() As String
    Dim openPosition As Long
    Dim parsedBasis As String
    hOut = ""
    basis = ""
    conc = ""
    temp = ""
    unit = "C"
    value = Trim$(formula)
    If Left$(value, 1) = "=" Then value = Trim$(Mid$(value, 2))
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
    If UBound(parts) >= 4 Then
        unit = UCase$(Unquote(parts(4)))
        If unit = "" Then unit = "C"
    End If
    If hOut = "" Or conc = "" Then Exit Function
    EGASP_ParseFormula = True
End Function

Public Function EGASP_ParseFormulaReport(ByVal formula As String) As String
    Dim hOut As String
    Dim basis As String
    Dim conc As String
    Dim temp As String
    Dim unit As String
    If EGASP_ParseFormula(formula, hOut, basis, conc, temp, unit) Then
        EGASP_ParseFormulaReport = "OK|" & hOut & "|" & basis & "|" & conc & "|" & temp & "|" & unit
    Else
        EGASP_ParseFormulaReport = "FAIL"
    End If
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
    report = "OK" & vbLf & frmEGASPQuery.BuildFormulaFromInputs() & vbLf & frmEGASPQuery.ResultFromInputs()
    frmEGASPQuery.SetInputsForTest "rho", "$B$1", "$B$2", "A5", "C"
    report = report & vbLf & frmEGASPQuery.BuildFormulaFromInputs() & vbLf & frmEGASPQuery.ResultFromInputs()
    frmEGASPQuery.SetInputsForTest "tb", "vf", "0.5", "", "K"
    report = report & vbLf & frmEGASPQuery.BuildFormulaFromInputs() & vbLf & frmEGASPQuery.ResultFromInputs()
    frmEGASPQuery.SetInputsForTest "h", "vf", "0.5", "25", "C"
    report = report & vbLf & frmEGASPQuery.BuildFormulaFromInputs() & vbLf & frmEGASPQuery.ResultFromInputs()
    frmEGASPQuery.SetInputsForTest "rho", "vf", "0.5", "", "C"
    report = report & vbLf & frmEGASPQuery.BuildFormulaFromInputs() & vbLf & frmEGASPQuery.ResultFromInputs()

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
