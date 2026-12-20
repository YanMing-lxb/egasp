"""生成 Excel/WPS 查询面板的离线交互预览页面。

预览页面不启动 Excel/WPS，也不需要安装 ``EGASP.xlam``；它按当前
``frmEGASPQuery`` 的布局与交互逻辑在浏览器中复刻可视化查询面板，
并用 EGW-TP5 内嵌系数模型实时计算预览结果，便于人工检查界面和交互。
"""

from __future__ import annotations

import argparse
import json
import math
import shutil
import sys
import webbrowser
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

from egasp._contract import PROPERTY_NAMES  # noqa: E402
from egasp.kernel import get_kernel  # noqa: E402
from egasp.version import __version__  # noqa: E402

LOGO_SOURCE = ROOT / "addin" / "egasp-logo.bmp"
DEFAULT_OUTPUT = ROOT / "build" / "preview" / "query-panel-preview.html"


def _number(value: float) -> float | None:
    value = float(value)
    return value if math.isfinite(value) else None


def build_preview_data() -> dict[str, object]:
    """从 EGW-TP5 内嵌模型按预览网格现算只读表数据。"""
    kernel = get_kernel("tp5")
    module = kernel.module
    # 预览表固定 5 vol% 步长的 21 行网格；相界由数据契约的相界曲面插值。
    preview_vols = [float(v) for v in np.arange(0.0, 100.0 + 1e-9, 5.0)]
    temperatures = np.arange(-50.0, 126.0, 1.0)
    properties: dict[str, list[list[float | None]]] = {name: [] for name in PROPERTY_NAMES}
    valid: dict[str, list[list[int]]] = {name: [] for name in PROPERTY_NAMES}
    phase: list[list[int]] = []
    freezing_row: list[float | None] = []
    boiling_row: list[float | None] = []
    for vol_pct in preview_vols:
        fraction = float(vol_pct) / 100.0
        mass = kernel.volume_to_mass(fraction)
        freezing, boiling = module.phase_limits(mass)
        rows = module.evaluate_rows_many(mass, temperatures)
        in_phase = (
            np.isfinite(freezing)
            and np.isfinite(boiling)
            and (temperatures >= freezing - 1e-9) & (temperatures <= boiling + 1e-9)
        )
        mask = (
            np.asarray(in_phase, dtype=bool)
            if not isinstance(in_phase, bool)
            else np.full(temperatures.shape, in_phase)
        )
        for index, name in enumerate(PROPERTY_NAMES):
            row = np.where(mask, rows[index], np.nan)
            properties[name].append([_number(v) for v in row])
            valid[name].append([1 if math.isfinite(float(v)) else 0 for v in row])
        freezing_row.append(_number(freezing))
        boiling_row.append(_number(boiling))
        if not (math.isfinite(freezing) and math.isfinite(boiling)):
            phase.append([1] * len(temperatures))
        else:
            phase.append([0 if bool(ok) else 1 for ok in mask])
    version = __version__
    return {
        "version": str(version),
        "vol": preview_vols,
        "T": [float(v) for v in temperatures],
        "phase": phase,
        "freezing": freezing_row,
        "boiling": boiling_row,
        "rho_w": float(kernel.rho_w20),
        "rho_eg": float(kernel.rho_eg20),
        "properties": properties,
        "valid": valid,
    }


