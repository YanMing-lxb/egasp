"""用 Inkscape 和 Pillow 从 SVG 重生成透明 PNG 和多尺寸 Windows ICO。"""

from __future__ import annotations

import argparse
import shutil
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from shared.config import ICO_PATH, LOGO_SOURCE  # noqa: E402
from shared.utils import console  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
PNG_PATH = LOGO_SOURCE.with_suffix(".png")
PNG_SIZE = 1024
ICO_SIZES = (16, 32, 48, 64, 128, 256)
ADDIN_LOGO_PATH = ROOT / "addin" / "egasp-logo.bmp"
ADDIN_LOGO_SIZE = 120
ADDIN_LOGO_PADDING = 12
ADDIN_LOGO_BASE = (255, 255, 255)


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


def generate_addin_logo() -> Path:
    """把透明 PNG 合成到白底，输出 24 位 BMP 供 MSForms 窗体加载。"""
    from PIL import Image

    with Image.open(PNG_PATH) as source:
        logo = source.convert("RGBA")
        bounds = logo.getchannel("A").getbbox()
        if bounds is None:
            raise ValueError("图标没有可见像素")
        logo = logo.crop(bounds)
        inner = ADDIN_LOGO_SIZE - ADDIN_LOGO_PADDING * 2
        logo.thumbnail((inner, inner), Image.Resampling.LANCZOS)
        canvas = Image.new("RGB", (ADDIN_LOGO_SIZE, ADDIN_LOGO_SIZE), ADDIN_LOGO_BASE)
        canvas.paste(
            logo,
            ((ADDIN_LOGO_SIZE - logo.width) // 2, (ADDIN_LOGO_SIZE - logo.height) // 2),
            logo,
        )
        ADDIN_LOGO_PATH.parent.mkdir(parents=True, exist_ok=True)
        canvas.save(ADDIN_LOGO_PATH, format="BMP")
    return ADDIN_LOGO_PATH


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--logo-only", action="store_true", help="只从现有 PNG 生成加载项 Logo BMP")
    args = parser.parse_args()
    if args.logo_only:
        try:
            output = generate_addin_logo()
        except (ModuleNotFoundError, OSError, ValueError) as exc:
            console.print(f"Logo 生成失败：{exc}", style="error")
            return 1
        console.print(f"已生成 {output}", style="success")
        return 0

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
