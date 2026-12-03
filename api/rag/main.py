import os
from collections.abc import AsyncIterable
from contextlib import asynccontextmanager

from dotenv import load_dotenv
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.sse import EventSourceResponse, ServerSentEvent
from openai import AsyncOpenAI
from pydantic import BaseModel

from rag.answer import SYSTEM, build_prompt
from rag.constants import (
    CHAT_K,
    CHAT_MODEL,
    CORS_ORIGINS,
    MAX_OUTPUT_TOKENS,
    OFF_TOPIC_REPLY,
    OPENROUTER_BASE_URL,
)
from rag.lexical import get_index
from rag.retrieve import retrieve
from rag.route import TOPIC_ROUTES, is_off_topic, warm
from rag.store import get_collection

# Stated here rather than inherited from `rag.embeddings`' import side effect:
# the key below is this module's dependency, so this module loads the .env.
load_dotenv()

resources: dict = {}
_llm: AsyncOpenAI | None = None


def get_llm() -> AsyncOpenAI:
    """Built on first use, not at import. Mirrors `embeddings.get_client()`.

    Importing this module must not require a key, so that `TestClient(app)`
    and offline schema generation work without one.
    """
    global _llm
    if _llm is None:
        _llm = AsyncOpenAI(
            base_url=OPENROUTER_BASE_URL,
            api_key=os.environ["OPENROUTER_API_KEY_PERSONAL"],
        )
    return _llm


@asynccontextmanager
async def lifespan(app: FastAPI):
    resources["collection"] = get_collection()
    get_index(resources["collection"])
    warm(TOPIC_ROUTES)
    print(f"ready: {resources['collection'].count()} chunks")
    yield
    resources.clear()


app = FastAPI(title="React Docs Chatbot", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=CORS_ORIGINS,
    allow_methods=["*"],
    allow_headers=["*"],
)


class Ask(BaseModel):
    question: str
    k: int = CHAT_K


@app.get("/health")
async def health() -> dict:
    return {"ok": True, "chunks": resources["collection"].count()}


@app.post("/chat/stream", response_class=EventSourceResponse)
async def chat_stream(req: Ask) -> AsyncIterable[ServerSentEvent]:
    if is_off_topic(req.question):
        # Same three events the client always gets, in the same order, so the
        # web app needs no change. No search runs and no model is called.
        yield ServerSentEvent(data=[], event="sources")
        yield ServerSentEvent(data=OFF_TOPIC_REPLY, event="token")
        yield ServerSentEvent(raw_data="[DONE]", event="done")
        return

    hits = retrieve(req.question, k=req.k, collection=resources["collection"])
    yield ServerSentEvent(data=[h.model_dump() for h in hits], event="sources")
    prompt = build_prompt(req.question, [h.text for h in hits])

    try:
        async with get_llm().responses.stream(
            model=CHAT_MODEL,
            max_output_tokens=MAX_OUTPUT_TOKENS,
            instructions=SYSTEM,
            input=prompt,
        ) as stream:
            async for event in stream:
                if event.type == "response.output_text.delta":
                    yield ServerSentEvent(data=event.delta, event="token")
    # Deliberate catch-all: this is the stream boundary. Anything that escapes
    # here truncates the SSE response with no error event, so the client would
    # just see the stream stop. Log the real thing, show a safe thing.
    except Exception as exc:  # noqa: BLE001
        print(f"stream failed: {exc!r}")
        yield ServerSentEvent(data="Sorry, the answer stream failed.", event="error")

    yield ServerSentEvent(raw_data="[DONE]", event="done")
