"""egasp 0.3.5 公共 API 可重复基准与精度验收脚本。

运行：
    uv run --locked python tools/benchmark_api.py
    uv run --locked python tools/benchmark_api.py --old-src <上一版 src 目录> --json

``--old-src`` 指向旧实现包所在的 ``src`` 目录（例如用 ``git archive HEAD`` 导出），
脚本会在隔离子进程中用旧 API 生成全网格参考，再与新 API 对比物性与反解精度。
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from typing import Any

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from egasp import PROPERTY_NAMES, Mixture  # noqa: E402

CASES: dict[str, tuple[float, ...]] = {
    "tp5": (0.0, 0.0445, 0.25, 0.5, 0.75, 0.9, 1.0),
    "sr1": (0.1, 0.3, 0.5, 0.7, 0.9),
}
NAMES_FIVE = ("rho", "cp", "k", "mu", "h")
TARGETS = {
    "scalar_props_us": 6.0,
    "array_props_n24_us": 30.0,
    "array_props_n496_us": 45.0,
    "scalar_inverse_us": 4.5,
    "array_inverse_n24_us": 40.0,
    "array_n1_ratio": 1.5,
}


def _measure(fn: Any, *, loops: int = 4000, repeat: int = 5, warmup: int = 400) -> float:
    for _ in range(warmup):
        fn()
    best = float("inf")
    for _ in range(repeat):
        start = time.perf_counter_ns()
        for _ in range(loops):
            fn()
        elapsed = (time.perf_counter_ns() - start) / loops / 1000.0
        best = min(best, elapsed)
    return best


def run_benchmarks() -> dict[str, Any]:
    mix = Mixture(0.5)
    temps24 = np.linspace(-20.0, 90.0, 24)
    temps496 = np.linspace(-20.0, 90.0, 496)
    h24 = mix.property("h", temps24)
    h1 = np.array([mix.property("h", 25.0)])
    h_scalar = mix.property("h", 25.0)
    metrics = {
        "mixture_construct_us": _measure(lambda: Mixture(0.5), loops=5000),
        "scalar_props_us": _measure(lambda: mix.properties(25.0, names=NAMES_FIVE)),
        "array_props_n24_us": _measure(lambda: mix.properties(temps24, names=NAMES_FIVE)),
        "array_props_n496_us": _measure(lambda: mix.properties(temps496, names=NAMES_FIVE), loops=1000),
        "scalar_inverse_us": _measure(lambda: mix.temperature(h=h_scalar)),
        "array_inverse_n24_us": _measure(lambda: mix.temperature(h=h24)),
        "array_n1_us": _measure(lambda: mix.temperature(h=h1)),
    }
    metrics["array_n1_ratio"] = metrics["array_n1_us"] / metrics["scalar_inverse_us"]
    metrics["targets_ok"] = all(metrics[key] <= limit for key, limit in TARGETS.items())
    return metrics


def run_accuracy_checks() -> dict[str, Any]:
    max_abs = {name: 0.0 for name in PROPERTY_NAMES}
    max_domain_rel = {name: 0.0 for name in PROPERTY_NAMES}
    max_temp_err = {"h": 0.0, "s": 0.0}
    max_residual_t = {"h": 0.0, "s": 0.0}
    for dataset, volumes in CASES.items():
        for volume in volumes:
            mix = Mixture(volume, dataset=dataset)
            lo, hi = mix.valid_range
            grid = np.linspace(lo + 1e-6, hi - 1e-6, 401)
            array_rows = mix.properties(grid)
            for row_index, name in enumerate(PROPERTY_NAMES):
                ref = array_rows[row_index]
                scalar_rows = np.array([mix.property(name, float(temp)) for temp in grid])
                diff = np.abs(scalar_rows - ref)
                scale = max(1.0, float(np.max(np.abs(ref))))
                max_abs[name] = max(max_abs[name], float(np.max(diff)))
                max_domain_rel[name] = max(max_domain_rel[name], float(np.max(diff) / scale))
            for coord in ("h", "s"):
                values = array_rows[PROPERTY_NAMES.index(coord)]
                solved = mix.temperature(**{coord: values})
                max_temp_err[coord] = max(max_temp_err[coord], float(np.max(np.abs(solved - grid))))
                back = mix.property(coord, solved)
                cp = mix.property("cp", solved)
                max_residual_t[coord] = max(max_residual_t[coord], float(np.max(np.abs(back - values) / cp)))
    overall_domain_rel = max(max_domain_rel.values())
    overall_temp_err = max(max_temp_err.values())
    overall_residual = max(max_residual_t.values())
    return {
        "property_max_abs": max_abs,
        "property_max_domain_rel": max_domain_rel,
        "property_max_domain_rel_overall": overall_domain_rel,
        "property_ok": overall_domain_rel <= 1e-12,
        "inversion_max_temp_error": max_temp_err,
        "inversion_max_temp_error_overall": overall_temp_err,
        "inversion_ok": overall_temp_err <= 1e-9,
        "newton_max_residual_t": max_residual_t,
        "newton_max_residual_t_overall": overall_residual,
        "newton_ok": overall_residual <= 1e-11,
    }


_OLD_SNIPPET = r"""
import json, sys
import numpy as np
old_src, out_path = sys.argv[1], sys.argv[2]
sys.path.insert(0, old_src)
from egasp import Mixture
cases = json.loads(sys.argv[3])
out = {}
for index, (dataset, volume) in enumerate(cases):
    mix = Mixture(volume, dataset=dataset)
    lo, hi = mix.valid_range
    grid = np.linspace(lo + 1e-6, hi - 1e-6, 401)
    rows = mix.evaluate(grid)
    out[f"grid_{index}"] = grid
    out[f"rows_{index}"] = rows
    out[f"th_{index}"] = mix.temperature(h=rows[2])
    out[f"ts_{index}"] = mix.temperature(s=rows[5])
