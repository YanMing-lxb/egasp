"""表格桥接 ABI 渲染器与既有导入路径。

跨语言事实统一定义在 ``egasp._registry``；本模块只保留既有公开私有常量与
生成 VBA、C 头文件、预览契约的纯渲染函数。
"""

from __future__ import annotations

from typing import Final

from egasp._registry import (
    ABI_VERSION,
    CARD_GRID,
    PROPERTY_NAMES,
    PROPERTY_SPECS,
    REGISTRY,
    UNIT_SYSTEMS,
    BasisCode,
    BridgeStatus,
    CardGridSpec,
    ContractRegistry,
    Conversion,
    PropertyKind,
    PropertySpec,
    TemperatureUnitCode,
    UnitSystemSpec,
)

ABI_VERSION_CODE: Final[int] = REGISTRY.abi_version_code
PROPERTY_BY_ID: Final[dict[int, PropertySpec]] = REGISTRY.property_by_id
PROPERTY_BY_CODE: Final[dict[str, PropertySpec]] = REGISTRY.property_by_code
PROPERTY_ALIASES: Final[dict[str, str]] = REGISTRY.property_aliases
BASIS_ALIASES: Final[dict[str, str]] = REGISTRY.basis_aliases
GROUP_CODES: Final[dict[str, str]] = REGISTRY.group_codes


def _format_number(value: float) -> str:
    return str(int(value)) if float(value).is_integer() else repr(float(value))


def conversion_expression(conversion: Conversion) -> str:
    """返回公式后缀表达式，如 ``/1000``、``*9/5+32``。"""
    if conversion.mul == 1.0 and conversion.add == 0.0:
        return f"/{_format_number(conversion.div)}"
    if conversion.div == 1.0 and conversion.add == 0.0:
        return f"*{_format_number(conversion.mul)}"
    return f"*{_format_number(conversion.mul)}/{_format_number(conversion.div)}+{_format_number(conversion.add)}"


def _vba_ascii(text: str) -> str:
    return '"' + text.replace('"', '""') + '"'


def _vba_string(text: str) -> str:
    """把任意文本编码为纯 ASCII 的 VBA 字符串表达式（中文用 EGASP_W 拼接）。"""
    if not text:
        return '""'
    parts: list[str] = []
    buffer = ""
    for char in text:
        if ord(char) < 128:
            buffer += char
        else:
            if buffer:
                parts.append(_vba_ascii(buffer))
                buffer = ""
            parts.append(f"EGASP_W(&H{ord(char):04X})")
    if buffer:
        parts.append(_vba_ascii(buffer))
    return " & ".join(parts)


def _vba_assignment(name: str, text: str, indent: str = "") -> str:
    return f"{indent}{name} = {_vba_string(text)}"


def _vba_conversion_expr(conversion: Conversion) -> str:
    if conversion.mul == 1.0 and conversion.add == 0.0:
        return f"value / {_format_number(conversion.div)}"
    if conversion.div == 1.0 and conversion.add == 0.0:
        return f"value * {_format_number(conversion.mul)}"
    return (
        f"value * {_format_number(conversion.mul)} / "
        f"{_format_number(conversion.div)} + {_format_number(conversion.add)}"
    )


def _group_by_expression(
    system: str,
    *,
    include_phase: bool = False,
    specs: tuple[PropertySpec, ...] = PROPERTY_SPECS,
) -> tuple[tuple[str, tuple[str, ...]], ...]:
    grouped: dict[str, list[str]] = {}
    for spec in specs:
        if spec.kind is not PropertyKind.THERMAL and not (include_phase and spec.kind is PropertyKind.PHASE):
            continue
        conversion = spec.conversion(system)
        if conversion.is_identity():
            continue
        grouped.setdefault(conversion_expression(conversion), []).append(spec.code)
    return tuple((expression, tuple(codes)) for expression, codes in grouped.items())


def _wrapper_tokens(specs: tuple[PropertySpec, ...] = PROPERTY_SPECS) -> tuple[str, ...]:
    """按注册表顺序派生公式包装 token：相界优先，其后按物性声明顺序与 ENG/IP 展开。"""
    tokens: list[str] = []

    def add(token: str) -> None:
        if token not in tokens:
            tokens.append(token)

    for spec in specs:
        if spec.kind is PropertyKind.PHASE:
            conversion = spec.conversion("IP")
            if not conversion.is_identity():
                add(conversion_expression(conversion))
    for spec in specs:
        if spec.kind is not PropertyKind.THERMAL:
            continue
        for system in ("ENG", "IP"):
            conversion = spec.conversion(system)
            if not conversion.is_identity():
                add(conversion_expression(conversion))
    return tuple(tokens)