TEMPLATE = r"""<!doctype html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>EGASP 物性查询面板 · 交互预览</title>
<style>
  :root {
    /* 色板与 VBA 设计时常量一一对应；调整时同步 spreadsheet_xlam.py / frmEGASPQuery.bas */
    --bg: #ECF0F3;
    --white: #FFFFFF;
    --surface: #FFFFFF;
    --surface-2: #F3F6F8;
    --surface-3: #E7EDF2;
    --text: #11181F;
    --text-soft: #2B3640;
    --muted: #343D47;
    --faint: #788593;
    --border: #C8D1DA;
    --border-soft: #DEE5EB;
    --result: #0B3B42;
    --primary: #176B66;
    --primary-strong: #115753;
    --primary-soft: #E4F2EF;
    --primary-soft-2: #CFE6E1;
    --selected-bg: #E4F2EF;
    --selected-border: #176B66;
    --disabled: #8B949E;
    --danger: #C00000;
    --radius-card: 8px;
    --radius-ctrl: 5px;
    --shadow-card: 0 1px 2px rgba(15, 32, 39, .05), 0 5px 16px rgba(15, 32, 39, .08);
    --shadow-pop: 0 12px 34px rgba(15, 32, 39, .18);
  }
  * { box-sizing: border-box; }
  html, body { margin: 0; padding: 0; }
  body {
    min-height: 100vh;
    background: linear-gradient(180deg, #F2F5F7 0%, #E8EDF1 100%);
    color: var(--text);
    font-family: "Microsoft YaHei UI", "Segoe UI", Arial, sans-serif;
    font-size: 13px;
  }
  .devbar {
    position: sticky;
    top: 0;
    z-index: 50;
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 10px 18px;
    padding: 12px 20px;
    background: rgba(255, 255, 255, .94);
    border-bottom: 1px solid #D5DCE3;
    box-shadow: 0 2px 10px rgba(17, 24, 31, .06);
    backdrop-filter: blur(8px);
  }
  .devbar h1 {
    display: flex;
    align-items: center;
    gap: 8px;
    margin: 0;
    color: var(--result);
    font-size: 15px;
    font-weight: 700;
    letter-spacing: .2px;
  }
  .devbar h1::before {
    content: "";
    width: 9px;
    height: 9px;
    border-radius: 2px;
    background: var(--primary);
  }
  .devbar .note {
    color: var(--muted);
    font-size: 12px;
    flex: 1 1 320px;
    min-width: 220px;
  }
  .devbar .tools {
    display: flex;
    align-items: center;
    gap: 5px;
  }
  .devbar .tools > span { color: var(--muted); margin-right: 2px; }
  .devbar button {
    border: 1px solid var(--border);
    background: #FFFFFF;
    color: var(--text);
    border-radius: 5px;
    padding: 5px 10px;
    font: inherit;
    font-size: 12px;
    cursor: pointer;
    transition: background .12s ease, border-color .12s ease, color .12s ease;
  }
  .devbar button:hover { background: #F0F4F6; border-color: #A7B6C3; }
  .devbar button.active {
    background: var(--selected-bg);
    border-color: var(--selected-border);
    color: var(--result);
    font-weight: 700;
  }
  .layout {
    display: flex;
    flex-wrap: wrap;
    align-items: flex-start;
    justify-content: center;
    gap: 20px;
    max-width: 1320px;
    margin: 0 auto;
    padding: 20px;
  }
  .stage-column { display: flex; flex-direction: column; align-items: center; gap: 10px; }
  .stage-scaler { position: relative; }
  .app-window {
    position: absolute;
    left: 0;
    top: 0;
    transform-origin: top left;
    background: var(--bg);
    border: 1px solid #A9B6C2;
    border-radius: 7px;
    box-shadow: 0 14px 36px rgba(17, 24, 31, .16), 0 2px 6px rgba(17, 24, 31, .08);
    overflow: hidden;
  }
  .titlebar {
    position: absolute;
    left: 0;
    top: 0;
    width: 100%;
    background: #FFFFFF;
    border-bottom: 1px solid var(--border);
    display: flex;
    align-items: center;
    padding-left: 9pt;
    color: var(--text);
    font-size: 9pt;
    user-select: none;
  }
  .titlebar .close-x {
    position: absolute;
    right: 10pt;
    top: 50%;
    transform: translateY(-50%);
    width: 20pt;
    height: 18pt;
    border: 0;
    background: transparent;
    color: #4B5560;
    font-size: 12pt;
    line-height: 18pt;
    padding: 0;
    cursor: pointer;
  }
  .titlebar .close-x:hover { background: #E81123; color: #FFFFFF; }
  .client { position: absolute; overflow: hidden; background: var(--bg); }
  .frame {
    position: absolute;
    background: var(--white);
    border: 1px solid var(--border);
    overflow: visible;
  }
  .frame.plain { border: 0; }
  .lbl {
    position: absolute;
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
    color: var(--text);
    line-height: 1.25;
    pointer-events: none;
    user-select: none;
  }
  .lbl.bold { font-weight: 700; }
  .lbl.title { font-size: 9.5pt; }
  .lbl.muted { color: var(--muted); }
  .btn {
    position: absolute;
    border: 1px solid var(--border);
    background: var(--white);
    color: var(--text);
    font-family: inherit;
    font-size: 9pt;
    padding: 0;
    cursor: pointer;
    white-space: nowrap;
    overflow: hidden;
    outline: none;
  }
  .btn:hover { background: #F0F2F4; }
  .btn:focus-visible { outline: 1px solid var(--primary); outline-offset: -2px; }
  .btn.muted { color: var(--muted); }
  .btn.primary {
    background: var(--primary);
    border-color: var(--primary);
    color: #FFFFFF;
    font-weight: 700;
  }
  .btn.primary:hover { background: #125B57; }
  .btn:disabled {
    background: #F0F2F4;
    border-color: var(--border);
    color: var(--disabled);
    cursor: not-allowed;
  }
  .input {
    position: absolute;
    border: 1px solid var(--border);
    background: var(--white);
    color: var(--text);
    font-family: inherit;
    font-size: 9pt;
    padding: 0 3pt;
    outline: none;
  }
  .input:focus {
    border-color: var(--primary);
    box-shadow: 0 0 0 2px rgba(23, 107, 102, .14);
  }
  .input:disabled { background: #F0F2F4; color: var(--disabled); }
  .combo-wrap { position: absolute; }
  .combo-wrap select {
    width: 100%;
    height: 100%;
    border: 1px solid var(--border);
    background: var(--white);
    color: var(--text);
    font-family: inherit;
    font-size: 9pt;
    padding: 0 16pt 0 3pt;
    appearance: none;
    -webkit-appearance: none;
    outline: none;
  }
  .combo-wrap:focus-within select {
    border-color: var(--primary);
    box-shadow: 0 0 0 2px rgba(23, 107, 102, .14);
  }
  .combo-wrap.disabled select { background: #F0F2F4; color: var(--disabled); }
  .combo-wrap::after {
    content: "";
    position: absolute;
    right: 6pt;
    top: 50%;
    margin-top: -1.5pt;
    border-left: 3.5pt solid transparent;
    border-right: 3.5pt solid transparent;
    border-top: 4.5pt solid var(--muted);
    pointer-events: none;
  }
  .combo-wrap.disabled::after { border-top-color: var(--disabled); }
  .check-label {
    position: absolute;
    display: flex;
    align-items: center;
    gap: 3pt;
    white-space: nowrap;
    overflow: hidden;
    user-select: none;
    cursor: pointer;
    font-size: 9pt;
  }
  input[type="checkbox"].check {
    margin: 0;
    accent-color: var(--primary);
    cursor: pointer;
    flex: 0 0 auto;
    padding: 0;
  }
  input[type="checkbox"].check:disabled { cursor: not-allowed; }
  .prop-card {
    position: absolute;
    background: var(--white);
    border: 1px solid var(--border);
    border-radius: 3px;
    cursor: pointer;
    user-select: none;
    transition: background .12s ease, border-color .12s ease;
  }
  .prop-card:hover { border-color: #9AAAB8; }
  .prop-card.selected {
    background: var(--selected-bg);
    border-color: var(--selected-border);
  }
  .prop-check { position: absolute; }
  .prop-name { position: absolute; font-weight: 600; font-size: 9pt; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; pointer-events: none; }
  .prop-code { position: absolute; font-size: 8.5pt; color: var(--muted); white-space: nowrap; overflow: hidden; text-overflow: ellipsis; pointer-events: none; }
  .preview-box {
    position: absolute;
    border: 1px solid var(--border);
    background: var(--white);
    color: var(--text);
    font-family: Consolas, "Courier New", monospace;
    font-size: 8.5pt;
    line-height: 1.35;
    padding: 3pt 4pt;
    resize: none;
    outline: none;
    white-space: pre;
    overflow: auto;
  }
  .sep { position: absolute; background: var(--border); pointer-events: none; }
  .result-number { color: var(--result); font-weight: 700; font-size: 20pt; line-height: 28px; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
  .result-small { color: var(--text); font-size: 9pt; line-height: 15px; white-space: normal; overflow: hidden; }
  .footer-note {
    font-size: 12px;
    color: var(--muted);
    text-align: center;
    max-width: 760px;
  }
  .mock-panel {
    width: min(620px, 100%);
    background: #FFFFFF;
    border: 1px solid var(--border);
    border-radius: 7px;
    box-shadow: 0 2px 12px rgba(17, 24, 31, .06);
    padding: 14px 16px;
  }
  .mock-panel h2 {
    margin: 0 0 4px;
    color: var(--result);
    font-size: 14px;
  }
  .mock-panel p {
    margin: 0 0 10px;
    color: var(--muted);
    font-size: 12px;
    line-height: 1.55;
  }
  .status-line {
    min-height: 20px;
    margin-bottom: 8px;
    color: var(--result);
    font-size: 12px;
    font-weight: 700;
  }
  .status-line.error { color: var(--danger); }
  .sheet-wrap { overflow: auto; border: 1px solid var(--border); }
  table.sheet { border-collapse: collapse; font-size: 12px; width: 100%; }
  table.sheet th, table.sheet td { border: 1px solid #DDE3E9; min-width: 66px; height: 28px; }
  table.sheet th { background: #F0F2F4; color: var(--muted); font-weight: 600; text-align: center; }
  table.sheet td { padding: 0; }
  table.sheet td input {
    width: 100%;
    height: 100%;
    border: 0;
    padding: 2px 5px;
    font: inherit;
    color: var(--text);
    background: transparent;
    outline: none;
  }
  table.sheet td input:focus { background: #F3FAF8; box-shadow: inset 0 0 0 1px var(--selected-border); }
  table.sheet td.cell-formula input { color: #1D4F91; font-family: Consolas, monospace; }
  table.sheet td.cell-error input { color: var(--danger); font-weight: 700; }
  .closed-overlay {
    display: none;
    position: absolute;
    left: 0;
    top: 38.667px;
    width: 100%;
    height: calc(100% - 38.667px);
    z-index: 5;
    align-items: center;
    justify-content: center;
    flex-direction: column;
    gap: 10px;
    color: var(--muted);
    background: #FFFFFF;
    border-top: 1px dashed var(--border);
  }
  .closed-overlay button {
    border: 1px solid var(--primary);
    background: var(--primary);
    color: #FFFFFF;
    padding: 6px 14px;
    font: inherit;
    cursor: pointer;
  }
  @media (max-width: 780px) {
    .layout { padding: 10px; }
  }

  /* ============================================================
     Visual refresh · 现代浅色卡片主题（色值与 VBA 设计时样式同源）
     ============================================================ */
  body {
    background:
      radial-gradient(1100px 560px at 12% -12%, #f5f9fb 0%, rgba(245, 249, 251, 0) 60%),
      linear-gradient(180deg, #eef2f5 0%, #e1e7ec 100%);
  }
  .app-window { border: 1px solid #c2cdd7; border-radius: 10px; box-shadow: var(--shadow-pop); }
  .titlebar { background: #fbfcfd; border-bottom: 1px solid var(--border-soft); letter-spacing: .2px; }
  .client { background: var(--bg); }

  /* 大分区：去掉生硬直角描边，改为柔和白色卡片（VBA 端为平面直角白块） */
  #fraGroup, #fraInput, #fraPreview {
    background: var(--surface);
    border: 1px solid var(--border-soft);
    border-radius: var(--radius-card);
    box-shadow: var(--shadow-card);
  }
  #fraBanner { background: var(--surface); border-bottom: 0; }
  #fraFooter {
    background: var(--surface);
    border: 0;
    border-top: 1px solid var(--border-soft);
    border-radius: 0 0 10px 10px;
  }

  /* 分区标题使用品牌主色，建立层级 */
  #lblGroupTitle, #lblInputTitle, #lblPreviewTitle {
    color: var(--primary);
    font-size: 10pt;
    letter-spacing: .3px;
  }
  #lblBrand { color: var(--result); font-size: 12pt; letter-spacing: .3px; }
  #lblGroupHint, #lblPreviewName, #lblFormulaTitle, #lblResultUnit { color: var(--faint); }
  #lblGroup, #lblLayout { color: var(--muted); }
  .sep { background: var(--border-soft); }

  /* 按钮：与 Excel 端扁平 Label 按钮保持一致的直角色块 */
  .btn {
    display: inline-flex;
    align-items: center;
    justify-content: center;
    border-radius: 3px;
    border-color: var(--border-soft);
    background: var(--surface);
    color: var(--text-soft);
    letter-spacing: .2px;
    transition: background .13s ease, border-color .13s ease, color .13s ease;
  }
  .btn:hover { background: var(--surface-2); border-color: #c2ced8; }
  .btn:active { background: var(--surface-3); }
  .btn.muted, #btnLang, #btnClose { background: var(--surface-2); border-color: transparent; color: var(--muted); }
  .btn.muted:hover, #btnLang:hover, #btnClose:hover { background: var(--surface-3); color: var(--text); border-color: transparent; }
  #btnInsertValue { background: var(--primary-soft); border-color: transparent; color: var(--primary); }
  #btnInsertValue:hover { background: var(--primary-soft-2); color: var(--primary-strong); border-color: transparent; }
  .btn.primary, #btnInsert {
    background: var(--primary);
    border-color: var(--primary);
    border-radius: 3px;
    letter-spacing: .6px;
    box-shadow: none;
  }
  .btn.primary:hover, #btnInsert:hover { background: var(--primary-strong); box-shadow: none; }
  .btn.primary:active, #btnInsert:active { background: #0e4d49; box-shadow: none; }

  /* 拾取与组操作小按钮：轻量化，降低视觉噪音 */
  [id^="btnPick"] { background: var(--surface-2); border-color: transparent; color: var(--muted); }
  [id^="btnPick"]:hover { background: var(--surface-3); color: var(--text); border-color: transparent; }
  #btnSaveGroup, #btnDeleteGroup, #btnSelectAll, #btnReset { font-size: 8.5pt; border-radius: 3px; border-color: transparent; }
  #btnSaveGroup { background: var(--primary-soft); color: var(--primary); }
  #btnSaveGroup:hover { background: var(--primary-soft-2); color: var(--primary-strong); border-color: transparent; }
  #btnDeleteGroup { background: var(--surface-2); color: var(--muted); }
  #btnDeleteGroup:hover { background: #f6e3e0; color: #b3261e; border-color: transparent; }
  #btnSelectAll, #btnReset { background: var(--surface-2); color: var(--muted); }
  #btnSelectAll:hover, #btnReset:hover { background: var(--primary-soft); color: var(--primary); border-color: transparent; }

  /* 输入控件 */
  .input, .combo-wrap select { border-radius: var(--radius-ctrl); border-color: var(--border); padding-left: 5pt; }
  .input:focus, .combo-wrap:focus-within select { border-color: var(--primary); box-shadow: 0 0 0 3px rgba(23, 107, 102, .13); }
  .input:disabled, .combo-wrap.disabled select { background: var(--surface-2); }

  /* 物性卡片：内嵌 chip 质感，选中态用主色实边强化 */
  .prop-card { background: var(--surface-2); border: 1px solid var(--border-soft); border-radius: 6px; transition: background .13s ease, border-color .13s ease, box-shadow .13s ease; }
  .prop-card:hover { border-color: var(--primary-soft-2); background: #fff; box-shadow: 0 2px 8px rgba(15, 32, 39, .07); }
  .prop-card.selected { background: var(--primary-soft); border-color: var(--selected-border); box-shadow: inset 0 0 0 1px rgba(23, 107, 102, .10); }
  .prop-card.selected:hover { background: #dcf0ec; }
  .prop-code { color: var(--faint); }

  /* 公式代码框与结果数字 */
  .preview-box { background: #f7fafb; border: 1px solid var(--border-soft); border-radius: 6px; color: #22303a; line-height: 1.5; padding: 5pt 6pt; }
  .result-number { letter-spacing: -.5px; font-variant-numeric: tabular-nums; }
  input[type="checkbox"].check { accent-color: var(--primary); }

  .mock-panel { border-radius: 10px; box-shadow: var(--shadow-card); }
  .devbar { box-shadow: 0 1px 0 var(--border-soft), 0 4px 14px rgba(15, 32, 39, .05); }
</style>
</head>
<body>
<header class="devbar">
  <h1>EGASP 物性查询面板 · 交互预览</h1>
  <div class="note">离线预览：不启动 Excel / WPS，不安装插件。数值由 EGW-TP5 内嵌模型实时计算，仅用于人工检查面板布局与交互。</div>
  <div class="tools">
    <span>缩放</span>
    <button type="button" data-zoom="1">100%</button>
    <button type="button" data-zoom="1.25">125%</button>
    <button type="button" data-zoom="1.5">150%</button>
    <button type="button" id="btnResetState">重置预览</button>
  </div>
</header>
<main class="layout">
  <div class="stage-column">
    <div class="stage-scaler" id="stageScaler">
      <div class="app-window" id="appWindow">
        <div class="titlebar">
          <span id="titleBarText">EGASP 物性查询</span>
          <button type="button" class="close-x" id="titleCloseX" title="关闭预览面板">×</button>
        </div>
        <div class="client" id="client"></div>
        <div class="closed-overlay" id="closedOverlay">
          <div id="closedText">面板已关闭（预览模拟）</div>
          <button type="button" id="btnReopen">重新打开预览</button>
        </div>
      </div>
    </div>
    <div class="footer-note">外观按窗体 480×520 pt（96 dpi 下 640×693 px）绘制；“模拟工作表”用于观察插入公式/数值和单元格引用的结果。</div>
  </div>
  <div class="mock-panel">
    <h2>模拟工作表（预览专用）</h2>
    <p>可直接编辑单元格。开启「单元格引用」后，在浓度基准、浓度或温度中填入如 <code>$B$1</code>、<code>$B$2</code>、<code>A5</code> 即可测试引用解析；点击「插入公式 / 仅插入数值」会写入下方对应目标单元格。</p>
    <div class="status-line" id="statusLine">就绪</div>
    <div class="sheet-wrap"><table class="sheet" id="mockSheet"></table></div>
  </div>
</main>
<script>
const DATA = __DATA__;
const VERSION = "__VERSION__";
const PX = 96 / 72;
const W = 480, H = 520, DX = 6, DY = 29, CW = 468, CH = 491;

const CODES = ["rho", "cp", "k", "mu", "h", "s", "tf", "tb", "vf", "mf"];
const PROP_NAMES = {
  zh: { rho: "密度", cp: "比热容", h: "比焓", k: "导热系数", mu: "动力粘度", tf: "冰点", tb: "沸点", mf: "质量分数", vf: "体积分数", s: "熵值" },
  en: { rho: "Density", cp: "Specific heat", h: "Enthalpy", k: "Thermal cond.", mu: "Viscosity", tf: "Freezing point", tb: "Boiling point", mf: "Mass fraction", vf: "Volume fraction", s: "Entropy" }
};
const UNITS = [
  { code: "SI", zh: "SI (°C)", en: "SI (°C)", temp: "C" },
  { code: "SI_K", zh: "SI (K)", en: "SI (K)", temp: "K" },
  { code: "STARCCM", zh: "STAR-CCM+ (默认)", en: "STAR-CCM+ (Default)", temp: "K" },
  { code: "ENG", zh: "工程常用 (kJ, mPa·s)", en: "Engineering (kJ, mPa·s)", temp: "C" },
  { code: "IP", zh: "英制 (IP)", en: "Imperial (IP)", temp: "F" }
];
const BUILT_GROUPS = [
  { key: "single", codes: "rho", label: "group_single" },
  { key: "thermal", codes: "rho,cp,k,mu,h,s", label: "group_thermal" },
  { key: "phase", codes: "tf,tb,vf,mf", label: "group_phase" },
  { key: "all", codes: "rho,cp,k,mu,h,s,tf,tb,vf,mf", label: "group_all" }
];
const L = {
  zh: {
    unit_system: "单位制", title: "EGASP 物性查询", solution: "乙二醇水溶液",
    group_card: "物性与分组", input_card: "工况与写入位置", preview_card: "实时预览",
    formula_title: "写入公式", formula_title_batch: "实时结果与公式", batch_value: "数值",
    batch_adjust_hint: "选择至少 2 项后可调整", basis_vf: "vf · 体积分数", basis_mf: "mf · 质量分数",
    dimensionless: "无量纲", selected_items: "已选 %1 项", group: "物性组", save_group: "保存",
    delete_group: "删除", select_all: "全选", reset: "重置", layout: "批量排列",
    layout_vertical: "纵向（按行）", layout_horizontal: "横向（按列）", include_header: "附带名称与单位",
    group_all: "全部物性 10 项", group_thermal: "热物性 6 项", group_phase: "相变与浓度 4 项", group_single: "单物性",
    group_none: "请至少勾选一项物性", group_single_mode: "已选 %1 项 · 单物性",
    group_batch_mode: "已选 %1 项 · 批量模式", batch_name: "物性名", batch_unit: "单位", items: "项",
    group_name: "组名", group_name_prompt: "请输入组名", group_name_invalid: "组名无效或与内置组重名",
    group_saved: "组已保存", group_builtin_locked: "内置组不可删除", group_delete_confirm: "确定删除该组？",
    group_deleted: "组已删除", group_not_custom: "当前不是自定义组",
    batch_written: "已写入 %1 项，跳过 %2 项，异常 %3 项",
    hint: "勾选物性并填写工况，预览会实时更新。", batch_hint: "批量模式：可一次预览并写入所选物性。",
    single_hint: "单物性模式：公式与结果实时更新。", basis: "浓度基准", cellref: "单元格引用",
    conc: "浓度值", temp: "温度", unit: "温度单位", absolute: "绝对引用 $A$1", target: "写入目标",
    keepopen: "插入后保持面板打开", insert: "插入公式", insertvalue: "仅插入数值", close: "关闭",
    pick: "拾取", lang: "EN", err_num: "超出范围 (#NUM!)", err_value: "输入无效 (#VALUE!)",
    err_na: "无可用数据 (#N/A)", incomplete: "参数不完整，无法计算。", temp_missing: "该物性需要温度。",
    basis_invalid: "浓度基准无效，请输入 vf、mf 或单元格引用。", no_value: "当前参数无法得到有效数值。",
    target_invalid: "目标单元格无效，请输入有效地址。", inserted: "公式已插入。", value_inserted: "数值已插入。",
    pick_prompt: "请选择单元格或区域", closed: "面板已关闭（预览模拟）", reopen: "重新打开预览",
    custom_group: "自定义组合", ready: "就绪", pick_filled: "预览模式：已模拟拾取单元格 %1",
    empty_selection: "请至少勾选一项物性。"
  },
  en: {
    unit_system: "Units", title: "EGASP Property Query", solution: "Ethylene glycol solution",
    group_card: "Properties & groups", input_card: "Conditions & target", preview_card: "Live preview",
    formula_title: "Write formula", formula_title_batch: "Live results & formulas", batch_value: "Value",
    batch_adjust_hint: "Select 2 or more to adjust", basis_vf: "vf · Vol. frac.", basis_mf: "mf · Mass frac.",
    dimensionless: "unitless", selected_items: "%1 selected", group: "Group", save_group: "Save",
    delete_group: "Delete", select_all: "All", reset: "Reset", layout: "Batch layout",
    layout_vertical: "Vertical (by row)", layout_horizontal: "Horizontal (by column)", include_header: "Names & units",
    group_all: "All 10", group_thermal: "Thermal 6", group_phase: "Phase & conc. 4", group_single: "Single property",
    group_none: "Select at least one property.", group_single_mode: "%1 selected · single",
    group_batch_mode: "%1 selected · batch", batch_name: "Property", batch_unit: "Unit", items: "items",
    group_name: "Group name", group_name_prompt: "Enter a group name", group_name_invalid: "Invalid name or clashes with a built-in group.",
    group_saved: "Group saved.", group_builtin_locked: "Built-in groups cannot be deleted.", group_delete_confirm: "Delete this group?",
    group_deleted: "Group deleted.", group_not_custom: "The current group is not a custom group.",
    batch_written: "Wrote %1, skipped %2, errors %3.",
    hint: "Tick properties and fill in the conditions; the preview updates live.", batch_hint: "Batch mode: preview and write all selected properties at once.",
    single_hint: "Single-property mode: formula and result update live.", basis: "Basis", cellref: "Cell ref",
    conc: "Conc.", temp: "Temp.", unit: "Unit", absolute: "Absolute $A$1", target: "Target",
    keepopen: "Keep open", insert: "Insert formula", insertvalue: "Insert values", close: "Close",
    pick: "Pick", lang: "中文", err_num: "Out of range (#NUM!)", err_value: "Invalid input (#VALUE!)",
    err_na: "No data (#N/A)", incomplete: "Inputs incomplete; cannot calculate.", temp_missing: "This property needs a temperature.",
    basis_invalid: "Basis must be vf, mf, or a valid cell reference.", no_value: "No valid numeric result for these inputs.",
    target_invalid: "Invalid target cell address.", inserted: "Inserted.", value_inserted: "Value inserted.",
    pick_prompt: "Select a cell or range", closed: "Panel closed (preview simulation)", reopen: "Reopen preview",
    custom_group: "Custom selection", ready: "Ready", pick_filled: "Preview: simulated pick %1",
    empty_selection: "Select at least one property."
  }
};
const STORAGE_KEY = "egasp.preview.groups.v1";

const state = {
  lang: "zh",
  units: "SI",
  tempUnit: "C",
  basis: "vf",
  cellBasis: false,
  conc: "0.5",
  temp: "25",
  basisRef: "",
  target: "$A$1",
  absolute: true,
  keepOpen: false,
  layout: "vertical",
  includeHeader: true,
  selected: new Set(["rho"]),
  groupKey: "single",
  customGroups: [],
  zoom: 1,
  closed: false,
  mockCells: {
    "B1": "vf",
    "B2": "0.5",
    "A5": "25"
  },
  insertedRows: []
};
const refs = {};
const propRefs = [];
let statusTimer = 0;

function byId(id) { return document.getElementById(id); }
function u(v) { return (v * PX).toFixed(3) + "px"; }
function Ls(key) { return L[state.lang][key] !== undefined ? L[state.lang][key] : key; }
function fmtText(template, values) {
  let text = String(template);
  values.forEach((v, i) => { text = text.replace("%" + (i + 1), String(v)); });
  return text;
}
function make(tag, cls, parent) {
  const el = document.createElement(tag);
  if (cls) el.className = cls;
  if (parent) parent.appendChild(el);
  return el;
}
function place(el, parent, x, y, w, h, id) {
  if (id) { el.id = id; el.dataset.control = id; refs[id] = el; }
  el.style.position = "absolute";
  el.style.left = u(x); el.style.top = u(y); el.style.width = u(w); el.style.height = u(h);
  parent.appendChild(el);
  return el;
}
function label(parent, x, y, w, h, id, cls) {
  const el = place(make("div", "lbl" + (cls ? " " + cls : ""), parent), parent, x, y, w, h, id);
  return el;
}
function button(parent, x, y, w, h, id, cls) {
  const el = place(make("button", "btn" + (cls ? " " + cls : ""), parent), parent, x, y, w, h, id);
  el.type = "button";
  return el;
}
function input(parent, x, y, w, h, id) {
  const el = place(make("input", "input", parent), parent, x, y, w, h, id);
  el.type = "text";
  el.spellcheck = false;
  return el;
}
function combo(parent, x, y, w, h, id) {
  const wrap = place(make("div", "combo-wrap", parent), parent, x, y, w, h, id + "Wrap");
  const sel = make("select", "", wrap);
  sel.id = id;
  sel.dataset.control = id;
  refs[id] = sel;
  sel.style.width = "100%"; sel.style.height = "100%";
  return sel;
}
function check(parent, x, y, w, h, id, withText) {
  if (!withText) {
    const cb = place(make("input", "check prop-check", parent), parent, x, y, w, h, id);
    cb.type = "checkbox";
    return cb;
  }
  const lab = place(make("label", "check-label", parent), parent, x, y, w, h, id + "Label");
  const cb = make("input", "check", lab);
  cb.type = "checkbox"; cb.id = id; cb.dataset.control = id; refs[id] = cb;
  cb.style.width = u(13); cb.style.height = u(13);
  const span = make("span", "", lab);
  refs[id + "Text"] = span;
  return cb;
}
function sep(parent, x, y, w, h, id) {
  const el = place(make("div", "sep", parent), parent, x, y, w, h, id);
  return el;
}
function frame(parent, x, y, w, h, id, plain) {
  return place(make("div", "frame" + (plain ? " plain" : ""), parent), parent, x, y, w, h, id);
}

function buildDom() {
  const client = byId("client");
  client.style.left = u(DX);
  client.style.top = u(DY);
  client.style.width = u(CW);
  client.style.height = u(CH);
  byId("appWindow").style.width = u(W);
  byId("appWindow").style.height = u(H);
  const tb = document.querySelector(".titlebar");
  tb.style.height = u(DY);
  tb.style.fontFamily = "\"Microsoft YaHei UI\", \"Segoe UI\", sans-serif";
  byId("titleCloseX").style.width = u(20);
  byId("titleCloseX").style.height = u(18);
  byId("titleCloseX").style.fontSize = u(11);

  // Banner
  const banner = frame(client, 0, 0, CW, 52, "fraBanner", true);
  const logo = place(make("img", "", banner), banner, 8, 4, 44, 44, "imgLogo");
  logo.src = "egasp-logo.bmp";
  logo.alt = "";
  label(banner, 58, 14, 176, 22, "lblBrand", "bold").style.fontSize = "12pt";
  label(banner, 242, 18, 48, 16, "lblUnitSys", "muted").style.fontSize = "8.5pt";
  const cboUnitSys = combo(banner, 296, 16, 114, 20, "cboUnitSys");
  const btnLang = button(banner, 418, 16, 42, 20, "btnLang", "muted");
  sep(client, 0, 51, CW, 1, "lblHeaderLine");

  // Group frame
  const group = frame(client, 4, 56, 250, 254, "fraGroup");
  label(group, 6, 4, 100, 14, "lblGroupTitle", "bold title");
  label(group, 130, 5, 112, 14, "lblGroupHint", "muted").style.fontSize = "8.5pt";
  refs.lblGroupHint.style.textAlign = "right";
  label(group, 6, 23, 30, 16, "lblGroup").style.fontSize = "9pt";
  combo(group, 40, 20, 75, 20, "cboGroup");
  button(group, 119, 20, 34, 20, "btnSaveGroup");
  button(group, 155, 20, 28, 20, "btnDeleteGroup");
  button(group, 185, 20, 28, 20, "btnSelectAll");
  button(group, 215, 20, 28, 20, "btnReset");
  const cardWidth = 119, cardGap = 4;
  for (let i = 0; i < CODES.length; i++) {
    const col = i % 2, row = Math.floor(i / 2);
    const cx = 4 + col * (cardWidth + cardGap), cy = 54 + row * 40;
    const card = place(make("div", "prop-card", group), group, cx, cy, cardWidth, 32, "lblPropCard" + i);
    const cb = check(group, cx + 3, cy + 9, 14, 14, "chkProp" + i, false);
    const nameLbl = label(group, cx + 20, cy + 1, cardWidth - 24, 14, "lblPropName" + i);
    const codeLbl = label(group, cx + 20, cy + 16, cardWidth - 24, 13, "lblPropCode" + i);
    nameLbl.className += " prop-name"; codeLbl.className += " prop-code";
    propRefs.push({ card, cb, nameLbl, codeLbl });
    card.addEventListener("click", (e) => { if (e.target === cb) return; setPropSelected(i, !cb.checked); });
    cb.addEventListener("change", () => setPropSelected(i, cb.checked));
  }

  // Input frame
  const inputFrame = frame(client, 258, 56, 206, 254, "fraInput");
  label(inputFrame, 6, 4, 200, 14, "lblInputTitle", "bold title");
  label(inputFrame, 6, 22, 46, 16, "lblBasis").style.fontSize = "9pt";
  combo(inputFrame, 52, 20, 72, 20, "cboBasis");
  check(inputFrame, 130, 20, 68, 20, "chkCellBasis", true);
  input(inputFrame, 52, 60, 104, 20, "txtBasis");
  button(inputFrame, 160, 60, 38, 20, "btnPickBasis");
  label(inputFrame, 6, 72, 46, 16, "lblConc").style.fontSize = "9pt";
  input(inputFrame, 52, 70, 104, 20, "txtConc");
  button(inputFrame, 160, 70, 38, 20, "btnPickConc");
  label(inputFrame, 6, 122, 46, 16, "lblTemp").style.fontSize = "9pt";
  input(inputFrame, 52, 120, 58, 20, "txtTemp");
  combo(inputFrame, 114, 120, 42, 20, "cboUnit");
  button(inputFrame, 160, 120, 38, 20, "btnPickTemp");
  label(inputFrame, 6, 172, 46, 16, "lblTarget").style.fontSize = "9pt";
  input(inputFrame, 52, 170, 104, 20, "txtTarget");
  button(inputFrame, 160, 170, 38, 20, "btnPickTarget");
  check(inputFrame, 52, 220, 146, 18, "chkAbsolute", true);

  // Preview frame
  const preview = frame(client, 4, 314, 460, 129, "fraPreview");
  label(preview, 8, 3, 70, 14, "lblPreviewTitle", "bold title");
  label(preview, 80, 3, 104, 14, "lblPreviewName", "muted").style.fontSize = "8.5pt";
  label(preview, 8, 42, 110, 28, "lblResultValue", "result-number");
  label(preview, 122, 50, 62, 16, "lblResultUnit", "muted").style.fontSize = "9pt";
  sep(preview, 190, 18, 1, 75, "lblDivider");
  label(preview, 198, 3, 254, 14, "lblFormulaTitle", "muted").style.fontSize = "8.5pt";
  const txtPreview = place(make("textarea", "preview-box", preview), preview, 198, 18, 254, 75, "txtPreview");
  txtPreview.readOnly = true;
  sep(preview, 8, 97, 444, 1, "lblBatchSep");
  label(preview, 8, 104, 50, 14, "lblLayout", "muted").style.fontSize = "8.5pt";
  combo(preview, 62, 101, 110, 20, "cboLayout");
  check(preview, 178, 101, 88, 20, "chkIncludeHeader", true);
  label(preview, 274, 104, 178, 14, "lblBatchHint", "muted").style.fontSize = "8.5pt";

  // Footer frame
  const footer = frame(client, 0, 447, 468, 44, "fraFooter");
  check(footer, 8, 13, 190, 18, "chkKeepOpen", true);
  button(footer, 206, 10, 58, 24, "btnClose", "muted");
  button(footer, 270, 10, 92, 24, "btnInsertValue");
  button(footer, 368, 10, 92, 24, "btnInsert", "primary");

  bindEvents();
  buildMockSheet();
  populateStaticCombos();
  syncAll();
  applyZoom(1);
}

function populateStaticCombos() {
  const selUnit = refs.cboUnitSys;
  selUnit.innerHTML = "";
  UNITS.forEach((item) => {
    const opt = document.createElement("option");
    opt.value = item.code; opt.dataset.labelKey = "unit:" + item.code;
    selUnit.appendChild(opt);
  });
  const cboUnit = refs.cboUnit;
  cboUnit.innerHTML = "";
  [["C", "°C"], ["K", "K"], ["F", "°F"]].forEach(([v, label]) => {
    const opt = document.createElement("option"); opt.value = v; opt.textContent = label; cboUnit.appendChild(opt);
  });
  const cboBasis = refs.cboBasis;
  cboBasis.innerHTML = "";
  [["vf"], ["mf"]].forEach(([v]) => { const opt = document.createElement("option"); opt.value = v; cboBasis.appendChild(opt); });
  const cboLayout = refs.cboLayout;
  cboLayout.innerHTML = "";
  [["vertical"], ["horizontal"]].forEach(([v]) => { const opt = document.createElement("option"); opt.value = v; cboLayout.appendChild(opt); });
}

function buildMockSheet() {
  const table = byId("mockSheet");
  table.innerHTML = "";
  const cols = ["A", "B", "C", "D", "E", "F", "G", "H", "I", "J"];
  const rows = 12;
  const head = document.createElement("tr");
  head.appendChild(document.createElement("th"));
  cols.forEach((c) => { const th = document.createElement("th"); th.textContent = c; head.appendChild(th); });
  table.appendChild(head);
  for (let r = 1; r <= rows; r++) {
    const tr = document.createElement("tr");
    const rowHead = document.createElement("th"); rowHead.textContent = String(r); tr.appendChild(rowHead);
    cols.forEach((c) => {
      const ref = c + r;
      const td = document.createElement("td");
      td.dataset.cell = ref;
      const cell = document.createElement("input");
      cell.type = "text"; cell.dataset.cellInput = ref;
      cell.value = state.mockCells[ref] || "";
      cell.addEventListener("input", () => {
        if (cell.value === "") delete state.mockCells[ref]; else state.mockCells[ref] = cell.value;
        refresh();
      });
      td.appendChild(cell);
      tr.appendChild(td);
    });
    table.appendChild(tr);
  }
  syncMockSheet();
}

function syncMockSheet() {
  document.querySelectorAll("td[data-cell]").forEach((td) => {
    const ref = td.dataset.cell;
    const val = state.mockCells[ref];
    const inp = td.querySelector("input");
    if (document.activeElement !== inp) inp.value = val === undefined ? "" : String(val);
    td.classList.remove("cell-formula", "cell-error");
    if (typeof val === "string" && val.startsWith("=")) td.classList.add("cell-formula");
    if (typeof val === "string" && val.startsWith("#")) td.classList.add("cell-error");
  });
}

function loadGroups() {
  try {
    const raw = window.localStorage.getItem(STORAGE_KEY);
    const parsed = raw ? JSON.parse(raw) : [];
    if (Array.isArray(parsed)) {
      state.customGroups = parsed.filter((g) => g && typeof g.name === "string" && typeof g.codes === "string");
    }
  } catch (e) { state.customGroups = []; }
}
function saveGroups() {
  try { window.localStorage.setItem(STORAGE_KEY, JSON.stringify(state.customGroups)); } catch (e) { /* 文件离线打开时可能禁用存储 */ }
}
function builtinByKey(key) { return BUILT_GROUPS.find((g) => g.key === key); }
function builtinLabel(g) { return Ls(g.label); }
function selectedCodesString() {
  return CODES.filter((c) => state.selected.has(c)).join(",");
}
function codesToSelected(codes) {
  state.selected = new Set(codes.split(",").map((s) => s.trim()).filter((c) => CODES.includes(c)));
}
function isBuiltinGroupLabel(name) {
  const lower = String(name || "").trim().toLowerCase();
  return BUILT_GROUPS.some((g) => {
    const zh = String((L.zh && L.zh[g.label]) || "").toLowerCase();
    const en = String((L.en && L.en[g.label]) || "").toLowerCase();
    return lower === zh || lower === en;
  });
}
function matchingGroupKey() {
  const codes = selectedCodesString();
  const built = BUILT_GROUPS.find((g) => g.codes === codes);
  if (built) return built.key;
  const custom = state.customGroups.find((g) => normalizeCodes(g.codes) === codes);
  return custom ? "custom:" + custom.name : "";
}
function groupKeyMatchesSelection(key) {
  if (!key) return false;
  const codes = selectedCodesString();
  const built = builtinByKey(key);
  if (built) return normalizeCodes(built.codes) === codes;
  if (!key.startsWith("custom:")) return false;
  const name = key.slice(7);
  const grp = state.customGroups.find((g) => g.name === name);
  return !!grp && normalizeCodes(grp.codes) === codes;
}
function normalizeCodes(codes) {
  const set = new Set(String(codes).split(",").map((s) => s.trim()));
  return CODES.filter((c) => set.has(c)).join(",");
}
function syncGroupOptions() {
  const sel = refs.cboGroup;
  const current = state.groupKey;
  sel.innerHTML = "";
  const custom = BUILT_GROUPS.concat(state.customGroups.map((g) => ({ key: "custom:" + g.name, label: g.name, codes: g.codes })));
  custom.forEach((g) => {
    const opt = document.createElement("option");
    opt.value = g.key;
    opt.textContent = g.key.startsWith("custom:") ? g.name : builtinLabel(g);
    sel.appendChild(opt);
  });
  const blank = document.createElement("option");
  blank.value = ""; blank.textContent = Ls("custom_group");
  sel.appendChild(blank);
  if ([...sel.options].some((o) => o.value === current)) sel.value = current;
  else sel.value = "";
}

function isRefText(text) {
  return /^\$?[A-Za-z]{1,3}\$?\d+$/.test(String(text).trim());
}
function resolveCell(ref) {
  const key = String(ref).trim().toUpperCase().replace(/\$/g, "");
  return state.mockCells[key];
}
function resolveRaw(text) {
  const raw = String(text === undefined || text === null ? "" : text).trim();
  if (raw === "") return "";
  if (isRefText(raw)) {
    const cell = resolveCell(raw);
    return cell === undefined ? "" : String(cell).trim();
  }
  return raw;
}
function parseNumber(text) {
  let raw = resolveRaw(text);
  if (!(typeof raw === "string")) raw = String(raw);
  raw = raw.trim();
  if (raw === "") return NaN;
  let percent = false;
  if (raw.endsWith("%")) { percent = true; raw = raw.slice(0, -1).trim(); }
  raw = raw.replace(",", ".");
  if (!/^[+-]?(\d+(\.\d*)?|\.\d+)([eE][+-]?\d+)?$/.test(raw)) return NaN;
  const value = Number(raw);
  return percent ? value / 100 : value;
}
function canonicalBasis(text) {
  const raw = String(text || "").trim().toLowerCase();
  if (["vf", "v", "volume", "vol", "phi", "volume_fraction", "volume_concentration"].includes(raw)) return "vf";
  if (["mf", "m", "mass", "wm", "mass_fraction", "mass_concentration"].includes(raw)) return "mf";
  return "";
}
function canonicalProperty(text) {
  const raw = String(text || "").trim().toLowerCase();
  if (raw === "density") return "rho";
  if (raw === "specific_heat") return "cp";
  if (raw === "enthalpy") return "h";
  if (raw === "thermal_conductivity") return "k";
  if (raw === "viscosity") return "mu";
  if (raw === "entropy") return "s";
  if (raw === "freezing" || raw === "freezing_point") return "tf";
  if (raw === "boiling" || raw === "boiling_point") return "tb";
  if (raw === "wm" || raw === "mass") return "mf";
  if (raw === "vol" || raw === "phi" || raw === "volume") return "vf";
  return CODES.includes(raw) ? raw : "";
}
function unitInfo(code) { return UNITS.find((x) => x.code === code) || UNITS[0]; }
function tempUnitFixed() { return ["SI_K", "STARCCM", "IP"].includes(state.units); }
function systemTempUnit(code) {
  const item = unitInfo(code);
  return item.temp;
}
function fromCelsius(value, unit) {
  if (unit === "K") return value + 273.15;
  if (unit === "F") return value * 9 / 5 + 32;
  return value;
}
function toCelsius(value, unit) {
  if (unit === "K") return value - 273.15;
  if (unit === "F") return (value - 32) * 5 / 9;
  return value;
}
function displayUnit(code) {
  if (code === "mf" || code === "vf") return "-";
  if (code === "tf" || code === "tb") {
    if (state.tempUnit === "K") return "K";
    if (state.tempUnit === "F") return "°F";
    return "°C";
  }
  if (state.units === "ENG") {
    return { cp: "kJ/(kg·K)", h: "kJ/kg", s: "kJ/(kg·K)", mu: "mPa·s", rho: "kg/m³", k: "W/(m·K)" }[code] || "";
  }
  if (state.units === "IP") {
    return { rho: "lb/ft³", cp: "BTU/(lb·°F)", s: "BTU/(lb·°F)", h: "BTU/lb", k: "BTU/(h·ft·°F)", mu: "cP" }[code] || "";
  }
  return { rho: "kg/m³", cp: "J/(kg·K)", h: "J/kg", s: "J/(kg·K)", k: "W/(m·K)", mu: "Pa·s" }[code] || "";
}
function digitsFor(code) {
  if (code === "rho") return 2;
  if (code === "cp") return state.units === "ENG" ? 3 : (state.units === "IP" ? 4 : 1);
  if (code === "h" || code === "s") return state.units === "ENG" ? 3 : (state.units === "IP" ? 2 : 0);
  if (code === "k") return 4;
  if (code === "mu") return (state.units === "ENG" || state.units === "IP") ? 3 : 6;
  if (code === "tf" || code === "tb") return 2;
  return 4;
}
function convertFromSI(code, value) {
  if (!Number.isFinite(value)) return value;
  if (state.units === "ENG") {
    if (["cp", "h", "s"].includes(code)) return value / 1000;
    if (code === "mu") return value * 1000;
    return value;
  }
  if (state.units === "IP") {
    if (code === "rho") return value * 0.0624279606;
    if (code === "cp" || code === "s") return value / 4186.8;
    if (code === "h") return value / 2326;
    if (code === "k") return value * 0.5777893165;
    if (code === "mu") return value * 1000;
    if (code === "tf" || code === "tb") return value * 9 / 5 + 32;
    return value;
  }
  return value;
}
function formatFixed(value, digits) {
  if (!Number.isFinite(value)) return "NaN";
  return value.toFixed(digits);
}
function propDisplayName(code) { return PROP_NAMES[state.lang][code] || code; }
function propCodeLabel(code) {
  if (code === "mf" || code === "vf") return code + " · " + Ls("dimensionless");
  return code + " · " + displayUnit(code);
}

// ---- TP5 数值计算（与 Python RuntimeAdapter 相同插值规则） ----
function volBracket(vol) {
  const grid = DATA.vol;
  let i1 = 0;
  while (i1 < grid.length && grid[i1] < vol) i1++;
  i1 = Math.min(Math.max(i1, 1), grid.length - 1);
  let i0 = i1 - 1;
  if (Math.abs(vol - grid[i0]) <= 1e-3) return [i0, i0, 0];
  if (Math.abs(vol - grid[i1]) <= 1e-3) return [i1, i1, 0];
  return [i0, i1, (vol - grid[i0]) / (grid[i1] - grid[i0])];
}
function linearInterp(xs, ys, x) {
  if (x <= xs[0]) return ys[0];
  if (x >= xs[xs.length - 1]) return ys[ys.length - 1];
  let lo = 0, hi = xs.length - 1;
  while (hi - lo > 1) { const mid = (lo + hi) >> 1; if (xs[mid] <= x) lo = mid; else hi = mid; }
  const f = (x - xs[lo]) / (xs[hi] - xs[lo]);
  return ys[lo] * (1 - f) + ys[hi] * f;
}
function nearestIndex(grid, value) {
  let best = 0, diff = Infinity;
  for (let i = 0; i < grid.length; i++) {
    const d = Math.abs(grid[i] - value);
    if (d < diff) { diff = d; best = i; }
  }
  return best;
}
function massFractionFromVol(volPct) {
  const phi = volPct / 100;
  return phi * DATA.rho_eg / (phi * DATA.rho_eg + (1 - phi) * DATA.rho_w);
}
function volFromMassFraction(mass) {
  return 100 * mass * DATA.rho_w / (DATA.rho_eg * (1 - mass) + mass * DATA.rho_w);
}
function propertyAt(volPct, tempC, code) {
  const [i0, i1, f] = volBracket(volPct);
  const j = nearestIndex(DATA.T, tempC);
  if (DATA.phase[i0][j] !== 0 || DATA.phase[i1][j] !== 0) return NaN;
  const valid = DATA.valid[code];
  if (!valid[i0][j] || !valid[i1][j]) return NaN;
  const rows = DATA.properties[code];
  const xs = DATA.T;
  const k = linearInterpIndex(xs, tempC);
  const t0 = k.index, t1 = k.t1, ft = k.f;
  function val(row, col) { const v = rows[row][col]; return v === null ? NaN : v; }
  const y0 = val(i0, t0) * (1 - f) + val(i1, t0) * f;
  const y1 = val(i0, t1) * (1 - f) + val(i1, t1) * f;
  return y0 * (1 - ft) + y1 * ft;
}
function linearInterpIndex(xs, x) {
  if (x <= xs[0]) return { index: 0, t1: 0, f: 0 };
  if (x >= xs[xs.length - 1]) { const i = xs.length - 1; return { index: i, t1: i, f: 0 }; }
  let lo = 0, hi = xs.length - 1;
  while (hi - lo > 1) { const mid = (lo + hi) >> 1; if (xs[mid] <= x) lo = mid; else hi = mid; }
  return { index: lo, t1: hi, f: (x - xs[lo]) / (xs[hi] - xs[lo]) };
}
function phaseLimits(volPct) {
  return {
    freezing: linearInterp(DATA.vol, DATA.freezing.map((v) => v === null ? NaN : v), volPct),
    boiling: linearInterp(DATA.vol, DATA.boiling.map((v) => v === null ? NaN : v), volPct)
  };
}

function selectionInfo() {
  const codes = CODES.filter((c) => state.selected.has(c));
  return { codes, count: codes.length };
}
function needsTemperature(code) { return !["tf", "tb", "mf", "vf"].includes(code); }
function needsUnit(code) { return !["mf", "vf"].includes(code); }
function selectionNeedsTemp() { return selectionInfo().codes.some(needsTemperature); }
function selectionNeedsUnit() { return selectionInfo().codes.some(needsUnit); }

function currentBasisRaw() {
  if (state.cellBasis) return state.basisRef;
  return state.basis;
}
function resolveBasis() {
  const raw = String(currentBasisRaw() || "").trim();
  const direct = canonicalBasis(raw);
  if (direct) return { ok: true, basis: direct, raw };
  if (isRefText(raw)) {
    const val = resolveCell(raw);
    const can = canonicalBasis(val === undefined ? "" : String(val).trim());
    if (can) return { ok: true, basis: can, raw };
  }
  return { ok: false, basis: "", raw };
}
function resolveConc(rawText) {
  const rawResolved = resolveRaw(rawText);
  if (rawResolved === "") return null;
  const val = parseNumber(rawText);
  return Number.isFinite(val) ? val : null;
}
function resolveTempC(tempText) {
  const resolved = resolveRaw(tempText);
  if (resolved === "") return null;
  const val = parseNumber(tempText);
  if (!Number.isFinite(val)) return null;
  return toCelsius(val, state.tempUnit);
}
function formulaArgText(text) {
  const raw = String(text || "").trim();
  if (raw === "") return "";
  if (isRefText(raw)) return raw;
  const val = parseNumber(raw);
  return Number.isFinite(val) ? String(Number(val.toPrecision(15))) : "";
}
function buildFormulaFor(code) {
  const basisInfo = resolveBasis();
  if (!basisInfo.ok) return "";
  const basisText = "\"" + basisInfo.basis + "\"";
  const concText = formulaArgText(state.conc);
  if (concText === "") return "";
  const system = state.units;
  const rawTempUnit = String(state.tempUnit || "C").toUpperCase();
  let unitText = rawTempUnit === "K" ? "K" : "C";
  let tempIsF = rawTempUnit === "F";
  if (system === "SI_K" || system === "STARCCM") {
    unitText = "K";
    tempIsF = false;
  }
  if (system === "IP") {
    unitText = "C";
    tempIsF = true;
  }
  const tempText = formulaArgText(state.temp);
  let tempArg = "";
  if (system === "IP") {
    if (tempText !== "") tempArg = "(" + tempText + "-32)*5/9";
  } else if (tempIsF && tempText !== "") {
    tempArg = "(" + tempText + "-32)*5/9";
  } else {
    tempArg = tempText;
  }
  let native = "";
  if (code === "tf" || code === "tb") {
    native = unitText === "K" ? "=EGASP(\"" + code + "\"," + basisText + "," + concText + ",,\"K\")" : "=EGASP(\"" + code + "\"," + basisText + "," + concText + ")";
  } else if (code === "mf" || code === "vf") {
    native = "=EGASP(\"" + code + "\"," + basisText + "," + concText + ")";
  } else {
    if (tempArg === "") return "";
    native = unitText === "K" ? "=EGASP(\"" + code + "\"," + basisText + "," + concText + "," + tempArg + ",\"K\")" : "=EGASP(\"" + code + "\"," + basisText + "," + concText + "," + tempArg + ")";
  }
  if (system === "ENG") {
    if (["cp", "h", "s"].includes(code)) native += "/1000";
    else if (code === "mu") native += "*1000";
  } else if (system === "IP") {
    if (code === "rho") native += "*0.0624279606";
    else if (code === "cp") native += "/4186.8";
    else if (code === "s") native += "/4186.8";
    else if (code === "h") native += "/2326";
    else if (code === "k") native += "*0.5777893165";
    else if (code === "mu") native += "*1000";
  }
  if ((code === "tf" || code === "tb") && tempIsF) native += "*9/5+32";
  return native;
}

function computeFor(code) {
  const basisInfo = resolveBasis();
  if (!basisInfo.ok) return { state: "basis" };
  const concVal = resolveConc(state.conc);
  if (concVal === null) return { state: "incomplete" };
  if (concVal < 0) return { state: "ok", error: "#NUM!" };
  let volPct;
  if (basisInfo.basis === "vf") volPct = concVal * 100;
  else volPct = volFromMassFraction(concVal);
  if (!Number.isFinite(volPct) || volPct < 0 || volPct > 100.0000001) return { state: "ok", error: "#NUM!" };
  volPct = Math.min(100, Math.max(0, volPct));
  if (needsTemperature(code)) {
    if (String(state.temp).trim() === "") return { state: "temp" };
    const tempC = resolveTempC(state.temp);
    if (tempC === null) return { state: "incomplete" };
    if (tempC < -50 - 1e-6 || tempC > 125 + 1e-6) return { state: "ok", error: "#NUM!" };
    const raw = propertyAt(volPct, tempC, code);
    if (!Number.isFinite(raw)) return { state: "ok", error: "#N/A" };
    return { state: "ok", value: convertFromSI(code, raw) };
  }
  if (code === "mf") return { state: "ok", value: massFractionFromVol(volPct) };
  if (code === "vf") return { state: "ok", value: volPct / 100 };
  if (code === "tf" || code === "tb") {
    const limits = phaseLimits(volPct);
    const base = code === "tf" ? limits.freezing : limits.boiling;
    if (!Number.isFinite(base)) return { state: "ok", error: "#N/A" };
    let out = base;
    if (state.tempUnit === "K") out = base + 273.15;
    else if (state.tempUnit === "F") out = base * 9 / 5 + 32;
    return { state: "ok", value: out };
  }
  return { state: "incomplete" };
}

function errorText(err) {
  if (err === "#NUM!") return Ls("err_num");
  if (err === "#N/A") return Ls("err_na");
  return Ls("err_value");
}
function statusText(stateName, result) {
  if (stateName === "basis") return Ls("basis_invalid");
  if (stateName === "temp") return Ls("temp_missing");
  if (stateName === "ok" && result.error) return errorText(result.error);
  return Ls("incomplete");
}

function refresh() {
  syncTexts();
  syncControls();
  syncPreview();
  syncMockSheet();
}

function syncTexts() {
  const lang = state.lang;
  const t = L[lang];
  byId("titleBarText").textContent = t.title;
  document.title = t.title + " · 交互预览";
  refs.lblBrand.textContent = t.solution;
  refs.lblUnitSys.textContent = t.unit_system;
  refs.btnLang.textContent = t.lang;
  refs.lblGroupTitle.textContent = t.group_card;
  refs.lblGroup.textContent = t.group;
  refs.btnSaveGroup.textContent = t.save_group;
  refs.btnDeleteGroup.textContent = t.delete_group;
  refs.btnSelectAll.textContent = t.select_all;
  refs.btnReset.textContent = t.reset;
  refs.lblInputTitle.textContent = t.input_card;
  refs.lblBasis.textContent = t.basis;
  refs.chkCellBasisText.textContent = t.cellref;
  refs.lblConc.textContent = t.conc;
  refs.lblTemp.textContent = t.temp;
  refs.lblTarget.textContent = t.target;
  refs.chkAbsoluteText.textContent = t.absolute;
  refs.btnPickBasis.textContent = t.pick;
  refs.btnPickConc.textContent = t.pick;
  refs.btnPickTemp.textContent = t.pick;
  refs.btnPickTarget.textContent = t.pick;
  refs.lblPreviewTitle.textContent = t.preview_card;
  refs.lblLayout.textContent = t.layout;
  refs.chkIncludeHeaderText.textContent = t.include_header;
  refs.lblBatchHint.textContent = selectionInfo().count >= 2 ? t.batch_hint : t.batch_adjust_hint;
  refs.chkKeepOpenText.textContent = t.keepopen;
  refs.btnClose.textContent = t.close;
  refs.btnInsertValue.textContent = t.insertvalue;
  refs.btnInsert.textContent = t.insert;
  byId("closedText").textContent = t.closed;
  byId("btnReopen").textContent = t.reopen;
  document.querySelectorAll("option[data-label-key]").forEach((opt) => {
    const key = opt.dataset.labelKey;
    if (key.startsWith("unit:")) {
      const code = key.slice(5);
      const info = unitInfo(code);
      opt.textContent = info[lang] || info.en;
    }
  });
  const cboBasis = refs.cboBasis;
  cboBasis.options[0].textContent = t.basis_vf;
  cboBasis.options[1].textContent = t.basis_mf;
  const cboLayout = refs.cboLayout;
  cboLayout.options[0].textContent = t.layout_vertical;
  cboLayout.options[1].textContent = t.layout_horizontal;
  // 字体切换：中文 Microsoft YaHei UI，英文 Segoe UI（与 VBA 一致）
  const fontFamily = lang === "zh" ? "\"Microsoft YaHei UI\", \"Segoe UI\", sans-serif" : "\"Segoe UI\", \"Microsoft YaHei UI\", sans-serif";
  const client = byId("client");
  client.style.fontFamily = fontFamily;
  byId("titleBarText").style.fontFamily = fontFamily;
  propRefs.forEach((p, i) => {
    const code = CODES[i];
    p.nameLbl.textContent = propDisplayName(code);
    p.codeLbl.textContent = propCodeLabel(code);
  });
}

function syncControls() {
  const count = selectionInfo().count;
  const batch = count >= 2;
  const basisInfo = resolveBasis();
  refs.cboUnitSys.value = state.units;
  const fixedUnit = tempUnitFixed();
  if (fixedUnit) state.tempUnit = systemTempUnit(state.units);
  refs.cboUnit.value = state.tempUnit;
  const needTemp = selectionNeedsTemp();
  const needUnit = selectionNeedsUnit();
  refs.txtTemp.disabled = !needTemp;
  refs.btnPickTemp.disabled = !needTemp;
  refs.cboUnit.disabled = !needUnit || fixedUnit;
  refs.cboBasis.disabled = state.cellBasis;
  refs.cboBasis.value = state.basis;
  refs.txtBasis.disabled = !state.cellBasis;
  refs.btnPickBasis.disabled = !state.cellBasis;
  refs.txtBasis.value = state.basisRef;
  refs.txtConc.value = state.conc;
  refs.txtTemp.value = state.temp;
  refs.txtTarget.value = state.target;
  refs.chkCellBasis.checked = state.cellBasis;
  refs.chkAbsolute.checked = state.absolute;
  refs.chkKeepOpen.checked = state.keepOpen;
  refs.chkIncludeHeader.checked = state.includeHeader;
  refs.cboLayout.value = state.layout;
  refs.cboLayout.disabled = !batch;
  refs.chkIncludeHeader.disabled = !batch;
  // 单元格引用展开时，下方三行整体下移 22 pt
  const expanded = state.cellBasis;
  refs.txtBasis.style.display = expanded ? "" : "none";
  refs.btnPickBasis.style.display = expanded ? "" : "none";
  if (refs.cboBasis.parentElement) refs.cboBasis.parentElement.style.display = expanded ? "none" : "";
  // 右栏各行等距排布：折叠态 50 pt 步进，展开单元格引用时整体下移并收紧为 40 pt 步进
  const rowStep = expanded ? 40 : 50;
  const rowTop = expanded ? 100 : 70;
  setRow(refs.lblConc, 6, rowTop + 2, 46, 16);
  setRow(refs.txtConc, 52, rowTop, 104, 20);
  setRow(refs.btnPickConc, 160, rowTop, 38, 20);
  setRow(refs.lblTemp, 6, rowTop + rowStep + 2, 46, 16);
  setRow(refs.txtTemp, 52, rowTop + rowStep, 58, 20);
  setRow(refs.cboUnit.parentElement, 114, rowTop + rowStep, 42, 20);
  setRow(refs.btnPickTemp, 160, rowTop + rowStep, 38, 20);
  setRow(refs.lblTarget, 6, rowTop + rowStep * 2 + 2, 46, 16);
  setRow(refs.txtTarget, 52, rowTop + rowStep * 2, 104, 20);
  setRow(refs.btnPickTarget, 160, rowTop + rowStep * 2, 38, 20);
  setRow(refs.chkAbsoluteLabel, 52, rowTop + rowStep * 3, 146, 18);
  // group combo/options
  if (!groupKeyMatchesSelection(state.groupKey)) {
    state.groupKey = matchingGroupKey();
  }
  syncGroupOptions();
  // cards
  propRefs.forEach((p, i) => {
    const code = CODES[i];
    const selected = state.selected.has(code);
    p.card.classList.toggle("selected", selected);
    p.cb.checked = selected;
    p.nameLbl.style.color = selected ? "var(--result)" : "var(--text)";
  });
  refs.lblGroupHint.textContent = count === 1
    ? fmtText(Ls("group_single_mode"), [count])
    : (count >= 2 ? fmtText(Ls("group_batch_mode"), [count]) : Ls("group_none"));
  refs.lblBatchHint.textContent = batch ? Ls("batch_hint") : Ls("batch_adjust_hint");
  refs.lblBatchHint.style.color = "var(--muted)";
  refs.chkCellBasisText.textContent = Ls("cellref");
  refs.txtConc.placeholder = "";
}
function setRow(el, x, y, w, h) {
  if (!el) return;
  el.style.left = u(x); el.style.top = u(y); el.style.width = u(w); el.style.height = u(h);
}

function syncPreview() {
  const info = selectionInfo();
  const count = info.count;
  if (count === 0) {
    refs.lblPreviewName.textContent = "";
    refs.lblFormulaTitle.textContent = Ls("formula_title");
    refs.lblResultValue.className = "lbl result-small";
    refs.lblResultValue.textContent = "-";
    refs.lblResultUnit.textContent = "";
    refs.txtPreview.value = Ls("group_none");
    return;
  }
  if (count === 1) {
    const code = info.codes[0];
    refs.lblPreviewName.textContent = propDisplayName(code);
    refs.lblFormulaTitle.textContent = Ls("formula_title");
    const formula = buildFormulaFor(code) || "";
    refs.txtPreview.value = formula || Ls("incomplete");
    const result = computeFor(code);
    if (result.state !== "ok") {
      refs.lblResultValue.className = "lbl result-small";
      refs.lblResultValue.textContent = statusText(result.state, result);
      refs.lblResultUnit.textContent = "";
    } else if (result.error) {
      refs.lblResultValue.className = "lbl result-small";
      refs.lblResultValue.textContent = errorText(result.error);
      refs.lblResultUnit.textContent = "";
    } else {
      refs.lblResultValue.className = "lbl result-number";
      refs.lblResultValue.textContent = formatFixed(result.value, digitsFor(code));
      refs.lblResultUnit.textContent = displayUnit(code);
    }
    return;
  }
  refs.lblPreviewName.textContent = fmtText(Ls("selected_items"), [count]);
  refs.lblFormulaTitle.textContent = Ls("formula_title_batch");
  refs.lblResultValue.className = "lbl result-number";
  refs.lblResultValue.textContent = String(count);
  refs.lblResultUnit.textContent = Ls("items");
  const lines = [];
  info.codes.forEach((code) => {
    let line = propDisplayName(code) + " (" + code + ")";
    const formula = buildFormulaFor(code);
    const result = computeFor(code);
    if (result.state !== "ok") {
      line += ": " + statusText(result.state, result);
    } else if (result.error) {
      line += ": " + errorText(result.error);
    } else {
      line += ": " + formatFixed(result.value, digitsFor(code)) + " " + displayUnit(code);
    }
    if (result.state === "ok" && formula) line += "    " + formula;
    lines.push(line);
  });
  refs.txtPreview.value = lines.join("\n");
}

function setPropSelected(index, selected) {
  const code = CODES[index];
  if (selected) state.selected.add(code); else state.selected.delete(code);
  const info = selectionInfo();
  if (info.count === 1 && !state.cellBasis && (info.codes[0] === "vf" || info.codes[0] === "mf")) {
    if (state.basis === info.codes[0]) state.basis = info.codes[0] === "vf" ? "mf" : "vf";
  }
  refresh();
}

function applyGroupKey(key) {
  if (!key) return;
  const built = builtinByKey(key);
  if (built) { codesToSelected(built.codes); state.groupKey = key; refresh(); return; }
  if (key.startsWith("custom:")) {
    const name = key.slice(7);
    const grp = state.customGroups.find((g) => g.name === name);
    if (grp) { codesToSelected(grp.codes); state.groupKey = key; refresh(); }
  }
}

function selectAll() { state.selected = new Set(CODES); refresh(); }
function resetSelection() {
  state.selected = new Set(["rho"]);
  state.groupKey = "single";
  refresh();
}
function resetInputs() {
  state.basis = "vf"; state.cellBasis = false; state.basisRef = "";
  state.conc = "0.5"; state.temp = "25";
  state.units = "SI"; state.tempUnit = "C";
  state.selected = new Set(["rho"]); state.groupKey = "single";
  state.target = "$A$1"; state.absolute = true; state.keepOpen = false;
  state.layout = "vertical"; state.includeHeader = true;
  refresh();
}

function pickValue(field) {
  const abs = state.absolute ? "$" : "";
  const sample = {
    basis: abs + "B" + abs + "1",
    conc: abs + "B" + abs + "2",
    temp: abs + "A" + abs + "5",
    target: abs + "A" + abs + "1"
  }[field];
  if (field === "basis") { state.cellBasis = true; state.basisRef = sample; }
  else if (field === "conc") state.conc = sample;
  else if (field === "temp") state.temp = sample;
  else if (field === "target") state.target = sample;
  setStatus(fmtText(Ls("pick_filled"), [sample]));
  refresh();
}

function setStatus(text, isError) {
  const el = byId("statusLine");
  el.textContent = text || Ls("ready");
  el.classList.toggle("error", !!isError);
  if (statusTimer) clearTimeout(statusTimer);
  if (!isError && text) {
    statusTimer = setTimeout(() => {
      if (byId("statusLine").textContent === text) {
        byId("statusLine").textContent = Ls("ready");
        byId("statusLine").classList.remove("error");
      }
    }, 5000);
  }
}

function parseTarget() {
  const raw = String(state.target || "").trim();
  const m = raw.match(/^\$?([A-Za-z]{1,3})\$?(\d+)$/);
  if (!m) return null;
  const col = m[1].toUpperCase().split("").reduce((n, ch) => n * 26 + ch.charCodeAt(0) - 64, 0) - 1;
  const row = parseInt(m[2], 10) - 1;
  if (col < 0 || col > 25 || row < 0 || row > 99) return null;
  return { col, row, ref: m[1].toUpperCase() + m[2] };
}
function cellName(row, col) {
  let n = col + 1, s = "";
  while (n > 0) { const r = (n - 1) % 26; s = String.fromCharCode(65 + r) + s; n = Math.floor((n - 1) / 26); }
  return s + (row + 1);
}
function setMockCell(ref, value) {
  const key = ref.toUpperCase().replace(/\$/g, "");
  state.mockCells[key] = value;
}
function insertSingle(formulaMode) {
  const info = selectionInfo();
  if (info.count === 0) { setStatus(Ls("empty_selection"), true); return; }
  const target = parseTarget();
  if (!target) { setStatus(Ls("target_invalid"), true); return; }
  const code = info.codes[0];
  if (info.count === 1) {
    const formula = buildFormulaFor(code);
    const result = computeFor(code);
    if (!formula || result.state !== "ok") {
      setStatus(statusText(result.state, result), true);
      return;
    }
    if (formulaMode) {
      setMockCell(target.ref, formula);
      setStatus(Ls("inserted"));
    } else if (result.error) {
      setStatus(errorText(result.error), true);
      syncMockSheet();
      return;
    } else {
      setMockCell(target.ref, Number(result.value.toPrecision(12)));
      setStatus(Ls("value_inserted"));
    }
  } else {
    // 批量写入：横向/纵向与 VBA 面板的写入规则一致
    const rows = info.codes.map((c) => ({ code: c, formula: buildFormulaFor(c), result: computeFor(c) }));
    const header = state.includeHeader;
    const vertical = state.layout === "vertical";
    let wrote = 0, skipped = 0, failed = 0;
    const writeItem = (row, col, item) => {
      let hasPayload = false;
      let payload = "";
      let isError = false;
      if (formulaMode) {
        if (item.formula) { hasPayload = true; payload = item.formula; }
      } else if (item.result.state === "ok") {
        hasPayload = true;
        if (item.result.error) { payload = item.result.error; isError = true; }
        else payload = Number(item.result.value.toPrecision(12));
      }
      if (!hasPayload) { skipped += 1; return; }
      setMockCell(cellName(row, col), payload);
      if (isError) failed += 1; else wrote += 1;
    };
    if (vertical) {
      const dataStart = target.row + (header ? 1 : 0);
      if (header) {
        setMockCell(cellName(target.row, target.col), Ls("batch_name"));
        setMockCell(cellName(target.row, target.col + 1), Ls("batch_value"));
        setMockCell(cellName(target.row, target.col + 2), Ls("batch_unit"));
      }
      rows.forEach((item, index) => {
        const row = dataStart + index;
        if (header) {
          setMockCell(cellName(row, target.col), propDisplayName(item.code));
          setMockCell(cellName(row, target.col + 2), displayUnit(item.code));
          writeItem(row, target.col + 1, item);
        } else {
          writeItem(row, target.col, item);
        }
      });
    } else {
      const dataRow = target.row + (header ? 1 : 0);
      rows.forEach((item, index) => {
        const col = target.col + index;
        if (header) setMockCell(cellName(target.row, col), propDisplayName(item.code) + " (" + displayUnit(item.code) + ")");
        writeItem(dataRow, col, item);
      });
    }
    if (wrote + failed > 0) {
      if (skipped + failed > 0) setStatus(fmtText(Ls("batch_written"), [wrote, skipped, failed]), true);
      else setStatus(Ls(formulaMode ? "inserted" : "value_inserted"));
      syncMockSheet();
      if (!state.keepOpen && skipped + failed === 0) closePanel();
    } else {
      const tempMissing = selectionNeedsTemp() && String(state.temp).trim() === "";
      setStatus(tempMissing ? Ls("temp_missing") : Ls("no_value"), true);
      syncMockSheet();
    }
    return;
  }
  syncMockSheet();
  if (!state.keepOpen) closePanel();
}

function closePanel() {
  state.closed = true;
  byId("client").style.display = "none";
  byId("closedOverlay").style.display = "flex";
}
function reopenPanel() {
  state.closed = false;
  byId("client").style.display = "";
  byId("closedOverlay").style.display = "none";
  refresh();
}

function applyZoom(zoom) {
  state.zoom = zoom;
  const win = byId("appWindow");
  win.style.transform = "scale(" + zoom + ")";
  const scaler = byId("stageScaler");
  scaler.style.width = u(W * zoom);
  scaler.style.height = u(H * zoom);
  document.querySelectorAll("button[data-zoom]").forEach((b) => {
    b.classList.toggle("active", Number(b.dataset.zoom) === zoom);
  });
}

function syncAll() { refresh(); }

function bindEvents() {
  refs.btnLang.addEventListener("click", () => { state.lang = state.lang === "zh" ? "en" : "zh"; refresh(); });
  refs.cboUnitSys.addEventListener("change", () => {
    const oldUnit = state.tempUnit;
    state.units = refs.cboUnitSys.value;
    const newUnit = systemTempUnit(state.units);
    if (!isRefText(state.temp)) {
      const num = parseNumber(state.temp);
      if (Number.isFinite(num)) state.temp = String(Number(fromCelsius(toCelsius(num, oldUnit), newUnit).toPrecision(12)));
    }
    state.tempUnit = newUnit;
    refresh();
  });
  refs.cboUnit.addEventListener("change", () => { state.tempUnit = refs.cboUnit.value; refresh(); });
  refs.cboBasis.addEventListener("change", () => { state.basis = refs.cboBasis.value; refresh(); });
  refs.chkCellBasis.addEventListener("change", () => { state.cellBasis = refs.chkCellBasis.checked; refresh(); });
  refs.txtBasis.addEventListener("input", () => { state.basisRef = refs.txtBasis.value; refresh(); });
  refs.txtConc.addEventListener("input", () => { state.conc = refs.txtConc.value; refresh(); });
  refs.txtTemp.addEventListener("input", () => { state.temp = refs.txtTemp.value; refresh(); });
  refs.txtTarget.addEventListener("input", () => { state.target = refs.txtTarget.value; refresh(); });
  refs.chkAbsolute.addEventListener("change", () => { state.absolute = refs.chkAbsolute.checked; refresh(); });
  refs.chkKeepOpen.addEventListener("change", () => { state.keepOpen = refs.chkKeepOpen.checked; refresh(); });
  refs.chkIncludeHeader.addEventListener("change", () => { state.includeHeader = refs.chkIncludeHeader.checked; refresh(); });
  refs.cboLayout.addEventListener("change", () => { state.layout = refs.cboLayout.value; refresh(); });
  refs.cboGroup.addEventListener("change", () => { applyGroupKey(refs.cboGroup.value); });
  refs.btnSelectAll.addEventListener("click", selectAll);
  refs.btnReset.addEventListener("click", resetSelection);
  refs.btnSaveGroup.addEventListener("click", () => {
    const codes = selectedCodesString();
    if (!codes) { setStatus(Ls("empty_selection"), true); return; }
    const name = (window.prompt(Ls("group_name_prompt"), "") || "").trim();
    if (!name || name.length > 40 || name.startsWith("#") || isBuiltinGroupLabel(name)) {
      setStatus(Ls("group_name_invalid"), true);
      return;
    }
    const existing = state.customGroups.find((g) => g.name.toLowerCase() === name.toLowerCase());
    if (existing) {
      existing.name = name;
      existing.codes = codes;
    } else {
      state.customGroups.push({ name, codes });
    }
    state.groupKey = "custom:" + name;
    saveGroups(); refresh(); setStatus(Ls("group_saved"));
  });
  refs.btnDeleteGroup.addEventListener("click", () => {
    const key = state.groupKey || "";
    if (!key.startsWith("custom:")) {
      setStatus(Ls("group_builtin_locked"), true); return;
    }
    const name = key.slice(7);
    if (!window.confirm(Ls("group_delete_confirm"))) return;
    state.customGroups = state.customGroups.filter((g) => g.name !== name);
    state.groupKey = "single"; codesToSelected("rho");
    saveGroups(); refresh(); setStatus(Ls("group_deleted"));
  });
  refs.btnPickBasis.addEventListener("click", () => pickValue("basis"));
  refs.btnPickConc.addEventListener("click", () => pickValue("conc"));
  refs.btnPickTemp.addEventListener("click", () => pickValue("temp"));
  refs.btnPickTarget.addEventListener("click", () => pickValue("target"));
  refs.btnClose.addEventListener("click", closePanel);
  byId("titleCloseX").addEventListener("click", closePanel);
  byId("btnReopen").addEventListener("click", reopenPanel);
  refs.btnInsertValue.addEventListener("click", () => insertSingle(false));
  refs.btnInsert.addEventListener("click", () => insertSingle(true));
  document.querySelectorAll("button[data-zoom]").forEach((b) => {
    b.addEventListener("click", () => applyZoom(Number(b.dataset.zoom)));
  });
  byId("btnResetState").addEventListener("click", () => {
    resetInputs(); applyZoom(1); reopenPanel(); setStatus(Ls("ready"));
  });
}

loadGroups();
buildDom();
</script>
</body>
</html>
"""


