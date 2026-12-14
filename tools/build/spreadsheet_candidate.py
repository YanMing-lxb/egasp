"""验证版本配套，构建表格安装包和 SHA-256。"""

import argparse
import hashlib
import runpy
import shutil
import subprocess
import tomllib
import xml.etree.ElementTree as ET
from pathlib import Path
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[2]
DC_NS = "http://purl.org/dc/elements/1.1/"


def _step(message: str) -> None:
    print(f"==> {message}", flush=True)


def _ok(message: str) -> None:
    print(f"✓ {message}", flush=True)


def validate_bridge_payload(payload: Path) -> None:
    bridge = Path("egasp/spreadsheet_bridge.py")
    bundled = (payload / "packages" / bridge).read_text(encoding="utf-8")
    if bundled != (ROOT / "src" / bridge).read_text(encoding="utf-8"):
        raise ValueError("载荷校验失败：表格桥接代码与仓库源码不一致，请重建桥接 DLL 和私有运行时")


def validate_payload(payload: Path, expected: str) -> None:
    for name in (
        "egasp.exe",
        "egasp_bridge.dll",
        "python315.dll",
        "python315.zip",
        "EGASP-LICENSE.txt",
        "EGASP-Spreadsheet-Help.html",
    ):
        if not (payload / name).is_file():
            raise ValueError(f"载荷校验失败：缺少 {name}")
    version = runpy.run_path(str(payload / "packages/egasp/version.py"))["__version__"]
    if version != expected:
        raise ValueError(f"载荷校验失败：随包 EGASP 版本不符：{version}，预期 {expected}")
    validate_bridge_payload(payload)
    with ZipFile(payload / "EGASP.xlam") as bundle:
        for name in ("xl/vbaProject.bin", "customUI/customUI14.xml", "_rels/.rels"):
            if not bundle.getinfo(name).file_size:
                raise ValueError(f"载荷校验失败：加载项内部缺少有效的 {name}")
        root = ET.fromstring(bundle.read("docProps/core.xml"))
        if root.findtext(f"{{{DC_NS}}}description") != f"EGASP build {expected}":
            raise ValueError("载荷校验失败：加载项版本与仓库版本不一致")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--payload", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    payload = args.payload.resolve(strict=True)
    output = args.output.resolve()
    compiler = shutil.which("ISCC.exe")
    if compiler is None:
        parser.error("未找到 ISCC.exe（Inno Setup 命令行编译器），请先安装 Inno Setup 6.5+ 并加入 PATH。")
    version = runpy.run_path(str(ROOT / "src/egasp/version.py"))["__version__"]
    _step("校验载荷文件与版本配套…")
    validate_payload(payload, version)
    project = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))["project"]
    size = sum(
        path.stat().st_size
        for path in payload.rglob("*")
        if path.is_file()
        and path.suffix != ".pyc"
        and not {"build", "__pycache__"}.intersection(path.relative_to(payload).parts[:-1])
    )
    output.mkdir(parents=True, exist_ok=True)
    _step("调用 Inno Setup 打包 Windows 安装程序…")
    subprocess.run(
        [
            compiler,
            "-q",
            f"-dEGASPVersion={version}",
            f"-dPayload={payload}",
            f"-o{output}",
            f"-dEGASPPublisher={project['authors'][0]['name']}",
            f"-dEGASPHomepage={project['urls']['Homepage']}",
            f"-dEGASPSupportURL={project['urls']['Bug Tracker']}",
            f"-dEGASPPayloadSize={size}",
            str(Path(__file__).with_name("spreadsheet.iss")),
        ],
        check=True,
    )
    installer = output / f"egasp-{version}-windows-x64.exe"
    checksum = installer.with_suffix(".exe.sha256")
    with installer.open("rb") as file:
        digest = hashlib.file_digest(file, "sha256").hexdigest()
    checksum.write_text(f"{digest}  {installer.name}\n", encoding="ascii")
    _ok(f"安装程序：{installer}")
    _ok(f"SHA-256 校验和：{checksum}")


if __name__ == "__main__":
    main()
