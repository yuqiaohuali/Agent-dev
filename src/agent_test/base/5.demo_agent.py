from langchain.agents import create_agent
from agent_test.tools.common import com_llm, create_calc_tools, com_chat_prompt_template

# ==========================================
# 1. 创建 Agent
# ==========================================
# 确保 create_calc_tools() 返回的是一个工具列表，例如 [add_tool]
agent = create_agent(
    tools=create_calc_tools(),
    model=com_llm,
)

# ==========================================
# 2. 格式化提示词
# ==========================================
# 使用 .format_messages() 或 .invoke() 来填入变量，而不是 .from_messages()
messages = com_chat_prompt_template.format_messages(
    role="计算",
    domain="使用工具进行数学计算",
    question="100+100=?"
)

# ==========================================
# 3. 调用 Agent (核心修正：包装在字典中)
# ==========================================
# create_agent 期望接收包含 "messages" 键的字典
resp = agent.invoke({"messages": messages})

# ==========================================
# 4. 输出结果
# ==========================================
# resp 通常是一个字典，包含完整的对话历史 ("messages" 列表)
# 最后一条消息就是 Agent 的最终自然语言回答
print("=" * 60)
print("🎯 最终回答：")
print("=" * 60)
print(resp["messages"][-1].content)