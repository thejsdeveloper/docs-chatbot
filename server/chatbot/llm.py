from langchain_openai import OpenAIEmbeddings
from langchain_openrouter import ChatOpenRouter

from chatbot.rerank import OpenRouterReranker
from chatbot.settings import get_settings


def get_model() -> ChatOpenRouter:
    settings = get_settings()
    return ChatOpenRouter(
        model=settings.chat_model,
        api_key=settings.openrouter_api_key_personal,
        app_title="docs-chatbot",
        max_tokens=settings.max_tokens,
    )


def get_embeddings() -> OpenAIEmbeddings:
    settings = get_settings()
    return OpenAIEmbeddings(
        model=settings.embedding_model,
        base_url="https://openrouter.ai/api/v1",
        api_key=settings.openrouter_api_key_personal,
        default_headers={"X-Title": "docs-chatbot"},
    )


def get_reranker(top_n: int = 4) -> OpenRouterReranker:
    settings = get_settings()
    return OpenRouterReranker(
        api_key=settings.openrouter_api_key_personal,
        model=settings.rerank_model,
        top_n=top_n,
    )
