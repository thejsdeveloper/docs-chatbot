from langchain_core.documents import Document
from langchain_core.retrievers import BaseRetriever
from langchain_core.vectorstores import VectorStore
from sqlalchemy import Engine, text

from chatbot.store import get_engine

RRF_K = 60
FETCH_K = 20

KEYWORD_SQL = text("""
WITH q AS (
    SELECT CAST(
        replace(CAST(plainto_tsquery('english', :question) AS text), '&', '|')  
        AS tsquery
    ) AS query
)
SELECT id, content, metadata
FROM chunks, q
WHERE content_tsv @@ query                                                  
ORDER BY ts_rank(content_tsv, query) DESC, id                               
LIMIT :k
""")


class KeywordRetriever(BaseRetriever):
    engine: Engine
    k: int = 4

    def _get_relevant_documents(self, query: str) -> list[Document]:
        with self.engine.connect() as conn:
            rows = conn.execute(KEYWORD_SQL, {"question": query, "k": self.k})
            return [
                Document(row.content, metadata=row.metadata, id=row.id) for row in rows
            ]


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


def get_retriever(store: VectorStore, k: int = 4) -> HybridRetriever:
    dense = store.as_retriever(search_kwargs={"k": FETCH_K})
    keyword = KeywordRetriever(engine=get_engine(), k=FETCH_K)
    return HybridRetriever(retrievers=[dense, keyword], k=k)
