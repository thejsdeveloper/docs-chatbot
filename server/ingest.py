import time

from chatbot.llm import get_embeddings
from chatbot.loader import ReactDocsLoader
from chatbot.split import split_documents
from chatbot.store import count_chunks, create_schema, get_store, with_ids

BATCH = 500

chunks = with_ids(split_documents(ReactDocsLoader("corpus").load()))
create_schema()
store = get_store(get_embeddings())

start = time.perf_counter()
for i in range(0, len(chunks), BATCH):
    store.add_documents(chunks[i : i + BATCH])
    print(f"stored {min(i + BATCH, len(chunks))} / {len(chunks)}")

seconds = time.perf_counter() - start
print(f"done in {seconds:.0f}s,  the table holds {count_chunks()} chunks")
