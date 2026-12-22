import asyncio

from langchain.agents import create_agent
from langchain_core.prompts import PromptTemplate
from langchain_core.messages import HumanMessage  # 确保已导入
from langchain_mcp_adapters.client import MultiServerMCPClient
from agent_test.tools.common import com_llm

import os

async def create_amap_mcp_client():
    amap_key = os.getenv("A_MAP_KEY")

    if not amap_key:
        print("⚠️ 警告: 未找到环境变量 A_MAP_KEY，请确保已在 .env 中正确设置！")
        return None, None

    mcp_config = {
        "amap": {
            "url": f"https://mcp.amap.com/sse?key={amap_key}",
            "transport": "sse",
        }
    }

    client = MultiServerMCPClient(mcp_config)
    tools = await client.get_tools()

    # print(f"✅ 成功加载了 {len(tools)} 个工具:")
    # for tool in tools:
    #     print(f" - {tool.name}: {tool.description}")

    return client, tools


async def create_and_run_agent():
    client, tools = await create_amap_mcp_client()

    if not tools:
        print("❌ 工具加载失败，退出运行。")
        return

    # 创建智能体
    agent = create_agent(
        tools=tools,
        model=com_llm,
    )

    prompt_template = PromptTemplate.from_template(
        "你是一个智能助手，可以调用高德 MCP 工具。\n\n问题：{input}"
    )

    prompt_str = prompt_template.format(input="提供从深圳福田地铁站站到深圳沙田地铁站的公交或地铁的路线")
    print(f"📝 生成的 Prompt:\n{prompt_str}\n" + "=" * 50)

    response = await agent.ainvoke({
        "messages": [HumanMessage(content=prompt_str)]
    })

    print("\n🤖 Agent 最终回复:")
    print(response)
    print(response["messages"][-1].content)


if __name__ == "__main__":
    asyncio.run(create_and_run_agent())