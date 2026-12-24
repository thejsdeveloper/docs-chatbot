from collections import Counter
from functools import lru_cache

from langchain_core.documents import Document
from langchain_core.embeddings import Embeddings
from langchain_postgres import PGEngine, PGVectorStore
from sqlalchemy import Engine, create_engine, text

from chatbot.settings import get_settings

SCHEMA = """
CREATE EXTENSION IF NOT EXISTS vector; 
CREATE TABLE IF NOT EXISTS chunks (                                         
    id          text PRIMARY KEY,
    content     text NOT NULL,
    metadata    json NOT NULL,
    embedding   vector(1536) NOT NULL,                                      
    content_tsv tsvector GENERATED ALWAYS AS (to_tsvector('english', content)) STORED  
);
CREATE INDEX IF NOT EXISTS chunks_content_tsv ON chunks USING gin (content_tsv);
"""


@lru_cache
def get_engine() -> Engine:
    return create_engine(get_settings().database_url, pool_pre_ping=True)


def create_schema() -> None:
    with get_engine().begin() as conn:
        conn.execute(text(SCHEMA))


def count_chunks() -> int:
    with get_engine().connect() as conn:
        return conn.execute(text("SELECT count(*) FROM chunks")).scalar_one()


def get_store(embeddings_fns: Embeddings) -> PGVectorStore:
    engine = PGEngine.from_connection_string(
        get_settings().database_url, pool_pre_ping=True
    )

    return PGVectorStore.create_sync(
        engine=engine,
        embedding_service=embeddings_fns,
        table_name="chunks",
        id_column="id",
        content_column="content",
        embedding_column="embedding",
        metadata_json_column="metadata",
    )


def with_ids(chunks: list[Document]) -> list[Document]:
    seen: Counter[str] = Counter()
    for chunk in chunks:
        source = chunk.metadata["source"]
        chunk.id = f"{source}#{seen[source]}"
        seen[source] += 1
    return chunks
