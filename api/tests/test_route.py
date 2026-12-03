"""The router and the embedding cache, offline.

A fake `embed` puts every text on one of two axes, so which route wins is
arithmetic we control: no key, no cost, no model that quietly changes.
"""

from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

from rag import embeddings, main, route
from rag.constants import OFF_TOPIC_REPLY

ROUTES = {
    "cats": ("cat one", "cat two", "cat three"),
    "dogs": ("dog one", "dog two", "dog three"),
}


def fake_embed(texts: list[str]) -> list[list[float]]:
    return [[1.0, 0.0] if "cat" in text else [0.0, 1.0] for text in texts]


@pytest.fixture(autouse=True)
def no_network(monkeypatch):
    """`route` imported `embed` by name, so patch it in `route`'s namespace."""
    monkeypatch.setattr(route, "embed", fake_embed)
    # example_vectors remembers across tests. Start and end every test empty.
    route.example_vectors.cache_clear()
    yield
    route.example_vectors.cache_clear()


def test_a_question_leans_towards_the_route_it_sits_closest_to():
    assert route.scores("a cat question", ROUTES) == {"cats": 1.0, "dogs": 0.0}
    assert route.margin("a cat question", ROUTES, "cats") == 1.0
    assert route.margin("a cat question", ROUTES, "dogs") == -1.0


def test_embed_only_sends_texts_it_has_not_seen(monkeypatch):
    sent: list[list[str]] = []

    def create(model, input):
        sent.append(list(input))
        return SimpleNamespace(
            data=[SimpleNamespace(embedding=[float(len(t))]) for t in input]
        )

    fake = SimpleNamespace(embeddings=SimpleNamespace(create=create))
    monkeypatch.setattr(embeddings, "get_client", lambda: fake)
    monkeypatch.setattr(embeddings, "_cache", {})

    embeddings.embed(["a", "bb"])
    vectors = embeddings.embed(["bb", "ccc", "bb"])

    assert sent == [["a", "bb"], ["ccc"]]  # "bb" never went twice
    assert vectors == [[2.0], [3.0], [2.0]]  # still one vector per text, in order


def test_an_off_topic_question_is_refused_without_a_search(monkeypatch):
    monkeypatch.setattr(main, "is_off_topic", lambda question: True)
    monkeypatch.setattr(main, "retrieve", lambda *a, **kw: pytest.fail("searched"))

    response = TestClient(main.app).post(
        "/chat/stream", json={"question": "Any good pizza near me?"}
    )

    assert OFF_TOPIC_REPLY in response.text
    assert "event: done" in response.text
