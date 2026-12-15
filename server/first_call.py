from chatbot.llm import get_model

model = get_model()

full = None
for chunk in model.stream("Explain useEffect cleanup in two sentences."):
    print(chunk.text, end="", flush=True)
    full = chunk if full is None else full + chunk

print()
print(type(full).__name__, full.usage_metadata)
