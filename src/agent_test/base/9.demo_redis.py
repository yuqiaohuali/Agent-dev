from langchain_core.runnables import RunnableConfig
from langgraph.checkpoint.redis import RedisSaver
from langchain.agents import create_agent

from agent_test.tools.common import com_llm


def build_agent():
    ctx_manager = RedisSaver.from_conn_string("redis://localhost:6379")

    memory = ctx_manager.__enter__()
    memory.setup()

    agent = create_agent(
        model=com_llm,
        checkpointer=memory,
        debug=True,
    )

    return agent, ctx_manager


def run_agent():
    config = RunnableConfig(configurable={"thread_id": "2"})

    agent, ctx_manager = build_agent()

    try:
        # print("=" * 60)
        # print("🤖 第一次调用: 你好，我是小白")
        # res1 = agent.invoke({"messages": [("user", "你好，我是小白")]}, config=config)
        # # 直接打印 AI 的文本回复，更清晰
        # print(res1["messages"][-1].content)
        # print("=" * 60)

        # print("🤖 第二次调用: 我是谁？ (测试 Redis 记忆)")
        # res2 = agent.invoke({"messages": [("user", "我是谁？")]}, config=config)
        # print(res2["messages"][-1].content)
        # print("=" * 60)

        print("🤖 第三次调用: 我们刚才聊了什么？ (测试 Redis 记忆)")
        res2 = agent.invoke({"messages": [("user", "我们刚才聊了什么？")]}, config=config)
        print(res2["messages"][-1].content)
        print("=" * 60)

    finally:
        # 4. 确保程序执行完毕或发生异常时，优雅地关闭 Redis 连接
        ctx_manager.__exit__(None, None, None)


if __name__ == "__main__":
    run_agent()