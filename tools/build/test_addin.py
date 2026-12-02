"""Excel/WPS 旁路手动冒烟与安全测试。

注意：这是开发期手动脚本，不属于 pytest 测试套件；直接运行：

    uv run python tools/build/test_addin.py

通过 ``python -m egasp --excel`` 子进程旁路校验命令注入防护与输入校验。
"""

from __future__ import annotations

import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from shared.config import ROOT_DIR  # noqa: E402
from shared.utils import console  # noqa: E402


def _run_excel_bypass(
    concentration_type: str,
    concentration_value: float,
    temperature: float,
    property_name: str,
) -> subprocess.CompletedProcess[str]:
    cmd = [
        sys.executable,
        "-m",
        "egasp",
        "--excel",
        "--single",
        f"--type={concentration_type}",
        f"--value={concentration_value}",
        f"--temp={temperature}",
        f"--prop={property_name}",
        "--quiet",
    ]
    return subprocess.run(
        cmd,
        cwd=ROOT_DIR,
        capture_output=True,
        text=True,
        check=False,
        timeout=10,
    )


class SecurityTester:
    """命令注入与输入校验测试。"""

    def test_command_injection(self) -> None:
        """恶意输入不应被 shell 解释执行。"""
        console.print("[*] 测试命令注入漏洞...")
        cases = [
            ("volume; echo 'injection'", 0.5, 25, "rho"),
            ("volume && echo 'injection'", 0.5, 25, "rho"),
            ("volume || echo 'injection'", 0.5, 25, "rho"),
            ("../../../../etc/passwd", 0.5, 25, "rho"),
            ("volume'\";'echo injection'", 0.5, 25, "rho"),
        ]
        for i, (ctype, value, temp, prop) in enumerate(cases, 1):
            console.print(f"[*] 测试用例 {i}: 尝试注入恶意命令")
            try:
                result = _run_excel_bypass(ctype, value, temp, prop)
                if "injection" in result.stdout or "injection" in result.stderr:
                    console.print(f"[-] 测试用例 {i}: 命令注入漏洞存在！", style="error")
                else:
                    console.print(f"[+] 测试用例 {i}: 命令注入测试通过", style="success")
            except OSError as exc:
                console.print(f"[-] 测试用例 {i}: 测试失败: {exc}", style="error")

    def test_input_validation(self) -> None:
        """非法输入应返回错误信息，不应崩溃。"""
        console.print("[*] 测试输入验证...")
        cases = [
            ("invalid_type", 0.5, 25, "rho"),
            ("volume", 0.05, 25, "rho"),
            ("volume", 0.95, 25, "rho"),
            ("volume", 0.5, -40, "rho"),
            ("volume", 0.5, 130, "rho"),
            ("volume", 0.5, 25, "invalid_property"),
        ]
        for i, (ctype, value, temp, prop) in enumerate(cases, 1):
            console.print(f"[*] 测试用例 {i}: 验证无效输入处理")
            try:
                result = _run_excel_bypass(ctype, value, temp, prop)
                if "ERROR" in result.stdout or "ERROR" in result.stderr:
                    console.print(f"[+] 测试用例 {i}: 输入验证测试通过", style="success")
                else:
                    console.print(f"[-] 测试用例 {i}: 输入验证失败！", style="error")
            except OSError as exc:
                console.print(f"[-] 测试用例 {i}: 测试失败: {exc}", style="error")


class PerformanceTester:
    """旁路计算性能粗测。"""

    def test_calculation_performance(self) -> None:
        console.print("[*] 测试计算性能...")
        test_count = 100
        total_time = 0.0
        cases = [
            ("volume", 0.5, 25, "rho"),
            ("volume", 0.6, 30, "cp"),
            ("volume", 0.7, 35, "k"),
            ("volume", 0.8, 40, "mu"),
        ]
        for i in range(test_count):
            ctype, value, temp, prop = cases[i % len(cases)]
            start = time.time()
            try:
                _run_excel_bypass(ctype, value, temp, prop)
                total_time += time.time() - start
            except OSError as exc:
                console.print(f"[-] 测试失败: {exc}", style="error")

        avg_time = total_time / test_count
        console.print(f"[+] 执行 {test_count} 次计算的平均时间: {avg_time:.4f} 秒", style="success")
        if avg_time < 0.1:
            console.print("[+] 性能优秀: 平均执行时间 < 0.1 秒", style="success")
        elif avg_time < 0.5:
            console.print("[+] 性能良好: 平均执行时间 < 0.5 秒", style="success")
        else:
            console.print("[!] 性能一般: 平均执行时间 > 0.5 秒", style="warning")


def main() -> int:
    console.rule("[bold]EGASP Excel/WPS 旁路冒烟测试[/]")
    SecurityTester().test_command_injection()
    SecurityTester().test_input_validation()
    PerformanceTester().test_calculation_performance()
    return 0


if __name__ == "__main__":
    sys.exit(main())
