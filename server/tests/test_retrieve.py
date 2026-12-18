from langchain_core.documents import Document
from langchain_core.retrievers import BaseRetriever

from chatbot.retrieve import HybridRetriever, KeywordRetriever, fuse, tokenize


def doc(doc_id: str, text: str = "") -> Document:
    return Document(text or doc_id, id=doc_id)


class FixedRetriever(BaseRetriever):
    docs: list[Document]

    def _get_relevant_documents(self, query: str) -> list[Document]:
        return self.docs


def test_tokenize_lowercases_and_drops_punctuation():
    assert tokenize("`useState(initialState)` caveats!") == [
        "usestate",
        "initialstate",
        "caveats",
    ]


def test_keyword_retriever_ranks_the_exact_word_first():
    docs = [
        doc("a", "Effects run after render."),
        doc("b", "useState returns a pair."),
        doc("c", "Refs hold a value."),
    ]
    retriever = KeywordRetriever.from_documents(docs, k=1)
    assert [d.id for d in retriever.invoke("useState")] == ["b"]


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
