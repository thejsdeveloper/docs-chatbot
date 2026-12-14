"""Grade the agent on the golden set, the questions evals.retrieval uses.

Run from `api/`:

    uv run python -m evals.agent

Unlike evals.retrieval, this calls the chat model on every step, so it costs
money: roughly $0.15 for the 28 questions. Writes evals/agent.jsonl,
overwriting it.
"""

import json
import statistics
import time
from collections import defaultdict
from pathlib import Path

from evals.golden import GOLDEN, Golden
from rag.agent import run_agent

OUT = Path(__file__).parent / "agent.jsonl"
REFUSAL = "I don't know based on the documents."

# US dollars per million tokens for CHAT_MODEL, from openrouter.ai/models
# (anthropic/claude-haiku-4.5, December 2026). Prices change: check them.
PRICE_IN = 1.00
PRICE_OUT = 5.00


def score_one(golden: Golden) -> dict:
    started = time.perf_counter()
    run = run_agent(golden.text)
    ms = round((time.perf_counter() - started) * 1000)

    wanted = set(golden.relevant)
    # Which search (1, 2, ...) first brought back a relevant page, if any did.
    found_on = next(
        (
            number
            for number, search in enumerate(run.searches, start=1)
            if any(hit.source in wanted for hit in search.hits)
        ),
        None,
    )
    return {
        "id": golden.id,
        "kind": golden.kind,
        "found": found_on is not None,
        "found_on_search": found_on,
        "queries": [search.query for search in run.searches],
        "steps": run.steps,
        "capped": run.capped,
        "refused": run.answer.strip().startswith(REFUSAL),
        "input_tokens": run.input_tokens,
        "output_tokens": run.output_tokens,
        "ms": ms,
        "answer": run.answer,
    }


def main() -> None:
    rows = []
    for golden in GOLDEN:
        row = score_one(golden)
        rows.append(row)
        mark = f"found on search {row['found_on_search']}" if row["found"] else "MISSED"
        print(f"{row['id']}  {mark:<18} {row['queries']}")

    by_kind: dict[str, list[dict]] = defaultdict(list)
    for row in rows:
        by_kind[row["kind"]].append(row)

    found = sum(row["found"] for row in rows)
    print(f"\nagent   found {found}/{len(rows)}")
    for kind in sorted(by_kind):
        group = by_kind[kind]
        print(f"  {kind:<12} {sum(r['found'] for r in group)}/{len(group)}")
    missed = [row["id"] for row in rows if not row["found"]]
    print(f"  missed:      {', '.join(missed) or 'none'}")

    searches = statistics.median(len(row["queries"]) for row in rows)
    one_search = sum(len(row["queries"]) == 1 for row in rows)
    print(f"  searches     median {searches:g}, exactly one on {one_search}")
    print(f"  capped       {sum(row['capped'] for row in rows)}")
    print(f"  refused      {sum(row['refused'] for row in rows)}")
    print(f"  median time  {statistics.median(row['ms'] for row in rows):.0f} ms")

    tokens_in = sum(row["input_tokens"] for row in rows)
    tokens_out = sum(row["output_tokens"] for row in rows)
    dollars = (tokens_in * PRICE_IN + tokens_out * PRICE_OUT) / 1_000_000
    print(
        f"  model tokens {tokens_in} in, {tokens_out} out, "
        f"about ${dollars:.3f} (${dollars / len(rows):.4f} per question)"
    )

    with OUT.open("w") as file:
        for row in rows:
            file.write(json.dumps(row) + "\n")
    print(f"\nwrote {len(rows)} rows to {OUT}")


if __name__ == "__main__":
    main()
