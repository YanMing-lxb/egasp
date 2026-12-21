"""全仓生产代码静态审计：重复事实只允许在 canonical 定义处出现一次。"""

from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SCAN_ROOTS = (ROOT / "src", ROOT / "tools", ROOT / "addin")
SCAN_FILES = tuple(
    path
    for root in SCAN_ROOTS
    for path in root.rglob("*")
    if path.is_file()
    and "__pycache__" not in path.parts
    and path.suffix in {".py", ".bas", ".c", ".h", ".iss", ".ps1", ".md"}
) + (ROOT / "justfile",)


def _relative(path: Path) -> str:
    return path.relative_to(ROOT).as_posix()


def _matches(pattern: str, *, flags: int = 0) -> list[tuple[str, str]]:
    regex = re.compile(pattern, flags)
    hits: list[tuple[str, str]] = []
    for path in SCAN_FILES:
        text = path.read_text(encoding="utf-8", errors="replace")
        for match in regex.finditer(text):
            hits.append((_relative(path), match.group(0)))
    return hits


def _assert_only(pattern: str, allowed: dict[str, int], *, flags: int = 0) -> None:
    hits = _matches(pattern, flags=flags)
    counts: dict[str, int] = {}
    for path, _value in hits:
        counts[path] = counts.get(path, 0) + 1
    assert counts == allowed, f"pattern {pattern!r}: {counts} != {allowed}"


def test_no_duplicate_property_index_or_wrapper_order_or_private_attr_access():
    assert _matches(r"getattr\(mix\s*,") == []
    assert _matches(r"_vba_assignment\([^\n]*\"\"\)\.lstrip\(") == []
    assert _matches(r"order\s*=\s*\(\"\*9/5\+32\"") == []
    assert _matches(r"PROPERTY_NAMES\s*\[\s*\d+\s*\]") == []
    assert _matches(r"forms\._guid", flags=0) and {path for path, _ in _matches(r"forms\._guid")} == {
        "tools/build/spreadsheet_form_compat.py"
    }
    assert {path for path, _ in _matches(r"\._levels|\.stream\.sites|site\.values")} == {
        "tools/build/spreadsheet_form_compat.py"
    }


def test_numpy_loader_and_hint_are_defined_once():
    _assert_only(r"^_NUMPY_HINT\s*=", {"src/egasp/_numpy.py": 1}, flags=re.MULTILINE)
    assert _matches(r"_require_numpy|def require_numpy\(") and {
        path for path, _ in _matches(r"def require_numpy\(")
    } == {"src/egasp/_numpy.py"}


def test_golden_density_and_installer_literal_are_single_sourced():
    _assert_only(r"1064\.7333959645473", {"src/egasp/_golden.py": 1})
    assert _matches(r"1064\.73", flags=re.MULTILINE) == [("src/egasp/_golden.py", "1064.73")]
    assert _matches(r"1064\.73", flags=re.MULTILINE)  # canonical module is scanned
    iss = (ROOT / "tools" / "build" / "spreadsheet.iss").read_text(encoding="utf-8")
    assert "1064.73" not in iss and "{#GoldenRhoText}" in iss


def test_vba_has_single_w_and_language_detector_and_derived_layout():
    assert _matches(r"\bW\(") == []
    assert _matches(r"Function W\(") == []
    assert _matches(r"DetectChinese|(?<![A-Za-z0-9_])UiChinese\(") == []
    _assert_only(r"Public Function EGASP_UiChinese\(", {"addin/EGASP_QueryHelpers.bas": 1})
    assert _matches(r"For row = 0 To 4|mCodes\(0 To 9\)|cardWidth - 24") == []
    assert _matches(r"For row = 0 To EGASP_CARD_ROWS - 1") and {
        path for path, _ in _matches(r"For row = 0 To EGASP_CARD_ROWS - 1")
    } == {"addin/frmEGASPQuery.bas"}


def test_state_assert_dead_constants_and_tolerance_formula_are_cleaned():
    assert _matches(r"assert tuple\(State") == []
    assert _matches(r"DERIVED_NAMES") == []
    _assert_only(r"^_FRACTION_TYPES\s*[:=]", {"src/egasp/validate.py": 1}, flags=re.MULTILINE)
    _assert_only(r"1e-9 \* max\(1\.0", {"src/egasp/_inversion.py": 1})


def test_justfile_uses_locked_uv_and_single_confirmation_block():
    justfile = (ROOT / "justfile").read_text(encoding="utf-8")
    uv_lines = [line for line in justfile.splitlines() if "uv run " in line]
    assert uv_lines
    assert all("--locked" in line for line in uv_lines)
    assert "--no-project" not in justfile and "--no-sync" not in justfile
    assert justfile.count("Read-Host") == 1
    assert justfile.count("release_guide :=") == 1
    assert justfile.count("1) git push origin main") == 1
    assert justfile.count("已取消生成") == 1
