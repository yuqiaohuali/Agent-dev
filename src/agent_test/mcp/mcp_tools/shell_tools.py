import shlex
import subprocess
import sys
from typing import Annotated

from mcp.server.fastmcp import FastMCP
from pydantic import Field

mcp = FastMCP(log_level="WARNING")

IS_WINDOWS = sys.platform == "win32"

FORBIDDEN = ({"del", "erase", "rd", "rmdir", "format", "diskpart"}
             if IS_WINDOWS else
             {"rm", "rmdir", "unlink", "shred", "mkfs", "dd"})


@mcp.tool(name="run_shell", description="Run a shell command")
def run_shell_command_by_popen(
    command: Annotated[str, Field(description="shell command will be executed", examples=["ls -al"])],
) -> str:
    args = shlex.split(command)

    hits = FORBIDDEN & {a.lower() for a in args}
    if hits:
        return f"不允许使用 {', '.join(sorted(hits))}"

    try:
        p = subprocess.Popen(
            args,
            shell=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            encoding="gbk" if IS_WINDOWS else "utf-8",
            errors="replace",
            text=True,
        )

        stdout, stderr = p.communicate()

        if stdout:
            return stdout
        return stderr
    except Exception as e:
        return f"执行异常: {str(e)}"


if __name__ == "__main__":
    mcp.run(transport="stdio")
