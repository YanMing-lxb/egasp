"""内嵌系数模型完整性：解码、元数据契约、数据目录白名单与 LF 行尾。

物性参数库只保留 ``data/_egw_tp5.py`` 与 ``data/_egw_sr1.py`` 两个内嵌模型，
由 ``runtime_adapter`` 统一适配，不保留外部数据包归档或旧离散表路径。
"""

from __future__ import annotations

import math
from pathlib import Path
from types import ModuleType

import pytest

from egasp.data import _egw_sr1, _egw_tp5
from egasp.data.runtime_adapter import SR1Runtime, TP5Runtime

DATA = Path(__file__).resolve().parents[2] / "src" / "egasp" / "data"

CASES = (
    ("egw.tp5", "0.1.16", _egw_tp5, TP5Runtime),
    ("egw.sr1", "0.1.5", _egw_sr1, SR1Runtime),
)
_MODEL_FILES = {"__init__.py", "_egw_sr1.py", "_egw_tp5.py", "runtime_adapter.py"}


def test_data_dir_keeps_only_embedded_models_and_uses_lf() -> None:
    """物性参数库只保留两个内嵌系数模型：无归档目录，data/ 下 Python 文件仅限白名单。"""
    assert not (DATA / "egw-tp5").exists()
    assert not (DATA / "egw-sr1").exists()
    assert {path.name for path in DATA.glob("*.py")} == _MODEL_FILES
    assert not [path for path in DATA.rglob("*.npz")]
    for name in _MODEL_FILES:
        raw = (DATA / name).read_bytes()
        assert b"\r\n" not in raw, name
        assert not raw.startswith(b"\xef\xbb\xbf"), name


@pytest.mark.parametrize(
    ("dataset_id", "version", "module", "runtime_cls"),
    CASES,
    ids=lambda value: value if isinstance(value, str) else None,
)
def test_embedded_model_metadata_contract(
    dataset_id: str,
    version: str,
    module: ModuleType,
    runtime_cls: type,
) -> None:
    """解码缓存稳定、元数据字段齐全，且适配层绑定的就是这两个模型之一。"""
    model = module._load_embedded()  # noqa: SLF001 - 同包内嵌模型入口
    assert model is module._load_embedded()  # noqa: SLF001
    assert model["version"] == version == module._EMBED_VERSION
    assert model["dataset"]["id"] == dataset_id == module._EMBED_DATASET
    assert model["h_reference_c"] == pytest.approx(25.0)
    assert model["s_reference_c"] == pytest.approx(25.0)
    assert set(module.PROPERTY_NAMES) == {"rho", "mu", "cp", "k", "h", "s"}
    assert set(model["properties"]) >= set(module.PROPERTY_NAMES)
    assert "phase_limits" in module.__all__
    assert callable(module.phase_limits)

    surface = model["phase_surface"]
    n_anchors = len(surface["vol_pct"])
    assert n_anchors >= 2
    for key in ("mass_pct", "freezing_c", "boiling_c"):
        assert len(surface[key]) == n_anchors, key
    assert all(
        math.isfinite(left) and math.isfinite(right) and right > left
        for left, right in zip(surface["vol_pct"], surface["vol_pct"][1:], strict=False)
    )

    assert runtime_cls._MODEL_MODULE is module  # noqa: SLF001
    assert version in runtime_cls._LABEL


def test_composition_matches_between_adapter_and_models() -> None:
    """质量↔体积换算的 20 °C 端点密度在 TP5 默认配置与 SR1 元数据之间一致。"""
    sr1_composition = _egw_sr1._load_embedded()["composition"]  # noqa: SLF001
    assert TP5Runtime._DEFAULT_COMPOSITION == pytest.approx(  # noqa: SLF001
        (sr1_composition["rho_w20_c"], sr1_composition["rho_eg20_c"])
    )
