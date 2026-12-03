"""用 Inkscape 和 Pillow 从 SVG 重生成透明 PNG 和多尺寸 Windows ICO。"""

from __future__ import annotations

import shutil
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from shared.config import ICO_PATH, LOGO_SOURCE  # noqa: E402
from shared.utils import console  # noqa: E402

PNG_PATH = LOGO_SOURCE.with_suffix(".png")
PNG_SIZE = 1024
ICO_SIZES = (16, 32, 48, 64, 128, 256)


def generate_icons(inkscape: str) -> tuple[Path, Path]:
    """先完成 PNG 和 ICO 转换，再更新项目里的两份产物。"""
    from PIL import Image

    with TemporaryDirectory(prefix="egasp-icon-") as directory:
        png = Path(directory) / PNG_PATH.name
        ico = Path(directory) / ICO_PATH.name
        subprocess.run(
            [
                inkscape,
                str(LOGO_SOURCE),
                "--export-area-page",
                "--export-background-opacity=0",
                f"--export-width={PNG_SIZE}",
                f"--export-filename={png}",
            ],
            check=True,
        )

        with Image.open(png) as image:
            image.convert("RGBA").save(ico, sizes=[(size, size) for size in ICO_SIZES])

        shutil.copyfile(png, PNG_PATH)
        shutil.copyfile(ico, ICO_PATH)

    return PNG_PATH, ICO_PATH


def main() -> int:
    inkscape = shutil.which("inkscape")
    if inkscape is None:
        console.print("找不到 Inkscape 命令，请检查 PATH。", style="error")
        return 1

    try:
        outputs = generate_icons(inkscape)
    except ModuleNotFoundError as exc:
        if exc.name != "PIL":
            raise
        console.print("缺少 Pillow，请用 uv sync --locked --dev 准备开发依赖。", style="error")
        return 1
    except (OSError, ValueError, subprocess.CalledProcessError) as exc:
        console.print(f"图标生成失败：{exc}", style="error")
        return 1

    for output in outputs:
        console.print(f"已生成 {output}", style="success")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
