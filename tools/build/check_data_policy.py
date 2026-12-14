#!/usr/bin/env python3
"""检查 EGASP 数据包的分发口径；公开构建遇到 private_use_only 时拒绝。"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

DATA = Path(__file__).resolve().parents[2] / "src" / "egasp" / "data"
PACKAGES = ("egw-tp5", "egw-sr1")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--public",
        action="store_true",
        help="公开构建模式：只要存在 private_use_only 数据包就返回 1",
    )
    args = parser.parse_args(argv)

    private = []
    for name in PACKAGES:
        path = DATA / name / "manifest.json"
        if not path.exists():
            print(f"未找到 {path}", file=sys.stderr)
            return 2
        manifest = json.loads(path.read_text(encoding="utf-8"))
        distribution = manifest.get("distribution", "unknown")
        print(f"{name}: version={manifest.get('version')} distribution={distribution}")
        if distribution == "private_use_only":
            private.append(name)

    if args.public and private:
        print(
            "公开构建被拒绝：以下数据包标记为 private_use_only，"
            f"请先取得再分发授权或从公开分发包中移除：{', '.join(private)}",
            file=sys.stderr,
        )
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
