"""Babel 官方四命令工作流：pot (extract) → add-lang (init) → update → mo (compile)。

当前源码尚未接入 ``set_language('domain')`` 调用，扫描不到 domain 时各命令
给出明确提示并退出；工具链先就位，后续接入译文时无需再改脚本。

用法：
    uv run python tools/i18n/babel.py pot
    uv run python tools/i18n/babel.py add-lang
    uv run python tools/i18n/babel.py update
    uv run python tools/i18n/babel.py mo
"""

from __future__ import annotations

import re
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from shared.config import (  # noqa: E402
    BABEL_CFG_PATH,
    POT_DIR,
    PROJECT_NAME,
    SRC_DIR,
    SRC_LOCALE_DIR,
    __version__,
)
from shared.utils import console, run_command  # noqa: E402

BABEL_CFG = """[python: **.py]
encoding = utf-8
keywords = _
add_location = False
width = 120
"""


def _write_babel_cfg() -> None:
    BABEL_CFG_PATH.write_text(BABEL_CFG, encoding="utf-8")
    console.log(f"写入 babel.cfg 成功: {BABEL_CFG_PATH}")


def _get_modules() -> list[tuple[str, list[Path]]]:
    """扫描源码中 ``_ = set_language('domain')`` 调用，返回 domain → 文件列表。"""
    pattern = re.compile(r"_\s*=\s*set_language\(\s*['\"]([^'\"]+)['\"]\s*\)")
    domain_map: dict[str, list[Path]] = {}
    for file in SRC_DIR.rglob("*.py"):
        if "__pycache__" in str(file) or file.suffix.lower() != ".py":
            continue
        content = file.read_text(encoding="utf-8")
        matches = pattern.findall(content)
        if not matches:
            continue
        if len(matches) >= 2:
            console.print(
                f"文件 {file} 出现多个 domain {matches}，取第一个 {matches[0]}",
                style="warning",
            )
        domain = matches[0]
        domain_map.setdefault(domain, []).append(file.resolve())
    return sorted(domain_map.items(), key=lambda item: item[0])


def _generate_pot_files(locale_dir: Path, modules: list[tuple[str, list[Path]]]) -> None:
    _write_babel_cfg()
    for domain, files in modules:
        locale_dir.mkdir(parents=True, exist_ok=True)
        command = [
            "uv",
            "run",
            "pybabel",
            "extract",
            "--mapping-file",
            str(BABEL_CFG_PATH),
            "--output",
            str(locale_dir / f"{domain}.pot"),
            "--project",
            PROJECT_NAME,
            "--version",
            __version__,
            "--no-location",
            "--width=120",
            *[str(f) for f in files],
        ]
        run_command(
            command,
            f"pybabel extract 成功生成 {domain}.pot",
            f"pybabel extract 生成 {domain}.pot 失败",
            process_name="pybabel extract",
        )


def _discover_locales() -> list[str]:
    """返回 locale 目录下存在 LC_MESSAGES 的所有 locale code，跳过 templates。"""
    result: list[str] = []
    if not SRC_LOCALE_DIR.exists():
        return result
    for sub in SRC_LOCALE_DIR.iterdir():
        if not sub.is_dir() or sub.name == "templates":
            continue
        if (sub / "LC_MESSAGES").exists():
            result.append(sub.name)
    return sorted(result)


def _no_domain_exit() -> None:
    console.print(
        "✗ 未扫描到任何 domain（检查 src/egasp 下是否有 set_language('xxx') 调用）",
        style="error",
    )
    sys.exit(1)


def pot() -> None:
    modules = _get_modules()
    if not modules:
        _no_domain_exit()
    _generate_pot_files(POT_DIR, modules)
    console.log(f"POT 模板生成完成：共 {len(modules)} 份，已写入 {POT_DIR}")


def add_lang(locale_code_override: str | None = None) -> None:
    """交互式新增语言；``locale_code_override`` 用于测试（跳过 input）。"""
    modules = _get_modules()
    if not modules:
        _no_domain_exit()

    _generate_pot_files(POT_DIR, modules)

    if locale_code_override is None:
        prompt = "请输入要新增的语言 locale code（如 en_US / ja_JP / fr_FR，回车取消）: "
        try:
            locale_code = input(prompt).strip()
        except EOFError:
            locale_code = ""
    else:
        locale_code = locale_code_override.strip()

    if not locale_code:
        console.log("取消新增语言。")
        return

    if not re.fullmatch(r"[A-Za-z]{2,3}([_-][A-Za-z0-9]{2,8})?", locale_code):
        console.print(
            f"✗ 非法 locale code 格式：{locale_code!r}，只允许 2-3 字母 + 可选 _区域",
            style="error",
        )
        if locale_code_override is not None:
            sys.exit(1)
        return

    po_dir = SRC_LOCALE_DIR / locale_code / "LC_MESSAGES"
    if po_dir.exists() and any(po_dir.glob("*.po")):
        console.print(
            f"✗ 语言 {locale_code} 已存在；如需更新现有翻译请用 `make update`。",
            style="error",
        )
        return

    po_dir.mkdir(parents=True, exist_ok=True)
    init_ok = 0
    for domain, _ in modules:
        pot_file = POT_DIR / f"{domain}.pot"
        if not pot_file.exists():
            console.print(f"✗ 跳过 {locale_code}/{domain}：缺少 POT 模板 {pot_file}", style="error")
            continue
        command = [
            "uv",
            "run",
            "pybabel",
            "init",
            "--input-file",
            str(pot_file),
            "--output-dir",
            str(SRC_LOCALE_DIR),
            "--locale",
            locale_code,
            "--domain",
            domain,
        ]
        run_command(
            command,
            f"pybabel init 成功：{locale_code}/LC_MESSAGES/{domain}.po",
            f"pybabel init 失败：{locale_code}/{domain}",
            process_name="pybabel init",
        )
        init_ok += 1
    console.log(
        f"新增语言 {locale_code} 成功：共生成 {init_ok}/{len(modules)} 份 .po。"
        "请编辑 msgstr，完成后运行 `make update` 合并新 msgid + `make mo` 编译。"
    )