def render_vba_module(registry: ContractRegistry = REGISTRY) -> str:
    """生成纯 ASCII 的 VBA 契约模块（构建时注入 .xlam）。"""
    specs = registry.properties
    by_code = registry.property_by_code
    unit_systems = registry.unit_systems
    property_aliases = registry.property_aliases
    basis_aliases = registry.basis_aliases
    group_codes = registry.group_codes
    grid = registry.card_grid
    lines: list[str] = [
        "Option Explicit",
        "Option Private Module",
        "",
        "' Generated from egasp._registry; do not edit by hand.",
        f"Public Const EGASP_ABI_VERSION_CODE As Long = {registry.abi_version_code}",
        f"Public Const EGASP_PROPERTY_COUNT As Long = {len(specs)}",
        f"Public Const EGASP_UNIT_SYSTEM_COUNT As Long = {len(unit_systems)}",
        f"Public Const EGASP_CARD_COLUMNS As Long = {grid.columns}",
        f"Public Const EGASP_CARD_ROWS As Long = {registry.card_rows}",
        f"Public Const EGASP_CARD_GAP As Single = {grid.gap}",
        f"Public Const EGASP_CARD_PADDING As Single = {grid.padding}",
        f"Public Const EGASP_CARD_LEFT As Single = {grid.left}",
        f"Public Const EGASP_CARD_CHECK_INSET As Single = {grid.check_inset}",
        f"Public Const EGASP_CARD_TEXT_INSET As Single = {grid.text_inset}",
        f"Public Const EGASP_CARD_TEXT_PAD As Single = {grid.gap}",
    ]
    for status_name, status_value in registry.statuses:
        lines.append(f"Public Const EGASP_STATUS_{status_name} As Long = {status_value}")
    for basis_name, basis_value in registry.bases:
        lines.append(f"Public Const EGASP_BASIS_{basis_name} As Long = {basis_value}")
    lines.append('Public Const EGASP_BASIS_CODE_VF As String = "vf"')
    lines.append('Public Const EGASP_BASIS_CODE_MF As String = "mf"')
    for unit_name, unit_value in registry.temperature_units:
        lines.append(f"Public Const EGASP_UNIT_{unit_name} As Long = {unit_value}")
    lines += [
        "",
        "Public Function EGASP_W(ByVal code As Long) As String",
        "    EGASP_W = ChrW$(code)",
        "End Function",
        "",
        "Public Function EGASP_UnitSystemCode(ByVal text As String) As String",
        "    Select Case UCase$(Trim$(text))",
    ]
    for unit in unit_systems:
        if unit.code == unit_systems[0].code:
            continue
        lines.append(f'        Case "{unit.code}": EGASP_UnitSystemCode = "{unit.code}"')
    lines += [
        f'        Case Else: EGASP_UnitSystemCode = "{unit_systems[0].code}"',
        "    End Select",
        "End Function",
        "",
        "Public Function EGASP_UnitSystemCodeByIndex(ByVal index As Long) As String",
        "    Select Case index",
    ]
    for index, unit in enumerate(unit_systems):
        lines.append(f'        Case {index}: EGASP_UnitSystemCodeByIndex = "{unit.code}"')
    lines += [
        f'        Case Else: EGASP_UnitSystemCodeByIndex = "{unit_systems[0].code}"',
        "    End Select",
        "End Function",
        "",
        "Public Function EGASP_UnitSystemIndex(ByVal text As String) As Long",
        "    Select Case EGASP_UnitSystemCode(text)",
    ]
    for index, unit in enumerate(unit_systems):
        lines.append(f'        Case "{unit.code}": EGASP_UnitSystemIndex = {index}')
    lines += [
        "    End Select",
        "End Function",
        "",
        "Public Function EGASP_UnitSystemNameZh(ByVal text As String) As String",
        "    Select Case EGASP_UnitSystemCode(text)",
    ]
    for unit in unit_systems:
        lines.append(f'        Case "{unit.code}": ' + _vba_assignment("EGASP_UnitSystemNameZh", unit.zh))
    lines += [
        "    End Select",
        "End Function",
        "",
        "Public Function EGASP_UnitSystemNameEn(ByVal text As String) As String",
        "    Select Case EGASP_UnitSystemCode(text)",
    ]
    for unit in unit_systems:
        lines.append(f'        Case "{unit.code}": ' + _vba_assignment("EGASP_UnitSystemNameEn", unit.en))
    lines += [
        "    End Select",
        "End Function",
        "",
        "Public Function EGASP_UnitSystemTemp(ByVal text As String) As String",
        "    Select Case EGASP_UnitSystemCode(text)",
    ]
    for unit in unit_systems:
        lines.append(f'        Case "{unit.code}": EGASP_UnitSystemTemp = "{unit.temp}"')
    lines += [
        "    End Select",
        "End Function",
        "",
        "Public Function EGASP_UnitSystemTempFixed(ByVal text As String) As Boolean",
        "    Select Case EGASP_UnitSystemCode(text)",
    ]
    fixed_codes = ", ".join(f'"{unit.code}"' for unit in unit_systems if unit.fixed)
    lines += [
        f"        Case {fixed_codes}: EGASP_UnitSystemTempFixed = True",
        "    End Select",
        "End Function",
        "",
        "Public Function EGASP_PropertyCode(ByVal index As Long) As String",
        "    Select Case index",
    ]
    for index, spec in enumerate(specs):
        lines.append(f'        Case {index}: EGASP_PropertyCode = "{spec.code}"')
    lines += [
        '        Case Else: EGASP_PropertyCode = ""',
        "    End Select",
        "End Function",
        "",
        "Public Function EGASP_PropertyIndex(ByVal code As String) As Long",
        "    Select Case LCase$(Trim$(code))",
    ]
    for index, spec in enumerate(specs):
        lines.append(f'        Case "{spec.code}": EGASP_PropertyIndex = {index}')
    lines += [
        "        Case Else: EGASP_PropertyIndex = -1",
        "    End Select",
        "End Function",
        "",
        "Public Function EGASP_PropertyId(ByVal code As String) As Long",
        "    Dim index As Long",
        "    index = EGASP_PropertyIndex(code)",
        "    If index >= 0 Then EGASP_PropertyId = index + 1",
        "End Function",
        "",
        "Public Function EGASP_PropertyKind(ByVal code As String) As String",
        "    Select Case LCase$(Trim$(code))",
    ]
    for kind in PropertyKind:
        codes = ", ".join(f'"{spec.code}"' for spec in specs if spec.kind is kind)
        lines.append(f'        Case {codes}: EGASP_PropertyKind = "{kind.value}"')
    lines += [
        '        Case Else: EGASP_PropertyKind = ""',
        "    End Select",
        "End Function",
        "",
        "Public Function EGASP_PropertyNameZh(ByVal code As String) As String",
        "    Select Case LCase$(Trim$(code))",
    ]
    for spec in specs:
        lines.append(f'        Case "{spec.code}": ' + _vba_assignment("EGASP_PropertyNameZh", spec.zh))
    lines += [
        '        Case Else: EGASP_PropertyNameZh = ""',
        "    End Select",
        "End Function",
        "",
        "Public Function EGASP_PropertyNameEn(ByVal code As String) As String",
        "    Select Case LCase$(Trim$(code))",
    ]
    for spec in specs:
        lines.append(f'        Case "{spec.code}": ' + _vba_assignment("EGASP_PropertyNameEn", spec.en))
    lines += [
        '        Case Else: EGASP_PropertyNameEn = ""',
        "    End Select",
        "End Function",
        "",
        "Public Function EGASP_PropertySiUnit(ByVal code As String) As String",
        "    Select Case LCase$(Trim$(code))",
    ]
    for spec in specs:
        lines.append(f'        Case "{spec.code}": ' + _vba_assignment("EGASP_PropertySiUnit", spec.si_unit))
    lines += [
        '        Case Else: EGASP_PropertySiUnit = ""',
        "    End Select",
        "End Function",
        "",
        "Public Function EGASP_CanonicalProperty(ByVal text As String) As String",
        "    Dim value As String",
        "    value = Trim$(text)",
        '    If Left$(value, 1) = "=" Then value = Trim$(Mid$(value, 2))',
        "    Select Case LCase$(value)",
    ]
    for alias, code in sorted(property_aliases.items()):
        lines.append(f'        Case "{alias}": EGASP_CanonicalProperty = "{code}"')
    lines += [
        '        Case Else: EGASP_CanonicalProperty = ""',
        "    End Select",
        "End Function",
        "",
        "Public Function EGASP_CanonicalBasis(ByVal text As String) As String",
        "    Dim value As String",
        "    value = Trim$(text)",
        '    If Left$(value, 1) = "=" Then value = Trim$(Mid$(value, 2))',
        "    Select Case LCase$(value)",
    ]
    for alias, code in sorted(basis_aliases.items()):
        lines.append(f'        Case "{alias}": EGASP_CanonicalBasis = "{code}"')
    lines += [
        '        Case Else: EGASP_CanonicalBasis = ""',
        "    End Select",
        "End Function",
        "",
        "Public Function EGASP_GroupCodes(ByVal key As String) As String",
        "    Select Case LCase$(Trim$(key))",
    ]
    for key, codes in group_codes.items():
        lines.append(f'        Case "#{key}", "{key}": EGASP_GroupCodes = "{codes}"')
    lines += [
        '        Case Else: EGASP_GroupCodes = ""',
        "    End Select",
        "End Function",
        "",
        "Public Function EGASP_NeedsTemperature(ByVal code As String) As Boolean",
        '    EGASP_NeedsTemperature = (EGASP_PropertyKind(code) = "thermal")',
        "End Function",
        "",
        "Public Function EGASP_NeedsUnit(ByVal code As String) As Boolean",
        '    EGASP_NeedsUnit = (EGASP_PropertyKind(code) <> "fraction")',
        "End Function",
        "",
        "Public Function EGASP_DisplayUnit(ByVal code As String, ByVal unitSystem As String, ByVal tempUnit As String) As String",
        "    Dim key As String",
        "    Dim system As String",
        "    key = LCase$(Trim$(code))",
        "    system = UCase$(Trim$(unitSystem))",
        "    Select Case EGASP_PropertyKind(key)",
        '        Case "fraction": EGASP_DisplayUnit = "-"',
        '        Case "phase"',
        "            Select Case UCase$(Trim$(tempUnit))",
        '                Case "K": EGASP_DisplayUnit = "K"',
        f'                Case "F": EGASP_DisplayUnit = {_vba_string("°F")}',
        f"                Case Else: EGASP_DisplayUnit = {_vba_string('°C')}",
        "            End Select",
        "        Case Else",
        "            Select Case system",
    ]
    thermal_specs = [spec for spec in specs if spec.kind is PropertyKind.THERMAL]
    for system in ("ENG", "IP"):
        lines.append(f'                Case "{system}"')
        lines.append("                    Select Case key")
        for spec in thermal_specs:
            lines.append(
                f'                        Case "{spec.code}": '
                + _vba_assignment("EGASP_DisplayUnit", spec.unit(system))
            )
        lines.append('                        Case Else: EGASP_DisplayUnit = ""')
        lines.append("                    End Select")
    lines += ["                Case Else", "                    Select Case key"]
    for spec in thermal_specs:
        lines.append(
            f'                        Case "{spec.code}": ' + _vba_assignment("EGASP_DisplayUnit", spec.si_unit)
        )
    lines += [
        '                        Case Else: EGASP_DisplayUnit = ""',
        "                    End Select",
        "            End Select",
        "    End Select",
        "End Function",
        "",
        "Public Function EGASP_DisplayDigits(ByVal code As String, ByVal unitSystem As String) As Long",
        "    Dim key As String",
        "    Dim system As String",
        "    key = LCase$(Trim$(code))",
        "    system = UCase$(Trim$(unitSystem))",
        "    Select Case key",
    ]
    for spec in specs:
        table = dict(spec.digits)
        if len(set(table.values())) == 1:
            lines.append(f'        Case "{spec.code}": EGASP_DisplayDigits = {table["SI"]}')
            continue
        lines.append(f'        Case "{spec.code}"')
        lines.append("            Select Case system")
        for system, digits in spec.digits:
            if system == "SI":
                continue
            lines.append(f'                Case "{system}": EGASP_DisplayDigits = {digits}')
        lines.append(f"                Case Else: EGASP_DisplayDigits = {table['SI']}")
        lines.append("            End Select")
    lines += [
        "        Case Else: EGASP_DisplayDigits = 4",
        "    End Select",
        "End Function",
        "",
        "Public Function EGASP_ConvertFromSI(ByVal code As String, ByVal unitSystem As String, ByVal value As Double) As Double",
        "    Dim key As String",
        "    Dim system As String",
        "    key = LCase$(Trim$(code))",
        "    system = UCase$(Trim$(unitSystem))",
        "    EGASP_ConvertFromSI = value",
        "    Select Case system",
    ]
    for system in ("ENG", "IP"):
        lines.append(f'        Case "{system}"')
        lines.append("            Select Case key")
        for _expression, codes in _group_by_expression(system, include_phase=True, specs=specs):
            case_list = ", ".join(f'"{code}"' for code in codes)
            spec = by_code[codes[0]]
            expr = _vba_conversion_expr(spec.conversion(system))
            lines.append(f"                Case {case_list}: EGASP_ConvertFromSI = {expr}")
        lines.append("            End Select")
    lines += [
        "    End Select",
        "End Function",
        "",
        "Public Function EGASP_FormulaWrapper(ByVal code As String, ByVal unitSystem As String, ByVal tempIsF As Boolean) As String",
        "    Dim key As String",
        "    Dim system As String",
        "    key = LCase$(Trim$(code))",
        "    system = UCase$(Trim$(unitSystem))",
        "    Select Case system",
    ]
    for system in ("ENG", "IP"):
        lines.append(f'        Case "{system}"')
        lines.append("            Select Case key")
        for expression, codes in _group_by_expression(system, specs=specs):
            case_list = ", ".join(f'"{code}"' for code in codes)
            lines.append(f'                Case {case_list}: EGASP_FormulaWrapper = "{expression}"')
        lines.append("            End Select")
    lines += [
        "    End Select",
        '    If tempIsF And EGASP_PropertyKind(key) = "phase" Then',
        '        EGASP_FormulaWrapper = EGASP_FormulaWrapper & "*9/5+32"',
        "    End If",
        "End Function",
        "",
        "Public Function EGASP_WrapperTokens() As Variant",
        "    EGASP_WrapperTokens = Array(",
    ]
    tokens = _wrapper_tokens(specs)
    lines.append("        " + ", ".join(f'"{token}"' for token in tokens))
    lines += [
        "    )",
        "End Function",
        "",
        "Public Function EGASP_WrapperSystem(ByVal wrapper As String, ByVal tempInF As Boolean) As String",
        "    Select Case wrapper",
    ]
    eng_tokens: set[str] = set()
    ip_tokens: set[str] = set()
    for spec in specs:
        if spec.kind is not PropertyKind.THERMAL:
            continue
        eng = spec.conversion("ENG")
        ip = spec.conversion("IP")
        if not eng.is_identity():
            eng_tokens.add(conversion_expression(eng))
        if not ip.is_identity():
            ip_tokens.add(conversion_expression(ip))
    ip_tokens.add(conversion_expression(by_code["tf"].conversion("IP")))
    ip_only = [token for token in tokens if token in ip_tokens and token not in eng_tokens]
    if ip_only:
        lines.append("        Case " + ", ".join(f'"{token}"' for token in ip_only))
        lines.append('            EGASP_WrapperSystem = "IP"')
    common = [token for token in tokens if token in eng_tokens and token in ip_tokens]
    for token in common:
        lines.append(f'        Case "{token}"')
        lines.append("            If tempInF Then")
        lines.append('                EGASP_WrapperSystem = "IP"')
        lines.append("            Else")
        lines.append('                EGASP_WrapperSystem = "ENG"')
        lines.append("            End If")
    eng_only = [token for token in tokens if token in eng_tokens and token not in ip_tokens]
    if eng_only:
        lines.append("        Case " + ", ".join(f'"{token}"' for token in eng_only))
        lines.append('            EGASP_WrapperSystem = "ENG"')
    lines += [
        "    End Select",
        "End Function",
        "",
    ]
    return "\n".join(lines)


