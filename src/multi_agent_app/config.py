from dotenv import load_dotenv
from langchain_openai import ChatOpenAI


def init_env() -> None:
    load_dotenv(dotenv_path=".env", override=True)


def get_llm(model_name: str = "deepseek-chat", temperature: float = 0.0) -> ChatOpenAI:
    init_env()
    return ChatOpenAI(model_name=model_name, temperature=temperature)