def render_html(data: dict[str, object]) -> str:
    """把只读运行时数据嵌入单文件交互预览 HTML。"""
    payload = json.dumps(data, ensure_ascii=False, separators=(",", ":"), allow_nan=False)
    version = str(data["version"])
    return TEMPLATE.replace("__DATA__", payload).replace("__VERSION__", version)


def build_preview(output: Path | None = None, *, open_browser: bool = False) -> Path:
    """生成预览页面；默认输出到 build/preview/query-panel-preview.html。"""
    target = Path(output) if output is not None else DEFAULT_OUTPUT
    target = target.resolve()
    target.parent.mkdir(parents=True, exist_ok=True)
    logo_target = target.parent / LOGO_SOURCE.name
    if LOGO_SOURCE.resolve() != logo_target.resolve():
        shutil.copy2(LOGO_SOURCE, logo_target)
    target.write_text(render_html(build_preview_data()), encoding="utf-8")
    if open_browser:
        webbrowser.open(target.as_uri())
    return target


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT, help="预览 HTML 输出路径")
    parser.add_argument("--no-open", action="store_true", help="只生成文件，不自动打开默认浏览器")
    args = parser.parse_args(argv)
    output = build_preview(args.output, open_browser=not args.no_open)
    print(f"已生成查询面板预览：{output}")
    if args.no_open:
        print("未自动打开浏览器；可直接双击该 HTML 文件查看。")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
