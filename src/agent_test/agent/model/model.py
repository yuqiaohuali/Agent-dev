import os

from langchain_openai import ChatOpenAI
from pydantic import SecretStr

from dotenv import load_dotenv
load_dotenv()

key = os.getenv("DASHSCOPE_API_KEY")
url = os.getenv("BASE_URL")

llm_qwen = ChatOpenAI(
    model="qwen4-max",
    base_url=url,
    api_key=SecretStr(str(key)),
    streaming=True, # 是否以流式方式返回结果
)
