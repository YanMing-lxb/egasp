"""EGW-TP5 0.1.15 运行时适配层（按名取物性，禁止位置索引）。

数据包默认位于 ``src/egasp/data/egw-tp5``；可用 ``EGASP_TP5_PACKAGE`` 指向
其他解包目录。适配层只读 npz + metadata，不导入 property-lab 的构建脚本。
"""

from __future__ import annotations

from egasp.data.runtime_adapter import RuntimeAdapter


class TP5Runtime(RuntimeAdapter):
    """TP5 固定浓度切片；数组形状 (21, 5, 176)。"""

    _ENV_VAR = "EGASP_TP5_PACKAGE"
    _PACKAGE_NAME = "egw-tp5"
    _LABEL = "EGW-TP5 0.1.15"
    _RUNTIME_NPZ = "egw_tp5_runtime.npz"
    _METADATA = "egw_tp5_metadata.json"


__all__ = ["TP5Runtime"]
