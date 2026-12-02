"""Excel/WPS 表格集成模块 — 高性能、稳定的表格调用接口。

本模块同时提供两类入口：

* 库内接口：:class:`ExcelIntegration`、:class:`PropertyRequest`、
  :class:`PropertyResult` 等，供 Python 脚本与测试直接调用；
* 子进程旁路：:func:`excel_main` 解析 ``--excel`` 系列命令行参数，供
  Excel/VBA 宏以子进程方式调用。处理函数只返回退出码，统一由顶层
  ``sys.exit`` 收口，避免在业务函数内部直接退出进程。
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from dataclasses import dataclass
from enum import Enum
from typing import Any, ClassVar

from egasp.core import EGASP
from egasp.exceptions import InvalidInputError
from egasp.logger_config import setup_logger
from egasp.validate import (
    CONC_MAX,
    CONC_MIN,
    TEMP_MAX,
    TEMP_MIN,
    normalize_query_type,
)


# ===========================================================================
# 错误代码定义
# ===========================================================================
class ErrorCode(Enum):
    """Excel 旁路返回给调用方的错误码。"""

    SUCCESS = 0
    INVALID_PARAMETER = 1001
    INVALID_CONCENTRATION_TYPE = 1002
    INVALID_CONCENTRATION_VALUE = 1003
    INVALID_TEMPERATURE = 1004
    INVALID_PROPERTY = 1005
    DATA_MISSING = 2001
    CALCULATION_ERROR = 2002
    IO_ERROR = 3001
    INTERNAL_ERROR = 9999


# 错误消息映射
ERROR_MESSAGES: dict[ErrorCode, str] = {
    ErrorCode.SUCCESS: "操作成功",
    ErrorCode.INVALID_PARAMETER: "参数验证失败，请检查输入值是否正确",
    ErrorCode.INVALID_CONCENTRATION_TYPE: "无效的浓度类型，支持: volume/mass",
    ErrorCode.INVALID_CONCENTRATION_VALUE: f"浓度值超出范围，有效范围: {CONC_MIN}-{CONC_MAX}",
    ErrorCode.INVALID_TEMPERATURE: f"温度超出范围，有效范围: {TEMP_MIN}°C ~ {TEMP_MAX}°C",
    ErrorCode.INVALID_PROPERTY: "无效的物性参数，支持: rho/cp/h/k/mu/mass/volume/freezing/boiling",
    ErrorCode.DATA_MISSING: "数据缺失，无法完成计算",
    ErrorCode.CALCULATION_ERROR: "计算错误，请检查输入参数",
    ErrorCode.IO_ERROR: "文件操作错误",
    ErrorCode.INTERNAL_ERROR: "内部错误，请联系开发者",
}


def get_error_message(error_code: ErrorCode, details: str | None) -> str:
    """获取错误消息；``details`` 非空时附加在基础消息之后。"""
    base_message = ERROR_MESSAGES.get(error_code, "未知错误")
    if details:
        return f"{base_message}：{details}"
    return base_message


# ===========================================================================
# 数据类定义
# ===========================================================================
@dataclass
class PropertyRequest:
    """物性参数请求。"""

    concentration_type: str = "volume"
    concentration_value: float = 0.5
    temperature: float = 25.0
    property_name: str = "rho"


@dataclass
class PropertyResult:
    """物性参数结果。"""

    success: bool
    error_code: ErrorCode
    error_message: str | None
    mass_concentration: float | None = None
    volume_concentration: float | None = None
    freezing_point: float | None = None
    boiling_point: float | None = None
    density: float | None = None
    specific_heat: float | None = None
    enthalpy: float | None = None
    thermal_conductivity: float | None = None
    viscosity: float | None = None
    execution_time_ms: float = 0.0


@dataclass
class BatchRequest:
    """批量请求。"""

    requests: list[PropertyRequest | PropertyResult]
    return_full_data: bool = False


@dataclass
class BatchResult:
    """批量结果。"""

    success: bool
    results: list[PropertyResult]
    total_count: int = 0
    success_count: int = 0
    error_count: int = 0
    total_execution_time_ms: float = 0.0


# ===========================================================================
# Excel集成核心类
# ===========================================================================
class ExcelIntegration:
    """Excel/WPS 表格集成核心类。"""

    # 支持的物性参数映射
    PROPERTY_MAP: ClassVar[dict[str, str]] = {
        "mass": "mass_concentration",
        "volume": "volume_concentration",
        "freezing": "freezing_point",
        "boiling": "boiling_point",
        "rho": "density",
        "cp": "specific_heat",
        "h": "enthalpy",
        "enthalpy": "enthalpy",
        "k": "thermal_conductivity",
        "mu": "viscosity",
        # 别名支持
        "density": "density",
        "specific_heat": "specific_heat",
        "thermal_conductivity": "thermal_conductivity",
        "viscosity": "viscosity",
        "freezing_point": "freezing_point",
        "boiling_point": "boiling_point",
        "mass_concentration": "mass_concentration",
        "volume_concentration": "volume_concentration",
    }

    # 单位映射
    UNIT_MAP: ClassVar[dict[str, str]] = {
        "mass_concentration": "%",
        "volume_concentration": "%",
        "freezing_point": "°C",
        "boiling_point": "°C",
        "density": "kg/m³",
        "specific_heat": "J/kg·K",
        "enthalpy": "J/kg",
        "thermal_conductivity": "W/m·K",
        "viscosity": "Pa·s",
    }

    def __init__(self, verbose: bool = False, cache_size: int = 1000) -> None:
        self.logger = setup_logger(verbose)
        self.egasp = EGASP()

        # 性能统计
        self._total_calls = 0
        self._total_time_ms = 0.0

        # 缓存系统
        self._cache: dict[tuple[str, float, float], PropertyResult] = {}
        self._cache_size = cache_size
        self._cache_hits = 0
        self._cache_misses = 0

    def validate_request(self, request: PropertyRequest) -> tuple[bool, ErrorCode, str | None]:
        """验证请求参数。

        Returns
        -------
        tuple
            ``(is_valid, error_code, error_message)``；校验通过时
            ``error_code`` 为 :attr:`ErrorCode.SUCCESS`，消息为 ``None``。
        """
        try:
            # 验证浓度类型
            try:
                normalize_query_type(request.concentration_type)
            except InvalidInputError:
                return (
                    False,
                    ErrorCode.INVALID_CONCENTRATION_TYPE,
                    get_error_message(
                        ErrorCode.INVALID_CONCENTRATION_TYPE,
                        f"当前值: {request.concentration_type}",
                    ),
                )

            # 验证浓度值
            if not (CONC_MIN <= request.concentration_value <= CONC_MAX):
                return (
                    False,
                    ErrorCode.INVALID_CONCENTRATION_VALUE,
                    get_error_message(
                        ErrorCode.INVALID_CONCENTRATION_VALUE,
                        f"当前值: {request.concentration_value}",
                    ),
                )

            # 验证温度
            if not (TEMP_MIN <= request.temperature <= TEMP_MAX):
                return (
                    False,
                    ErrorCode.INVALID_TEMPERATURE,
                    get_error_message(
                        ErrorCode.INVALID_TEMPERATURE,
                        f"当前值: {request.temperature}°C",
                    ),
                )

            # 验证物性参数
            prop_name = request.property_name.lower()
            if prop_name not in self.PROPERTY_MAP:
                return (
                    False,
                    ErrorCode.INVALID_PROPERTY,
                    get_error_message(ErrorCode.INVALID_PROPERTY, f"当前值: {request.property_name}"),
                )

            return True, ErrorCode.SUCCESS, None

        except Exception as exc:  # noqa: BLE001 - 参数校验兜底
            return (
                False,
                ErrorCode.INVALID_PARAMETER,
                get_error_message(ErrorCode.INVALID_PARAMETER, str(exc)),
            )

    def calculate_single(self, request: PropertyRequest) -> PropertyResult:
        """计算单个物性参数。"""
        start_time = time.perf_counter()

        # 验证请求
        is_valid, error_code, error_msg = self.validate_request(request)
        if not is_valid:
            return PropertyResult(
                success=False,
                error_code=error_code,
                error_message=error_msg,
                execution_time_ms=(time.perf_counter() - start_time) * 1000,
            )

        # 检查缓存
        cached_result = self._check_cache(request)
        if cached_result:
            # 更新执行时间
            cached_result.execution_time_ms = (time.perf_counter() - start_time) * 1000
            # 更新统计
            self._total_calls += 1
            self._total_time_ms += cached_result.execution_time_ms
            return cached_result

        try:
            # 执行计算
            mass, volume, freezing, boiling, rho, cp, k, mu, h = self.egasp.props(
                request.temperature,
                request.concentration_type,
                request.concentration_value,
            )

            # 构建结果
            result = PropertyResult(
                success=True,
                error_code=ErrorCode.SUCCESS,
                error_message=None,
                mass_concentration=mass * 100 if mass is not None else None,
                volume_concentration=volume * 100 if volume is not None else None,
                freezing_point=freezing,
                boiling_point=boiling,
                density=rho,
                specific_heat=cp,
                enthalpy=h,
                thermal_conductivity=k,
                viscosity=mu,
                execution_time_ms=(time.perf_counter() - start_time) * 1000,
            )

            # 更新缓存
            self._update_cache(request, result)

            # 更新统计
            self._total_calls += 1
            self._total_time_ms += result.execution_time_ms

            return result

        except Exception as exc:
            self.logger.exception("计算失败")
            return PropertyResult(
                success=False,
                error_code=ErrorCode.CALCULATION_ERROR,
                error_message=get_error_message(ErrorCode.CALCULATION_ERROR, str(exc)),
                execution_time_ms=(time.perf_counter() - start_time) * 1000,
            )

    def get_property_value(self, request: PropertyRequest) -> float | None:
        """获取指定的单个物性值（简化接口）。"""
        result = self.calculate_single(request)
        if not result.success:
            return None

        prop_key = self.PROPERTY_MAP.get(request.property_name.lower())
        if prop_key is None:
            return None

        return getattr(result, prop_key, None)

    def calculate_batch(self, batch_request: BatchRequest) -> BatchResult:
        """批量计算物性参数。"""
        start_time = time.perf_counter()

        results: list[PropertyResult] = []
        success_count = 0
        error_count = 0

        for request in batch_request.requests:
            result = request if isinstance(request, PropertyResult) else self.calculate_single(request)
            results.append(result)
            if result.success:
                success_count += 1
            else:
                error_count += 1

        total_time = (time.perf_counter() - start_time) * 1000

        return BatchResult(
            success=error_count == 0,
            results=results,
            total_count=len(results),
            success_count=success_count,
            error_count=error_count,
            total_execution_time_ms=total_time,
        )

    def format_result(self, result: PropertyResult, include_metadata: bool = False) -> dict[str, Any]:
        """格式化结果为字典。"""
        data: dict[str, Any] = {}

        if result.success:
            prop_fields = [
                "mass_concentration",
                "volume_concentration",
                "freezing_point",
                "boiling_point",
                "density",
                "specific_heat",
                "enthalpy",
                "thermal_conductivity",
                "viscosity",
            ]

            for field in prop_fields:
                value = getattr(result, field, None)
                if value is not None:
                    unit = self.UNIT_MAP.get(field, "")
                    data[field] = {"value": value, "unit": unit}
        else:
            data["error"] = {
                "code": result.error_code.value,
                "message": result.error_message,
            }

        if include_metadata:
            data["metadata"] = {
                "execution_time_ms": result.execution_time_ms,
                "success": result.success,
            }

        return data

    def _generate_cache_key(self, request: PropertyRequest) -> tuple[str, float, float]:
        """生成缓存键（精确 tuple，不做温度舍入）。"""
        return (
            request.concentration_type,
            float(request.concentration_value),
            float(request.temperature),
        )

    def _check_cache(self, request: PropertyRequest) -> PropertyResult | None:
        """检查缓存。"""
        cache_key = self._generate_cache_key(request)
        if cache_key in self._cache:
            self._cache_hits += 1
            return self._cache[cache_key]
        self._cache_misses += 1
        return None

    def _update_cache(self, request: PropertyRequest, result: PropertyResult) -> None:
        """更新缓存。"""
        if len(self._cache) >= self._cache_size:
            # 简单的 FIFO 缓存淘汰策略
            oldest_key = next(iter(self._cache))
            del self._cache[oldest_key]

        cache_key = self._generate_cache_key(request)
        self._cache[cache_key] = result

    def clear_cache(self) -> None:
        """清除缓存。"""
        self._cache.clear()
        self._cache_hits = 0
        self._cache_misses = 0

    def get_statistics(self) -> dict[str, Any]:
        """获取性能统计信息。"""
        avg_time = self._total_time_ms / self._total_calls if self._total_calls > 0 else 0
        cache_hit_rate = (
            self._cache_hits / (self._cache_hits + self._cache_misses) * 100
            if (self._cache_hits + self._cache_misses) > 0
            else 0
        )
        return {
            "total_calls": self._total_calls,
            "total_time_ms": self._total_time_ms,
            "average_time_ms": avg_time,
            "cache_hits": self._cache_hits,
            "cache_misses": self._cache_misses,
            "cache_hit_rate": cache_hit_rate,
        }


# ===========================================================================
# Excel调用入口函数
# ===========================================================================
def excel_main(argv: list[str] | None = None) -> int:
    """Excel/WPS 调用的主入口；返回进程退出码。"""
    parser = argparse.ArgumentParser(
        description="EGASP Excel/WPS 子进程旁路：供 VBA/脚本调用，支持单属性、全量与批量 JSON 查询。",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
示例用法:
  # 单个属性查询
  egasp --excel --type=volume --value=0.5 --temp=25 --prop=rho

  # 完整数据查询（JSON输出）
  egasp --excel --type=volume --value=0.5 --temp=25 --full

  # 批量查询（JSON输入）
  egasp --excel --batch --input=requests.json --output=results.json

  # 静默模式（只输出结果值）
  egasp --excel --type=volume --value=0.5 --temp=25 --prop=rho --quiet

  # 单属性 JSON 输出
  egasp --excel --single --type=volume --value=0.5 --temp=25 --prop=rho --json
        """,
    )

    # 模式选择
    mode_group = parser.add_mutually_exclusive_group(required=True)
    mode_group.add_argument("--single", action="store_true", help="单属性查询")
    mode_group.add_argument("--full", action="store_true", help="全量物性查询")
    mode_group.add_argument("--batch", action="store_true", help="批量 JSON 查询")

    g_query = parser.add_argument_group("查询参数")
    g_query.add_argument(
        "--type",
        type=str,
        default="volume",
        help="浓度类型：volume 体积浓度（默认）/ mass 质量浓度",
    )
    g_query.add_argument("--value", type=float, default=0.5, help="浓度小数分数 0.1~0.9，默认 0.5")
    g_query.add_argument(
        "--temp",
        type=float,
        required=False,
        help="温度 °C，范围 -35~125；单属性/全量模式必填",
    )
    g_query.add_argument(
        "--prop",
        type=str,
        default="rho",
        help=(
            "物性参数，缩写或英文别名均可：rho/density, cp/specific_heat, h/enthalpy, "
            "k/thermal_conductivity, mu/viscosity, freezing/freezing_point, "
            "boiling/boiling_point, mass/mass_concentration, volume/volume_concentration；默认 rho"
        ),
    )

    g_batch = parser.add_argument_group("批量文件")
    g_batch.add_argument("--input", type=str, help="批量请求 JSON 文件路径（批量模式必填）")
    g_batch.add_argument("--output", type=str, help="批量结果 JSON 文件路径（缺省打印到标准输出）")

    g_out = parser.add_argument_group("输出控制")
    g_out.add_argument("--quiet", "-q", action="store_true", help="静默，只输出结果值，错误以 #ERROR: 前缀")
    g_out.add_argument("--verbose", "-v", action="store_true", help="输出 DEBUG/INFO 详细日志")
    g_out.add_argument("--json", action="store_true", help="单属性模式以 JSON 格式输出")

    args = parser.parse_args(argv)

    # 初始化
    integration = ExcelIntegration(verbose=args.verbose)
    logger = integration.logger

    try:
        if args.batch:
            # 批量模式
            return _handle_batch_mode(integration, args)
        if args.full:
            # 完整数据模式
            return _handle_full_mode(integration, args)
        # 单属性模式
        return _handle_single_mode(integration, args)

    except Exception as exc:  # noqa: BLE001 - 子进程旁路兜底
        logger.exception("执行失败")
        if not args.quiet:
            print(f"ERROR: {exc!s}", file=sys.stderr)
        return 1


