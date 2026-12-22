from collections.abc import AsyncGenerator, AsyncIterable
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.sse import EventSourceResponse, ServerSentEvent
from pydantic import BaseModel, Field

from chatbot.answer import answer_events, build_chain
from chatbot.llm import get_embeddings, get_model, get_reranker
from chatbot.rerank import get_reranked_retriever
from chatbot.settings import get_settings
from chatbot.store import get_store

resources = {}


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None]:
    store = get_store(get_embeddings())
    resources["retriever"] = get_reranked_retriever(store, get_reranker())
    resources["chain"] = build_chain(get_model())
    yield
    resources.clear()


app = FastAPI(lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=get_settings().cors_origins,
    allow_methods=["POST"],
    allow_headers=["Content-Type"],
)


class ChatRequest(BaseModel):
    question: str = Field(min_length=1, max_length=2000)


@app.get("/health")
async def health() -> dict:
    return {"status": "ok"}


@app.post("/chat/stream", response_class=EventSourceResponse)
async def chat_stream(req: ChatRequest) -> AsyncIterable[ServerSentEvent]:
    async for event in answer_events(
        req.question, resources["retriever"], resources["chain"]
    ):
        yield event
