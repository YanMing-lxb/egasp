"""为已验收的 EGASP 安装器生成 WinGet 社区仓库清单。"""

import argparse
import base64
import hashlib
import json
import os
import re
import sys
import tomllib
from pathlib import Path
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from manifest import ROOT, digest, installer_name

PACKAGE = "YanMing-lxb.EGASP"
REPOSITORY = "YanMing-lxb/egasp"
MANIFEST_ROOT = "manifests/y/YanMing-lxb/EGASP"
SCHEMA = "1.28.0"


def github(path: str):
    headers = {"Accept": "application/vnd.github+json"}
    if token := os.environ.get("GH_TOKEN"):
        headers["Authorization"] = f"Bearer {token}"
    try:
        with urlopen(Request(f"https://api.github.com/{path}", headers=headers), timeout=30) as response:
            return json.load(response)
    except HTTPError as exc:
        if exc.code == 404:
            return None
        raise


def write_manifests(output: Path, version: str, url: str, sha256: str) -> Path:
    project = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))["project"]
    publisher = json.dumps(project["authors"][0]["name"], ensure_ascii=False)
    target = output / MANIFEST_ROOT / version
    target.mkdir(parents=True, exist_ok=True)
    prefix = f"PackageIdentifier: {PACKAGE}\nPackageVersion: {version}\n"
    for suffix, kind, body in (
        ("", "version", "DefaultLocale: en-US\n"),
        (
            ".installer",
            "installer",
            f"""InstallerType: inno
Scope: user
UpgradeBehavior: install
InstallerSwitches:
  SilentWithProgress: /SP- /VERYSILENT /SUPPRESSMSGBOXES /NORESTART
Installers:
- Architecture: x64
  InstallerUrl: {url}
  InstallerSha256: {sha256.upper()}
  ProductCode: EGASP.Spreadsheet_is1
  AppsAndFeaturesEntries:
  - DisplayName: EGASP
    Publisher: {publisher}
    DisplayVersion: {version}
    ProductCode: EGASP.Spreadsheet_is1
""",
        ),
        (
            ".locale.en-US",
            "defaultLocale",
            f"""PackageLocale: en-US
Publisher: {publisher}
PublisherUrl: {project["urls"]["Homepage"]}
PublisherSupportUrl: {project["urls"]["Bug Tracker"]}
PackageName: EGASP
PackageUrl: {project["urls"]["Homepage"]}
License: {project["license"]}
LicenseUrl: https://github.com/{REPOSITORY}/blob/v{version}/LICENSE
ShortDescription: Ethylene glycol aqueous solution properties for Excel, WPS Spreadsheet, and the command line.
Description: |-
  Query density, specific heat, enthalpy, thermal conductivity, dynamic viscosity, freezing point, and boiling point.
  The EGASP worksheet function accepts mass or volume fractions and supports Celsius and Kelvin.
  The installer includes an offline bilingual spreadsheet guide and a command-line tool with table and JSON output.
  The add-in requires x64 Excel or x64 WPS Spreadsheet with VBA support.
Moniker: egasp
Tags:
- ethylene-glycol
- thermophysical-properties
- excel
- wps
ReleaseNotesUrl: https://github.com/{REPOSITORY}/releases/tag/v{version}
InstallationNotes: |-
  Open a new terminal and run egasp --version. You can also launch EGASP from the Start menu.
  Restart Excel or WPS Spreadsheet, then open the EGASP tab for worksheet help. The add-in requires x64 Excel or x64 WPS Spreadsheet with VBA support. Setup skips 32-bit editions.
  Search the Start menu for EGASP - Setup Guide. See %LOCALAPPDATA%\\EGASP\\Logs for which spreadsheet applications were configured or skipped.
""",
        ),
        (
            ".locale.zh-CN",
            "locale",
            """PackageLocale: zh-CN
ShortDescription: 适用于 Excel、WPS 表格和命令行的乙二醇水溶液物性查询工具
Description: |-
  查询乙二醇水溶液的密度、比热容、焓、导热系数、动力黏度、冰点和沸点。
  EGASP 工作表函数接受质量分数或体积分数，支持摄氏度和开尔文。
  安装包带有离线双语表格帮助，以及支持表格和 JSON 输出的命令行工具。
  加载项需要 x64 Excel 或支持 VBA 的 x64 WPS 表格。
Tags:
- 乙二醇
- 物性查询
- excel
- wps
InstallationNotes: |-
  打开新终端，运行 egasp --version。也可以从开始菜单打开 EGASP。
  重启 Excel 或 WPS 表格，在 EGASP 选项卡打开表格帮助。加载项仅支持 x64 Excel 或支持 VBA 的 x64 WPS 表格，安装时会跳过 32 位版本。
  在开始菜单搜索 EGASP - Setup Guide 查看安装指南。已配置或跳过的表格软件可在 %LOCALAPPDATA%\\EGASP\\Logs 中查看。
""",
        ),
    ):
        schema = f"https://aka.ms/winget-manifest.{kind}.{SCHEMA}.schema.json"
        (target / f"{PACKAGE}{suffix}.yaml").write_text(
            f"# yaml-language-server: $schema={schema}\n\n{prefix}{body}ManifestType: {kind}\nManifestVersion: {SCHEMA}\n",
            encoding="utf-8",
            newline="\n",
        )
    return target


