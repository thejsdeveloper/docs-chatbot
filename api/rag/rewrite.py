"""Stage zero: turn the user's question into the words the docs would use.

A symptom question ("my component renders twice") shares almost nothing with
the page that answers it ("Strict Mode"), in words or in meaning. One model
call before the search closes that gap by naming the concept for the user.
"""

import openai
from pydantic import BaseModel, Field

from rag.constants import MAX_REWRITES, REWRITE_MODEL

# The same OpenRouter client the embeddings use. It is built on first use,
# so importing this module still needs no key.
from rag.embeddings import get_client

REWRITE_SYSTEM = """You write search queries for the official React documentation.

The user describes a problem in their own words. The documentation is written
in React's words: the names of concepts, APIs, hooks and rules. Your job is to
translate the first into the second.

Write between one and three short search queries:
- Name the React concept, API or rule that explains the behaviour, as the
  documentation would title it.
- If the question compares two things, write one query for each of them.
- Do not answer the question, and do not repeat it word for word."""


class Rewrites(BaseModel):
    queries: list[str] = Field(
        description="Short search queries phrased in the documentation's terms."
    )


def rewrite(question: str) -> list[str]:
    """The original question first, then up to MAX_REWRITES rewrites of it.

    Any failure returns just the original question. Rewriting improves some
    searches; it must never be the reason a search did not happen.
    """
    try:
        completion = get_client().chat.completions.parse(
            model=REWRITE_MODEL,
            messages=[
                {"role": "system", "content": REWRITE_SYSTEM},
                {"role": "user", "content": question},
            ],
            response_format=Rewrites,
            # Fail loudly rather than be routed to a provider that ignores
            # the schema and returns free text.
            extra_body={"provider": {"require_parameters": True}},
        )
    except openai.APIError:
        return [question]

    parsed = completion.choices[0].message.parsed
    if parsed is None:
        return [question]
    return [question, *parsed.queries[:MAX_REWRITES]]
