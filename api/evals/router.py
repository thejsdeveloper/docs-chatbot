"""Grade a router against questions whose right route we already know.

Run from `api/`:

    uv run python -m evals.router

No LLM is involved. It costs one embedding call per batch of new texts.
"""

from evals.golden import GOLDEN
from evals.questions import QUESTIONS
from rag.constants import OFF_TOPIC_MARGIN
from rag.embeddings import embed
from rag.route import TOPIC_ROUTES, Routes, example_vectors, margin, similarity

# Off-topic questions written for this file only. None of them is a route
# example: grading a router on its own examples would only prove that it
# remembers them.
OFF_TOPIC_TESTS = (
    "Can you recommend a good pizza place?",
    "How do I write a for loop in Java?",
    "What is a Docker volume?",
    "Summarise the plot of Hamlet.",
    "How do I install Node.js on Ubuntu?",
    "What does Angular's ngOnInit do?",
    "How do I debounce a function in JavaScript?",
    "What is the difference between let and const in JavaScript?",
)

# (id, question, the route it should take)
Case = tuple[str, str, str]


def nearest(question: str, routes: Routes) -> tuple[str, str]:
    """The one example the question sits closest to, and that example's route."""
    vector = embed([question])[0]
    _, name, text = max(
        (similarity(vector, vec), name, text)
        for name, examples in routes.items()
        for text, vec in zip(examples, example_vectors(examples), strict=True)
    )
    return name, text


def grade(
    title: str, routes: Routes, cases: list[Case], positive: str, threshold: float
) -> None:
    # One call embeds every case. Each margin() below then hits the cache.
    embed([text for _, text, _ in cases])

    positives = sum(1 for _, _, want in cases if want == positive)
    negatives = len(cases) - positives
    caught = alarms = 0
    mistakes: list[str] = []
    for case_id, text, want in cases:
        lean = margin(text, routes, positive)
        flagged = lean > threshold
        should_flag = want == positive
        if flagged and should_flag:
            caught += 1
        if flagged and not should_flag:
            alarms += 1
        if flagged != should_flag:
            route, example = nearest(text, routes)
            mistakes.append(
                f"  {case_id:<4} margin {lean:+.3f}  {text}\n"
                f"       nearest example ({route}): {example}"
            )

    print(f"\n{title}   (positive = {positive})")
    print(f"  TPR {caught}/{positives}  of the {positive} questions, caught")
    print(f"  TNR {negatives - alarms}/{negatives}  of the others, left alone")
    print("\n".join(mistakes) if mistakes else "  no mistakes")


def main() -> None:
    topic_cases: list[Case] = (
        [(g.id, g.text, "react") for g in GOLDEN]
        + [(q.id, q.text, "react") for q in QUESTIONS]
        + [
            (f"x{i}", text, "off_topic")
            for i, text in enumerate(OFF_TOPIC_TESTS, start=1)
        ]
    )
    grade("topic router", TOPIC_ROUTES, topic_cases, "off_topic", OFF_TOPIC_MARGIN)


if __name__ == "__main__":
    main()
