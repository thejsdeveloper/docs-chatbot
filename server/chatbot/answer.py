import logging
from collections.abc import AsyncIterator

from fastapi.sse import ServerSentEvent
from langchain_core.documents import Document
from langchain_core.language_models import BaseChatModel
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.retrievers import BaseRetriever
from langchain_core.runnables import Runnable

logger = logging.getLogger(__name__)

ERROR_MESSAGE = "Something went wrong. Please try again."

SYSTEM = """You answer questions about React using only the documentation excerpts \
the user provides. If the excerpts do not contain the answer, say that you could not \
find it in the React docs. Answer directly, without mentioning the excerpts. Keep \
answers short, and show code only when it helps."""


HUMAN = """Documentation excerpts:

{context}

Question: {question}"""


PROMPT = ChatPromptTemplate.from_messages([("system", SYSTEM), ("human", HUMAN)])


def format_docs(docs: list[Document]) -> str:
    return "\n\n".join(
        f'<doc title="{doc.metadata["title"]}" url="{doc.metadata["url"]}">\n'
        f"{doc.page_content}\n</doc>"
        for doc in docs
    )


def build_chain(model: BaseChatModel) -> Runnable:
    return PROMPT | model


def source_hits(docs: list[Document]) -> list[dict]:
    return [
        {
            "text": doc.page_content,
            "source": doc.metadata["source"],
            "position": int(doc.id.rsplit("#", 1)[1]) if doc.id else 0,
            "distance": None,
        }
        for doc in docs
    ]


async def answer_events(
    question: str, retriever: BaseRetriever, chain: Runnable
) -> AsyncIterator[ServerSentEvent]:
    try:
        docs = await retriever.ainvoke(question)
        yield ServerSentEvent(data=source_hits(docs), event="sources")
        inputs = {"context": format_docs(docs), "question": question}
        async for chunk in chain.astream(inputs):
            if chunk.text:
                yield ServerSentEvent(data=chunk.text, event="token")
    except Exception:
        logger.exception("answering failed")
        yield ServerSentEvent(data=ERROR_MESSAGE, event="error")
        return
    yield ServerSentEvent(raw_data="[DONE]", event="done")