def update() -> None:
    """重新抽取 POT，对所有已存在 locale 执行 pybabel update；缺的 domain 补 init。"""
    modules = _get_modules()
    if not modules:
        _no_domain_exit()

    _generate_pot_files(POT_DIR, modules)
    locales = _discover_locales()
    if not locales:
        console.print(
            "⚠ 当前未发现任何已存在的 locale。请先 `make add-lang`，再执行 update。",
            style="warning",
        )
        return

    processed = 0
    for locale_code in locales:
        po_dir = SRC_LOCALE_DIR / locale_code / "LC_MESSAGES"
        for domain, _ in modules:
            pot_file = POT_DIR / f"{domain}.pot"
            po_file = po_dir / f"{domain}.po"
            if not pot_file.exists():
                console.print(f"✗ 跳过 {locale_code}/{domain}：缺少 POT 模板 {pot_file}", style="error")
                continue
            if po_file.exists():
                command = [
                    "uv",
                    "run",
                    "pybabel",
                    "update",
                    "--input-file",
                    str(pot_file),
                    "--output-dir",
                    str(SRC_LOCALE_DIR),
                    "--locale",
                    locale_code,
                    "--domain",
                    domain,
                    "--previous",
                    "--no-fuzzy-matching",
                ]
                run_command(
                    command,
                    f"pybabel update 成功：{locale_code}/{domain}",
                    f"pybabel update 失败：{locale_code}/{domain}",
                    process_name="pybabel update",
                )
            else:
                command = [
                    "uv",
                    "run",
                    "pybabel",
                    "init",
                    "--input-file",
                    str(pot_file),
                    "--output-dir",
                    str(SRC_LOCALE_DIR),
                    "--locale",
                    locale_code,
                    "--domain",
                    domain,
                ]
                run_command(
                    command,
                    f"pybabel init（缺失 domain 补全）成功：{locale_code}/{domain}",
                    f"pybabel init（缺失 domain 补全）失败：{locale_code}/{domain}",
                    process_name="pybabel init",
                )
            processed += 1

    console.log(
        f"update() 完成：已重新抽取 POT，并对 {len(locales)} 套语言 × {len(modules)} 个 domain，"
        f"共处理 {processed} 份 .po。请人工补充新增空 msgstr，然后运行 `make mo` 编译。"
    )


def mo() -> None:
    """将所有已存在 locale 的 .po 编译为 .mo；缺 .po 只警告跳过。"""
    modules = _get_modules()
    if not modules:
        _no_domain_exit()
    locales = _discover_locales()
    if not locales:
        console.print("⚠ 当前未发现任何已存在的 locale。请先 `make add-lang`，再执行 mo 编译。", style="warning")
        return

    compiled = 0
    skipped = 0
    for locale_code in locales:
        for domain, _ in modules:
            po_file = SRC_LOCALE_DIR / locale_code / "LC_MESSAGES" / f"{domain}.po"
            if not po_file.exists():
                console.print(
                    f"⚠ [跳过 compile] {locale_code}/LC_MESSAGES/{domain}.po 不存在",
                    style="warning",
                )
                skipped += 1
                continue
            command = [
                "uv",
                "run",
                "pybabel",
                "compile",
                "--domain",
                domain,
                "--directory",
                str(SRC_LOCALE_DIR),
                "--locale",
                locale_code,
                "--statistics",
            ]
            run_command(
                command,
                f"pybabel compile 成功：{locale_code}/LC_MESSAGES/{domain}.mo",
                f"pybabel compile 失败：{locale_code}/{domain}",
                process_name="pybabel compile",
            )
            compiled += 1
    console.log(f"mo 编译完成：compile 成功 {compiled} 份，跳过 {skipped} 份缺失 .po。")


def main() -> None:
    targets = {
        "pot": pot,
        "update": update,
        "mo": mo,
        "add-lang": add_lang,
    }

    if len(sys.argv) < 2 or sys.argv[1] not in targets:
        console.log(f"用法: {sys.argv[0]} <目标>")
        console.log("可用目标（pybabel 官方 4 命令）: pot, add-lang, update, mo")
        sys.exit(1)

    target = sys.argv[1]
    try:
        targets[target]()
    except subprocess.CalledProcessError as exc:
        console.log(f"执行命令时出错: {exc}")
        sys.exit(1)


if __name__ == "__main__":
    main()
