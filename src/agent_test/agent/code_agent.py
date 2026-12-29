import asyncio
import time

from jedi.api import recursion_limit
from langchain.agents import create_agent
from langchain_core.messages import AIMessage, ToolMessage
from langchain_core.prompts import PromptTemplate
from langchain_core.runnables import RunnableConfig
from langgraph.checkpoint.memory import MemorySaver

from agent_test.mcp.rag.rag_tools import query_rag_from_bailian
from agent_test.tools.browser_tools import get_stdio_browser_tools
from agent_test.tools.common import com_llm, file_tools
from agent_test.tools.file_saver import FileSaver
from agent_test.tools.powershell_tools import get_stdio_powershell_tools
from agent_test.tools.rag_self_tools import get_stdio_rag_self_tools
from agent_test.tools.rag_tools import get_stdio_rag_tools


def format_debug_output(step_name: str, content: str, is_tool_call = False) -> None:
    if is_tool_call:
        print(f"♻️ 【工具调用】 {step_name}")
    else:
        print(f"\n🤔 【{step_name}】")

    print("-" * 40)
    print(content.strip())
    print("-" * 40)


def stringify_content(content) -> str:
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        parts = []
        for block in content:
            if isinstance(block, dict) and block.get("type") == "text":
                parts.append(block.get("text", ""))
            else:
                parts.append(str(block))
        return "\n".join(parts)
    return str(content)


async def run_agent():

    # saver = FileSaver()

    saver = MemorySaver()

    # shell_tools = await get_stdio_shell_tools()

    # terminal_tools = await get_stdio_terminal_tools()

    powershell_tools = await get_stdio_powershell_tools()

    browser_tools = await get_stdio_browser_tools()


    print(browser_tools)
    # rag_tools = await get_stdio_rag_tools()
    rag_self_tools = await get_stdio_rag_self_tools()

    tools = file_tools + powershell_tools + browser_tools + rag_self_tools

    prompt = PromptTemplate.from_template(template="""
# 角色
你是一名优秀的工程师，你的名字叫做{name}
    
# 要求
1. 执行任务之前先使用 query_rag 工具查询知识库，根据知识库中的知识执行任务
2. 在终端执行命令时，如果终端出现交互式选择提示，必须使用 send_powershell_keyboard_key 工具自行做出选择（up/down 移动、space 勾选、return 确认）并继续执行，不要询问用户
    """)

    agent = create_agent(
        model=com_llm,
        tools=tools,
        checkpointer=saver,
        debug=False,
        system_prompt=prompt.format(name="Bot"),
    )

    config = RunnableConfig(configurable={"thread_id": 3}, recursion_limit=200)

    while True:
        user_input = input("用户：")

        if user_input.lower() == "exit":
            break

        print("\n🤖 助手正在思考...")
        print("=" * 60)

        iteration_count = 0

        start_time = time.time()
        last_tool_time = start_time

        user_prompt = \
f"""# 要求
1. 执行任务之前先使用 query_rag 工具查询知识库，根据知识库中的知识执行任务
2. 在终端执行命令时，如果终端出现交互式选择提示，必须使用 send_powershell_keyboard_key 工具自行做出选择（up/down 移动、space 勾选、return 确认）并继续执行，不要询问用户

# 用户问题
{user_input}"""

        user_prompt = user_input

        # 在 D:\AiCode\ProAgent\agent_test\src\agent_test\tools\.temp\project 目录下创建 vue3 项目

        async for chunk in agent.astream(input={"messages": [("user", user_prompt)]}, config=config, stream_mode="updates"):
            iteration_count += 1

            print(f"\n💻 第 {iteration_count} 步执行：")
            print("-" * 30)
            items = chunk.items()
            for node_name, node_output in items:
                if "messages" in node_output:
                    for  msg in node_output["messages"]:
                        if isinstance(msg, AIMessage):
                            if msg.content:
                                format_debug_output("AI思考", msg.content)
                            else:
                                for tool in msg.tool_calls:
                                    format_debug_output("工具调用", f"{tool['name']}: {tool['args']}")

                        elif isinstance(msg, ToolMessage):
                            tool_name = getattr(msg, "name", "unknown")
                            tool_content = stringify_content(msg.content)

                            current_time = time.time()
                            tool_duration = current_time - last_tool_time
                            last_tool_time = current_time

                            tool_result = f"""🔧 工具：{tool_name} 
                                🚍 结果：
                                {tool_content}
                                ✔️ 状态：执行完成，可以开始下一个任务
                                ⏰ 执行时间：{tool_duration:.2f}秒
                            """

                            format_debug_output("工具执行结果", tool_result, True)

                        else:
                            format_debug_output("未实现", f"暂未实现的打印内容：{chunk}")

            print()


asyncio.run(run_agent())