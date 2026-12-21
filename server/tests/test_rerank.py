from collections.abc import Sequence

from langchain_core.callbacks import Callbacks
from langchain_core.documents import BaseDocumentCompressor, Document
from langchain_core.retrievers import BaseRetriever
from pydantic import SecretStr

from chatbot.rerank import OpenRouterReranker, RerankRetriever, apply_ranking


def make_docs(*ids: str) -> list[Document]:
    return [
        Document(f"text of {doc_id}", metadata={"source": doc_id}, id=doc_id)
        for doc_id in ids
    ]


class FixedRetriever(BaseRetriever):
    docs: list[Document]

    def _get_relevant_documents(self, query: str) -> list[Document]:
        return self.docs


class ReverseCompressor(BaseDocumentCompressor):
    seen_query: str = ""

    def compress_documents(
        self,
        documents: Sequence[Document],
        query: str,
        callbacks: Callbacks | None = None,
    ) -> Sequence[Document]:
        self.seen_query = query
        return list(reversed(documents))[:2]


def test_apply_ranking_reorders_and_keeps_ids():
    docs = make_docs("a", "b", "c")
    results = [
        {"index": 2, "relevance_score": 0.9},
        {"index": 0, "relevance_score": 0.4},
    ]

    ranked = apply_ranking(docs, results)

    assert [doc.id for doc in ranked] == ["c", "a"]
    assert ranked[0].metadata == {"source": "c", "relevance_score": 0.9}
    assert "relevance_score" not in docs[2].metadata


def test_rerank_retriever_passes_the_query_to_the_compressor():
    compressor = ReverseCompressor()
    retriever = RerankRetriever(
        retriever=FixedRetriever(docs=make_docs("a", "b", "c")),
        compressor=compressor,
    )

    docs = retriever.invoke("useState caveats")

    assert [doc.id for doc in docs] == ["c", "b"]
    assert compressor.seen_query == "useState caveats"


def test_reranker_falls_back_to_retriever_order_when_the_call_fails(caplog):
    reranker = OpenRouterReranker(
        api_key=SecretStr("not-used"),
        model="any",
        top_n=2,
        url="http://127.0.0.1:9/rerank",
    )

    docs = reranker.compress_documents(make_docs("a", "b", "c"), "question")

    assert [doc.id for doc in docs] == ["a", "b"]
    assert "rerank failed" in caplog.text