def _handle_single_mode(integration: ExcelIntegration, args: argparse.Namespace) -> int:
    """处理单属性查询模式；返回退出码。"""
    if args.temp is None:
        print("错误: 单属性模式必须指定 --temp 参数", file=sys.stderr)
        return 1

    request = PropertyRequest(
        concentration_type=args.type,
        concentration_value=args.value,
        temperature=args.temp,
        property_name=args.prop,
    )

    result = integration.calculate_single(request)

    if args.json:
        output = {
            "success": result.success,
            "error_code": result.error_code.value if result.error_code else None,
            "error_message": result.error_message,
            "value": integration.get_property_value(request),
            "execution_time_ms": result.execution_time_ms,
        }
        print(json.dumps(output, ensure_ascii=False, indent=2))
    else:
        if result.success:
            value = integration.get_property_value(request)
            if args.quiet:
                print(value)
            else:
                prop_key = integration.PROPERTY_MAP.get(request.property_name.lower(), request.property_name)
                unit = integration.UNIT_MAP.get(prop_key, "")
                print(f"{value} {unit}".strip())
        else:
            if not args.quiet:
                print(
                    f"错误 [{result.error_code.value}]: {result.error_message}",
                    file=sys.stderr,
                )
            # 不要退出，返回错误信息让调用方处理
            print(f"#ERROR: {result.error_message}")
    return 0


