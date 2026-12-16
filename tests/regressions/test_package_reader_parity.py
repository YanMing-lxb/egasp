"""数据包内 RuntimeTable 与主包 RuntimeAdapter 的数值一致性回归。"""

from __future__ import annotations

import importlib.util
from pathlib import Path

import numpy as np
import pytest

from egasp.compiled import get_runtime

DATASETS = [("tp5", "egw-tp5"), ("sr1", "egw-sr1")]


def _load_reader(package: Path):
    spec = importlib.util.spec_from_file_location(
        f"runtime_reader_{package.name}", package / "tables/runtime/runtime_reader.py"
    )
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    npz = next((package / "tables/runtime").glob("*runtime.npz"))
    return module.RuntimeTable(npz)


@pytest.mark.parametrize(("dataset", "package_dir"), DATASETS)
def test_reader_and_adapter_agree(dataset: str, package_dir: str) -> None:
    runtime = get_runtime(dataset)
    reader = _load_reader(runtime.package)
    assert runtime.package.name == package_dir
    compared = 0
    for vol in (10.0, 30.0, 50.0, 70.0, 90.0):
        for temp in (-20.0, 25.0, 75.0):
            adapter_values = runtime.at(vol, temp)
            reader_values = reader.sample(vol, temp)
            for name, expected in adapter_values.items():
                actual = reader_values[name]
                if np.isfinite(expected) and np.isfinite(actual):
                    assert actual == pytest.approx(expected, rel=1e-12, abs=1e-12)
                    compared += 1
                else:
                    assert np.isnan(expected) and np.isnan(actual)
    assert compared > 0
