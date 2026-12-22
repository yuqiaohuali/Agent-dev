import os
from langchain_mcp_adapters.client import MultiServerMCPClient

async def create_mcp_studio_client(name, params):
    # 1. 复制当前系统的环境变量
    env = os.environ.copy()

    # 2. 强制注入 Python 的 UTF-8 环境变量
    # PYTHONUTF8=1 会让 Python 3.11 在 Windows 下全局默认使用 UTF-8 处理 IO
    # PYTHONIOENCODING=utf-8 作为双重保险，强制标准输入输出使用 utf-8
    env["PYTHONUTF8"] = "1"
    env["PYTHONIOENCODING"] = "utf-8"

    # 3. 在配置中加入 env 参数
    config = {
        name: {
            "transport": "stdio",
            "env": env,  # <--- 关键修改：将环境变量传递给 MCP Server 子进程
            **params,
        }
    }

    # print(config)
    client = MultiServerMCPClient(config)
    tools = await client.get_tools()

    return client, tools