import os

from langchain_openai import ChatOpenAI
from pydantic import SecretStr
from langchain_core.prompts import PromptTemplate, ChatPromptTemplate

key = os.getenv("DASHSCOPE_API_KEY")
llm = ChatOpenAI(
    model="qwen4-max",
    api_key=SecretStr(str(key)),
    base_url="https://ws-ld508hpi6bud4hes.cn-beijing.maas.aliyuncs.com/compatible-mode/v1",
    streaming=True, # 是否以流式方式返回结果
)
print(llm)

# 创建提示词模板
prompt_template = PromptTemplate.from_template("今天{something}真不错")

# 把模板转换成提示词 （模板 + 变量 => 提示词）
prompt = prompt_template.format(something="天气")
print(prompt)

resp = llm.invoke(prompt)

print(resp.content)

for chunk in llm.stream(prompt):
    if chunk.content:
        print(chunk.content, end="", flush=True)


print("\n\n")

# 对话提示词模板
chat_prompt_template = ChatPromptTemplate.from_messages([
    ("system", "你是一名{role}专家，擅长回答{domain}领域的问题，叫做天问"),
    ("human", "用户问题：{question}")
])

chat_prompt = chat_prompt_template.format_messages(
    role="编程",
    domain="Web开发",
    question="如何构建一个基于Vue的前端应用？"
)

print(chat_prompt)

for chunk in llm.stream(chat_prompt):
    if chunk.content:
        print(chunk.content, end="", flush=True)
