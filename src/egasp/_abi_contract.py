"""表格桥接 ABI 与物性元数据的唯一来源。

所有跨 Python、VBA 与 C 探针共享的编号、状态码、物性别名、展示单位、
换算系数和内置物性组都在这里定义一次；VBA 模块、C 头文件与查询面板
预览数据均由本模块生成，其他位置不得再手写第二份映射。
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import IntEnum, StrEnum
from typing import Final

from egasp._properties import PROPERTY_NAMES

ABI_VERSION: Final[tuple[int, int]] = (1, 1)
ABI_VERSION_TEXT: Final[str] = f"{ABI_VERSION[0]}.{ABI_VERSION[1]}"
# C/VBA 跨语言只比较整数码：major * 100 + minor（1.1 -> 101），避免浮点相等。
ABI_VERSION_CODE: Final[int] = ABI_VERSION[0] * 100 + ABI_VERSION[1]


class BridgeStatus(IntEnum):
    """表格桥接返回状态；数值进入 VBA 后映射为 Excel 错误。"""

    SUCCESS = 1
    INVALID_ARGUMENT = 2
    OUT_OF_RANGE = 3
    NOT_AVAILABLE = 4
    INTERNAL_ERROR = 5


class BasisCode(IntEnum):
    """浓度基准编码。"""

    VOLUME_FRACTION = 1
    MASS_FRACTION = 2


class TemperatureUnitCode(IntEnum):
    """温度单位编码。"""

    CELSIUS = 1
    KELVIN = 2


class PropertyKind(StrEnum):
    """物性类别决定温度/相态处理方式。"""

    THERMAL = "thermal"
    PHASE = "phase"
    FRACTION = "fraction"


@dataclass(frozen=True)
class Conversion:
    """SI 到目标单位制的线性换算：``value * mul / div + add``。"""

    mul: float = 1.0
    div: float = 1.0
    add: float = 0.0

    def is_identity(self) -> bool:
        return self.mul == 1.0 and self.div == 1.0 and self.add == 0.0

    def apply(self, value: float) -> float:
        return value * self.mul / self.div + self.add


@dataclass(frozen=True)
class PropertySpec:
    """一项表格 ABI 物性的完整元数据。"""

    prop_id: int
    code: str
    kind: PropertyKind
    zh: str
    en: str
    aliases: tuple[str, ...]
    si_unit: str
    display_units: tuple[tuple[str, str], ...]
    digits: tuple[tuple[str, int], ...]
    conversions: tuple[tuple[str, Conversion], ...]
    source: str = "property"
    cli_format: str = ""

    def unit(self, system: str) -> str:
        return dict(self.display_units).get(system, self.si_unit)

    def digits_for(self, system: str) -> int:
        table = dict(self.digits)
        return table.get(system, table["SI"])

    def conversion(self, system: str) -> Conversion:
        return dict(self.conversions).get(system, Conversion())


@dataclass(frozen=True)
class UnitSystemSpec:
    """查询面板单位制条目（离线预览与 VBA 面板共用）。"""

    code: str
    zh: str
    en: str
    temp: str
    fixed: bool


# 编号顺序与核心库 PROPERTY_NAMES 及查询面板卡片顺序一致，ID = 下标 + 1：
# 1-6 热物性（rho, cp, k, mu, h, s），7-8 相界，9-10 浓度换算。
PROPERTY_SPECS: Final[tuple[PropertySpec, ...]] = (
    PropertySpec(
        1,
        "rho",
        PropertyKind.THERMAL,
        "密度",
        "Density",
        ("density",),
        "kg/m³",
        (("ENG", "kg/m³"), ("IP", "lb/ft³")),
        (("SI", 2), ("ENG", 2), ("IP", 2)),
        (("IP", Conversion(mul=0.0624279606)),),
        cli_format=".2f",
    ),
    PropertySpec(
        2,
        "cp",
        PropertyKind.THERMAL,
        "比热容",
        "Specific heat",
        ("specific_heat",),
        "J/(kg·K)",
        (("ENG", "kJ/(kg·K)"), ("IP", "BTU/(lb·°F)")),
        (("SI", 1), ("ENG", 3), ("IP", 4)),
        (("ENG", Conversion(div=1000.0)), ("IP", Conversion(div=4186.8))),
        cli_format=".2f",
    ),
    PropertySpec(
        3,
        "k",
        PropertyKind.THERMAL,
        "导热系数",
        "Thermal cond.",
        ("thermal_conductivity",),
        "W/(m·K)",
        (("ENG", "W/(m·K)"), ("IP", "BTU/(h·ft·°F)")),
        (("SI", 4), ("ENG", 4), ("IP", 4)),
        (("IP", Conversion(mul=0.5777893165)),),
        cli_format=".4f",
    ),
    PropertySpec(
        4,
        "mu",
        PropertyKind.THERMAL,
        "动力粘度",
        "Viscosity",
        ("viscosity",),
        "Pa·s",
        (("ENG", "mPa·s"), ("IP", "cP")),
        (("SI", 6), ("ENG", 3), ("IP", 3)),
        (("ENG", Conversion(mul=1000.0)), ("IP", Conversion(mul=1000.0))),
        cli_format=".4e",
    ),
    PropertySpec(
        5,
        "h",
        PropertyKind.THERMAL,
        "比焓",
        "Enthalpy",
        ("enthalpy",),
        "J/kg",
        (("ENG", "kJ/kg"), ("IP", "BTU/lb")),
        (("SI", 0), ("ENG", 3), ("IP", 2)),
        (("ENG", Conversion(div=1000.0)), ("IP", Conversion(div=2326.0))),
        cli_format=".2f",
    ),
    PropertySpec(
        6,
        "s",
        PropertyKind.THERMAL,
        "熵值",
        "Entropy",
        ("entropy",),
        "J/(kg·K)",
        (("ENG", "kJ/(kg·K)"), ("IP", "BTU/(lb·°F)")),
        (("SI", 0), ("ENG", 3), ("IP", 2)),
        (("ENG", Conversion(div=1000.0)), ("IP", Conversion(div=4186.8))),
        cli_format=".2f",
    ),
    PropertySpec(
        7,
        "tf",
        PropertyKind.PHASE,
        "冰点",
        "Freezing point",
        ("freezing", "freezing_point"),
        "°C / K",
        (),
        (("SI", 2), ("ENG", 2), ("IP", 2)),
        (("IP", Conversion(mul=9.0, div=5.0, add=32.0)),),
        "freezing_point",
    ),
    PropertySpec(
        8,
        "tb",
        PropertyKind.PHASE,
        "沸点",
        "Boiling point",
        ("boiling", "boiling_point"),
        "°C / K",
        (),
        (("SI", 2), ("ENG", 2), ("IP", 2)),
        (("IP", Conversion(mul=9.0, div=5.0, add=32.0)),),
        "boiling_point",
    ),
    PropertySpec(
        9,
        "vf",
        PropertyKind.FRACTION,
        "体积分数",
        "Volume fraction",
        ("vol", "phi", "volume", "volume_fraction", "volume_concentration"),
        "-",
        (),
        (("SI", 4), ("ENG", 4), ("IP", 4)),
        (),
        "volume_fraction",
    ),
    PropertySpec(
        10,
        "mf",
        PropertyKind.FRACTION,
        "质量分数",
        "Mass fraction",
        ("wm", "mass", "mass_fraction", "mass_concentration"),
        "-",
        (),
        (("SI", 4), ("ENG", 4), ("IP", 4)),
        (),
        "mass_fraction",
    ),
)

if tuple(spec.code for spec in PROPERTY_SPECS if spec.kind is PropertyKind.THERMAL) != PROPERTY_NAMES:
    raise RuntimeError("ABI 热物性编号顺序与 egasp._properties.PROPERTY_NAMES 不一致")
if tuple(spec.prop_id for spec in PROPERTY_SPECS) != tuple(range(1, len(PROPERTY_SPECS) + 1)):
    raise RuntimeError("ABI 物性编号必须从 1 连续递增")
if tuple(spec.code for spec in PROPERTY_SPECS) != (*PROPERTY_NAMES, "tf", "tb", "vf", "mf"):
    raise RuntimeError("ABI 物性代码顺序与核心物性顺序不一致")
if not all(spec.cli_format for spec in PROPERTY_SPECS if spec.kind is PropertyKind.THERMAL):
    raise RuntimeError("ABI 热物性缺少 CLI 展示格式")

PROPERTY_BY_ID: Final[dict[int, PropertySpec]] = {spec.prop_id: spec for spec in PROPERTY_SPECS}
PROPERTY_BY_CODE: Final[dict[str, PropertySpec]] = {spec.code: spec for spec in PROPERTY_SPECS}

PROPERTY_ALIASES: Final[dict[str, str]] = {
    alias: spec.code for spec in PROPERTY_SPECS for alias in (spec.code, *spec.aliases)
}
BASIS_ALIASES: Final[dict[str, str]] = {
    "vf": "vf",
    "v": "vf",
    "volume": "vf",
    "vol": "vf",
    "phi": "vf",
    "volume_fraction": "vf",
    "volume_concentration": "vf",
    "mf": "mf",
    "m": "mf",
    "mass": "mf",
    "wm": "mf",
    "mass_fraction": "mf",
    "mass_concentration": "mf",
}

# 内置物性组代码串；键值同时兼容 VBA 的 #single 形式。
GROUP_CODES: Final[dict[str, str]] = {
    "single": PROPERTY_SPECS[0].code,
    "thermal": ",".join(spec.code for spec in PROPERTY_SPECS if spec.kind is PropertyKind.THERMAL),
    "phase": ",".join(spec.code for spec in PROPERTY_SPECS if spec.kind in (PropertyKind.PHASE, PropertyKind.FRACTION)),
    "all": ",".join(spec.code for spec in PROPERTY_SPECS),
}

UNIT_SYSTEMS: Final[tuple[UnitSystemSpec, ...]] = (
    UnitSystemSpec("SI", "SI (°C)", "SI (°C)", "C", False),
    UnitSystemSpec("SI_K", "SI (K)", "SI (K)", "K", True),
    UnitSystemSpec("STARCCM", "STAR-CCM+ (默认)", "STAR-CCM+ (Default)", "K", True),
    UnitSystemSpec("ENG", "工程常用 (kJ, mPa·s)", "Engineering (kJ, mPa·s)", "C", False),
    UnitSystemSpec("IP", "英制 (IP)", "Imperial (IP)", "F", True),
)

# 兼容旧式常量导入：状态码直接导出 IntEnum 成员。
SUCCESS: Final[BridgeStatus] = BridgeStatus.SUCCESS
INVALID_ARGUMENT: Final[BridgeStatus] = BridgeStatus.INVALID_ARGUMENT
OUT_OF_RANGE: Final[BridgeStatus] = BridgeStatus.OUT_OF_RANGE
NOT_AVAILABLE: Final[BridgeStatus] = BridgeStatus.NOT_AVAILABLE
INTERNAL_ERROR: Final[BridgeStatus] = BridgeStatus.INTERNAL_ERROR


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
    """把任意文本编码为纯 ASCII 的 VBA 字符串表达式（中文用 ChrW$ 拼接）。"""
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
            parts.append(f"W(&H{ord(char):04X})")
    if buffer:
        parts.append(_vba_ascii(buffer))
    return " & ".join(parts)


def _vba_assignment(name: str, text: str, indent: str = "            ") -> str:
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


def _group_by_expression(system: str, *, include_phase: bool = False) -> tuple[tuple[str, tuple[str, ...]], ...]:
    grouped: dict[str, list[str]] = {}
    for spec in PROPERTY_SPECS:
        if spec.kind is not PropertyKind.THERMAL and not (include_phase and spec.kind is PropertyKind.PHASE):
            continue
        conversion = spec.conversion(system)
        if conversion.is_identity():
            continue
        grouped.setdefault(conversion_expression(conversion), []).append(spec.code)
    return tuple((expression, tuple(codes)) for expression, codes in grouped.items())


def _wrapper_tokens() -> tuple[str, ...]:
    tokens: list[str] = []
    for spec in PROPERTY_SPECS:
        for system in ("ENG", "IP"):
            conversion = spec.conversion(system)
            if spec.kind is PropertyKind.THERMAL and not conversion.is_identity():
                token = conversion_expression(conversion)
                if token not in tokens:
                    tokens.append(token)
    phase_token = next(
        conversion_expression(spec.conversion("IP")) for spec in PROPERTY_SPECS if spec.kind is PropertyKind.PHASE
    )
    if phase_token not in tokens:
        tokens.insert(0, phase_token)

    def sort_key(token: str) -> tuple[int, int]:
        order = ("*9/5+32", "*0.0624279606", "*0.5777893165", "/4186.8", "/2326", "*1000", "/1000")
        return (order.index(token) if token in order else len(order), len(token))

    return tuple(sorted(tokens, key=sort_key))


def render_vba_module() -> str:
    """生成纯 ASCII 的 VBA 契约模块（构建时注入 .xlam）。"""
    lines: list[str] = [
        "Option Explicit",
        "Option Private Module",
        "",
        "' Generated from egasp._abi_contract.py; do not edit by hand.",
        f"Public Const EGASP_ABI_VERSION_CODE As Long = {ABI_VERSION_CODE}",
        f"Public Const EGASP_PROPERTY_COUNT As Long = {len(PROPERTY_SPECS)}",
        f"Public Const EGASP_UNIT_SYSTEM_COUNT As Long = {len(UNIT_SYSTEMS)}",
    ]
    for status in BridgeStatus:
        lines.append(f"Public Const EGASP_STATUS_{status.name} As Long = {status.value}")
    for basis_name, basis in (("VF", BasisCode.VOLUME_FRACTION), ("MF", BasisCode.MASS_FRACTION)):
        lines.append(f"Public Const EGASP_BASIS_{basis_name} As Long = {basis.value}")
    lines.append('Public Const EGASP_BASIS_CODE_VF As String = "vf"')
    lines.append('Public Const EGASP_BASIS_CODE_MF As String = "mf"')
    for unit_name, unit in (("C", TemperatureUnitCode.CELSIUS), ("K", TemperatureUnitCode.KELVIN)):
        lines.append(f"Public Const EGASP_UNIT_{unit_name} As Long = {unit.value}")
    lines += [
        "",
        "Private Function W(ByVal code As Long) As String",
        "    W = ChrW$(code)",
        "End Function",
        "",
        "Public Function EGASP_UnitSystemCode(ByVal text As String) As String",
        "    Select Case UCase$(Trim$(text))",
    ]
    for unit in UNIT_SYSTEMS:
        if unit.code == UNIT_SYSTEMS[0].code:
            continue
        lines.append(f'        Case "{unit.code}": EGASP_UnitSystemCode = "{unit.code}"')
    lines += [
        f'        Case Else: EGASP_UnitSystemCode = "{UNIT_SYSTEMS[0].code}"',
        "    End Select",
        "End Function",
        "",
        "Public Function EGASP_UnitSystemCodeByIndex(ByVal index As Long) As String",
        "    Select Case index",
    ]
    for index, unit in enumerate(UNIT_SYSTEMS):
        lines.append(f'        Case {index}: EGASP_UnitSystemCodeByIndex = "{unit.code}"')
    lines += [
        f'        Case Else: EGASP_UnitSystemCodeByIndex = "{UNIT_SYSTEMS[0].code}"',
        "    End Select",
        "End Function",
        "",
        "Public Function EGASP_UnitSystemIndex(ByVal text As String) As Long",
        "    Select Case EGASP_UnitSystemCode(text)",
    ]
    for index, unit in enumerate(UNIT_SYSTEMS):
        lines.append(f'        Case "{unit.code}": EGASP_UnitSystemIndex = {index}')
    lines += [
        "    End Select",
        "End Function",
        "",
        "Public Function EGASP_UnitSystemNameZh(ByVal text As String) As String",
        "    Select Case EGASP_UnitSystemCode(text)",
    ]
    for unit in UNIT_SYSTEMS:
        lines.append(f'        Case "{unit.code}": ' + _vba_assignment("EGASP_UnitSystemNameZh", unit.zh, "").lstrip())
    lines += [
        "    End Select",
        "End Function",
        "",
        "Public Function EGASP_UnitSystemNameEn(ByVal text As String) As String",
        "    Select Case EGASP_UnitSystemCode(text)",
    ]
    for unit in UNIT_SYSTEMS:
        lines.append(f'        Case "{unit.code}": ' + _vba_assignment("EGASP_UnitSystemNameEn", unit.en, "").lstrip())
    lines += [
        "    End Select",
        "End Function",
        "",
        "Public Function EGASP_UnitSystemTemp(ByVal text As String) As String",
        "    Select Case EGASP_UnitSystemCode(text)",
    ]
    for unit in UNIT_SYSTEMS:
        lines.append(f'        Case "{unit.code}": EGASP_UnitSystemTemp = "{unit.temp}"')
    lines += [
        "    End Select",
        "End Function",
        "",
        "Public Function EGASP_UnitSystemTempFixed(ByVal text As String) As Boolean",
        "    Select Case EGASP_UnitSystemCode(text)",
    ]
    fixed_codes = ", ".join(f'"{unit.code}"' for unit in UNIT_SYSTEMS if unit.fixed)
    lines += [
        f"        Case {fixed_codes}: EGASP_UnitSystemTempFixed = True",
        "    End Select",
        "End Function",
        "",
        "Public Function EGASP_PropertyCode(ByVal index As Long) As String",
        "    Select Case index",
    ]
    for index, spec in enumerate(PROPERTY_SPECS):
        lines.append(f'        Case {index}: EGASP_PropertyCode = "{spec.code}"')
    lines += [
        '        Case Else: EGASP_PropertyCode = ""',
        "    End Select",
        "End Function",
        "",
        "Public Function EGASP_PropertyIndex(ByVal code As String) As Long",
        "    Select Case LCase$(Trim$(code))",
    ]
    for index, spec in enumerate(PROPERTY_SPECS):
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
        codes = ", ".join(f'"{spec.code}"' for spec in PROPERTY_SPECS if spec.kind is kind)
        lines.append(f'        Case {codes}: EGASP_PropertyKind = "{kind.value}"')
    lines += [
        '        Case Else: EGASP_PropertyKind = ""',
        "    End Select",
        "End Function",
        "",
        "Public Function EGASP_PropertyNameZh(ByVal code As String) As String",
        "    Select Case LCase$(Trim$(code))",
    ]
    for spec in PROPERTY_SPECS:
        lines.append(f'        Case "{spec.code}": ' + _vba_assignment("EGASP_PropertyNameZh", spec.zh, "").lstrip())
    lines += [
        '        Case Else: EGASP_PropertyNameZh = ""',
        "    End Select",
        "End Function",
        "",
        "Public Function EGASP_PropertyNameEn(ByVal code As String) As String",
        "    Select Case LCase$(Trim$(code))",
    ]
    for spec in PROPERTY_SPECS:
        lines.append(f'        Case "{spec.code}": ' + _vba_assignment("EGASP_PropertyNameEn", spec.en, "").lstrip())
    lines += [
        '        Case Else: EGASP_PropertyNameEn = ""',
        "    End Select",
        "End Function",
        "",
        "Public Function EGASP_PropertySiUnit(ByVal code As String) As String",
        "    Select Case LCase$(Trim$(code))",
    ]
    for spec in PROPERTY_SPECS:
        lines.append(
            f'        Case "{spec.code}": ' + _vba_assignment("EGASP_PropertySiUnit", spec.si_unit, "").lstrip()
        )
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
    for alias, code in sorted(PROPERTY_ALIASES.items()):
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
    for alias, code in sorted(BASIS_ALIASES.items()):
        lines.append(f'        Case "{alias}": EGASP_CanonicalBasis = "{code}"')
    lines += [
        '        Case Else: EGASP_CanonicalBasis = ""',
        "    End Select",
        "End Function",
        "",
        "Public Function EGASP_GroupCodes(ByVal key As String) As String",
        "    Select Case LCase$(Trim$(key))",
    ]
    for key, codes in GROUP_CODES.items():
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
    thermal_specs = [spec for spec in PROPERTY_SPECS if spec.kind is PropertyKind.THERMAL]
    for system in ("ENG", "IP"):
        lines.append(f'                Case "{system}"')
        lines.append("                    Select Case key")
        for spec in thermal_specs:
            lines.append(
                f'                        Case "{spec.code}": '
                + _vba_assignment("EGASP_DisplayUnit", spec.unit(system), "").lstrip()
            )
        lines.append('                        Case Else: EGASP_DisplayUnit = ""')
        lines.append("                    End Select")
    lines += ["                Case Else", "                    Select Case key"]
    for spec in thermal_specs:
        lines.append(
            f'                        Case "{spec.code}": '
            + _vba_assignment("EGASP_DisplayUnit", spec.si_unit, "").lstrip()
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
    for spec in PROPERTY_SPECS:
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
        for _expression, codes in _group_by_expression(system, include_phase=True):
            case_list = ", ".join(f'"{code}"' for code in codes)
            spec = PROPERTY_BY_CODE[codes[0]]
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
        for expression, codes in _group_by_expression(system):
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
    tokens = _wrapper_tokens()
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
    for spec in PROPERTY_SPECS:
        if spec.kind is not PropertyKind.THERMAL:
            continue
        eng = spec.conversion("ENG")
        ip = spec.conversion("IP")
        if not eng.is_identity():
            eng_tokens.add(conversion_expression(eng))
        if not ip.is_identity():
            ip_tokens.add(conversion_expression(ip))
    ip_tokens.add(conversion_expression(PROPERTY_BY_CODE["tf"].conversion("IP")))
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


def render_c_header(golden: dict[str, float] | None = None) -> str:
    """生成 C 探针使用的 ABI 常量头文件。"""
    lines = [
        "#ifndef EGASP_ABI_CONTRACT_H",
        "#define EGASP_ABI_CONTRACT_H",
        "",
        f"#define EGASP_ABI_VERSION_CODE {ABI_VERSION_CODE}",
        f"#define EGASP_PROPERTY_COUNT {len(PROPERTY_SPECS)}",
    ]
    for spec in PROPERTY_SPECS:
        lines.append(f"#define EGASP_PROP_{spec.code.upper()} {spec.prop_id}")
    for basis_name, basis in (("VF", BasisCode.VOLUME_FRACTION), ("MF", BasisCode.MASS_FRACTION)):
        lines.append(f"#define EGASP_BASIS_{basis_name} {basis.value}")
    for unit_name, unit in (("C", TemperatureUnitCode.CELSIUS), ("K", TemperatureUnitCode.KELVIN)):
        lines.append(f"#define EGASP_UNIT_{unit_name} {unit.value}")
    for status in BridgeStatus:
        lines.append(f"#define EGASP_STATUS_{status.name} {status.value}")
    if golden:
        lines.append("")
        for key, value in golden.items():
            lines.append(f"#define EGASP_GOLDEN_{key.upper()} {value!r}")
    lines += ["", "#endif", ""]
    return "\n".join(lines)


def preview_contract() -> dict[str, object]:
    """生成查询面板离线预览使用的只读元数据。"""
    properties: dict[str, object] = {}
    for spec in PROPERTY_SPECS:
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
    return {
        "abiVersion": ABI_VERSION_TEXT,
        "abiVersionCode": ABI_VERSION_CODE,
        "codes": [spec.code for spec in PROPERTY_SPECS],
        "properties": properties,
        "propertyAliases": dict(PROPERTY_ALIASES),
        "basisAliases": dict(BASIS_ALIASES),
        "groups": dict(GROUP_CODES),
        "unitSystems": [
            {"code": unit.code, "zh": unit.zh, "en": unit.en, "temp": unit.temp, "fixed": unit.fixed}
            for unit in UNIT_SYSTEMS
        ],
    }


__all__ = [
    "ABI_VERSION",
    "ABI_VERSION_CODE",
    "ABI_VERSION_TEXT",
    "BASIS_ALIASES",
    "BasisCode",
    "BridgeStatus",
    "Conversion",
    "GROUP_CODES",
    "INTERNAL_ERROR",
    "INVALID_ARGUMENT",
    "NOT_AVAILABLE",
    "OUT_OF_RANGE",
    "PROPERTY_ALIASES",
    "PROPERTY_BY_CODE",
    "PROPERTY_BY_ID",
    "PROPERTY_SPECS",
    "PropertyKind",
    "PropertySpec",
    "SUCCESS",
    "TemperatureUnitCode",
    "UNIT_SYSTEMS",
    "UnitSystemSpec",
    "preview_contract",
    "render_c_header",
    "render_vba_module",
]
