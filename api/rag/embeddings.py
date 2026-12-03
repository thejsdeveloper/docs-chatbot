import os

from dotenv import load_dotenv
from openai import OpenAI

from rag.constants import EMBED_CACHE_SIZE, EMBED_MODEL, OPENROUTER_BASE_URL

load_dotenv()

_client: OpenAI | None = None

# text -> vector, oldest entry first. A router embeds the question to pick a
# path, and retrieval embeds the same question again moments later. The second
# time is answered from here instead of from the network.
_cache: dict[str, list[float]] = {}


def get_client() -> OpenAI:
    """Built on first use, not at import.

    Importing this module must not require a key: the store tests exercise
    ingest and search with their own vectors and never reach the API.
    """
    global _client
    if _client is None:
        _client = OpenAI(
            base_url=OPENROUTER_BASE_URL,
            api_key=os.environ["OPENROUTER_API_KEY_PERSONAL"],
        )
    return _client


def embed(texts: list[str]) -> list[list[float]]:
    """One vector per text, in order.

    Only texts not seen before go to the API, and they go in ONE call, so a
    batch is still one round trip.
    """
    found = {text: _cache[text] for text in texts if text in _cache}
    # dict.fromkeys drops repeats and keeps order, like [...new Set(texts)].
    missing = [text for text in dict.fromkeys(texts) if text not in found]
    if missing:
        response = get_client().embeddings.create(model=EMBED_MODEL, input=missing)
        fresh = {
            text: item.embedding
            for text, item in zip(missing, response.data, strict=True)
        }
        found |= fresh
        _cache.update(fresh)
        # Ingest embeds thousands of chunks and never asks for them again.
        # Dropping the oldest entries keeps memory flat.
        while len(_cache) > EMBED_CACHE_SIZE:
            del _cache[next(iter(_cache))]
    return [found[text] for text in texts]
