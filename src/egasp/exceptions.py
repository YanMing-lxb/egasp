"""egasp 库级异常体系。

所有计算内核错误都用下面这些 Exception 子类抛出，不调用 sys.exit()。
CLI 的 main() 捕获 EGASPError 基类并转为友好打印。
"""

from __future__ import annotations

from typing import Any


class EGASPError(Exception):
    """egasp 所有库级异常的基类。"""

    code: str = "egasp_error"


class PropertyOutOfRangeError(EGASPError, ValueError):
    """温度 / 浓度等输入超出数据库有效范围。

    同时继承 ``ValueError`` 以兼容历史上按 ValueError 捕获的调用方。
    """

    code = "out_of_range"

    def __init__(self, value: float, lo: float, hi: float, *, param: str = "value") -> None:
        self.value = value
        self.lo = lo
        self.hi = hi
        self.param = param
        super().__init__(f"{param} {value} 超出有效范围 [{lo}, {hi}]")


class InvalidInputError(EGASPError, ValueError):
    """输入非法：NaN/Inf、未知物性、非法枚举或非标量输入等。

    同时继承 ``ValueError`` 以兼容历史上按 ValueError 捕获的调用方。
    """

    code = "invalid_input"

    def __init__(self, message: str, *, value: Any | None = None) -> None:
        self.value = value
        super().__init__(message)


class RuntimeDataError(EGASPError):
    """运行时数据包缺失、损坏或数组契约不符（库内部状态错误，非用户输入非法）。"""

    code = "runtime_data"
