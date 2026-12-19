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
from pathlib import Path

from rich.console import Console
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

# 子进程输出保留的最近行数；错误详情只回显末尾窗口，避免日志过长。
_RECENT_LINES_CAP = 20
_ERROR_DETAIL_LINES = 8


# ======================
# 工具函数
# ======================


def step(message: str) -> None:
    """打印构建流程的步骤标题。"""
    print(f"==> {message}", flush=True)


def ok(message: str) -> None:
    """打印构建流程的完成项。"""
    print(f"✓ {message}", flush=True)


def _tail_detail(recent_lines: list[str]) -> str:
    """回显最近若干行输出并限制总长度。"""
    detail = " | ".join(recent_lines[-_ERROR_DETAIL_LINES:])
    return detail[-1200:] if len(detail) > 1200 else detail


def _kill_process_tree(pid: int) -> None:
    """终止进程及其子进程；Windows 走 taskkill /T，POSIX 杀整个进程组。"""
    try:
        if sys.platform == "win32":
            subprocess.run(
                ["taskkill", "/F", "/T", "/PID", str(pid)],
                capture_output=True,
                timeout=5,
                check=False,
            )
            return
        try:
            os.killpg(os.getpgid(pid), signal.SIGKILL)
        except ProcessLookupError:
            pass
    except (subprocess.SubprocessError, OSError, AttributeError) as exc:
        console.print(f"⚠ 终止进程树失败 (pid={pid}): {exc}", style="warning")


def _stop_process(process: subprocess.Popen[str], wait_seconds: float = 5.0) -> None:
    """兜底终止仍存活的进程树并等待其退出。"""
    if process.poll() is not None:
        return
    _kill_process_tree(process.pid)
    try:
        process.wait(timeout=wait_seconds)
    except subprocess.TimeoutExpired:
        console.print(f"⚠ 终止后进程仍未退出 (pid={process.pid})", style="warning")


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

    recent_lines: list[str] = []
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
            errors="replace",
            cwd=cwd,
            env=env,
            start_new_session=sys.platform != "win32",
        )

        output_queue: queue.Queue[str | None] = queue.Queue()

        def _reader() -> None:
            try:
                if process.stdout is not None:
                    for line in process.stdout:
                        output_queue.put(line)
            except OSError, ValueError:
                pass
            finally:
                output_queue.put(None)

        reader_thread = threading.Thread(target=_reader, daemon=True)
        reader_thread.start()

        deadline = None
        if timeout is not None:
            deadline = time.monotonic() + timeout

        timed_out = False
        try:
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
                        if len(recent_lines) > _RECENT_LINES_CAP:
                            recent_lines.pop(0)

            if timed_out:
                _stop_process(process)
                reader_thread.join(timeout=2)
                console.print(
                    f"✗ {error_msg}: 命令执行超时 / Command timed out after {timeout}s",
                    style="error",
                )
                return False

            try:
                process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                console.print(f"⚠ 等待进程退出超时，已兜底终止 (pid={process.pid})", style="warning")
                _stop_process(process)
            reader_thread.join(timeout=2)

            if process.returncode == 0:
                duration = time.time() - start_time
                if duration > 60:
                    format_duration = f"{duration // 60:.0f}m {duration % 60:.1f}s"
                else:
                    format_duration = f"{duration:.2f}s"
                console.print(f"✓ {success_msg} [time](耗时: {format_duration})[/]", style="success")
                return True

            raise subprocess.CalledProcessError(process.returncode, command, f"退出码: {process.returncode}")
        finally:
            _stop_process(process)
            if process.stdout is not None:
                try:
                    process.stdout.close()
                except OSError:
                    pass
            reader_thread.join(timeout=2)

    except (subprocess.CalledProcessError, OSError) as exc:
        detail = _tail_detail(recent_lines)
        message = f"✗ {error_msg}: {exc}"
        if detail:
            message += f"\n最近输出: {detail}"
        if isinstance(exc, subprocess.CalledProcessError) and os.environ.get("GITHUB_ACTIONS") == "true":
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
