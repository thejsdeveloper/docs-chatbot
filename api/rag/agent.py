"""Agentic RAG: the model decides whether to search, what for, and when to stop.

Every other retrieval mode is a workflow: your code fixes the steps, and the
model only writes the answer from what it is handed. Here the model holds the
steering wheel. It reads the results of each search before choosing its next
move, so it can notice a bad search and try different words.

Run from `api/`:

    uv run python -m rag.agent "Why does my component render twice?"
"""

import json
import sys

from openai.types.responses import FunctionToolParam, Response
from pydantic import BaseModel

from rag.constants import AGENT_MAX_STEPS, CHAT_K, CHAT_MODEL, MAX_OUTPUT_TOKENS

# The same OpenRouter client the embeddings and the rewrite use.
from rag.embeddings import get_client
from rag.retrieve import retrieve
from rag.store import Hit

AGENT_SYSTEM = """You answer questions about React, using the official react.dev documentation.

You cannot see the documentation until you search it with the search_docs tool.

- Search before you answer, every time.
- If the results do not contain the answer, search again with different words.
  The documentation names concepts, APIs and rules; use those names.
- Answer ONLY from the search results. If they do not contain the answer,
  reply with exactly:
I don't know based on the documents.

Each result begins with its section heading. Use it to orient yourself, but
do not cite it in your answer -- the UI lists the sources separately."""

OUT_OF_SEARCHES = (
    "You have used all your searches. Answer now, using only the search "
    "results above. If they do not contain the answer, reply with exactly: "
    "I don't know based on the documents."
)

# The model's only knowledge of the tool is this text. Write it for the model.
SEARCH_DOCS: FunctionToolParam = {
    "type": "function",
    "name": "search_docs",
    "description": (
        "Search the official React documentation (react.dev). Returns the "
        f"{CHAT_K} most relevant extracts, each labelled with the page it came "
        "from. Phrase the query the way the documentation would title the "
        "topic, e.g. 'StrictMode double rendering' rather than 'my component "
        "renders twice'. One topic per query: to compare two things, call it "
        "once for each."
    ),
    "parameters": {
        "type": "object",
        "properties": {
            "query": {
                "type": "string",
                "description": "A short search query in the documentation's terms.",
            }
        },
        "required": ["query"],
        "additionalProperties": False,
    },
    "strict": True,
}


class Search(BaseModel):
    query: str
    hits: list[Hit]


class AgentRun(BaseModel):
    """Everything one question did, so an eval can grade it afterwards."""

    answer: str = ""
    searches: list[Search] = []
    steps: int = 0
    capped: bool = False
    input_tokens: int = 0
    output_tokens: int = 0


def search_docs(query: str) -> list[Hit]:
    """The tool. Rerank mode: the model's own queries already are rewrites."""
    return retrieve(query, k=CHAT_K, mode="rerank")


def format_hits(hits: list[Hit]) -> str:
    return "\n\n".join(f'<result page="{h.source}">\n{h.text}\n</result>' for h in hits)


def call_tool(name: str, arguments: str, run: AgentRun) -> str:
    """Run one tool call and return the text the model will read.

    Never raises. A mistake goes back to the model as text, so it can fix its
    own call on the next step instead of crashing the request.
    """
    if name != "search_docs":
        return f"error: there is no tool called {name}"
    try:
        query = json.loads(arguments)["query"]
    except (json.JSONDecodeError, KeyError, TypeError) as exc:
        return f"error: arguments must be JSON with a 'query' string ({exc!r})"
    hits = search_docs(query)
    run.searches.append(Search(query=query, hits=hits))
    return format_hits(hits)


def ask(items: list, run: AgentRun, **options) -> Response:
    """One model call. Counts the step and the tokens on the way through."""
    response = get_client().responses.create(
        model=CHAT_MODEL,
        instructions=AGENT_SYSTEM,
        input=items,
        tools=[SEARCH_DOCS],
        max_output_tokens=MAX_OUTPUT_TOKENS,
        **options,
    )
    run.steps += 1
    if response.usage:
        run.input_tokens += response.usage.input_tokens
        run.output_tokens += response.usage.output_tokens
    return response


def run_agent(question: str, max_steps: int = AGENT_MAX_STEPS) -> AgentRun:
    run = AgentRun()
    # The whole conversation so far. It is sent again on every step, because
    # the API keeps no memory between calls.
    items: list = [{"role": "user", "content": question}]

    for _ in range(max_steps):
        response = ask(items, run)
        calls = [item for item in response.output if item.type == "function_call"]
        if not calls:
            # No tool call means the model is done: this is the stop condition.
            run.answer = response.output_text
            return run
        # The model's turn goes into the history first, then one result per call.
        items += response.output
        for call in calls:
            items.append(
                {
                    "type": "function_call_output",
                    "call_id": call.call_id,
                    "output": call_tool(call.name, call.arguments, run),
                }
            )

    # The cap is code's rule, not the model's. One last call, tools off.
    run.capped = True
    items.append({"role": "user", "content": OUT_OF_SEARCHES})
    response = ask(items, run, tool_choice="none")
    run.answer = response.output_text
    return run


if __name__ == "__main__":
    result = run_agent(sys.argv[1])
    for number, search in enumerate(result.searches, start=1):
        pages = ", ".join(hit.source for hit in search.hits)
        print(f"search {number}: {search.query!r}\n  -> {pages}")
    capped = "  (hit the cap)" if result.capped else ""
    print(
        f"{result.steps} model calls, {result.input_tokens} tokens in, "
        f"{result.output_tokens} out{capped}\n"
    )
    print(result.answer)
