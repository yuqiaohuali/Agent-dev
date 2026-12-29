import sys

from agent_test.utils.mcp import create_mcp_studio_client


async def get_stdio_rag_self_tools():
    params = {
        "command": sys.executable,
        "args":[
            "D:/AiCode/ProAgent/agent_test/src/agent_test/mcp/rag/self_rag.py",
        ]
    }

    client, tools = await create_mcp_studio_client("self_rag_tools", params)
    return tools
