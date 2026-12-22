import uuid
import sqlite3

from langchain.agents import create_agent
from langchain_core.messages import HumanMessage, SystemMessage, AIMessageChunk
from langgraph.checkpoint.sqlite import SqliteSaver

from agent_test.tools.file_tools import create_file_tools
from agent_test.agent.model.model import llm_qwen

# 初始化本地持久化存储 (替代 FileChatMessageHistory)
# 会在当前目录生成 chat_history.db，安全存储所有对话历史
conn = sqlite3.connect("chat_history.db", check_same_thread=False)
memory = SqliteSaver(conn)

# 绑定文件管理工具
file_tools = create_file_tools(root_dir="D:/AiCode/ProAgent/agent_test/")

# 创建 Agent (最简参数，避开版本参数争议)
agent = create_agent(
    model=llm_qwen,
    tools=file_tools,
    checkpointer=memory,
    debug=True,
)

# 交互式对话循环
session_id = str(uuid.uuid4())
print(f"✅ 会话已创建，Session ID: {session_id}")
print("助理：你好！我是你的技术助手。输入 'quit' 或 'exit' 退出。\n")

# 系统提示词：只在第一轮注入一次。
# 因为 checkpointer 会自动累积历史消息，之后每轮只需传新的 HumanMessage。
SYSTEM_PROMPT = "你是一位优秀的技术专家，擅长解决各种开发中的技术问题!"

config = {"configurable": {"thread_id": session_id}}
is_first_turn = True

while True:
    user_input = input("用户：").strip()
    if user_input.lower() in ("quit", "exit"):
        break
    if not user_input:
        continue

    # 把用户真正输入的内容传给模型x
    new_messages = [HumanMessage(content=user_input)]
    if is_first_turn:
        new_messages.insert(0, SystemMessage(content=SYSTEM_PROMPT))
        is_first_turn = False

    print("助理：", end="", flush=True)

    # stream_mode="messages" 逐 token 流式输出
    for msg, metadata in agent.stream(
            {"messages": new_messages},
            config=config,
            stream_mode="messages",
    ):
        # 只输出 AI 的文本 token：
        # - 排除 ToolMessage（工具执行结果）
        # - 工具调用参数 chunk 的 content 为空，自然被跳过
        if isinstance(msg, AIMessageChunk) and msg.content:
            print(msg.content, end="", flush=True)

    print("\n")

# 程序退出时关闭数据库连接
conn.close()
print("👋 会话已结束，历史记录已安全保存至 chat_history.db")
