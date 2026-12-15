from langchain.messages import AnyMessage

from chatbot.chat import reply
from chatbot.llm import get_model

model = get_model()

history: list[AnyMessage] = []

while True:
    text = input("you >").strip()

    if text in ("", "exit"):
        break
    answer = reply(model, history, text)
    print(f"bot > {answer.text} \n")
    print(f"     ({len(history)} messages in history)\n")
