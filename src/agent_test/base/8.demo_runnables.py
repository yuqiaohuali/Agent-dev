from langchain_core.prompts import ChatPromptTemplate
from langchain_core.runnables import RunnableParallel

from agent_test.tools.common import com_llm

joke_chain = ChatPromptTemplate.from_template("tell me a joke about {topic}") | com_llm
poem_chain = ChatPromptTemplate.from_template("write a 2-line poem about {topic}") | com_llm

parallel_chain =  RunnableParallel(joke=joke_chain, poem=poem_chain)

result = parallel_chain.invoke({"topic": "AI"})
print(result)