import uuid

from aiohttp.web_middlewares import middleware
from langchain_core.output_parsers import StrOutputParser
from langchain_core.runnables import RunnableWithMessageHistory, RunnableSequence, RunnableParallel
from langchain_community.chat_message_histories import ChatMessageHistory, FileChatMessageHistory
from langchain_community.agent_toolkits.file_management import FileManagementToolkit

from agent_test.agent.model.model import llm_qwen
from agent_test.agent.prompts.multi_chat_prompts import multi_chat_prompt

store = {}

def get_session_history_old(session_id: str):
     if session_id not in store:
          store[session_id] = ChatMessageHistory()
     print(store)
     return store[session_id]

def get_session_history(session_id: str):
     return FileChatMessageHistory(f"{session_id}.json")

# 绑定工具
file_management_toolkit = FileManagementToolkit(root_dir="D:/AiCode/ProAgent/agent_test/src/agent_test/agent")
file_tools = file_management_toolkit.get_tools()

llm_with_tools = llm_qwen.bind_tools(file_tools)

# 串行写法一
# chain = multi_chat_prompt.pipe(llm_with_tools).pipe(StrOutputParser())

# 串行写法二  链式调用
# chain = multi_chat_prompt | llm_with_tools | StrOutputParser()

# 串行写法三
chain = RunnableSequence(
     first=multi_chat_prompt,
     middle=[llm_with_tools],
     last=StrOutputParser()
)

chain_with_history = RunnableWithMessageHistory(
     runnable=chain,
     get_session_history=get_session_history,
     input_messages_key="question",
     history_messages_key="chat_history",
)

# session_id = uuid.uuid4()
session_id = "1"
print(session_id)

while True:
     user_input = input("用户：")
     if user_input.lower() == "quit" or user_input.lower() == "exit":
          break
     print(user_input)

     response = chain_with_history.stream(
          {"question": user_input},
          config={"configurable": {"session_id": session_id}},
     )
     print("助理：")
     for chunk in response:
          print(chunk, end="")

     print("\n")


# chat_history = ChatMessageHistory(messages=[HumanMessage("我是 LittleBai")])
# for chunk in chain.stream({"question": "我是谁？", "chat_history": chat_history.messages}):
#      print(chunk, end="")

# chat_history = ChatMessageHistory()
# chat_history.add_user_message(HumanMessage(content="我们要做什么项目？"))
# chat_history.add_ai_message(AIMessage(content="我们要做编程智能体的项目"))
# # 流式输出
# for chunk in chain.stream({"question": "我们要做什么项目？", "chat_history": chat_history.messages}):
#     print(chunk, end="")

