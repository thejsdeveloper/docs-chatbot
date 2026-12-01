"""Query rewriting, offline. The model is faked at the HTTP boundary, so the
request the OpenAI SDK builds and the parse it does are both real.
"""

import json

import httpx
import openai
import pytest

from rag import retrieve as retrieve_module
from rag import rewrite as rewrite_module
from rag.store import Hit


def fake_client(handler) -> openai.OpenAI:
    return openai.OpenAI(
        api_key="test",
        base_url="https://openrouter.test/api/v1",
        http_client=httpx.Client(transport=httpx.MockTransport(handler)),
        max_retries=0,
    )


def chat_reply(content: str) -> httpx.Response:
    """The smallest chat.completions response the SDK will parse."""
    return httpx.Response(
        200,
        json={
            "id": "x",
            "object": "chat.completion",
            "created": 0,
            "model": "m",
            "choices": [
                {
                    "index": 0,
                    "finish_reason": "stop",
                    "message": {"role": "assistant", "content": content},
                }
            ],
        },
    )


class EmptyIndex:
    """Stands in for the BM25 index: finds nothing, needs no collection."""

    def search(self, query: str, k: int) -> list[Hit]:
        return []


def test_original_question_comes_first_and_rewrites_are_capped(monkeypatch):
    sent = {}

    def handler(request: httpx.Request) -> httpx.Response:
        sent["body"] = json.loads(request.read())
        queries = ["Strict Mode", "keeping components pure", "a", "b", "c"]
        return chat_reply(json.dumps({"queries": queries}))

    monkeypatch.setattr(rewrite_module, "get_client", lambda: fake_client(handler))

    queries = rewrite_module.rewrite("Why does it render twice?")

    assert queries[0] == "Why does it render twice?"
    assert queries[1:] == ["Strict Mode", "keeping components pure", "a"]
    # The Pydantic model reached the wire as a strict JSON schema.
    assert sent["body"]["response_format"]["type"] == "json_schema"


def test_a_failed_rewrite_falls_back_to_the_question(monkeypatch):
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(503, json={"error": {"message": "down"}})

    monkeypatch.setattr(rewrite_module, "get_client", lambda: fake_client(handler))

    assert rewrite_module.rewrite("q") == ["q"]


def test_rewrite_mode_searches_every_query_and_reranks_on_the_original(
    monkeypatch,
):
    searched: list[str] = []
    reranked_with: list[str] = []

    def fake_search(query, k, collection=None):
        searched.append(query)
        return [Hit(text=query, source=f"{query}.md", position=0)]

    def fake_rerank(question, candidates, k):
        reranked_with.append(question)
        return candidates[:k]

    monkeypatch.setattr(retrieve_module, "rewrite", lambda q: [q, "Strict Mode"])
    monkeypatch.setattr(
        retrieve_module,
        "search_many",
        lambda qs, k, collection=None: [fake_search(q, k) for q in qs],
    )
    monkeypatch.setattr(retrieve_module, "get_index", lambda c=None: EmptyIndex())
    monkeypatch.setattr(retrieve_module, "rerank", fake_rerank)

    hits = retrieve_module.retrieve("renders twice", k=4, mode="rewrite")

    assert searched == ["renders twice", "Strict Mode"]
    assert reranked_with == ["renders twice"]
    assert {h.source for h in hits} == {"renders twice.md", "Strict Mode.md"}


@pytest.mark.parametrize("mode", ["hybrid", "rerank"])
def test_other_modes_never_call_the_model(monkeypatch, mode):
    monkeypatch.setattr(
        retrieve_module, "rewrite", lambda q: pytest.fail("rewrite called")
    )
    monkeypatch.setattr(
        retrieve_module, "search_many", lambda qs, k, collection=None: [[] for _ in qs]
    )
    monkeypatch.setattr(retrieve_module, "get_index", lambda c=None: EmptyIndex())
    monkeypatch.setattr(retrieve_module, "rerank", lambda q, c, k: c[:k])

    assert retrieve_module.retrieve("q", k=4, mode=mode) == []


def test_rewrite_mode_keeps_the_original_pile_whole(monkeypatch):
    # Three rewrites all agree on the same chunks, so fusion ranks those above
    # anything only the original question found. Before the fix, the cut after
    # fusion dropped the original's chunks (golden question g28 regressed).
    def fake_search(query, k, collection=None):
        name = "orig" if query == "q" else "rewrite"
        return [Hit(text=name, source=f"{name}-{i}.md", position=0) for i in range(k)]

    piles: list[list[str]] = []

    def fake_rerank(question, candidates, k):
        piles.append([h.source for h in candidates])
        return candidates[:k]

    monkeypatch.setattr(retrieve_module, "CANDIDATE_K", 3)
    monkeypatch.setattr(retrieve_module, "REWRITE_EXTRA_K", 2)
    monkeypatch.setattr(retrieve_module, "rewrite", lambda q: [q, "a", "b", "c"])
    monkeypatch.setattr(
        retrieve_module,
        "search_many",
        lambda qs, k, collection=None: [fake_search(q, k) for q in qs],
    )
    monkeypatch.setattr(retrieve_module, "get_index", lambda c=None: EmptyIndex())
    monkeypatch.setattr(retrieve_module, "rerank", fake_rerank)

    retrieve_module.retrieve("q", k=4, mode="rewrite")

    assert piles == [
        ["orig-0.md", "orig-1.md", "orig-2.md", "rewrite-0.md", "rewrite-1.md"]
    ]
