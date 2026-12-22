"""跨平台 shell 执行工具：自动判断系统 + 自动选编码 + 永不静默失败。"""
from __future__ import annotations

import ctypes
import os
import platform
import shlex
import shutil
import subprocess
import sys

IS_WINDOWS = sys.platform == "win32"
IS_MACOS   = sys.platform == "darwin"
IS_LINUX   = sys.platform.startswith("linux")


def native_encoding() -> str:
    """子进程原生输出编码：Windows 取系统 OEM 代码页，其他平台 UTF-8。"""
    if IS_WINDOWS:
        return f"cp{ctypes.windll.kernel32.GetOEMCP()}"   # 中文 Windows → cp936
    return "utf-8"


def _decode(raw: bytes) -> str:
    """UTF-8 优先，本地编码兜底，最后 replace 保底——永不抛异常。"""
    if not raw:
        return ""
    for enc in ("utf-8", native_encoding()):
        try:
            return raw.decode(enc)
        except UnicodeDecodeError:
            continue
    return raw.decode(native_encoding(), errors="replace")


def system_info() -> dict:
    return {
        "os": platform.system(),          # Windows / Darwin / Linux
        "release": platform.release(),
        "arch": platform.machine(),
        "encoding": native_encoding(),
        "cwd": os.getcwd(),
    }


# 语义动作 → (Windows cmd 模板, POSIX 模板)
_CMD_MAP: dict[str, tuple[str, str]] = {
    "list":    ("dir",                        "ls -la"),
    "pwd":     ("cd",                         "pwd"),
    "env":     ("set",                        "env"),
    "procs":   ("tasklist",                   "ps aux"),
    "ports":   ("netstat -ano",               "ss -tlnp"),
    "disk":    ("wmic logicaldisk get caption,freespace,size", "df -h"),
    "sysinfo": ("systeminfo",                 "uname -a"),
    "cat":     ("type {0}",                   "cat {0}"),
    "which":   ("where {0}",                  "command -v {0}"),
    "mkdir":   ("mkdir {0}",                  "mkdir -p {0}"),
    "grep":    ("findstr /n {0} {1}",         "grep -rn {0} {1}"),
}


def _quote(arg: str) -> str:
    """cmd 和 sh 的转义规则完全不同，必须分开处理。"""
    if IS_WINDOWS:
        if any(c in arg for c in '&|<>^%!'):
            raise ValueError(f"参数含 cmd 元字符，已拒绝执行：{arg!r}")
        return f'"{arg}"'
    return shlex.quote(arg)


def build_command(action: str, *args: str) -> str:
    if action not in _CMD_MAP:
        raise ValueError(f"未知 action：{action}；可选：{sorted(_CMD_MAP)}")
    tpl = _CMD_MAP[action][0 if IS_WINDOWS else 1]
    return tpl.format(*(_quote(a) for a in args)) if args else tpl


def run_shell_command(command: str, cwd: str | None = None,
                      timeout: int = 60, use_bash: bool = False) -> dict:
    extra = {}
    if not IS_WINDOWS and use_bash:
        bash = shutil.which("bash")
        if bash:
            extra["executable"] = bash        # 默认 /bin/sh，需要 bash 语法时切换

    try:
        p = subprocess.run(command, shell=True, cwd=cwd,
                           capture_output=True, timeout=timeout, **extra)
        return {
            "ok": p.returncode == 0,
            "exit_code": p.returncode,
            "stdout": _decode(p.stdout),
            "stderr": _decode(p.stderr),
            "os": platform.system(),          # ★ 回传给模型，帮它自我纠错
        }
    except subprocess.TimeoutExpired as e:
        return {"ok": False, "exit_code": -1, "os": platform.system(),
                "stdout": _decode(e.stdout or b""), "stderr": f"命令超时（{timeout}s）"}
    except Exception as e:
        return {"ok": False, "exit_code": -1, "os": platform.system(),
                "stdout": "", "stderr": f"{type(e).__name__}: {e}"}


def run_action(action: str, *args: str, **kw) -> dict:
    """按语义执行，屏蔽平台差异：run_action('list') / run_action('cat', 'a.txt')"""
    return run_shell_command(build_command(action, *args), **kw)


if __name__ == "__main__":
    print(system_info())
    r = run_action("list")
    print(r["stdout"] or r["stderr"])