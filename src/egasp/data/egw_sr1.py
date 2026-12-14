"""EGW-SR1 0.1.4 运行时适配层（按名取物性，禁止位置索引）。

数据包默认位于 ``src/egasp/data/egw-sr1``；可用 ``EGASP_SR1_PACKAGE`` 指向
其他解包目录。适配层只读 npz + metadata，不导入 property-lab 的构建脚本。
"""

from __future__ import annotations

from egasp.data.runtime_adapter import RuntimeAdapter


class SR1Runtime(RuntimeAdapter):
    """SR-1 固定浓度切片；数组形状 (21, 5, 176)。"""

    _ENV_VAR = "EGASP_SR1_PACKAGE"
    _PACKAGE_NAME = "egw-sr1"
    _LABEL = "EGW-SR1 0.1.4"
    _RUNTIME_NPZ = "egw_sr1_runtime.npz"
    _METADATA = "egw_sr1_metadata.json"


__all__ = ["SR1Runtime"]
