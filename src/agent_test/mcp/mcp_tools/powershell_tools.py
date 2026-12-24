import os
import subprocess
import sys
import tempfile
import time
import ctypes
from ctypes import wintypes
from typing import Annotated

import pyautogui
import pyperclip
from pydantic import Field

import psutil

from mcp.server.fastmcp import FastMCP

mcp = FastMCP(log_level="WARNING")

# 记录 open_powershell 打开的目标窗口进程，供 get_powershell_text 定位
_PID_FILE = os.path.join(tempfile.gettempdir(), "agent_test_powershell_window.pid")


def _save_pid(pid: int):
    with open(_PID_FILE, "w", encoding="utf-8") as f:
        f.write(str(pid))


def _get_tracked_pid() -> int | None:
    try:
        with open(_PID_FILE, encoding="utf-8") as f:
            pid = int(f.read().strip())
        if 'powershell' in (psutil.Process(pid).name() or '').lower():
            return pid
    except Exception:
        pass
    return None

def get_powershell_processes():
    """获取所有 PowerShell 进程"""
    processes = []
    for proc in psutil.process_iter(['pid', 'name', 'cmdline']):
        try:
            if proc.info['name'] and 'powershell' in proc.info['name'].lower():
                processes.append({
                    'pid': proc.info['pid'],
                    'name': proc.info['name'],
                    'cmdline': proc.info['cmdline']
                })
        except (psutil.NoSuchProcess, psutil.AccessDenied):
            pass
    return processes


@mcp.tool(name="close_powershell", description="关闭所有 PowerShell 进程")
def close_all_powershell() -> str:
    """关闭所有 PowerShell 进程"""
    try:
        processes = get_powershell_processes()
        if not processes:
            return "没有找到需要关闭的 PowerShell 进程"

        closed_count = 0
        for proc_info in processes:
            try:
                proc = psutil.Process(proc_info['pid'])
                proc.terminate()
                closed_count += 1
            except (psutil.NoSuchProcess, psutil.AccessDenied):
                pass

        if os.path.exists(_PID_FILE):
            os.remove(_PID_FILE)

        return f"已成功关闭 {closed_count} 个 PowerShell 进程"
    except Exception as e:
        return f"关闭 PowerShell 进程失败: {str(e)}"

@mcp.tool(name="open_powershell", description="打开新的 PowerShell 窗口")
def open_new_powershell(working_directory:
    Annotated[str, Field(description="可选的工作目录，为空则使用当前目录", examples=["C:\\Users"])] = "") -> str:
    """打开新的 PowerShell 窗口"""
    try:
        # MCP stdio 会话结束时客户端会杀掉整棵进程树（Job Object），
        # Start-Process 的子进程会被连带杀掉，所以用 WMI 创建脱离进程树的独立进程
        wd = working_directory if (working_directory and os.path.exists(working_directory)) else os.getcwd()
        wd = wd.replace("'", "''")
        arguments = f"@{{ CommandLine = 'powershell.exe'; CurrentDirectory = '{wd}' }}"

        command = (
            f"$r = Invoke-CimMethod -ClassName Win32_Process -MethodName Create -Arguments {arguments}; "
            "Write-Output ($r.ReturnValue.ToString() + ' ' + $r.ProcessId.ToString())"
        )

        stdout, stderr, returncode = run_powershell_command(command)

        parts = stdout.split()
        if returncode != 0 or len(parts) != 2 or parts[0] != "0":
            return f"打开 PowerShell 失败: {stderr or stdout}"

        _save_pid(int(parts[1]))

        time.sleep(2)  # 等待窗口打开
        processes = get_powershell_processes()
        return f"PowerShell 已打开（PID: {parts[1]}），当前运行进程数: {len(processes)}"
    except Exception as e:
        return f"打开 PowerShell 失败: {str(e)}"

def run_powershell_command(command: str, capture_output: bool = True):
    """执行 PowerShell 命令"""
    try:
        # 使用 PowerShell 执行命令
        cmd = ["powershell", "-Command", command]
        if capture_output:
            result = subprocess.run(cmd, capture_output=True, text=True, shell=True)
            return result.stdout.strip(), result.stderr.strip(), result.returncode
        else:
            result = subprocess.run(cmd, shell=True)
            return "", "", result.returncode
    except Exception as e:
        return "", str(e), 1


def _find_powershell_window():
    """查找 PowerShell 窗口，找不到返回 None"""
    windows = pyautogui.getWindowsWithTitle('Windows PowerShell')
    if not windows:
        windows = pyautogui.getWindowsWithTitle('PowerShell')
    return windows[0] if windows else None


def activate_powershell_window():
    """激活 PowerShell 窗口"""
    try:
        # 设置 pyautogui 的安全设置
        pyautogui.FAILSAFE = True
        pyautogui.PAUSE = 0.1

        window = _find_powershell_window()
        if window:
            # 激活找到的 PowerShell 窗口
            window.activate()
            time.sleep(0.5)  # 等待窗口激活
            return True
        else:
            # 如果没找到窗口，尝试通过快捷键
            pyautogui.hotkey('alt', 'tab')
            time.sleep(0.5)
            return False
    except Exception as e:
        print(f"激活 PowerShell 窗口失败: {e}", file=sys.stderr)
        return False

