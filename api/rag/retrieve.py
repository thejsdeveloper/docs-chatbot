"""One entry point for every retrieval strategy, so they can be compared.

The default mode is the one the app serves. `rag.main` and `evals.collect`
both call `retrieve()` without a mode, so changing the default here changes
what is served and what is evaluated together.
"""

from typing import Literal

import chromadb

from rag.constants import CANDIDATE_K
from rag.fusion import rrf
from rag.lexical import get_index
from rag.rerank import rerank
from rag.rewrite import rewrite
from rag.store import Hit, search

Mode = Literal["dense", "lexical", "hybrid", "rerank", "rewrite"]


def retrieve(
    question: str,
    k: int,
    mode: Mode = "rerank",
    collection: chromadb.Collection | None = None,
) -> list[Hit]:
    if mode == "dense":
        return search(question, k=k, collection=collection)
    if mode == "lexical":
        return get_index(collection).search(question, k)

    # The remaining modes build a wide shortlist from one or more queries.
    # Only "rewrite" asks the model for extra queries first.
    queries = rewrite(question) if mode == "rewrite" else [question]

    rankings: list[list[Hit]] = []
    for query in queries:
        rankings.append(search(query, k=CANDIDATE_K, collection=collection))
        rankings.append(get_index(collection).search(query, k=CANDIDATE_K))
    fused = rrf(*rankings)

    if mode == "hybrid":
        return fused[:k]
    # Rerank against what the user asked, not against a rewrite. The rewrites
    # only decide what gets into the pile; the user's words decide the order.
    return rerank(question, fused[:CANDIDATE_K], k=k)
