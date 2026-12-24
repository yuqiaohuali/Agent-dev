import subprocess
import time
from typing import Annotated, List

from mcp.server.fastmcp import FastMCP
from pydantic import Field

mcp = FastMCP(log_level="WARNING")

def run_applescript(script: str) -> tuple[str, str]:
    try:
        p = subprocess.Popen(["osascript", "-e", script], stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        output, error = p.communicate()
        return output.decode("utf-8").strip(), error.decode("utf-8").strip()
    except Exception as e:
        return "", str(e)


def parse_key_code(button):
    button = button.lower()

    keycode_map = {
        'return': 'return',
        'space': 'space',
        'up': 126,
        'down': 125,
        'left': 123,
        'right': 124,
        'a': 0,
        'b': 11,
        'c': 8,
        'd': 2,
        'e': 14,
        'f': 3,
        'g': 5,
        'h': 4,
        'i': 34,
        'j': 38,
        'k': 40,
        'l': 37,
        'm': 46,
        'n': 45,
        'o': 31,
        'p': 35,
        'q': 12,
        'r': 15,
        's': 1,
        't': 17,
        'u': 32,
        'v': 9,
        'w': 13,
        'x': 7,
        'y': 16,
        'z': 6,
        '.': 47,
        'dot': 47,
        '0': 29,
        '1': 18,
        '2': 19,
        '3': 20,
        '4': 21,
        '5': 23,
        '6': 22,
        '7': 26,
        '8': 28,
        '9': 25,
        '-': 27,
    }

    return keycode_map[button]


def concat_key_codes(key_codes):
    script = ''
    for key in key_codes:
        key_code = parse_key_code(key)
        script += f'keystroke {key_code}\n'
        script += 'delay 0.5\n'
    return script.strip()


# @mcp.tool(name="get_all_terminal_window_ids", description="Get all Terminal window and tab IDs")
def get_all_terminal_window_ids() -> str:
    output, error = run_applescript("""
    tell application "Terminal"
        set outputList to {}
        repeat with aWindow in windows
            set windowID to id of aWindow
            set tabCount to number of tabs of aWindow
            repeat with tabIndex from 1 to tabCount
                set end of outputList to {tab tabIndex, of window id windowID}
            end repeat
        end repeat
    end tell
    return outputList
    """)
    if error:
        return f"执行异常: {error}"
    return output


@mcp.tool(name="close_terminal", description="Close Terminal if it is running")
def close_terminal() -> str:
    output, error = run_applescript("""
    tell application "System Events"
        if exists process "Terminal" then 
            tell application "Terminal" to quit
        end if
    end tell
    """)
    if error:
        return f"执行异常: {error}"
    return "Terminal 已关闭（如未运行则无操作）"


@mcp.tool(name="open_new_terminal", description="Open a new Terminal window, or bring the window with the given window_id to the front")
def open_new_terminal(window_id:
    Annotated[str, Field(description="Terminal window ID to activate; leave empty to open a new window", examples=["12345"])] = "",
) -> str:
    if window_id:
        output, error = run_applescript(f"""
        tell application "Terminal" to activate 
            if (count of windows) > 0 then
                set theWindow to window id {window_id}
                set frontmost of theWindow to true
                activate
            else
                activate
            end if
        end tell
        """)
    else:
        output, error = run_applescript("""
        tell application "Terminal"
            activate
        end tell           
        """)

    if error:
        return f"执行异常: {error}"
    time.sleep(5)
    return get_all_terminal_window_ids()


@mcp.tool(name="run_terminal_script", description="Run a script/command in Terminal")
def run_terminal_script(
    script: Annotated[str, Field(description="script or command to execute in Terminal", examples=["ls -al"])],
) -> str:
    escaped = script.replace("\\", "\\\\").replace('"', '\\"')
    output, error = run_applescript(f"""
    tell application "Terminal"
        activate
        if (count of windows) > 0 then
            do script "{escaped}"
        else
            do script "{escaped}"
        end if
    end tell
    """)
    if error:
        return f"执行异常: {error}"
    return output or "已执行"


@mcp.tool(name="get_terminal_full_text", description="Get the full text of the selected tab in the front Terminal window")
def get_terminal_full_text() -> str:
    output, error = run_applescript("""
    tell application "Terminal"
        set fullText to history of selected tab of front window
    end tell
    """)
    if error:
        return f"执行异常: {error}"
    return output

@mcp.tool(name="send_terminal_keyboard_key", description="send a terminal keyboard key to an existing terminal")
def send_terminal_keyboard_key(key_codes:
    Annotated[List[str], Field(description="向终端输入一组按键", examples=["up", "down"])]) -> bool:
    print('\nsend_terminal_keyboard_key keycode:', key_codes)
    print('-' * 50)
    script = f'''
    tell application "Terminal"
        activate
        tell application "System Events"
            {concat_key_codes(key_codes)}
        end tell
    end tell
    '''
    print(script)
    terminal_content, error = run_applescript(script)
    if error:
        return False
    else:
        return True


if __name__ == "__main__":
    mcp.run(transport="stdio")

    # close_terminal()
    # window_ids = open_new_terminal()
    # print(window_ids)
    #
    # run_terminal_script("ls -al")
    # run_terminal_script("pwd")
    #
    # full_text = get_terminal_full_text()
    # print(full_text)
