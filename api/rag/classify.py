"""Ask a classification model what kind of question this is.

The embedding router cannot tell a symptom question from a concept question
on the same subject, because an embedding records what a text is about, not
how it is put. Jev reads the question and answers a multiple-choice question
about it, with a probability for each option. It writes no text.
"""

import os

import httpx
from dotenv import load_dotenv

from rag.constants import CLASSIFY_MODEL, CLASSIFY_URL, SYMPTOM_THRESHOLD

load_dotenv()

KIND = {
    "type": "choice",
    "instructions": "Classify the user's question about React.",
    # option -> what it means. Jev reads these descriptions, so write them
    # for the model, the way you would write route examples for the router.
    "criteria": {
        "symptom": "describes a problem or unexpected behaviour they observed "
        "in their own app",
        "concept": "asks how a React feature or concept works, "
        "or how two things compare",
    },
}


def symptom_probability(question: str) -> float:
    response = httpx.post(
        CLASSIFY_URL,
        headers={
            "Authorization": f"Bearer {os.environ['OPENROUTER_API_KEY_PERSONAL']}"
        },
        json={"model": CLASSIFY_MODEL, "state": question, "questions": {"kind": KIND}},
        timeout=10,
    )
    response.raise_for_status()
    return response.json()["answers"]["kind"]["probabilities"]["symptom"]


def is_symptom(question: str) -> bool:
    """Any failure answers "no", so the question takes the rerank path.

    A broken classifier must never be the reason a search did not happen.
    It prints why, because a classifier that always fails looks exactly like
    one that never sees a symptom.
    """
    try:
        return symptom_probability(question) > SYMPTOM_THRESHOLD
    except httpx.HTTPStatusError as exc:
        print(f"classify failed: {exc.response.status_code} {exc.response.text}")
    except (httpx.HTTPError, KeyError) as exc:
        print(f"classify failed: {exc!r}")
    return False
