"""EGW-TP5 乙二醇-水物性求值器（仅标准库，系数模型）。

支持 4 个核心物性 rho / mu / cp / k、总焓 h / 总熵 s，以及派生量
nu / alpha / pr / dh / ds。默认只接受单相液态域内的输入：
先检查浓度 0–1、温度 -50–125 °C，再按 model.json 的 phase_surface
插值 freezing_c / boiling_c；越界或跨相界抛 DomainError。

用法：
    python evaluate.py --list
    python evaluate.py rho 0.30 25
    python evaluate.py k 0.7699298432 -40
    python evaluate.py h 0.50 80
    python evaluate.py dh 0.50 80
    python evaluate.py --allow-extrapolation k 0.00 120

参数顺序：物性、乙二醇质量分数 w（0–1）、摄氏温度 T。
`h`/`s` 是相对环境基准 T0=25 °C 的总焓/总熵（J/kg、J/(kg·K)），由 Chebyshev
系数曲面给出，含离线绝对基准 h0/s0、显热与校正项。
`dh`/`ds` 是相对 T0 的显热增量，由 cp 在 1 °C 网格上梯形积分得到
（dh = ∫ cp dT，ds = ∫ cp/T_K dT），低于 T0 段取负面积。
"""

from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path

MODEL = Path(__file__).with_name("model.json")
CORE = ("rho", "mu", "cp", "k")
TOTAL_THERMO = ("h", "s")
DERIVED = ("nu", "alpha", "pr", "dh", "ds")
PROPERTIES = CORE + TOTAL_THERMO + DERIVED
# 环境基准参考温度（与 model.json h_reference_c / s_reference_c 对齐）。
T0_C = 25.0
UNITS = {
    "rho": "kg/m3",
    "mu": "Pa*s",
    "cp": "J/(kg*K)",
    "k": "W/(m*K)",
    "h": "J/kg (total enthalpy, T0=25 C reference)",
    "s": "J/(kg*K) (total entropy, T0=25 C reference)",
    "nu": "m2/s",
    "alpha": "m2/s",
    "pr": "-",
    "dh": "J/kg (sensible enthalpy increment relative to T0=25 C)",
    "ds": "J/(kg*K) (sensible entropy increment relative to T0=25 C)",
}


class DomainError(ValueError):
    """工况超出模型适用域或跨越相界。"""


def load_model(path: str | Path | None = None) -> dict:
    target = Path(path) if path is not None else MODEL
    with target.open(encoding="utf-8") as handle:
        return json.load(handle)


def poly(coef: list[float], dw: int, dt: int, w: float, t_c: float) -> float:
    x = w
    y = (t_c + 50.0) / 175.0
    total = 0.0
    index = 0
    for i in range(dw + 1):
        for j in range(dt + 1):
            total += coef[index] * (x**i) * (y**j)
            index += 1
    if index != len(coef):
        raise ValueError(f"coefficient count {len(coef)} != {index}")
    return total


def cheb_t(x: float, n: int) -> list[float]:
    out = [1.0]
    if n == 0:
        return out
    out.append(x)
    for _i in range(2, n + 1):
        out.append(2.0 * x * out[-1] - out[-2])
    return out


def cheb_tensor(coef: list[float], dw: int, dt: int, w: float, t_c: float) -> float:
    tx = cheb_t(2.0 * w - 1.0, dw)
    ty = cheb_t(2.0 * (t_c + 50.0) / 175.0 - 1.0, dt)
    total = 0.0
    index = 0
    for i in range(dw + 1):
        for j in range(dt + 1):
            total += coef[index] * tx[i] * ty[j]
            index += 1
    if index != len(coef):
        raise ValueError(f"coefficient count {len(coef)} != {index}")
    return total


def cheb_tensor_recip(
    coef: list[float],
    dw: int,
    dt: int,
    w: float,
    t_c: float,
    t_min_c: float = -50.0,
    t_max_c: float = 125.0,
) -> float:
    """Chebyshev tensor in w and 1/(T+273.15), matching r5_fit.cheb_design."""
    tx = cheb_t(2.0 * w - 1.0, dw)
    cold = 1.0 / (t_min_c + 273.15)
    hot = 1.0 / (t_max_c + 273.15)
    y = 2.0 * (1.0 / (t_c + 273.15) - hot) / (cold - hot) - 1.0
    ty = cheb_t(y, dt)
    total = 0.0
    index = 0
    for i in range(dw + 1):
        for j in range(dt + 1):
            total += coef[index] * tx[i] * ty[j]
            index += 1
    if index != len(coef):
        raise ValueError(f"coefficient count {len(coef)} != {index}")
    return total


