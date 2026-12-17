from langchain_core.documents import Document
from langchain_core.embeddings import DeterministicFakeEmbedding

from chatbot.store import get_store, with_ids


def chunks():
    return with_ids(
        [
            Document("useState adds state.", metadata={"source": "a.md"}),
            Document("It returns a pair.", metadata={"source": "a.md"}),
            Document("useRef holds a value.", metadata={"source": "b.md"}),
        ]
    )


def test_ids_count_up_within_each_page():
    assert [c.id for c in chunks()] == ["a.md#0", "a.md#1", "b.md#0"]


def test_adding_the_same_chunks_twice_does_not_duplicate(tmp_path):
    store = get_store(DeterministicFakeEmbedding(size=8), persist_dir=str(tmp_path))
    store.add_documents(chunks())
    store.add_documents(chunks())
    assert len(store.get()["ids"]) == 3


def test_search_returns_metadata_and_a_distance(tmp_path):
    store = get_store(DeterministicFakeEmbedding(size=8), persist_dir=str(tmp_path))
    store.add_documents(chunks())
    doc, distance = store.similarity_search_with_score("useRef holds a value.", k=1)[0]
    assert doc.id == "b.md#0"
    assert doc.metadata["source"] == "b.md"
    assert distance < 0.01