@mcp.tool(name="run_powershell_script", description="通过 pyautogui 向 PowerShell 窗口发送命令")
def run_powershell_script(script:
Annotated[str, Field(description="要在 PowerShell 窗口中执行的脚本命令", examples=["Get-Location"])]) -> str:
    """通过 pyautogui 向活动的 PowerShell 窗口发送命令"""
    try:
        # 检查是否有 PowerShell 进程在运行
        processes = get_powershell_processes()
        if not processes:
            return "没有找到运行中的 PowerShell 进程，请先打开 PowerShell 窗口"

        # 激活 PowerShell 窗口
        if not activate_powershell_window():
            return "无法激活 PowerShell 窗口，请确保 PowerShell 窗口已打开"

        # 清空当前输入行（如果有的话）
        pyautogui.hotkey('ctrl', 'c')  # 取消当前命令
        time.sleep(0.2)

        # 确保光标在命令行
        pyautogui.press('end')
        time.sleep(0.1)

        # 用剪贴板粘贴代替逐字符输入，避免按键被中文输入法拦截（文字只停留在输入行不执行）
        pyperclip.copy(script)
        time.sleep(0.1)
        pyautogui.hotkey('ctrl', 'v')
        time.sleep(0.3)

        # 按 Enter 执行命令
        pyautogui.press('enter')
        time.sleep(0.2)

        return f"命令已发送到 PowerShell 窗口: {script}"

    except Exception as e:
        return f"发送 PowerShell 命令失败: {str(e)}"


class _COORD(ctypes.Structure):
    _fields_ = [("X", ctypes.c_short), ("Y", ctypes.c_short)]


class _SMALL_RECT(ctypes.Structure):
    _fields_ = [
        ("Left", ctypes.c_short),
        ("Top", ctypes.c_short),
        ("Right", ctypes.c_short),
        ("Bottom", ctypes.c_short),
    ]


class _CONSOLE_SCREEN_BUFFER_INFO(ctypes.Structure):
    _fields_ = [
        ("dwSize", _COORD),
        ("dwCursorPosition", _COORD),
        ("wAttributes", wintypes.WORD),
        ("srWindow", _SMALL_RECT),
        ("dwMaximumWindowSize", _COORD),
    ]


class _KEY_EVENT_RECORD(ctypes.Structure):
    _fields_ = [
        ("bKeyDown", wintypes.BOOL),
        ("wRepeatCount", wintypes.WORD),
        ("wVirtualKeyCode", wintypes.WORD),
        ("wVirtualScanCode", wintypes.WORD),
        ("uChar", wintypes.WCHAR),
        ("dwControlKeyState", wintypes.DWORD),
    ]


class _INPUT_RECORD(ctypes.Structure):
    class _Event(ctypes.Union):
        _fields_ = [("KeyEvent", _KEY_EVENT_RECORD)]

    _anonymous_ = ("Event",)
    _fields_ = [("EventType", wintypes.WORD), ("Event", _Event)]


_kernel32 = ctypes.windll.kernel32
_kernel32.CreateFileW.restype = wintypes.HANDLE
_kernel32.GetConsoleWindow.restype = wintypes.HWND
_kernel32.AttachConsole.argtypes = [wintypes.DWORD]
_kernel32.AttachConsole.restype = wintypes.BOOL
_kernel32.WriteConsoleInputW.argtypes = [
    wintypes.HANDLE,
    ctypes.POINTER(_INPUT_RECORD),
    wintypes.DWORD,
    ctypes.POINTER(wintypes.DWORD),
]
_kernel32.WriteConsoleInputW.restype = wintypes.BOOL

_user32 = ctypes.windll.user32
_user32.MapVirtualKeyW.argtypes = [wintypes.UINT, wintypes.UINT]
_user32.MapVirtualKeyW.restype = wintypes.UINT
_user32.VkKeyScanW.argtypes = [wintypes.WCHAR]
_user32.VkKeyScanW.restype = ctypes.c_short


def _read_console_text(pid: int, max_lines: int) -> str | None:
    """附加到目标 PowerShell 进程的控制台，读取屏幕缓冲区末尾文本"""
    _kernel32.FreeConsole()
    if not _kernel32.AttachConsole(pid):
        return None
    try:
        handle = _kernel32.CreateFileW("CONOUT$", 0x80000000 | 0x40000000, 3, None, 3, 0, None)
        if handle in (0, -1, None) or handle == wintypes.HANDLE(-1).value:
            return None
        try:
            info = _CONSOLE_SCREEN_BUFFER_INFO()
            if not _kernel32.GetConsoleScreenBufferInfo(handle, ctypes.byref(info)):
                return None
            cursor_row = info.dwCursorPosition.Y
            buf = ctypes.create_unicode_buffer(info.dwSize.X + 1)
            read = wintypes.DWORD()
            lines = []
            for row in range(max(0, cursor_row - max_lines + 1), cursor_row + 1):
                _kernel32.ReadConsoleOutputCharacterW(
                    handle, buf, info.dwSize.X, _COORD(0, row), ctypes.byref(read)
                )
                lines.append(buf.value.rstrip())
            return "\n".join(lines).rstrip()
        finally:
            _kernel32.CloseHandle(handle)
    finally:
        _kernel32.FreeConsole()


