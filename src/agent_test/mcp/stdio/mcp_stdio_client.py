import asyncio

from langchain.agents import create_agent
from mcp import StdioServerParameters, ClientSession
from mcp.client.stdio import stdio_client
from langchain_mcp_adapters.tools import load_mcp_tools

from agent_test.tools.common import com_llm


async def create_mcp_stdio_client():
    server_params = StdioServerParameters(
        command="python",
        args=["D:/AiCode/ProAgent/agent_test/src/agent_test/mcp/stdio/mcp_stdio_server.py"],
    )

    async with stdio_client(server_params) as (read, write):
        async with ClientSession(read, write) as session:
            await session.initialize()
            tools = await load_mcp_tools(session)
            print("Loaded tools:", tools)

            agent = create_agent(
                tools=tools,
                model=com_llm,
            )

            # ✅ Pass a dictionary with a "messages" key instead of a raw string
            input_state = {
                "messages": [{"role": "user", "content": "1 + 2 * 5=?"}]
            }

            resp = await agent.ainvoke(input_state)

            # Optional: Print the final response content for clarity
            final_message = resp["messages"][-1]
            print("\n--- Agent Response ---")
            print(final_message.content)

            return resp


if __name__ == "__main__":
    asyncio.run(create_mcp_stdio_client())