import asyncio
import os

from dotenv import load_dotenv
from langchain.agents import create_agent
from langchain_core.messages import HumanMessage, AIMessage, ToolMessage
from langchain_mcp_adapters.tools import load_mcp_tools
from mcp import StdioServerParameters, stdio_client, ClientSession

from agent_test.base.common import com_llm

load_dotenv()


async def mcp_github_client():
    github_token = os.environ.get("GITHUB_PERSONAL_ACCESS_TOKEN", "")
    server_params = StdioServerParameters(
        command="npx",
        args=["-y", "@modelcontextprotocol/server-github"],
        env={
            "GITHUB_PERSONAL_ACCESS_TOKEN": github_token,
        }
    )

    async with stdio_client(server_params) as (read, write):
        async with ClientSession(read, write) as session:
            await session.initialize()
            tools = await load_mcp_tools(session)
            print(f"成功加载 {len(tools)} 个工具:")
            for tool in tools:
                print(f" - {tool.name}")

            agent = create_agent(
                tools=tools,
                model=com_llm,
                debug=True, # 开启 debug 模式
            )

            input_state = {"messages":[("user", "查看 yuqiaohuali 有哪些代码仓库？Star数是多少？")]}

            response = await agent.ainvoke(input=input_state)
            print(response)

            messages = response["messages"]
            for msg in messages:
                if isinstance(msg, HumanMessage):
                    print("用户：", msg.content)
                elif isinstance(msg, AIMessage):
                    if msg.content:
                        print("助理：", msg.content)
                    else:
                        for tool_call in msg.tool_calls:
                            print("助理[调用工具]：", tool_call["name"], tool_call["args"])
                elif isinstance(msg, ToolMessage):
                    print("调用工具：", msg.name)

if __name__ == "__main__":
    asyncio.run(mcp_github_client())