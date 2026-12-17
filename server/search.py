import sys

from chatbot.llm import get_embeddings
from chatbot.store import get_store

question = " ".join(sys.argv[1:])
store = get_store(get_embeddings())

for doc, distance in store.similarity_search_with_score(question, k=4):
    heading = doc.metadata.get("h3") or doc.metadata.get("h2") or ""
    print(f"{distance:.3f}  {doc.id}  {heading}")
    print(f"       {doc.metadata['url']}")