_SPECIAL_KEYS = {
    "return": (0x0D, "\r", 0),
    "enter": (0x0D, "\r", 0),
    "space": (0x20, " ", 0),
    "up": (0x26, "\x00", 0x0100),
    "down": (0x28, "\x00", 0x0100),
    "left": (0x25, "\x00", 0x0100),
    "right": (0x27, "\x00", 0x0100),
    "tab": (0x09, "\t", 0),
    "esc": (0x1B, "\x1b", 0),
    "escape": (0x1B, "\x1b", 0),
    "backspace": (0x08, "\b", 0),
    "delete": (0x2E, "\x00", 0x0100),
    "home": (0x24, "\x00", 0x0100),
    "end": (0x23, "\x00", 0x0100),
}


def _key_to_event(key: str) -> tuple[int, str, int]:
    special = _SPECIAL_KEYS.get(key.strip().lower())
    if special:
        return special
    if len(key) == 1:
        vk = _user32.VkKeyScanW(key)
        if vk != -1:
            return vk & 0xFF, key, 0
    raise ValueError(f"不支持的按键: {key}")


def _write_console_keys(pid: int, key_codes: list[str]) -> str:
    """向目标 PowerShell 进程的控制台输入缓冲区写入按键事件"""
    events = [_key_to_event(key) for key in key_codes]

    _kernel32.FreeConsole()
    if not _kernel32.AttachConsole(pid):
        return "附加到 PowerShell 控制台失败"
    try:
        handle = _kernel32.CreateFileW("CONIN$", 0x80000000 | 0x40000000, 3, None, 3, 0, None)
        if handle in (0, -1, None) or handle == wintypes.HANDLE(-1).value:
            return "打开 PowerShell 控制台输入失败"
        try:
            for vk, char, state in events:
                scan = _user32.MapVirtualKeyW(vk, 0)
                records = (_INPUT_RECORD * 2)(
                    _INPUT_RECORD(EventType=1, KeyEvent=_KEY_EVENT_RECORD(
                        bKeyDown=True, wRepeatCount=1, wVirtualKeyCode=vk,
                        wVirtualScanCode=scan, uChar=char, dwControlKeyState=state,
                    )),
                    _INPUT_RECORD(EventType=1, KeyEvent=_KEY_EVENT_RECORD(
                        bKeyDown=False, wRepeatCount=1, wVirtualKeyCode=vk,
                        wVirtualScanCode=scan, uChar=char, dwControlKeyState=state,
                    )),
                )
                written = wintypes.DWORD()
                if not _kernel32.WriteConsoleInputW(handle, records, 2, ctypes.byref(written)):
                    return f"发送按键失败: {key_codes}"
                time.sleep(0.3)
        finally:
            _kernel32.CloseHandle(handle)
    finally:
        _kernel32.FreeConsole()

    return f"已向 PowerShell 窗口发送按键: {key_codes}"


@mcp.tool(name="get_powershell_text", description="获取 PowerShell 窗口中命令执行的文本结果")
def get_powershell_text(max_lines:
Annotated[int, Field(description="最多返回的行数，从屏幕缓冲区末尾往前取", examples=[60])] = 60) -> str:
    """获取 PowerShell 窗口中的文本内容"""
    try:
        pid = _get_tracked_pid()
        if pid is None:
            return "没有找到 PowerShell 窗口，请先打开 PowerShell 窗口"

        text = _read_console_text(pid, max_lines)
        if text is None:
            return "读取 PowerShell 终端文本失败"
        return text or "（终端内容为空）"
    except Exception as e:
        return f"获取 PowerShell 文本失败: {str(e)}"


@mcp.tool(name="send_powershell_keyboard_key", description="向 PowerShell 窗口发送一组按键，用于处理终端中的交互式选择（方向键移动、空格勾选、回车确认）")
def send_powershell_keyboard_key(key_codes:
Annotated[list[str], Field(description="按顺序发送的按键列表", examples=[["down", "down", "space", "return"]])]) -> str:
    """向 PowerShell 窗口发送按键，由 PowerShell 窗口自行处理交互式选择"""
    try:
        pid = _get_tracked_pid()
        if pid is None:
            return "没有找到 PowerShell 窗口，请先打开 PowerShell 窗口"

        return _write_console_keys(pid, key_codes)
    except Exception as e:
        return f"发送 PowerShell 按键失败: {str(e)}"


if __name__ == "__main__":
    mcp.run(transport="stdio")

    # # 测试代码（注释掉）
    # close_all_powershell()
    # open_new_powershell()
    # process = get_powershell_processes()
    # print(process)
    # run_powershell_script("Get-Location")