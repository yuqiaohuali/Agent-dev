import os
from pathlib import Path

from dotenv import load_dotenv
from langchain_core.tools import tool
from langchain_openai import ChatOpenAI
from pydantic import BaseModel, SecretStr, Field
from langchain_core.prompts import ChatMessagePromptTemplate, ChatPromptTemplate

from agent_test.tools.file_tools import create_file_tools

load_dotenv()

os.environ.setdefault("LANGCHAIN_OPENAI_TCP_KEEPALIVE", "0")

key = os.getenv("DASHSCOPE_API_KEY")

com_llm = ChatOpenAI(
    model="qwen4-max",
    api_key=SecretStr(str(key)),
    base_url="https://token-plan.cn-beijing.maas.aliyuncs.com/compatible-mode/v1",
    streaming=True, # 是否以流式方式返回结果
)


# 对话提示词模板
system_message_template = ChatMessagePromptTemplate.from_template(
    template="你是一名{role}专家，擅长回答{domain}领域的问题，叫做天问。你必须使用可用的工具来完成任务，不要直接回答。如果用户要求计算，必须调用相应的计算工具。",
    role="system"
)

human_message_template = ChatMessagePromptTemplate.from_template(
    template="用户问题：{question}",
    role="user"
)

com_chat_prompt_template = ChatPromptTemplate.from_messages([
    system_message_template,
    human_message_template
])

class AddInputArgs(BaseModel):
    a: int = Field(description="first number")
    b: int = Field(description="second number")

@tool(
    description="Add two numbers together and return the sum. ",
    args_schema=AddInputArgs,
    return_direct=False,
)
def add(a, b):
    """Add two numbers together and return the sum."""
    return a + b

def create_calc_tools():
    return [add]

file_tools = create_file_tools(root_dir=Path(__file__).parent / ".temp")