def require_matching_installer(source: str, url: str, sha256: str) -> None:
    expected = {"InstallerUrl": url, "InstallerSha256": sha256.upper()}
    for key, value in expected.items():
        matches = re.findall(rf"^\s*{key}:\s*([^\r\n]+)", source, re.MULTILINE)
        found = [entry.strip().strip("'\"") for entry in matches]
        if key == "InstallerSha256":
            found = [entry.upper() for entry in found]
        if found != [value]:
            raise ValueError("WinGet 已有同版本清单，但安装器 URL 或 SHA-256 与本次发布不符")


def pending_update(version: str, url: str, sha256: str) -> bool:
    repo = "repos/microsoft/winget-pkgs"
    path = f"{MANIFEST_ROOT}/{version}/{PACKAGE}.installer.yaml"
    if existing := github(f"{repo}/contents/{path}"):
        require_matching_installer(base64.b64decode(existing["content"]).decode("utf-8-sig"), url, sha256)
        print(f"WinGet {PACKAGE} {version} 已入库。")
        return False
    if github(f"{repo}/contents/{MANIFEST_ROOT}") is None:
        raise ValueError("WinGet 首版尚未入库，请按发布文档人工提交并在合并后启用自动更新")
    title = f"Update {PACKAGE} to {version}"
    query = urlencode({"q": f'repo:microsoft/winget-pkgs is:pr is:open in:title "{title}"'})
    for item in github(f"search/issues?{query}")["items"]:
        if item["title"] != title:
            continue
        entries = github(f"{repo}/pulls/{item['number']}/files")
        installer = next((entry for entry in entries if entry["filename"] == path), None)
        if installer is None:
            raise ValueError(f"WinGet PR {item['html_url']} 缺少预期的安装器清单")
        added = "\n".join(line[1:] for line in installer.get("patch", "").splitlines() if line.startswith("+"))
        require_matching_installer(added, url, sha256)
        print(f"WinGet 已有待审核 PR：{item['html_url']}")
        return False
    return True


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("tag")
    parser.add_argument("output", type=Path)
    parser.add_argument("--sha256", required=True)
    parser.add_argument("--installer", type=Path, help="使用本地安装器为对应 tag 生成待审清单")
    parser.add_argument("--check-upstream", action="store_true")
    args = parser.parse_args()
    if not re.fullmatch(r"v\d+\.\d+\.\d+", args.tag) or not re.fullmatch(r"[a-fA-F0-9]{64}", args.sha256):
        parser.error("需要 v<主版本>.<次版本>.<修订版本> 和 64 位十六进制 SHA-256")
    if args.installer and args.check_upstream:
        parser.error("检查上游时必须下载公开安装器")
    version = args.tag[1:]
    url = f"https://github.com/{REPOSITORY}/releases/download/{args.tag}/{installer_name(version)}"
    try:
        if args.installer:
            actual = digest(args.installer)
        else:
            with urlopen(url, timeout=60) as response:
                actual = hashlib.file_digest(response, "sha256").hexdigest()
        if actual != args.sha256.lower():
            raise ValueError("安装器 SHA-256 与已验收版本不一致")
        target = write_manifests(args.output, version, url, actual)
        print(target)
        if args.check_upstream and pending_update(version, url, actual):
            if output := os.environ.get("GITHUB_OUTPUT"):
                with Path(output).open("a", encoding="utf-8") as stream:
                    stream.write("pending=true\n")
    except (OSError, ValueError) as exc:
        print(exc, file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