def render_vba_text_module(registry: ContractRegistry = REGISTRY) -> str:
    """生成纯 ASCII 的 VBA 面板文案模块（构建时注入 .xlam）。"""
    lines: list[str] = [
        "Option Explicit",
        "Option Private Module",
        "",
        "' Generated from egasp._panel_text.py; do not edit by hand.",
    ]
    for suffix, index in (("Zh", 0), ("En", 1)):
        function = f"EGASP_Text{suffix}"
        lines += [
            "",
            f"Public Function {function}(ByVal key As String) As String",
            "    Select Case key",
        ]
        for key, pair in registry.panel_text:
            lines.append(f'        Case "{key}": ' + _vba_assignment(function, pair[index]))
        lines += [
            f"        Case Else: {function} = key",
            "    End Select",
            "End Function",
        ]
    lines.append("")
    return "\n".join(lines)


def render_c_header(golden: dict[str, float] | None = None, registry: ContractRegistry = REGISTRY) -> str:
    """生成 C 探针使用的 ABI 常量头文件。"""
    lines = [
        "#ifndef EGASP_ABI_CONTRACT_H",
        "#define EGASP_ABI_CONTRACT_H",
        "",
        f"#define EGASP_ABI_VERSION_CODE {registry.abi_version_code}",
        f"#define EGASP_PROPERTY_COUNT {len(registry.properties)}",
    ]
    for spec in registry.properties:
        lines.append(f"#define EGASP_PROP_{spec.code.upper()} {spec.prop_id}")
    for basis_name, basis_value in registry.bases:
        short = "VF" if basis_name == "VOLUME_FRACTION" else "MF"
        lines.append(f"#define EGASP_BASIS_{short} {basis_value}")
    for unit_name, unit_value in registry.temperature_units:
        short = "C" if unit_name == "CELSIUS" else "K"
        lines.append(f"#define EGASP_UNIT_{short} {unit_value}")
    for status_name, status_value in registry.statuses:
        lines.append(f"#define EGASP_STATUS_{status_name} {status_value}")
    if golden:
        lines.append("")
        for key, value in golden.items():
            lines.append(f"#define EGASP_GOLDEN_{key.upper()} {value!r}")
    lines += ["", "#endif", ""]
    return "\n".join(lines)


