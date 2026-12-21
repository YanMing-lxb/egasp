"""约束 VBA 加载项源码的缺省规则、帮助回调与编码契约。"""

from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
BAS = ROOT / "addin" / "EGASP_Native.bas"
RIBBON = ROOT / "addin" / "customUI.xml"


def _bas() -> str:
    # 构建链按 ascii 读入模块，源码必须保持纯 ASCII。
    return BAS.read_text(encoding="ascii")


def test_bas_is_ascii_and_keeps_help_callback() -> None:
    source = _bas()
    ribbon = RIBBON.read_text(encoding="utf-8")
    assert "EGASP_HelpRibbon" in source
    assert 'onAction="EGASP_HelpRibbon"' in ribbon
    assert source.count("__EGASP_PYTHON_DLL__") == 1


def test_temperature_default_applies_to_all_properties() -> None:
    source = _bas()
    # 不再按 prop < 6 拦截缺温度；所有物性缺省 25 °C / 298.15 K。
    assert "prop < 6" not in source
    assert "temperature = 25" in source
    assert "temperature = 298.15" in source


def test_empty_basis_falls_back_to_volume_fraction() -> None:
    source = _bas()
    assert "Len(Trim$(CStr(basis))) = 0" in source


def test_empty_unit_falls_back_to_celsius_and_uses_shared_alias_table() -> None:
    source = _bas()
    assert 'Case "", "C": unitCode = EGASP_UNIT_C' in source
    assert "EGASP_CanonicalProperty(hOut)" in source
    assert "BRIDGE_ABI" not in source
    assert "EGASP_ABI_VERSION_CODE" in source
    helpers = (ROOT / "addin" / "EGASP_QueryHelpers.bas").read_text(encoding="ascii")
    assert helpers.count("Public Function EGASP_BuildFormulaWithSystem") == 1
    assert helpers.count("EGASP_BuildFormula = EGASP_BuildFormulaWithSystem(") == 1
    assert "Public Function EGASP_CanonicalProperty" not in helpers


def test_numeric_and_finite_guards_present() -> None:
    source = _bas()
    assert "IsNumeric(conc)" in source
    assert "IsNumeric(temp)" in source
    assert "IsFiniteDouble" in source


def test_scientific_literals_stay_within_double_range() -> None:
    source = _bas()
    # VBA rejects a numeric literal above IEEE 754 Double max at compile time,
    # which would break EGASP_Native before any formula can run.
    literals = re.findall(r"(?<![\w.])(\d+(?:\.\d+)?[eE][+-]?\d+)", source)
    assert literals, "expected the finite-range guard literal"
    for literal in literals:
        assert float(literal) <= sys.float_info.max, f"{literal} exceeds the VBA Double range"


def test_helpers_use_contract_unit_system_lookup() -> None:
    helpers = (ROOT / "addin" / "EGASP_QueryHelpers.bas").read_text(encoding="ascii")
    # 辅助模块不能调用窗体私有函数 UnitSystemCode；单位制归一化统一走契约模块。
    assert "system = EGASP_UnitSystemCode(unitSystem)" in helpers
    assert not re.search(r"(?<!EGASP_)UnitSystemCode\(", helpers)


def test_form_does_not_shadow_brand_left_helper() -> None:
    form = (ROOT / "addin" / "frmEGASPQuery.bas").read_text(encoding="ascii")
    # 局部变量与函数同名会让 VBA 把 BrandLeft() 当成数组访问而报语法错误。
    assert "Dim brandLeft As Single" not in form
    assert "logoLeft = BrandLeft()" in form


def test_help_path_resolution_with_fallback() -> None:
    source = _bas()
    assert "ResolveHelpPath" in source
    assert "Dir(candidate)" in source
    assert "LOCALAPPDATA" in source
    assert "EGASP-Spreadsheet-Help.html" in source
