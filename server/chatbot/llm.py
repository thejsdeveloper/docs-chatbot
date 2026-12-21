import os

from dotenv import load_dotenv
from langchain_openai import OpenAIEmbeddings
from langchain_openrouter import ChatOpenRouter
from pydantic import SecretStr

from chatbot.rerank import OpenRouterReranker

load_dotenv()

CHAT_MODEL = "anthropic/claude-haiku-5.5"
EMBEDDING_MODEL = "openai/text-embedding-3-small"
RERANK_MODEL = "cohere/rerank-5-fast"


def get_model() -> ChatOpenRouter:
    return ChatOpenRouter(
        model=CHAT_MODEL,
        api_key=SecretStr(os.environ["OPENROUTER_API_KEY_PERSONAL"]),
        app_title="docs-chatbot",
        max_tokens=400,
    )


def get_embeddings() -> OpenAIEmbeddings:
    return OpenAIEmbeddings(
        model=EMBEDDING_MODEL,
        base_url="https://openrouter.ai/api/v1",
        api_key=SecretStr(os.environ["OPENROUTER_API_KEY_PERSONAL"]),
        default_headers={"X-Title": "docs-chatbot"},
    )


def get_reranker(top_n: int = 4) -> OpenRouterReranker:
    return OpenRouterReranker(
        api_key=SecretStr(os.environ["OPENROUTER_API_KEY_PERSONAL"]),
        model=RERANK_MODEL,
        top_n=top_n,
    )
