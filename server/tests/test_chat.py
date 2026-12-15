from langchain.messages import AIMessage, HumanMessage, SystemMessage
from langchain_core.language_models import GenericFakeChatModel

from chatbot.chat import reply


def test_reply_appends_both_turns():
    model = GenericFakeChatModel(messages=iter([AIMessage("hi"), AIMessage("19")]))
    history = []

    reply(model, history, "I use React 19")
    reply(model, history, "Which version?")

    assert [m.type for m in history] == ["human", "ai", "human", "ai"]
    assert history[-1].content == "19"


def test_system_prompt_is_not_stored():
    model = GenericFakeChatModel(messages=iter([AIMessage("ok")]))
    history = []

    reply(model, history, "hello")

    assert not any(isinstance(m, SystemMessage) for m in history)
    assert history[0] == HumanMessage("hello")
