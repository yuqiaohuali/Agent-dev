import asyncio

from langchain.agents import create_agent
from langchain_core.messages import HumanMessage, AIMessage, ToolMessage
from langchain_mcp_adapters.tools import load_mcp_tools
from mcp import StdioServerParameters, stdio_client, ClientSession

from agent_test.tools.common import com_llm


async def mcp_playwright_client():
    # 本地方式启动
    server_params = StdioServerParameters(
        command="node",
        args=["C:/Users/Lxb/AppData/Local/nvm/v22.14.0/node_modules/@playwright/mcp/cli.js"]
    )

    # # 调用远端服务 好处：包是新的
    # server_params = StdioServerParameters(
    #     command="npx",
    #     args=["-y", "@playwright/mcp"]
    # )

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

            input_state = {"messages":[("user", "在百度中查询深圳的天气")]}
            # input_state = {
            #     "messages": [{"role": "user", "content": "在百度中查询深圳的天气"}]
            # }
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
    asyncio.run(mcp_playwright_client())