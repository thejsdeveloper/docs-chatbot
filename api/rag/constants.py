"""Tunables shared across the pipeline.

Only values worth changing from one place live here. Regexes and the component
list in `clean.py` stay put: they are part of that module's logic, not knobs.
"""

# --- OpenRouter -------------------------------------------------------------
OPENROUTER_BASE_URL = "https://openrouter.ai/api/v1"
EMBED_MODEL = "openai/text-embedding-3-small"
CHAT_MODEL = "anthropic/claude-haiku-4.5"
REWRITE_MODEL = "anthropic/claude-haiku-4.5"
MAX_REWRITES = 3
MAX_OUTPUT_TOKENS = 800

# --- Vector store -----------------------------------------------------------
CHROMA_PATH = "./chroma"
COLLECTION_NAME = "docs"
# Embeddings are normalised, so cosine keeps distances in a readable 0-2 range.
DISTANCE_SPACE = "cosine"

# --- Chunking ---------------------------------------------------------------
CHUNK_SIZE = 400
CHUNK_OVERLAP = 50
# `####` earns its place: react.dev states its comparisons at h4 ("Fetching
# data with `useEffect`"). Stopping at `###` left those chunks labelled with the
# *other* side of the comparison ("Reading a Promise with `use`"), so the
# breadcrumb mislabelled them rather than merely omitting detail.
HEADERS_TO_SPLIT_ON = [
    ("#", "title"),
    ("##", "section"),
    ("###", "subsection"),
    ("####", "subsubsection"),
]

# --- Retrieval --------------------------------------------------------------
# `search()`'s own default; the API asks for more because the answer prompt has
# room for the extra context.
DEFAULT_K = 3
CHAT_K = 4

# How many candidates each first-stage search returns before fusion and
# reranking. Wide on purpose: a page at rank 40 is still in reach here, and
# only the top CHAT_K survive to the prompt.
CANDIDATE_K = 50
# Rewrite mode keeps the original question's whole CANDIDATE_K pile and adds
# up to this many chunks that only the rewrites found. Without the guarantee,
# fusing eight lists pushed original-only chunks out of the pile (g28).
REWRITE_EXTRA_K = 25
RERANK_MODEL = "voyageai/rerank-2.5"

# --- Ingestion --------------------------------------------------------------
DEFAULT_CORPUS_DIR = "corpus"

# --- HTTP -------------------------------------------------------------------
CORS_ORIGINS = ["http://localhost:3000"]


# --- Routing ----------------------------------------------------------------
# How many embedded texts `embed()` remembers. Questions and route examples
# are a few hundred at most; ingest overflows it and that is fine.
EMBED_CACHE_SIZE = 1024

# How much closer a question must sit to the off-topic examples than to the
# React ones before the app refuses it. 0.0 means "closer at all". Raise it
# to refuse less often.
OFF_TOPIC_MARGIN = 0.0

# Starts with the exact refusal sentence from `rag/answer.py`, so the eval
# checks count it as a refusal like any other.
OFF_TOPIC_REPLY = (
    "I don't know based on the documents. "
    "I only answer questions about React, from the react.dev docs."
)

# The symptom route asks Jev, TypeSafe's classification model, via OpenRouter.
# It answers a multiple-choice question with a probability per option and
# writes no text. Pinned: probabilities can shift between releases.
CLASSIFY_URL = "https://openrouter.ai/api/alpha/decisions"
CLASSIFY_MODEL = "typesafe/jev-1.13"

# How sure Jev must be that a question describes a symptom before that
# question pays for a rewrite. Raise it to rewrite less often.
SYMPTOM_THRESHOLD = 0.5


# --- Agent ------------------------------------------------------------------
# The most model calls one question may make while it can still search. When
# it is reached, one more call writes the answer with the tools turned off.
# Measured on the golden set: no question needed more than 4.
AGENT_MAX_STEPS = 4
