import os

from dotenv import load_dotenv
from langchain_openrouter import ChatOpenRouter
from pydantic import SecretStr

load_dotenv()

CHAT_MODEL = "anthropic/claude-haiku-5.5"


def get_model() -> ChatOpenRouter:
    return ChatOpenRouter(
        model=CHAT_MODEL,
        api_key=SecretStr(os.environ["OPENROUTER_API_KEY_PERSONAL"]),
        app_title="docs-chatbot",
        max_tokens=400,
    )