def preview_contract(registry: ContractRegistry = REGISTRY) -> dict[str, object]:
    """生成查询面板离线预览使用的只读元数据。"""
    properties: dict[str, object] = {}
    for spec in registry.properties:
        properties[spec.code] = {
            "id": spec.prop_id,
            "kind": spec.kind.value,
            "source": spec.source,
            "zh": spec.zh,
            "en": spec.en,
            "siUnit": spec.si_unit,
            "units": {"SI": spec.si_unit, "ENG": spec.unit("ENG"), "IP": spec.unit("IP")},
            "digits": {system: spec.digits_for(system) for system in ("SI", "ENG", "IP")},
            "convert": {
                system: {
                    "mul": conversion.mul,
                    "div": conversion.div,
                    "add": conversion.add,
                }
                for system in ("ENG", "IP")
                if not (conversion := spec.conversion(system)).is_identity()
            },
        }
    grid = registry.card_grid
    return {
        "abiVersion": registry.abi_version,
        "abiVersionCode": registry.abi_version_code,
        "codes": [spec.code for spec in registry.properties],
        "properties": properties,
        "propertyAliases": registry.property_aliases,
        "basisAliases": registry.basis_aliases,
        "groups": registry.group_codes,
        "layout": {
            "columns": grid.columns,
            "rows": registry.card_rows,
            "groupWidth": grid.group_width,
            "padding": grid.padding,
            "gap": grid.gap,
            "left": grid.left,
            "top": grid.top,
            "rowPitch": grid.row_pitch,
            "cardHeight": grid.card_height,
            "checkInset": grid.check_inset,
            "checkTop": grid.check_top,
            "checkSize": grid.check_size,
            "textInset": grid.text_inset,
            "nameTop": grid.name_top,
            "nameHeight": grid.name_height,
            "codeTop": grid.code_top,
            "codeHeight": grid.code_height,
        },
        "unitSystems": [
            {"code": unit.code, "zh": unit.zh, "en": unit.en, "temp": unit.temp, "fixed": unit.fixed}
            for unit in registry.unit_systems
        ],
    }


__all__ = [
    "ABI_VERSION",
    "ABI_VERSION_CODE",
    "BASIS_ALIASES",
    "BasisCode",
    "BridgeStatus",
    "CARD_GRID",
    "CardGridSpec",
    "ContractRegistry",
    "Conversion",
    "GROUP_CODES",
    "PROPERTY_ALIASES",
    "PROPERTY_BY_CODE",
    "PROPERTY_BY_ID",
    "PROPERTY_NAMES",
    "PROPERTY_SPECS",
    "PropertyKind",
    "PropertySpec",
    "REGISTRY",
    "TemperatureUnitCode",
    "UNIT_SYSTEMS",
    "UnitSystemSpec",
    "preview_contract",
    "render_c_header",
    "render_vba_module",
    "render_vba_text_module",
]
