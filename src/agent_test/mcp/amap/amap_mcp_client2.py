import asyncio

from langchain.agents import create_agent
from langchain_core.prompts import PromptTemplate
from langchain_core.messages import HumanMessage  # 确保已导入
from langchain_mcp_adapters.client import MultiServerMCPClient
from agent_test.tools.common import com_llm, file_tools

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
    return client, tools


async def create_and_run_agent():
    client, tools = await create_amap_mcp_client()

    if not tools:
        print("❌ 工具加载失败，退出运行。")
        return

    print(file_tools)

    # 创建智能体
    agent = create_agent(
        tools=tools + file_tools,
        model=com_llm,
    )

    prompt_template = PromptTemplate.from_template(
        "你是一个智能助手，可以调用高德 MCP 工具。\n\n问题：{input}"
    )

    prompt_str = prompt_template.format(input="""
    目标：
    - 明天上午十点我要从深圳福田高铁站到深圳坪山站
    - 线路选择：公交地铁或打车
    - 考虑到出行的时间和路线，以及天气状况和穿衣建议
    
    要求：
    - 制作一个网页来展示出行线路和位置，输出一个HTML页面到： D:\\AiCode\\ProAgent\\agent_test\\src\\agent_test\\.temp 目录下，名称为：trip1.html
    - 网页使用简约美观的页面风格，以及卡片展示
    - 行程规划的结果要能够在高德APP中展示，并集成到H5页面中
    """)
    print(f"📝 生成的 Prompt:\n{prompt_str}\n" + "=" * 150)

    response = await agent.ainvoke({
        "messages": [HumanMessage(content=prompt_str)]
    })

    print("\n🤖 Agent 最终回复:")
    print(response)
    print(response["messages"][-1].content)


if __name__ == "__main__":
    asyncio.run(create_and_run_agent())