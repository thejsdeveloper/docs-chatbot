from langchain_core.documents import Document
from langchain_core.embeddings import DeterministicFakeEmbedding
from langchain_core.retrievers import BaseRetriever

from chatbot.retrieve import HybridRetriever, KeywordRetriever, fuse
from chatbot.store import get_engine, get_store


def doc(doc_id: str, text: str = "") -> Document:
    return Document(text or doc_id, id=doc_id)


class FixedRetriever(BaseRetriever):
    docs: list[Document]

    def _get_relevant_documents(self, query: str) -> list[Document]:
        return self.docs


def test_keyword_retriever_matches_any_word_and_keeps_ids(test_db):
    get_store(DeterministicFakeEmbedding(size=1536)).add_documents(
        [
            doc("a", "Effects run after render."),
            doc("b", "The caveats of `useState(initialState)`."),
            doc("c", "useState returns a pair."),
        ]
    )
    retriever = KeywordRetriever(engine=get_engine())
    assert [d.id for d in retriever.invoke("what are useState caveats?")] == ["b", "c"]


def test_fuse_rewards_documents_both_lists_agree_on():
    first = [doc("a"), doc("b"), doc("c")]
    second = [doc("c"), doc("d"), doc("b")]
    assert [d.id for d in fuse([first, second])] == ["c", "b", "a", "d"]


def test_hybrid_merges_retrievers_and_cuts_to_k():
    hybrid = HybridRetriever(
        retrievers=[
            FixedRetriever(docs=[doc("a"), doc("b")]),
            FixedRetriever(docs=[doc("b"), doc("c")]),
        ],
        k=2,
    )
    assert [d.id for d in hybrid.invoke("anything")] == ["b", "a"]
