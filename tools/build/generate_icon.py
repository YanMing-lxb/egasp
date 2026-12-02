"""从母版图标重生成多尺寸 Windows ICO。

输入母版：``src/egasp/data/egasp.ico``（``shared.config.LOGO_SOURCE``）；
输出：覆盖写回同一 ``ICO_PATH``，内嵌 16/32/48/64/128/256 六个尺寸的 PNG 帧。

裁剪说明：本期只发 Windows x64，不产出 macOS ICNS 与 Linux PNG；将来若补多平台
目标，再从 PyTeXMK 的 ``generate_icon.py`` 移植对应分支。Pillow 为 dev 依赖；
未安装时打印警告并跳过，不阻断打包。

用法：
    uv run python tools/build/generate_icon.py
"""

from __future__ import annotations

import io
import struct
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from shared.config import ICO_PATH, LOGO_SOURCE, PROJECT_NAME, __version__  # noqa: E402
from shared.utils import console  # noqa: E402

ICO_SIZES = (16, 32, 48, 64, 128, 256)


def _read_png_dimensions(data: bytes) -> tuple[int, int]:
    """从 PNG IHDR 读取宽高（Pillow 缺失时的降级路径用）。"""
    if data[:8] != b"\x89PNG\r\n\x1a\n":
        raise ValueError("母版不是 PNG/ICO 内嵌 PNG 数据")
    width = struct.unpack(">I", data[16:20])[0]
    height = struct.unpack(">I", data[20:24])[0]
    return width, height


def _ico_pack(png_datas: list[tuple[int, bytes]]) -> bytes:
    """把多个 (尺寸, PNG 字节) 打包成单个 ICO 字节流。"""
    num = len(png_datas)
    header_size = 6
    entry_size = 16
    data_offset = header_size + entry_size * num

    header = struct.pack("<HHH", 0, 1, num)
    entries = b""
    image_data = b""
    offset = data_offset

    for size, png_data in png_datas:
        w = 0 if size >= 256 else size
        h = 0 if size >= 256 else size
        entries += struct.pack(
            "<BBBBHHII",
            w,
            h,
            0,
            0,
            1,
            0,
            len(png_data),
            offset,
        )
        image_data += png_data
        offset += len(png_data)

    return header + entries + image_data


def generate_ico() -> Path | None:
    """重生成多尺寸 ICO 并写回 ``ICO_PATH``；无 Pillow 时返回 ``None``。"""
    source_bytes = LOGO_SOURCE.read_bytes()
    try:
        from PIL import Image
    except ImportError:
        console.print("⚠️ 未安装 Pillow，跳过 ICO 重生成（dev 依赖 pillow 可用 `uv sync --locked --dev` 安装）", style="warning")
        return None

    img = Image.open(io.BytesIO(source_bytes)).convert("RGBA")
    png_datas: list[tuple[int, bytes]] = []
    for size in ICO_SIZES:
        resized = img.resize((size, size), Image.LANCZOS)
        buf = io.BytesIO()
        resized.save(buf, format="PNG")
        png_datas.append((size, buf.getvalue()))

    ICO_PATH.write_bytes(_ico_pack(png_datas))
    return ICO_PATH


def main() -> None:
    console.rule(f"[bold]🎨 图标重生成 v{__version__}[/]")
    if not LOGO_SOURCE.exists():
        console.print(f"✗ 母版图标不存在: {LOGO_SOURCE}", style="error")
        sys.exit(1)
    console.print(f"母版: {LOGO_SOURCE}", style="info")

    try:
        result = generate_ico()
    except (OSError, ValueError, AttributeError) as exc:
        console.print(f"✗ ICO 重生成失败: {exc}", style="error")
        sys.exit(1)

    if result is not None:
        size = result.stat().st_size
        console.print(f"✓ 已生成 {result}（{size} 字节，尺寸集 {list(ICO_SIZES)}）", style="success")
        console.print(f"ℹ️ 二进制打包入口: `make build`；图标产物归属 {PROJECT_NAME} 包数据")


if __name__ == "__main__":
    main()
