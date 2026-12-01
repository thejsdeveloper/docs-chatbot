from pathlib import Path
from typing import cast

import chromadb
from chromadb.api.types import Embeddings
from pydantic import BaseModel

from rag.chunker import chunk_markdown
from rag.constants import (
    CHROMA_PATH,
    CHUNK_OVERLAP,
    CHUNK_SIZE,
    COLLECTION_NAME,
    DEFAULT_K,
    DISTANCE_SPACE,
)
from rag.embeddings import embed

_client = None


class Hit(BaseModel):
    text: str
    source: str
    position: int
    # Cosine distance for a dense hit. A BM25 hit has a score on a different
    # scale, so it carries None rather than a number that looks comparable.
    distance: float | None = None


def get_collection() -> chromadb.Collection:
    """Open (once) and return the collection. Called from lifespan"""
    global _client
    if _client is None:
        _client = chromadb.PersistentClient(path=CHROMA_PATH)
    return _client.get_or_create_collection(
        COLLECTION_NAME, configuration={"hnsw": {"space": DISTANCE_SPACE}}
    )


def ingest(
    path: str,
    size: int = CHUNK_SIZE,
    overlap: int = CHUNK_OVERLAP,
    collection: chromadb.Collection | None = None,
    root: str | Path | None = None,
) -> int:
    """Ingest one file. Returns the number of chunks written.

    `source` is the path relative to the corpus root, not the bare filename:
    react.dev has nine `index.md` files plus five other duplicated basenames,
    which would collide on id and silently overwrite each other.
    """
    collection = collection or get_collection()
    source = str(Path(path).relative_to(root)) if root else Path(path).name
    chunks = chunk_markdown(Path(path).read_text(), size, overlap)
    if not chunks:
        return 0
    collection.upsert(
        ids=[f"{source}:{i}" for i in range(len(chunks))],
        embeddings=cast(Embeddings, embed(chunks)),
        documents=chunks,
        metadatas=[{"source": source, "position": i} for i in range(len(chunks))],
    )
    print(f"ingested {len(chunks)} chunks from {source}")
    return len(chunks)


def search(
    question: str,
    k: int = DEFAULT_K,
    where: dict | None = None,
    collection: chromadb.Collection | None = None,
) -> list[Hit]:
    return search_many([question], k=k, where=where, collection=collection)[0]


def search_many(
    questions: list[str],
    k: int = DEFAULT_K,
    where: dict | None = None,
    collection: chromadb.Collection | None = None,
) -> list[list[Hit]]:
    """One ranked list per question, from ONE embedding call and ONE query.

    Each embedding call is a network round trip (~570 ms measured), and its
    cost barely grows with the number of texts. Rewrite mode searches four
    queries, so embedding them together saves about three round trips.
    """
    collection = collection or get_collection()
    results = collection.query(
        query_embeddings=cast(Embeddings, embed(questions)),
        n_results=k,
        where=where,
    )

    documents = results["documents"]
    metadatas = results["metadatas"]
    distances = results["distances"]

    assert documents is not None and metadatas is not None and distances is not None

    return [
        [
            Hit(
                text=doc,
                distance=dist,
                source=str(meta["source"]),
                position=int(meta["position"]),  # type: ignore[arg-type]
            )
            # strict: Chroma returns three parallel lists. A length mismatch
            # would silently truncate the hits, so raise instead.
            for doc, meta, dist in zip(docs, metas, dists, strict=True)
        ]
        # One result row per question, in the order the questions were given.
        for docs, metas, dists in zip(documents, metadatas, distances, strict=True)
    ]
