import re
from typing import Self

from langchain_chroma import Chroma
from langchain_core.documents import Document
from langchain_core.retrievers import BaseRetriever
from rank_bm25 import BM25Okapi

RRF_K = 60
FETCH_K = 20


def tokenize(text: str) -> list[str]:
    return re.findall(r"\w+", text.lower())


class KeywordRetriever(BaseRetriever):
    docs: list[Document]
    bm25: BM25Okapi
    k: int = 4

    @classmethod
    def from_documents(cls, docs: list[Document], k: int = 4) -> Self:
        bm25 = BM25Okapi([tokenize(doc.page_content) for doc in docs])
        return cls(docs=docs, bm25=bm25, k=k)

    def _get_relevant_documents(self, query: str) -> list[Document]:
        scores = self.bm25.get_scores(tokenize(query))
        best = sorted(range(len(self.docs)), key=lambda i: scores[i], reverse=True)
        return [self.docs[i] for i in best[: self.k]]


def fuse(rankings: list[list[Document]]) -> list[Document]:
    scores: dict[str, float] = {}
    by_id: dict[str, Document] = {}

    for ranking in rankings:
        for rank, doc in enumerate(ranking, start=1):
            doc_id = doc.id
            if doc_id is None:
                raise ValueError("fuse() needs documents with ids; see store.with_ids")
            scores[doc_id] = scores.get(doc_id, 0.0) + 1 / (RRF_K + rank)
            by_id[doc_id] = doc

    best = sorted(scores, key=lambda doc_id: scores[doc_id], reverse=True)
    return [by_id[doc_id] for doc_id in best]


class HybridRetriever(BaseRetriever):
    retrievers: list[BaseRetriever]
    k: int = 4

    def _get_relevant_documents(self, query: str) -> list[Document]:
        rankings = [retriever.invoke(query) for retriever in self.retrievers]
        return fuse(rankings)[: self.k]


def stored_documents(store: Chroma) -> list[Document]:
    data = store.get()
    return [
        Document(text, metadata=meta, id=doc_id)
        for doc_id, text, meta in zip(
            data["ids"], data["documents"], data["metadatas"], strict=True
        )
    ]


def get_retriever(store: Chroma, k: int = 4) -> HybridRetriever:
    dense = store.as_retriever(search_kwargs={"k": FETCH_K})
    keyword = KeywordRetriever.from_documents(stored_documents(store), k=FETCH_K)
    return HybridRetriever(retrievers=[dense, keyword], k=k)
