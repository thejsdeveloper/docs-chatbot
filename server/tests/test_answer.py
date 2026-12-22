import asyncio

from langchain.messages import AIMessage
from langchain_core.documents import Document
from langchain_core.language_models import GenericFakeChatModel
from langchain_core.retrievers import BaseRetriever

from chatbot.answer import (
    ERROR_MESSAGE,
    answer_events,
    build_chain,
    format_docs,
    source_hits,
)

DOC = Document(
    "Call useState at the top level.",
    metadata={
        "source": "reference/react/useState.md",
        "title": "useState",
        "url": "https://react.dev/reference/react/useState",
    },
    id="reference/react/useState.md#2",
)


class FixedRetriever(BaseRetriever):
    docs: list[Document]

    def _get_relevant_documents(self, query: str) -> list[Document]:
        return self.docs


class BrokenRetriever(BaseRetriever):
    def _get_relevant_documents(self, query: str) -> list[Document]:
        raise RuntimeError("store is down")


def fake_chain(text: str):
    return build_chain(GenericFakeChatModel(messages=iter([AIMessage(text)])))


async def collect(question, retriever, chain):
    return [event async for event in answer_events(question, retriever, chain)]


def test_format_docs_labels_each_excerpt():
    text = format_docs([DOC])
    assert text.startswith('<doc title="useState" url="https://react.dev/')
    assert "Call useState at the top level." in text


def test_source_hits_match_the_web_contract():
    assert source_hits([DOC]) == [
        {
            "text": "Call useState at the top level.",
            "source": "reference/react/useState.md",
            "position": 2,
            "distance": None,
        }
    ]


def test_events_arrive_in_contract_order():
    chain = fake_chain("Call it at the top level.")
    events = asyncio.run(collect("q", FixedRetriever(docs=[DOC]), chain))

    names = [event.event for event in events]
    assert names[0] == "sources"
    assert names[-1] == "done"
    assert set(names[1:-1]) == {"token"}
    assert "".join(event.data for event in events[1:-1]) == "Call it at the top level."


def test_a_failure_becomes_an_error_event():
    events = asyncio.run(collect("q", BrokenRetriever(), fake_chain("unused")))

    assert [event.event for event in events] == ["error"]
    assert events[0].data == ERROR_MESSAGE
