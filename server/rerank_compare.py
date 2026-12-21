import sys
import time

from chatbot.llm import get_embeddings, get_reranker
from chatbot.rerank import get_reranked_retriever
from chatbot.store import get_store

QUESTIONS = sys.argv[1:] or [
    "useState caveats",
    "why does my state not update immediately after setState",
    "how do I read a ref during rendering",
]

reranked = get_reranked_retriever(get_store(get_embeddings()), get_reranker())
hybrid = reranked.retriever

for question in QUESTIONS:
    print(question)
    print("  hybrid:")
    for rank, doc in enumerate(hybrid.invoke(question)[:4], start=1):
        print(f"    {rank}. {doc.id}")
    start = time.perf_counter()
    docs = reranked.invoke(question)
    elapsed = time.perf_counter() - start
    print(f"  reranked ({elapsed:.1f} s):")
    for rank, doc in enumerate(docs, start=1):
        score = doc.metadata.get("relevance_score", 0.0)
        print(f"    {rank}. {score:.3f}  {doc.id}")