def evaluate(spec: dict, w: float, t_c: float) -> float:
    """按 model.json 的单个物性 spec 求值；不做域/相态检查。

    保留这个低层接口，供批量适配器复用；对外请用 evaluate_checked()。
    """
    kind = spec.get("kind")
    if kind == "log_cheb_reciprocal":
        return math.exp(
            cheb_tensor_recip(
                spec["coefficients"],
                int(spec["degree_w"]),
                int(spec["degree_t"]),
                w,
                t_c,
                float(spec.get("t_min_c", -50.0)),
                float(spec.get("t_max_c", 125.0)),
            )
        )
    if kind == "global_cheb":
        return math.exp(
            cheb_tensor(
                spec["coefficients"],
                int(spec["degree_w"]),
                int(spec["degree_t"]),
                w,
                t_c,
            )
        )
    if kind == "cheb_log":
        return math.exp(
            cheb_tensor(
                spec["coefficients"],
                int(spec["degree_w"]),
                int(spec["degree_t"]),
                w,
                t_c,
            )
        )
    if kind == "cheb_linear":
        return cheb_tensor(
            spec["coefficients"],
            int(spec["degree_w"]),
            int(spec["degree_t"]),
            w,
            t_c,
        )
    if kind == "global":
        z = poly(spec["coefficients"], int(spec["degree_w"]), int(spec["degree_t"]), w, t_c)
        transform = spec.get("transform")
        if transform in (None, "identity"):
            return z
        if transform == "log":
            return math.exp(z)
        raise ValueError(f"unsupported transform {transform!r} for kind {kind!r}")
    raise ValueError(f"unsupported property kind: {kind!r}")


def _interp(x: float, xs: list[float], ys: list[float]) -> float:
    if x <= xs[0]:
        return ys[0]
    if x >= xs[-1]:
        return ys[-1]
    for i in range(1, len(xs)):
        if x <= xs[i]:
            ratio = (x - xs[i - 1]) / (xs[i] - xs[i - 1])
            return ys[i - 1] + ratio * (ys[i] - ys[i - 1])
    return ys[-1]


def phase_status(model: dict, w: float, t_c: float) -> str:
    """返回 outside_domain / phase_invalid / single_phase。"""
    if not (0.0 <= w <= 1.0) or not (-50.0 <= t_c <= 125.0):
        return "outside_domain"
    surface = model.get("phase_surface") or {}
    mass_pct = w * 100.0
    freezing = _interp(mass_pct, surface["mass_pct"], surface["freezing_c"])
    boiling = _interp(mass_pct, surface["mass_pct"], surface["boiling_c"])
    if t_c < freezing - 1e-9 or t_c > boiling + 1e-9:
        return "phase_invalid"
    return "single_phase"


def _check_domain(prop: str, w: float, t_c: float, model: dict, allow_extrapolation: bool) -> str:
    if prop not in PROPERTIES:
        raise DomainError(f"不支持物性 {prop!r}，可选 {', '.join(PROPERTIES)}")
    if not all(math.isfinite(v) for v in (w, t_c)):
        raise DomainError("浓度和温度必须是有限数")
    if not 0.0 <= w <= 1.0:
        raise DomainError(f"质量分数 {w} 超出 [0,1]")
    if not -50.0 <= t_c <= 125.0:
        raise DomainError(f"温度 {t_c} °C 超出模型网格 [-50,125]")
    status = phase_status(model, w, t_c)
    if status == "outside_domain":
        raise DomainError(f"工况 w={w}, T={t_c} °C 超出模型域")
    if status == "phase_invalid" and not allow_extrapolation:
        raise DomainError(f"工况 w={w}, T={t_c} °C 不是单相液态；如确需外推，请显式使用 allow_extrapolation=True")
    return status


