from langchain.messages import AIMessage, AnyMessage, HumanMessage, SystemMessage
from langchain_core.language_models import BaseChatModel

SYSTEM = "You are a helpful assistant for React questions. Keep answers short."


def reply(model: BaseChatModel, history: list[AnyMessage], text: str) -> AIMessage:
    history.append(HumanMessage(text))
    answer = model.invoke([SystemMessage(SYSTEM), HumanMessage(text)])

    history.append(answer)
    return answer