def _handle_full_mode(integration: ExcelIntegration, args: argparse.Namespace) -> int:
    """处理完整数据查询模式；返回退出码。"""
    if args.temp is None:
        print("错误: 完整数据模式必须指定 --temp 参数", file=sys.stderr)
        return 1

    request = PropertyRequest(
        concentration_type=args.type,
        concentration_value=args.value,
        temperature=args.temp,
        property_name="rho",  # 占位，实际会计算所有属性
    )
    result = integration.calculate_single(request)
    formatted = integration.format_result(result, include_metadata=True)

    if args.quiet:
        # 静默模式输出所有值，制表符分隔
        values = []
        for field in [
            "mass_concentration",
            "volume_concentration",
            "freezing_point",
            "boiling_point",
            "density",
            "specific_heat",
            "enthalpy",
            "thermal_conductivity",
            "viscosity",
        ]:
            val = formatted.get(field, {}).get("value", "#N/A")
            values.append(str(val))
        print("\t".join(values))
    else:
        print(json.dumps(formatted, ensure_ascii=False, indent=2))
    return 0


def _parse_batch_row(item: Any) -> PropertyRequest | PropertyResult:
    try:
        if not isinstance(item, dict):
            raise TypeError("每行必须是 JSON 对象")
        kind = item.get("type", "volume")
        name = item.get("prop", "rho")
        concentration = item.get("value", 0.5)
        temperature = item.get("temp", 25.0)
        if not isinstance(kind, str) or not isinstance(name, str):
            raise TypeError("type 和 prop 必须是字符串")
        if isinstance(concentration, bool) or isinstance(temperature, bool):
            raise TypeError("浓度和温度必须是数值")
        return PropertyRequest(kind, float(concentration), float(temperature), name)
    except (TypeError, ValueError, OverflowError) as exc:
        code = ErrorCode.INVALID_PARAMETER
        return PropertyResult(success=False, error_code=code, error_message=get_error_message(code, str(exc)))


