import sys

from agent_test.utils.mcp import create_mcp_studio_client


async def get_stdio_rag_tools():
    params = {
        "command": sys.executable,
        "args":[
            "D:/AiCode/ProAgent/agent_test/src/agent_test/mcp/rag/rag_tools.py",
        ]
    }

    client, tools = await create_mcp_studio_client("rag_tools", params)
    return tools
