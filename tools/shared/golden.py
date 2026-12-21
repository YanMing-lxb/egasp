"""构建脚本对运行时金值模块的兼容重导出。"""

from __future__ import annotations

import sys
from pathlib import Path

_SRC = Path(__file__).resolve().parents[2] / "src"
if str(_SRC) not in sys.path:
    sys.path.insert(0, str(_SRC))

from egasp._golden import (  # noqa: E402
    GOLDEN_PROBE_VALUES,
    GOLDEN_VALUES,
    REFERENCE_BOILING_K,
    REFERENCE_FREEZING_C,
    REFERENCE_MASS_FRACTION,
    REFERENCE_TEMPERATURE_C,
    REFERENCE_TEMPERATURE_K,
    REFERENCE_VOLUME_FRACTION,
)

__all__ = [
    "GOLDEN_PROBE_VALUES",
    "GOLDEN_VALUES",
    "REFERENCE_BOILING_K",
    "REFERENCE_FREEZING_C",
    "REFERENCE_MASS_FRACTION",
    "REFERENCE_TEMPERATURE_C",
    "REFERENCE_TEMPERATURE_K",
    "REFERENCE_VOLUME_FRACTION",
]