def _handle_batch_mode(integration: ExcelIntegration, args: argparse.Namespace) -> int:
    """处理批量查询模式；返回退出码。"""
    if not args.input:
        print("错误: 批量模式必须指定 --input 参数", file=sys.stderr)
        return 1

    # 读取输入
    try:
        with open(args.input, encoding="utf-8") as f:
            input_data = json.load(f)
    except (json.JSONDecodeError, UnicodeError) as exc:
        print(f"错误: 无法解析批量请求文件：{exc}", file=sys.stderr)
        return 1
    if not isinstance(input_data, list):
        print("错误: 批量请求必须是 JSON 数组", file=sys.stderr)
        return 1

    # 构建批量请求
    batch_request = BatchRequest(requests=[_parse_batch_row(item) for item in input_data], return_full_data=True)
    batch_result = integration.calculate_batch(batch_request)

    # 构建输出
    output = {
        "success": batch_result.success,
        "total_count": batch_result.total_count,
        "success_count": batch_result.success_count,
        "error_count": batch_result.error_count,
        "total_execution_time_ms": batch_result.total_execution_time_ms,
        "results": [],
    }

    for result in batch_result.results:
        output["results"].append(integration.format_result(result, include_metadata=True))

    # 写入输出或打印
    output_str = json.dumps(output, ensure_ascii=False, indent=2)

    if args.output:
        with open(args.output, "w", encoding="utf-8") as f:
            f.write(output_str)
        if not args.quiet:
            print(f"批量计算完成，结果已写入: {args.output}")
    else:
        print(output_str)
    return 0


# ===========================================================================
# 便捷函数 - 直接从Python调用
# ===========================================================================
def get_property(
    concentration_type: str,
    concentration_value: float,
    temperature: float,
    property_name: str,
) -> float | None:
    """获取单个物性参数值；失败返回 ``None``。"""
    integration = ExcelIntegration()
    request = PropertyRequest(
        concentration_type=concentration_type,
        concentration_value=concentration_value,
        temperature=temperature,
        property_name=property_name,
    )
    return integration.get_property_value(request)


def get_all_properties(
    concentration_type: str, concentration_value: float, temperature: float
) -> dict[str, Any] | None:
    """获取所有物性参数；失败返回 ``None``。"""
    integration = ExcelIntegration()
    request = PropertyRequest(
        concentration_type=concentration_type,
        concentration_value=concentration_value,
        temperature=temperature,
        property_name="rho",
    )
    result = integration.calculate_single(request)
    if result.success:
        return integration.format_result(result)
    return None


if __name__ == "__main__":
    sys.exit(excel_main())
