import sys

from chatbot.llm import get_embeddings
from chatbot.retrieve import get_retriever
from chatbot.store import get_store

QUESTIONS = sys.argv[1:] or [
    "useState caveats",
    "what are the caveats of useState",
    "my effect runs twice in development",
]

hybrid = get_retriever(get_store(get_embeddings()))
dense, keyword = hybrid.retrievers

for name, retriever in [("dense", dense), ("keyword", keyword), ("hybrid", hybrid)]:
    print(f"== {name}")
    for question, docs in zip(QUESTIONS, retriever.batch(QUESTIONS), strict=True):
        print(f"  {question}")
        for rank, doc in enumerate(docs[:4], start=1):
            print(f"    {rank}. {doc.id}")
