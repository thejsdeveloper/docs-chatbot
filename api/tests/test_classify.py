"""The symptom route, offline: no key, no cost."""

import httpx
import pytest

from rag import classify
from rag import retrieve as retrieve_module


class FakeResponse:
    def __init__(self, probability: float):
        self.probability = probability

    def raise_for_status(self) -> None:
        pass

    def json(self) -> dict:
        p = self.probability
        return {"answers": {"kind": {"probabilities": {"symptom": p}}}}


def test_is_symptom_reads_the_probability(monkeypatch):
    monkeypatch.setattr(classify.httpx, "post", lambda *a, **kw: FakeResponse(0.9))
    assert classify.is_symptom("My input loses focus on every keystroke")
    monkeypatch.setattr(classify.httpx, "post", lambda *a, **kw: FakeResponse(0.1))
    assert not classify.is_symptom("What does useMemo cache?")


def test_a_failed_classifier_means_today_s_path(monkeypatch):
    def down(*args, **kwargs):
        raise httpx.ConnectError("offline")

    monkeypatch.setattr(classify.httpx, "post", down)
    assert classify.is_symptom("My input loses focus on every keystroke") is False


@pytest.mark.parametrize(
    ("symptom", "modes"), [(False, ["hybrid"]), (True, ["hybrid", "rewrite"])]
)
def test_only_a_symptom_pays_for_the_rewrite(monkeypatch, symptom, modes):
    real = retrieve_module.retrieve
    called: list[str] = []

    def spy(question, k, mode="routed", collection=None):
        # The routed call runs for real; the modes it delegates to are recorded.
        if mode == "routed":
            return real(question, k, mode, collection)
        called.append(mode)
        return []

    monkeypatch.setattr(retrieve_module, "retrieve", spy)
    monkeypatch.setattr(retrieve_module, "is_symptom", lambda question: symptom)
    monkeypatch.setattr(retrieve_module, "rerank", lambda question, pile, k: [])

    spy("a question", 4)
    assert called == modes
