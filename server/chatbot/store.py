from collections import Counter

from langchain_chroma import Chroma
from langchain_core.documents import Document
from langchain_core.embeddings import Embeddings

COLLECTION = "react_docs"
PERSIST_DIR = "chroma"


def get_store(embeddings_fns: Embeddings, persist_dir: str = PERSIST_DIR) -> Chroma:
    return Chroma(
        collection_name=COLLECTION,
        embedding_function=embeddings_fns,
        persist_directory=persist_dir,
        collection_configuration={"hnsw": {"space": "cosine"}},
    )


def with_ids(chunks: list[Document]) -> list[Document]:
    seen: Counter[str] = Counter()
    for chunk in chunks:
        source = chunk.metadata["source"]
        chunk.id = f"{source}#{seen[source]}"
        seen[source] += 1
    return chunks