def _trapezoid_cp(model: dict, w: float, t_c: float) -> tuple[float, float]:
    """从 T0=25 °C 到 t_c 在 1 °C 网格上梯形积分 cp；返回 (dh J/kg, ds J/(kg*K))。

    以 T0 为参考点的显热增量：dh = ∫ cp dT，ds = ∫ cp/T_K dT；
    低于 T0 段取负面积。末端非整数温度按部分区间梯形，cp 由模型在该点直接求值。
    注意：这里只返回显热增量，不含绝对基准 h0/s0 与校正项；总焓/总熵请用 h/s。
    """
    if t_c == T0_C:
        return 0.0, 0.0
    if t_c > T0_C:
        a, b = T0_C, t_c
    else:
        a, b = t_c, T0_C
    inner = [
        float(k)
        for k in range(math.floor(a) + 1, math.floor(b) + 1)
        if a < k < b
    ]
    nodes = [a, *inner, b]
    cp_nodes = [evaluate(model["properties"]["cp"], w, t) for t in nodes]
    dh = 0.0
    ds = 0.0
    for i in range(1, len(nodes)):
        t_prev, t_cur = nodes[i - 1], nodes[i]
        dt = t_cur - t_prev
        dh += 0.5 * (cp_nodes[i - 1] + cp_nodes[i]) * dt
        ds += 0.5 * (
            cp_nodes[i - 1] / (t_prev + 273.15)
            + cp_nodes[i] / (t_cur + 273.15)
        ) * dt
    if t_c > T0_C:
        return dh, ds
    return -dh, -ds


def evaluate_checked(
    prop: str,
    w: float,
    t_c: float,
    model: dict | None = None,
    allow_extrapolation: bool = False,
) -> float:
    """带域/相态检查的 11 物性入口（核心 4 + h/s + nu/alpha/pr/dh/ds）。"""
    model = model or load_model()
    _check_domain(prop, w, t_c, model, allow_extrapolation)
    if prop in CORE or prop in TOTAL_THERMO:
        return float(evaluate(model["properties"][prop], w, t_c))
    core = {name: float(evaluate(model["properties"][name], w, t_c)) for name in CORE}
    if prop == "nu":
        return core["mu"] / core["rho"]
    if prop == "alpha":
        return core["k"] / (core["rho"] * core["cp"])
    if prop == "pr":
        return core["cp"] * core["mu"] / core["k"]
    if prop in {"dh", "ds"}:
        dh, ds = _trapezoid_cp(model, w, t_c)
        return dh if prop == "dh" else ds
    raise DomainError(f"物性 {prop} 未实现")


def evaluate_all(
    w: float,
    t_c: float,
    model: dict | None = None,
    allow_extrapolation: bool = False,
) -> dict[str, float | str]:
    """一次返回核心/派生量与 phase_status，便于批量/表格调用。"""
    model = model or load_model()
    status = _check_domain("rho", w, t_c, model, allow_extrapolation)
    values: dict[str, float | str] = {"phase_status": status}
    for prop in CORE + TOTAL_THERMO:
        values[prop] = float(evaluate(model["properties"][prop], w, t_c))
    values["nu"] = values["mu"] / values["rho"]  # type: ignore[operator]
    values["alpha"] = values["k"] / (values["rho"] * values["cp"])  # type: ignore[operator]
    values["pr"] = values["cp"] * values["mu"] / values["k"]  # type: ignore[operator]
    dh, ds = _trapezoid_cp(model, w, t_c)
    values["dh"] = dh
    values["ds"] = ds
    return values


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="EGW-TP5 乙二醇-水物性求值器")
    parser.add_argument("property", nargs="?", help="物性：" + ", ".join(PROPERTIES))
    parser.add_argument("mass_fraction", nargs="?", type=float, help="乙二醇质量分数 (0..1)")
    parser.add_argument("temperature_c", nargs="?", type=float, help="摄氏温度 (°C)")
    parser.add_argument("--model", help="model.json 路径（默认取脚本同目录）")
    parser.add_argument(
        "--allow-extrapolation", action="store_true", help="允许 phase_invalid 工况外推（仍受 -50..125 °C 网格限制）"
    )
    parser.add_argument("--list", action="store_true", help="列出支持的物性与单位")
    parser.add_argument("--json", action="store_true", help="输出 JSON")
    args = parser.parse_args(argv)
    model = load_model(args.model)
    if args.list:
        for name in PROPERTIES:
            print(f"{name:8s} {UNITS[name]}")
        return 0
    if args.property is None or args.mass_fraction is None or args.temperature_c is None:
        parser.error("需要给出物性、质量分数和摄氏温度")
    try:
        value = evaluate_checked(args.property, args.mass_fraction, args.temperature_c, model, args.allow_extrapolation)
    except DomainError as error:
        print(f"域外：{error}", file=sys.stderr)
        return 2
    if args.json:
        print(
            json.dumps(
                {
                    "property": args.property,
                    "mass_fraction": args.mass_fraction,
                    "temperature_c": args.temperature_c,
                    "value": value,
                    "unit": UNITS[args.property],
                },
                ensure_ascii=False,
            )
        )
    else:
        print(f"{value:.12g}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
