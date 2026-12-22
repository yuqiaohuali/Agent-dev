from langchain_core.runnables import RunnableConfig
from langgraph.checkpoint.mongodb import MongoDBSaver
from pymongo import MongoClient  # 1. 引入原生的 MongoDB 客户端

# 按照你的要求，保留这个导入
from langchain.agents import create_agent

from agent_test.tools.common import com_llm


def build_agent():
    # 2. 直接创建 MongoDB 客户端连接
    client = MongoClient("mongodb://localhost:27017")
    # 带账号和密码的实例化方式
    # client = MongoClient("mongodb://admin：123456@localhost:27017")

    # 3. 将客户端传入 MongoDBSaver，这样得到的就是真正的 MongoDBSaver 实例
    # 默认会使用名为 "my_agent_memory" 的数据库
    memory = MongoDBSaver(client, db_name="my_agent_memory")

    # 4. 创建 Agent (注意：移除了 debug=True，因为 langchain.agents.create_agent 不支持此参数)
    agent = create_agent(
        model=com_llm,
        checkpointer=memory,
        debug=True,
    )

    # 返回 agent 和 client，以便后续安全关闭连接
    return agent, client


def run_agent():
    config = RunnableConfig(configurable={"thread_id": "1"})

    # 获取 agent 和 mongodb client
    agent, client = build_agent()

    try:
        print("=" * 60)
        print("🤖 第一次调用: 你好，我是小白")
        res1 = agent.invoke({"messages": [("user", "你好，我是小白")]}, config=config)
        print(res1["messages"][-1].content)
        print("=" * 60)

        print("🤖 第二次调用: 我是谁？ (测试 MongoDB 记忆)")
        res2 = agent.invoke({"messages": [("user", "我是谁？")]}, config=config)
        print(res2["messages"][-1].content)
        print("=" * 60)

        print("🤖 第三次调用: 我们刚才聊了什么？ (测试 MongoDB 记忆)")
        res3 = agent.invoke({"messages": [("user", "我们刚才聊了什么？")]}, config=config)
        print(res3["messages"][-1].content)
        print("=" * 60)

    finally:
        # 5. 确保程序执行完毕或发生异常时，优雅地关闭 MongoDB 连接池
        client.close()


if __name__ == "__main__":
    run_agent()