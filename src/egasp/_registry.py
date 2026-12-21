"""跨 Python、VBA、C 探针与构建脚本共享契约的唯一注册表。

本模块只保存事实与派生视图，不负责渲染具体产物；渲染器与消费者从
``REGISTRY`` 读取，测试通过构造变体注册表证明生成物会同步变化。
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import IntEnum, StrEnum
from math import ceil
from types import MappingProxyType
from typing import Final

from egasp._panel_text import PANEL_TEXT

ABI_VERSION: Final[str] = "1.1"


def _version_code(text: str) -> int:
    """人类可读版本转跨语言整数码：major * 100 + minor（1.1 -> 101）。"""
    major, minor = (int(part) for part in text.split("."))
    return major * 100 + minor


class Property(StrEnum):
    """六种可查询物性；枚举声明顺序即数组/State/JSON 的规范顺序。"""

    RHO = "rho"
    CP = "cp"
    K = "k"
    MU = "mu"
    H = "h"
    S = "s"

    @property
    def row(self) -> int:
        """该物性在 ``PROPERTY_NAMES`` 中的规范行号。"""
        return PROPERTY_INDEX[self.value]


class PhaseStatus(StrEnum):
    """温度点相对于模型域与单相有效域的状态。"""

    SINGLE_PHASE = "single_phase"
    PHASE_INVALID = "phase_invalid"
    OUTSIDE_DOMAIN = "outside_domain"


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


KELVIN_OFFSET: Final[float] = 273.15
REFERENCE_TEMPERATURE_C: Final[float] = 25.0
DOMAIN_TOL: Final[float] = 1e-9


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


@dataclass(frozen=True)
class CardGridSpec:
    """属性卡片网格与运行期自适应布局共享的几何参数。"""

    columns: int = 2
    group_width: int = 250
    padding: int = 8
    gap: int = 4
    left: int = 4
    top: int = 54
    row_pitch: int = 40
    card_height: int = 32
    check_inset: int = 3
    check_top: int = 9
    check_size: int = 14
    text_inset: int = 20
    name_top: int = 1
    name_height: int = 14
    code_top: int = 16
    code_height: int = 13

    @property
    def card_width(self) -> int:
        return (self.group_width - self.padding - self.gap) // self.columns

    @property
    def text_width(self) -> int:
        return self.card_width - self.text_inset - self.gap


@dataclass(frozen=True)
class AbiCodeSpec:
    """跨语言整数码项：``name`` 是 API 语义名，``symbol`` 是 C/VBA 兼容符号后缀。"""

    name: str
    value: int
    symbol: str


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

UNIT_SYSTEMS: Final[tuple[UnitSystemSpec, ...]] = (
    UnitSystemSpec("SI", "SI (°C)", "SI (°C)", "C", False),
    UnitSystemSpec("SI_K", "SI (K)", "SI (K)", "K", True),
    UnitSystemSpec("STARCCM", "STAR-CCM+ (默认)", "STAR-CCM+ (Default)", "K", True),
    UnitSystemSpec("ENG", "工程常用 (kJ, mPa·s)", "Engineering (kJ, mPa·s)", "C", False),
    UnitSystemSpec("IP", "英制 (IP)", "Imperial (IP)", "F", True),
)

CARD_GRID: Final[CardGridSpec] = CardGridSpec()


@dataclass(frozen=True)
class ContractRegistry:
    """可替换的只读契约快照，供渲染器与变异测试共同使用。"""

    properties: tuple[PropertySpec, ...]
    unit_systems: tuple[UnitSystemSpec, ...]
    card_grid: CardGridSpec
    panel_text: tuple[tuple[str, tuple[str, str]], ...]
    abi_version: str = ABI_VERSION
    statuses: tuple[tuple[str, int], ...] = tuple((status.name, status.value) for status in BridgeStatus)
    bases: tuple[AbiCodeSpec, ...] = (
        AbiCodeSpec("VOLUME_FRACTION", BasisCode.VOLUME_FRACTION.value, "VF"),
        AbiCodeSpec("MASS_FRACTION", BasisCode.MASS_FRACTION.value, "MF"),
    )
    temperature_units: tuple[AbiCodeSpec, ...] = (
        AbiCodeSpec("CELSIUS", TemperatureUnitCode.CELSIUS.value, "C"),
        AbiCodeSpec("KELVIN", TemperatureUnitCode.KELVIN.value, "K"),
    )

    @property
    def abi_version_code(self) -> int:
        return _version_code(self.abi_version)

    @property
    def property_by_id(self) -> dict[int, PropertySpec]:
        return {spec.prop_id: spec for spec in self.properties}

    @property
    def property_by_code(self) -> dict[str, PropertySpec]:
        return {spec.code: spec for spec in self.properties}

    @property
    def property_aliases(self) -> dict[str, str]:
        return {alias: spec.code for spec in self.properties for alias in (spec.code, *spec.aliases)}

    @property
    def basis_aliases(self) -> dict[str, str]:
        short_aliases = {"vf": ("v",), "mf": ("m",)}
        return {
            alias: spec.code
            for spec in self.properties
            if spec.kind is PropertyKind.FRACTION
            for alias in (spec.code, *spec.aliases, *short_aliases[spec.code])
        }

    @property
    def group_codes(self) -> dict[str, str]:
        return {
            "single": self.properties[0].code,
            "thermal": ",".join(spec.code for spec in self.properties if spec.kind is PropertyKind.THERMAL),
            "phase": ",".join(
                spec.code for spec in self.properties if spec.kind in (PropertyKind.PHASE, PropertyKind.FRACTION)
            ),
            "all": ",".join(spec.code for spec in self.properties),
        }

    @property
    def card_rows(self) -> int:
        return ceil(len(self.properties) / self.card_grid.columns)


REGISTRY: Final[ContractRegistry] = ContractRegistry(
    properties=PROPERTY_SPECS,
    unit_systems=UNIT_SYSTEMS,
    card_grid=CARD_GRID,
    panel_text=tuple(PANEL_TEXT.items()),
)

PROPERTY_NAMES: Final[tuple[str, ...]] = tuple(
    spec.code for spec in PROPERTY_SPECS if spec.kind is PropertyKind.THERMAL
)
PROPERTY_INDEX: Final[MappingProxyType[str, int]] = MappingProxyType(
    {name: index for index, name in enumerate(PROPERTY_NAMES)}
)
PROPERTY_UNITS: Final[MappingProxyType[str, str]] = MappingProxyType(
    {spec.code: spec.si_unit for spec in PROPERTY_SPECS if spec.kind is PropertyKind.THERMAL}
)
NON_PROPERTY_SOURCES: Final[frozenset[str]] = frozenset(
    {"freezing_point", "boiling_point", "volume_fraction", "mass_fraction"}
)


def validate_registry(registry: ContractRegistry = REGISTRY) -> None:
    """显式校验跨语言契约的闭合性；不放在导入期执行。"""
    specs = registry.properties
    if [spec.prop_id for spec in specs] != list(range(1, len(specs) + 1)):
        raise ValueError(f"物性编号必须连续从 1 开始：{[spec.prop_id for spec in specs]}")
    codes = [spec.code for spec in specs]
    if len(set(codes)) != len(codes):
        raise ValueError(f"物性代码重复：{codes}")
    if any(not alias or code not in codes for alias, code in registry.property_aliases.items()):
        raise ValueError(f"非法物性别名：{registry.property_aliases}")
    known_sources = {"property"} | NON_PROPERTY_SOURCES
    for spec in specs:
        if (spec.kind is PropertyKind.THERMAL and spec.source != "property") or spec.source not in known_sources:
            raise ValueError(f"{spec.code} 使用非法 source：{spec.source!r}")
        if set(dict(spec.digits)) != {"SI", "ENG", "IP"}:
            raise ValueError(f"{spec.code} 缺少 SI/ENG/IP 精度表")
        if not set(dict(spec.conversions)) <= {"ENG", "IP"}:
            raise ValueError(f"{spec.code} 含未知单位制换算")
    if not registry.unit_systems or len({unit.code for unit in registry.unit_systems}) != len(registry.unit_systems):
        raise ValueError("单位制表为空或代码重复")
    if registry.card_grid.columns <= 0 or registry.card_rows <= 0:
        raise ValueError("卡片网格行列数必须为正")
    if len({key for key, _pair in registry.panel_text}) != len(registry.panel_text) or any(
        not key or len(pair) != 2 for key, pair in registry.panel_text
    ):
        raise ValueError("面板文案键重复或条目非法")
    status_names = [name for name, _value in registry.statuses]
    if not status_names or len(set(status_names)) != len(status_names):
        raise ValueError("statuses 为空或名称重复")
    for table_name, table in (
        ("bases", registry.bases),
        ("temperature_units", registry.temperature_units),
    ):
        names = [item.name for item in table]
        symbols = [item.symbol for item in table]
        if not names or len(set(names)) != len(names):
            raise ValueError(f"{table_name} 为空或名称重复")
        if len(set(symbols)) != len(symbols) or any(not symbol.isidentifier() for symbol in symbols):
            raise ValueError(f"{table_name} symbol 重复或非法：{symbols}")
    if registry.abi_version_code <= 0:
        raise ValueError(f"ABI 版本非法：{registry.abi_version!r}")
