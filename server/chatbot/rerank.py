import logging
from collections.abc import Sequence

import httpx
from langchain_core.callbacks import Callbacks
from langchain_core.documents import BaseDocumentCompressor, Document
from langchain_core.retrievers import BaseRetriever
from langchain_core.vectorstores import VectorStore
from pydantic import SecretStr

from chatbot.retrieve import get_retriever

logger = logging.getLogger(__name__)

RERANK_URL = "https://openrouter.ai/api/v1/rerank"


def apply_ranking(documents: Sequence[Document], results: list[dict]) -> list[Document]:
    ranked = []
    for result in results:
        doc = documents[result["index"]]
        metadata = {**doc.metadata, "relevance_score": result["relevance_score"]}
        ranked.append(doc.model_copy(update={"metadata": metadata}))
    return ranked


class OpenRouterReranker(BaseDocumentCompressor):
    api_key: SecretStr
    model: str
    top_n: int = 4
    url: str = RERANK_URL
    timeout: float = 3.0

    def compress_documents(
        self,
        documents: Sequence[Document],
        query: str,
        callbacks: Callbacks | None = None,
    ) -> Sequence[Document]:
        if not documents:
            return []
        try:
            response = httpx.post(
                self.url,
                headers={"Authorization": f"Bearer {self.api_key.get_secret_value()}"},
                json={
                    "model": self.model,
                    "query": query,
                    "documents": [doc.page_content for doc in documents],
                    "top_n": self.top_n,
                },
                timeout=self.timeout,
            )
            response.raise_for_status()
        except httpx.HTTPError as error:
            logger.warning("rerank failed, keeping the retriever's order: %r", error)
            return list(documents[: self.top_n])
        return apply_ranking(documents, response.json()["results"])


class RerankRetriever(BaseRetriever):
    retriever: BaseRetriever
    compressor: BaseDocumentCompressor

    def _get_relevant_documents(self, query: str) -> list[Document]:
        candidates = self.retriever.invoke(query)
        return list(self.compressor.compress_documents(candidates, query))


CANDIDATES = 20


def get_reranked_retriever(
    store: VectorStore, reranker: BaseDocumentCompressor
) -> RerankRetriever:
    hybrid_retriever = get_retriever(store, k=CANDIDATES)
    return RerankRetriever(retriever=hybrid_retriever, compressor=reranker)
