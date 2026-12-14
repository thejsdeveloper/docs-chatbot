"""The agent loop, offline. The model is faked at the HTTP boundary, so the
requests the OpenAI SDK builds, history and all, are real.
"""

import json

import httpx
import openai

from rag import agent
from rag.store import Hit


def fake_client(replies: list[dict], sent: list[dict]) -> openai.OpenAI:
    """Answers each request with the next reply, and records what was sent."""

    def handler(request: httpx.Request) -> httpx.Response:
        sent.append(json.loads(request.content))
        return httpx.Response(200, json=replies[len(sent) - 1])

    return openai.OpenAI(
        api_key="test",
        base_url="https://openrouter.test/api/v1",
        http_client=httpx.Client(transport=httpx.MockTransport(handler)),
        max_retries=0,
    )


def reply(*output: dict) -> dict:
    """The smallest Responses API reply the SDK will parse."""
    return {
        "id": "resp",
        "object": "response",
        "created_at": 0,
        "model": "m",
        "status": "completed",
        "output": list(output),
        "usage": {"input_tokens": 100, "output_tokens": 10, "total_tokens": 110},
    }


def text(answer: str) -> dict:
    return {
        "type": "message",
        "id": "msg",
        "role": "assistant",
        "status": "completed",
        "content": [{"type": "output_text", "text": answer, "annotations": []}],
    }


def search(call_id: str, arguments: str) -> dict:
    return {
        "type": "function_call",
        "id": f"fc_{call_id}",
        "call_id": call_id,
        "name": "search_docs",
        "arguments": arguments,
        "status": "completed",
    }


def setup(monkeypatch, replies: list[dict]) -> tuple[list[dict], list[str]]:
    sent: list[dict] = []
    queries: list[str] = []

    def fake_search(query: str) -> list[Hit]:
        queries.append(query)
        return [
            Hit(text="Strict Mode renders twice.", source="StrictMode.md", position=0)
        ]

    client = fake_client(replies, sent)
    monkeypatch.setattr(agent, "get_client", lambda: client)
    monkeypatch.setattr(agent, "search_docs", fake_search)
    return sent, queries


def test_no_tool_call_means_done(monkeypatch):
    _, queries = setup(monkeypatch, [reply(text("Hello."))])
    run = agent.run_agent("hi")
    assert run.answer == "Hello."
    assert (run.steps, queries, run.capped) == (1, [], False)


def test_a_search_result_goes_back_with_its_call_id(monkeypatch):
    replies = [reply(search("c1", '{"query": "StrictMode"}')), reply(text("Twice."))]
    sent, queries = setup(monkeypatch, replies)

    run = agent.run_agent("Why does it render twice?")

    assert run.answer == "Twice."
    assert queries == ["StrictMode"]
    # The second request carries the whole history: question, call, result.
    history = sent[1]["input"]
    assert [item.get("type") for item in history[1:]] == [
        "function_call",
        "function_call_output",
    ]
    assert history[2]["call_id"] == "c1"
    assert "StrictMode.md" in history[2]["output"]
    assert run.input_tokens == 200


def test_the_cap_turns_the_tools_off(monkeypatch):
    replies = [reply(search(f"c{n}", '{"query": "again"}')) for n in range(2)]
    replies.append(reply(text("Best I can do.")))
    sent, queries = setup(monkeypatch, replies)

    run = agent.run_agent("Search forever", max_steps=2)

    assert run.capped and run.steps == 3 and len(queries) == 2
    assert sent[-1]["tool_choice"] == "none"
    assert sent[-1]["input"][-1]["content"] == agent.OUT_OF_SEARCHES
    assert run.answer == "Best I can do."


def test_bad_arguments_go_back_to_the_model_as_text(monkeypatch):
    replies = [reply(search("c1", "not json")), reply(text("Sorry."))]
    sent, queries = setup(monkeypatch, replies)

    run = agent.run_agent("hi")

    assert queries == []
    assert sent[1]["input"][-1]["output"].startswith("error:")
    assert run.answer == "Sorry."
