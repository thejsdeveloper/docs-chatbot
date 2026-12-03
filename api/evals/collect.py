import json
from pathlib import Path

from evals.llm import complete
from evals.questions import active
from rag.answer import SYSTEM, build_prompt
from rag.constants import CHAT_K, OFF_TOPIC_REPLY
from rag.retrieve import retrieve
from rag.route import is_off_topic

TRACES = Path(__file__).parent / "traces.jsonl"


def run_one(qid: str, question: str) -> dict:
    # The same guard the app runs, so the traces describe the app.
    if is_off_topic(question):
        hits, answer = [], OFF_TOPIC_REPLY
    else:
        hits = retrieve(question, k=CHAT_K)
        answer = complete(SYSTEM, build_prompt(question, [h.text for h in hits]))
    return {
        "id": qid,
        "question": question,
        "answer": answer,
        "sources": [f"{h.source}#{h.position}" for h in hits],
        "chunks": [h.text for h in hits],
    }


def main() -> None:
    done = set()
    if TRACES.exists():
        done = {
            json.loads(line)["id"]
            for line in TRACES.read_text().splitlines()
            if line.strip()
        }

    with TRACES.open("a") as out:
        for q in active():
            if q.id in done:
                continue
            print(f"{q.id} {q.text}")
            out.write(json.dumps(run_one(q.id, q.text)) + "\n")
            out.flush()


if __name__ == "__main__":
    main()