np.savez(out_path, **out)
"""


def compare_with_old(old_src: Path) -> dict[str, Any]:
    """在隔离子进程中按旧 API 生成参考，比较六物性与反解。"""
    cases = [(dataset, volume) for dataset, volumes in CASES.items() for volume in volumes]
    with tempfile.TemporaryDirectory() as tmp:
        reference_path = Path(tmp) / "old_reference.npz"
        result = subprocess.run(
            [
                sys.executable,
                "-c",
                _OLD_SNIPPET,
                str(old_src),
                str(reference_path),
                json.dumps(cases),
            ],
            capture_output=True,
            text=True,
        )
        if result.returncode != 0:
            raise RuntimeError(f"旧实现子进程失败: {result.stderr}")
        with np.load(reference_path) as reference:
            property_domain_rel = {name: 0.0 for name in PROPERTY_NAMES}
            inversion_temp_err = {"h": 0.0, "s": 0.0}
            for index, (dataset, volume) in enumerate(cases):
                mix = Mixture(volume, dataset=dataset)
                grid = reference[f"grid_{index}"]
                old_rows = reference[f"rows_{index}"]
                old_by_name = {
                    "rho": old_rows[0],
                    "cp": old_rows[1],
                    "h": old_rows[2],
                    "k": old_rows[3],
                    "mu": old_rows[4],
                    "s": old_rows[5],
                }
                new_rows = mix.properties(grid)
                for row_index, name in enumerate(PROPERTY_NAMES):
                    diff = np.abs(new_rows[row_index] - old_by_name[name])
                    scale = max(1.0, float(np.max(np.abs(old_by_name[name]))))
                    property_domain_rel[name] = max(property_domain_rel[name], float(diff.max() / scale))
                for coord, key in (("h", "th"), ("s", "ts")):
                    old_t = reference[f"{key}_{index}"]
                    new_t = mix.temperature(**{coord: old_by_name[coord]})
                    inversion_temp_err[coord] = max(inversion_temp_err[coord], float(np.max(np.abs(new_t - old_t))))
    overall_rel = max(property_domain_rel.values())
    overall_err = max(inversion_temp_err.values())
    return {
        "old_property_max_domain_rel": property_domain_rel,
        "old_property_max_domain_rel_overall": overall_rel,
        "old_property_ok": overall_rel <= 1e-12,
        "old_inversion_max_temp_error": inversion_temp_err,
        "old_inversion_max_temp_error_overall": overall_err,
        "old_inversion_ok": overall_err <= 1e-9,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--old-src", type=Path, help="旧实现 src 目录（用于全网格与反解对照）")
    parser.add_argument("--json", action="store_true", help="只输出 JSON")
    args = parser.parse_args(argv)

    report: dict[str, Any] = {
        "python": sys.version.split()[0],
        "numpy": np.__version__,
        "benchmarks": run_benchmarks(),
        "accuracy": run_accuracy_checks(),
    }
    if args.old_src is not None:
        report["old_comparison"] = compare_with_old(args.old_src)
    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=2, sort_keys=True))
    else:
        print(f"Python {report['python']} / numpy {report['numpy']}")
        print("性能目标（最佳重复均值，µs）：")
        for key in (
            "mixture_construct_us",
            "scalar_props_us",
            "array_props_n24_us",
            "array_props_n496_us",
            "scalar_inverse_us",
            "array_inverse_n24_us",
            "array_n1_us",
        ):
            limit = TARGETS.get(key)
            suffix = f" <= {limit:g}" if limit is not None else ""
            print(f"  {key:26s} {report['benchmarks'][key]:8.3f}{suffix}")
        print(f"  {'array_n1_ratio':26s} {report['benchmarks']['array_n1_ratio']:8.3f} <= 1.5")
        print(
            "精度：新 API 标量/数组全网格最大值域相对差 "
            f"{report['accuracy']['property_max_domain_rel_overall']:.3e} <= 1e-12；"
            f"反解最大温度误差 {report['accuracy']['inversion_max_temp_error_overall']:.3e} K <= 1e-9；"
            f"Newton 温度等效残差 {report['accuracy']['newton_max_residual_t_overall']:.3e} K <= 1e-11"
        )
        if "old_comparison" in report:
            old = report["old_comparison"]
            print(
                "旧实现对照：六物性最大值域相对差 "
                f"{old['old_property_max_domain_rel_overall']:.3e} <= 1e-12；"
                f"反解最大温度误差 {old['old_inversion_max_temp_error_overall']:.3e} K <= 1e-9"
            )
    passed = (
        report["benchmarks"]["targets_ok"]
        and report["accuracy"]["property_ok"]
        and report["accuracy"]["inversion_ok"]
        and report["accuracy"]["newton_ok"]
    )
    if "old_comparison" in report:
        passed = passed and report["old_comparison"]["old_property_ok"] and report["old_comparison"]["old_inversion_ok"]
    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
