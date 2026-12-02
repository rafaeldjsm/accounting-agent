from langchain_groq import ChatGroq
from accounting_agent import config


def get_llm(max_tokens: int = 1000):
    return ChatGroq(
        model=config.LLM_MODEL,
        api_key=config.GROQ_API_KEY,
        temperature=0,
        max_tokens=max_tokens,
    )