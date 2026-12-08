from langchain_ollama import ChatOllama

if __name__ == "__main__":
    llm = ChatOllama(
        model="gpt-oss:20b",
        temperature=0,
    )
    # resp = llm.invoke("你是谁？")
    # print(resp)

    messages = [
        (
            "system",
            "You are a helpful assistant that translates English to French. Translate the user sentence.",
        ),
        ("human", "I love programming."),
    ]
    # ai_msg = llm.invoke(messages)
    # print(ai_msg)
    # print(ai_msg.content_blocks)

    resp = llm.stream(messages)
    for chunk in resp:
        print(chunk.content, end="")


