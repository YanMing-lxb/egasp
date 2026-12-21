"""查询面板中英文案唯一来源。

``frmEGASPQuery`` 的 ``L()``、``EGASP_QueryHelpers.PanelText`` 与离线预览 HTML 的
``L`` 字典都从这里取文案：构建时生成纯 ASCII 的 VBA 文本模块 ``EGASP_PanelText``
（中文用 ``ChrW$`` 编码），预览页则直接嵌入 ``panel_text_by_language()``。
新增文案只改本文件，不要在 VBA 或 HTML 模板里手写第二份。
"""

from __future__ import annotations

import re
from typing import Final

# key -> (中文, English)；键顺序同时决定 VBA 模块与预览 JSON 的输出顺序。
PANEL_TEXT: Final[dict[str, tuple[str, str]]] = {
    "unit_system": ("单位制", "Units"),
    "title": ("EGASP 物性查询", "EGASP Property Query"),
    "solution": ("乙二醇水溶液", "Ethylene glycol solution"),
    "group_card": ("物性与分组", "Properties & groups"),
    "input_card": ("工况与写入位置", "Conditions & target"),
    "preview_card": ("实时预览", "Live preview"),
    "formula_title": ("写入公式", "Write formula"),
    "formula_title_batch": ("实时结果与公式", "Live results & formulas"),
    "batch_value": ("数值", "Value"),
    "batch_adjust_hint": ("选择至少 2 项后可调整", "Select 2 or more to adjust"),
    "basis_vf": ("vf · 体积分数", "vf · Vol. frac."),
    "basis_mf": ("mf · 质量分数", "mf · Mass frac."),
    "dimensionless": ("无量纲", "unitless"),
    "selected_items": ("已选 %1 项", "%1 selected"),
    "group": ("物性组", "Group"),
    "save_group": ("保存", "Save"),
    "delete_group": ("删除", "Delete"),
    "select_all": ("全选", "All"),
    "reset": ("重置", "Reset"),
    "layout": ("批量排列", "Batch layout"),
    "layout_vertical": ("纵向（按行）", "Vertical (by row)"),
    "layout_horizontal": ("横向（按列）", "Horizontal (by column)"),
    "include_header": ("附带名称与单位", "Names & units"),
    "group_all": ("全部物性 10 项", "All 10"),
    "group_thermal": ("热物性 6 项", "Thermal 6"),
    "group_phase": ("相变与浓度 4 项", "Phase & conc. 4"),
    "group_single": ("单物性", "Single property"),
    "group_none": ("请至少勾选一项物性", "Select at least one property."),
    "group_single_mode": ("已选 %1 项 · 单物性", "%1 selected · single"),
    "group_batch_mode": ("已选 %1 项 · 批量模式", "%1 selected · batch"),
    "batch_name": ("物性名", "Property"),
    "batch_unit": ("单位", "Unit"),
    "items": ("项", "items"),
    "group_name": ("组名", "Group name"),
    "group_name_prompt": ("请输入组名", "Enter a group name"),
    "group_name_invalid": ("组名无效或与内置组重名", "Invalid name or clashes with a built-in group."),
    "group_saved": ("组已保存", "Group saved."),
    "group_builtin_locked": ("内置组不可删除", "Built-in groups cannot be deleted."),
    "group_delete_confirm": ("确定删除该组？", "Delete this group?"),
    "group_deleted": ("组已删除", "Group deleted."),
    "group_not_custom": ("当前不是自定义组", "The current group is not a custom group."),
    "batch_written": ("已写入 %1 项，跳过 %2 项，异常 %3 项", "Wrote %1, skipped %2, errors %3."),
    "hint": (
        "勾选物性并填写工况，预览会实时更新。",
        "Tick properties and fill in the conditions; the preview updates live.",
    ),
    "batch_hint": (
        "批量模式：可一次预览并写入所选物性。",
        "Batch mode: preview and write all selected properties at once.",
    ),
    "single_hint": ("单物性模式：公式与结果实时更新。", "Single-property mode: formula and result update live."),
    "basis": ("浓度基准", "Basis"),
    "cellref": ("单元格引用", "Cell ref"),
    "conc": ("浓度值", "Conc."),
    "temp": ("温度", "Temp."),
    "unit": ("温度单位", "Unit"),
    "absolute": ("绝对引用 $A$1", "Absolute $A$1"),
    "target": ("写入目标", "Target"),
    "keepopen": ("插入后保持面板打开", "Keep open"),
    "insert": ("插入公式", "Insert formula"),
    "insertvalue": ("仅插入数值", "Insert values"),
    "close": ("关闭", "Close"),
    "pick": ("拾取", "Pick"),
    "lang": ("EN", "中文"),
    "err_num": ("超出范围 (#NUM!)", "Out of range (#NUM!)"),
    "err_value": ("输入无效 (#VALUE!)", "Invalid input (#VALUE!)"),
    "err_na": ("无可用数据 (#N/A)", "No data (#N/A)"),
    "incomplete": ("参数不完整，无法计算。", "Inputs incomplete; cannot calculate."),
    "temp_missing": ("该物性需要温度。", "This property needs a temperature."),
    "basis_invalid": ("浓度基准无效，请输入 vf、mf 或单元格引用。", "Basis must be vf, mf, or a valid cell reference."),
    "no_value": ("当前参数无法得到有效数值。", "No valid numeric result for these inputs."),
    "target_invalid": ("目标单元格无效，请输入有效地址。", "Invalid target cell address."),
    "inserted": ("公式已插入。", "Inserted."),
    "value_inserted": ("数值已插入。", "Value inserted."),
    "pick_prompt": ("请选择单元格或区域", "Select a cell or range"),
    "closed": ("面板已关闭（预览模拟）", "Panel closed (preview simulation)"),
    "reopen": ("重新打开预览", "Reopen preview"),
    "custom_group": ("自定义组合", "Custom selection"),
    "ready": ("就绪", "Ready"),
    "pick_filled": ("预览模式：已模拟拾取单元格 %1", "Preview: simulated pick %1"),
    "empty_selection": ("请至少勾选一项物性。", "Select at least one property."),
    "no_workbook": ("请先打开一个工作簿。", "Open a workbook first."),
    "no_sheet": ("请先激活一个工作表。", "Activate a worksheet first."),
    "protected": ("当前工作表受保护，无法插入公式。", "The active sheet is protected; cannot insert a formula."),
    "panel_error": ("无法打开物性查询面板。", "Could not open the property query panel."),
}


def _validate() -> None:
    placeholders = re.compile(r"%\d")
    for key, (chinese, english) in PANEL_TEXT.items():
        if not chinese or not english:
            raise RuntimeError(f"面板文案 {key} 缺少中文或英文")
        if sorted(placeholders.findall(chinese)) != sorted(placeholders.findall(english)):
            raise RuntimeError(f"面板文案 {key} 的中英文占位符不一致")


_validate()


def panel_text_by_language() -> dict[str, dict[str, str]]:
    """返回 ``{"zh": {...}, "en": {...}}``，供离线预览页直接嵌入。"""
    return {
        "zh": {key: pair[0] for key, pair in PANEL_TEXT.items()},
        "en": {key: pair[1] for key, pair in PANEL_TEXT.items()},
    }


__all__ = ["PANEL_TEXT", "panel_text_by_language"]
