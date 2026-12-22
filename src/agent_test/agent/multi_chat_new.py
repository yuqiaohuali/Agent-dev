import uuid
from langchain_core.messages import HumanMessage, SystemMessage
from langgraph.graph import StateGraph, MessagesState, START, END
from langgraph.checkpoint.memory import MemorySaver

from agent_test.agent.model.model import llm_qwen


# 1. 定义对话节点
def call_model(state: MessagesState):
    # 这里定义你的 System Prompt
    system_prompt = SystemMessage(content="你是一位优秀的技术专家，擅长解决各种开发中的技术问题!")

    # 将 system prompt 和历史消息拼接
    messages = [system_prompt] + state["messages"]

    # 调用 LLM
    response = llm_qwen.invoke(messages)
    return {"messages": [response]}


# 2. 构建 LangGraph 工作流
builder = StateGraph(MessagesState)
builder.add_node("agent", call_model)
builder.add_edge(START, "agent")
builder.add_edge("agent", END)

# 3. 使用 MemorySaver 作为检查点 (替代原来的 ChatMessageHistory)
memory = MemorySaver()
app = builder.compile(checkpointer=memory)

# 4. 启动对话循环
# thread_id 相当于原来的 session_id，用于隔离不同会话的记忆
thread_id = str(uuid.uuid4())
config = {"configurable": {"thread_id": thread_id}}

print("开始对话 (输入 'quit' 或 'exit' 退出)")
while True:
    user_input = input("用户：")
    if user_input.lower() in ("quit", "exit"):
        break

    print("助理：", end="", flush=True)

    # 使用 stream_mode="messages" 获取流式 Token 输出
    for chunk, metadata in app.stream(
            {"messages": [HumanMessage(content=user_input)]},
            config=config,
            stream_mode="messages"
    ):
        if chunk.content:
            print(chunk.content, end="", flush=True)

    print("\n")