"""tools 通用工具：Rich 主题控制台、性能跟踪、子进程命令执行、目录清理。"""

from __future__ import annotations

import os
import queue
import shutil
import signal
import subprocess
import sys
import threading
import time
from collections.abc import Callable
from pathlib import Path
from typing import Any

from rich.console import Console
from rich.table import Table
from rich.theme import Theme

if sys.stdout.encoding != "UTF-8":
    sys.stdout.reconfigure(encoding="utf-8")

# -----------------------------------------------------------------------
# 主题与样式配置
# -----------------------------------------------------------------------
custom_theme = Theme(
    {
        "success": "bold green",
        "warning": "bold yellow",
        "error": "bold red",
        "info": "bold blue",
        "status": "bold cyan",
        "time": "bold magenta",
    }
)
console = Console(theme=custom_theme)


# -----------------------------------------------------------------------
# 性能统计模块
# -----------------------------------------------------------------------
class PerformanceTracker:
    """记录多个步骤的执行时间，并生成可视化性能报告。"""

    def __init__(self) -> None:
        self.records: list[dict[str, Any]] = []

    def add_record(self, performance_data: dict[str, Any]) -> None:
        """添加一条性能记录（name / duration / status）。"""
        self.records.append(
            {
                "name": performance_data.get("name"),
                "duration": performance_data.get("duration"),
                "status": performance_data.get("status"),
            }
        )

    def execute_with_timing(self, func: Callable[[], Any], step_name: str) -> tuple[Any, dict[str, Any]]:
        """执行函数并记录耗时与状态；异常被捕获为失败状态，不中断报告。"""
        start_time = time.time()
        try:
            result = func()
            duration = time.time() - start_time
            status = "成功" if result else "失败"
            return result, {"name": step_name, "duration": duration, "status": status}
        except Exception as exc:  # noqa: BLE001 - 步骤级兜底，避免单步失败拖垮报告
            duration = time.time() - start_time
            console.print(f"❌ [{step_name}] 执行异常 - 耗时: {duration}, 错误: {exc!s}")
            return False, {"name": step_name, "duration": duration, "status": "异常"}

    def generate_report(self) -> None:
        """在控制台输出步骤耗时表格与总耗时。"""
        table = Table(title="性能报告")
        table.add_column("步骤", justify="left", style="cyan")
        table.add_column("耗时(秒)", justify="right", style="magenta")
        table.add_column("状态", justify="center")

        total_time = sum(record["duration"] for record in self.records)

        for record in self.records:
            status = record["status"]
            color = "green" if status == "成功" else "red" if status == "失败" else "yellow"
            table.add_row(
                record["name"],
                f"{record['duration']:.2f}s",
                f"[{color}]{status}[/]",
            )

        table.add_row("总耗时", f"{total_time:.2f}s", "")
        console.print(table)


# ======================
# 工具函数
# ======================


def _kill_process_tree(pid: int) -> None:
    """终止进程及其子进程；Windows 走 taskkill，POSIX 退化为标准库 SIGKILL。"""
    try:
        if sys.platform == "win32":
            subprocess.run(
                ["taskkill", "/F", "/T", "/PID", str(pid)],
                capture_output=True,
                timeout=5,
                check=False,
            )
        else:
            try:
                os.kill(pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
    except (subprocess.SubprocessError, OSError, AttributeError) as exc:
        console.print(f"⚠ 终止进程树失败 (pid={pid}): {exc}", style="warning")


def run_command(
    command: list[str],
    success_msg: str,
    error_msg: str,
    process_name: str = "执行命令",
    encoding: str = "utf-8",
    timeout: int | None = None,
    cwd: str | None = None,
    env_extra: dict[str, str] | None = None,
) -> bool:
    """运行子进程命令并提供友好的控制台输出与状态提示。

    Parameters
    ----------
    command:
        以列表形式提供的命令与参数。
    success_msg / error_msg:
        成功 / 失败时展示的消息。
    process_name:
        状态栏操作名称。
    timeout:
        超时秒数；到期后按进程树终止。``None`` 表示不设超时。
    cwd:
        子进程工作目录。
    env_extra:
        合并到当前环境变量表的额外变量。

    Returns
    -------
    bool
        命令是否以退出码 0 完成；非零退出码返回 ``False`` 并打印错误。
    """
    env = None
    if env_extra is not None:
        env = os.environ.copy()
        env.update(env_extra)

    try:
        console.print(f"[dim]执行命令: {' '.join(command)}[/]")
        start_time = time.time()

        process = subprocess.Popen(
            command,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            bufsize=1,
            encoding=encoding,
            errors="ignore",
            cwd=cwd,
            env=env,
        )

        output_queue: queue.Queue[str | None] = queue.Queue()

        def _reader() -> None:
            try:
                for line in process.stdout:
                    output_queue.put(line)
            finally:
                output_queue.put(None)

        reader_thread = threading.Thread(target=_reader, daemon=True)
        reader_thread.start()

        deadline = None
        if timeout is not None:
            deadline = time.monotonic() + timeout

        recent_lines: list[str] = []
        timed_out = False
        with console.status(f"[status]正在{process_name}..."):
            while True:
                remaining = None
                if deadline is not None:
                    remaining = deadline - time.monotonic()
                    if remaining <= 0:
                        timed_out = True
                        break
                try:
                    line = output_queue.get(timeout=0.1 if remaining is None else min(0.1, remaining))
                except queue.Empty:
                    if process.poll() is not None and output_queue.empty():
                        break
                    continue
                if line is None:
                    break
                if line:
                    console.print(f"[dim]{line.strip()}[/]")
                    recent_lines.append(line.strip())
                    if len(recent_lines) > 20:
                        recent_lines.pop(0)

        if timed_out:
            _kill_process_tree(process.pid)
            try:
                process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                pass
            reader_thread.join(timeout=2)
            console.print(
                f"✗ {error_msg}: 命令执行超时 / Command timed out after {timeout}s",
                style="error",
            )
            return False

        reader_thread.join(timeout=2)
        try:
            process.wait(timeout=5)
        except subprocess.TimeoutExpired:
            pass

        if process.returncode == 0:
            duration = time.time() - start_time
            if duration > 60:
                format_duration = f"{duration // 60:.0f}m {duration % 60:.1f}s"
            else:
                format_duration = f"{duration:.2f}s"
            console.print(
                f"✓ {success_msg} [time](耗时: {format_duration})[/]", style="success"
            )
            return True

        raise subprocess.CalledProcessError(
            process.returncode, command, f"退出码: {process.returncode}"
        )

    except subprocess.CalledProcessError as exc:
        detail = " | ".join(recent_lines[-8:])
        if len(detail) > 1200:
            detail = detail[-1200:]
        message = f"✗ {error_msg}: {exc}"
        if detail:
            message += f"\n最近输出: {detail}"
        if os.environ.get("GITHUB_ACTIONS") == "true":
            console.print(
                f"::error::{error_msg}: exit={exc.returncode}; {detail or '<no output>'}",
                markup=False,
            )
        console.print(message, style="error", markup=False)
        return False


def delete_folder(folder_path: str | Path) -> bool:
    """删除指定文件夹及其所有内容；不存在视为已删除。"""
    path = Path(folder_path)
    if not path.exists():
        print(f"⚠️ 文件夹不存在：{path}")
        return True
    try:
        shutil.rmtree(path)
        print(f"✓ 已删除文件夹：{path}")
        return True
    except OSError as exc:
        print(f"✗ 删除失败：{exc}")
        return False
