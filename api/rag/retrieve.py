"""One entry point for every retrieval strategy, so they can be compared.

The default mode is the one the app serves. `rag.main` and `evals.collect`
both call `retrieve()` without a mode, so changing the default here changes
what is served and what is evaluated together.
"""

from concurrent.futures import ThreadPoolExecutor
from typing import Literal

import chromadb

from rag.classify import is_symptom
from rag.constants import CANDIDATE_K, REWRITE_EXTRA_K
from rag.fusion import rrf
from rag.lexical import get_index
from rag.rerank import rerank
from rag.rewrite import rewrite
from rag.store import Hit, search, search_many

Mode = Literal["dense", "lexical", "hybrid", "rerank", "rewrite", "routed"]


def retrieve(
    question: str,
    k: int,
    mode: Mode = "routed",
    collection: chromadb.Collection | None = None,
) -> list[Hit]:
    if mode == "dense":
        return search(question, k=k, collection=collection)
    if mode == "lexical":
        return get_index(collection).search(question, k)
    if mode == "routed":
        # Ask the classifier while the search runs: neither needs the other.
        with ThreadPoolExecutor(max_workers=1) as pool:
            symptom = pool.submit(is_symptom, question)
            # Hybrid with k = CANDIDATE_K is exactly rerank mode's pile.
            pile = retrieve(question, CANDIDATE_K, "hybrid", collection)
            if not symptom.result():
                return rerank(question, pile, k=k)
        # Only a symptom pays for the rewrite. Its own embedding is cached.
        return retrieve(question, k, "rewrite", collection)

    # The remaining modes build a wide shortlist from one or more queries.
    # Only "rewrite" asks the model for extra queries first.
    queries = rewrite(question) if mode == "rewrite" else [question]

    # All queries are embedded in one call: each call is a network round trip.
    dense_lists = search_many(queries, k=CANDIDATE_K, collection=collection)
    rankings: list[list[Hit]] = []
    for query, dense in zip(queries, dense_lists, strict=True):
        rankings.append(dense)
        rankings.append(get_index(collection).search(query, k=CANDIDATE_K))
    fused = rrf(*rankings)

    if mode == "hybrid":
        return fused[:k]
    pile = fused[:CANDIDATE_K]
    if mode == "rewrite":
        # rankings[0] and [1] are the original question's dense and BM25 lists.
        # Their fused top CANDIDATE_K is exactly the rerank-mode pile. Keep all
        # of it, so a rewrite can only ADD candidates, never push one out.
        pile = rrf(rankings[0], rankings[1])[:CANDIDATE_K]
        seen = {(h.source, h.position) for h in pile}
        extra = [h for h in fused if (h.source, h.position) not in seen]
        pile += extra[:REWRITE_EXTRA_K]
    # Rerank against what the user asked, not against a rewrite. The rewrites
    # only widen the pile; the user's words decide the order.
    return rerank(question, pile, k=k)
