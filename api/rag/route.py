"""Choose a path for a question before any search runs. No model call.

A route is a name plus a handful of example questions. The router embeds the
examples once, embeds the question, and picks the route whose examples the
question sits closest to. Retrieval embeds the same question moments later,
and `embed()` answers that from its cache, so routing adds no round trip.
"""

from functools import cache

from rag.constants import OFF_TOPIC_MARGIN
from rag.embeddings import embed

# route name -> example questions. Tuples, not lists: `example_vectors` is
# cached by its argument, and a cache key must be immutable.
Routes = dict[str, tuple[str, ...]]

TOPIC_ROUTES: Routes = {
    "react": (
        "How do I share state between two components?",
        "What does useEffect do?",
        "Why does my component re-render so often?",
        "How do I fetch data in a React component?",
        "What are props?",
        "How do I handle a form submit in React?",
        "What is JSX?",
        "How do I render a list of items?",
        "My state update is not showing on screen.",
        "What is a ref used for?",
    ),
    "off_topic": (
        "What's the weather like in London today?",
        "Write me a poem about the sea.",
        "How do I center a div with CSS?",
        "How do I reverse a list in Python?",
        "What is the capital of Australia?",
        "Explain how Kubernetes pods work.",
        "Tell me a joke.",
        "How do I set up a Postgres database?",
        "What is the best laptop for programming?",
        "How do Vue computed properties work?",
    ),
}

# A route's score is the mean of its TOP closest examples, so one lucky
# example cannot decide on its own.
TOP = 3


@cache
def example_vectors(examples: tuple[str, ...]) -> list[list[float]]:
    """Embedded on first use, then served from memory for the process."""
    return embed(list(examples))


def similarity(a: list[float], b: list[float]) -> float:
    """Cosine similarity. These embeddings have length 1, so it is a dot product."""
    return sum(x * y for x, y in zip(a, b, strict=True))


def scores(question: str, routes: Routes) -> dict[str, float]:
    """Each route's score for this question. Higher means closer."""
    vector = embed([question])[0]
    result: dict[str, float] = {}
    for name, examples in routes.items():
        sims = sorted(
            (similarity(vector, ex) for ex in example_vectors(examples)),
            reverse=True,
        )
        result[name] = sum(sims[:TOP]) / TOP
    return result


def margin(question: str, routes: Routes, towards: str) -> float:
    """How much closer the question sits to `towards` than to the best other
    route. Above zero, it leans towards `towards`."""
    s = scores(question, routes)
    return s[towards] - max(score for name, score in s.items() if name != towards)


def is_off_topic(question: str) -> bool:
    return margin(question, TOPIC_ROUTES, "off_topic") > OFF_TOPIC_MARGIN


def warm(routes: Routes) -> None:
    """Embed every route's examples now, so the first user does not wait."""
    for examples in routes.values():
        example_vectors(examples)
