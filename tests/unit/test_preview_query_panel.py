"""离线查询面板预览：内嵌运行时数据、单文件输出与 justfile 入口约束。"""

import json
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path

import pytest

spec = spec_from_file_location(
    "preview_query_panel",
    Path(__file__).resolve().parents[2] / "tools/build/preview_query_panel.py",
)
preview = module_from_spec(spec)
spec.loader.exec_module(preview)

ROOT = Path(__file__).resolve().parents[2]


def test_preview_data_contains_entropy_and_grid():
    data = preview.build_preview_data()
    assert data["version"]
    assert len(data["vol"]) == 21
    assert len(data["T"]) == 176
    assert set(data["properties"]) == {"rho", "cp", "h", "k", "mu", "s"}
    assert set(data["valid"]) == set(data["properties"])
    assert len(data["properties"]["s"]) == 21
    assert len(data["properties"]["s"][0]) == 176
    # 50 vol%、25 °C 下的比熵（内嵌模型当前标定值）
    assert data["properties"]["s"][10][75] == pytest.approx(-289.31945874135545, rel=1e-12)


def test_preview_build_writes_self_contained_html(tmp_path):
    output = tmp_path / "nested" / "query-panel-preview.html"
    result = preview.build_preview(output, open_browser=False)
    assert result == output.resolve()
    html = output.read_text(encoding="utf-8")
    assert "__DATA__" not in html
    assert "熵值" in html
    assert "EGASP" in html
    assert "480×520" in html
    assert "写入目标" in html
    assert "保存为组" not in html
    assert "cboBasis.parentElement.style.display" in html
    assert "const CODES = CONTRACT.codes;" in html
    contract_prefix = "const CONTRACT = "
    contract_start = html.index(contract_prefix) + len(contract_prefix)
    contract_end = html.index(";\nconst PX", contract_start)
    contract = json.loads(html[contract_start:contract_end])
    assert contract["abiVersion"] == "1.1"
    assert contract["abiVersionCode"] == 101
    assert contract["codes"] == ["rho", "cp", "k", "mu", "h", "s", "tf", "tb", "vf", "mf"]
    assert contract["propertyAliases"]["density"] == "rho"
    # 内置物性组按“单物性 → 热物性 → 相变与浓度 → 全部”排序
    group_keys = ['key: "single"', 'key: "thermal"', 'key: "phase"', 'key: "all"']
    positions = [html.index(key) for key in group_keys]
    assert positions == sorted(positions)
    assert "egasp-logo.bmp" in html
    # 面板文案与 VBA 侧来自同一份 Python 文案表。
    from egasp._panel_text import panel_text_by_language

    text_prefix = "const L = "
    text_start = html.index(text_prefix) + len(text_prefix)
    text_end = html.index(";\nconst STORAGE_KEY", text_start)
    assert json.loads(html[text_start:text_end]) == panel_text_by_language()
    assert 'title: "EGASP 物性查询"' not in html
    assert (output.parent / "egasp-logo.bmp").is_file()
    # 页面不依赖任何外部 URL 或远程脚本，file:// 离线可用
    assert "<script src" not in html
    assert "<link" not in html
    assert "http://" not in html
    assert "https://" not in html


def test_preview_embeds_data_as_valid_json(tmp_path, capsys):
    output = tmp_path / "preview.html"
    assert preview.main(["--no-open", "--output", str(output)]) == 0
    printed = capsys.readouterr().out
    assert "查询面板预览" in printed
    html = output.read_text(encoding="utf-8")
    prefix = "<script>\nconst DATA = "
    data_start = html.index(prefix) + len(prefix)
    data_end = html.index(";\nconst VERSION", data_start)
    payload = json.loads(html[data_start:data_end])
    assert payload["properties"]["rho"][10][75] == pytest.approx(1064.7333959645464, rel=1e-12)


def test_justfile_exposes_preview_recipe():
    justfile = (ROOT / "justfile").read_text(encoding="utf-8")
    assert "\npreview *args:\n" in justfile
    assert "tools/build/preview_query_panel.py" in justfile
    assert "just preview" in justfile
