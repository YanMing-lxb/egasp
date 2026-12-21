"""pyopenvba 窗体构建的兼容隔离层。

上游目前没有公开的确定性 GUID 注入点，也没有公开的站点 TabIndex 写入接口；
这里将两处私有访问集中封装，GUID 补丁在上下文退出时无条件恢复。
"""

from __future__ import annotations

from collections.abc import Iterator, Mapping, Sequence
from contextlib import contextmanager
from typing import Any


@contextmanager
def fixed_form_guids(base_guid: str, instance_guid: str) -> Iterator[None]:
    """在构造单个 UserForm 期间提供固定 GUID 序列，退出后恢复原函数。"""
    import pyopenvba.forms as forms

    original = forms._guid
    guids = (base_guid, instance_guid)
    calls = 0

    def next_guid() -> str:
        nonlocal calls
        result = guids[calls % 2]
        calls += 1
        return result

    forms._guid = next_guid
    try:
        yield
    finally:
        forms._guid = original


def apply_tab_order(form: Any, order: Mapping[str, int]) -> None:
    """把设计器 Tab 顺序写入站点记录与公开控件树快照。"""
    controls = {control.name: control for control in form.walk()}
    for level in form._levels:
        for site in level.stream.sites:
            tab_index = order.get(site.name)
            if tab_index is None:
                continue
            site.values["TabIndex"] = tab_index
            controls[site.name].tab_index = tab_index


def required_order(names: Sequence[str], offsets: Mapping[str, int]) -> dict[str, int]:
    """按控件名偏移表生成顺序；供构建脚本与测试共用同一套规则。"""
    return {name: offsets[name] for name in names if name in offsets}
