"""Grade a router against questions whose right route we already know.

Run from `api/`:

    uv run python -m evals.router

No LLM is involved. It costs one embedding call per batch of new texts.
"""

import statistics
import time

from evals.golden import GOLDEN
from evals.questions import QUESTIONS
from rag.classify import symptom_probability
from rag.constants import OFF_TOPIC_MARGIN, SYMPTOM_THRESHOLD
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
# The experiment: can examples alone tell a symptom question from a concept
# question? Every symptom example has a concept twin on the same topic, so the
# topic cancels out and only the phrasing is left to decide.
STYLE_ROUTES: Routes = {
    "symptom": (
        "My input loses focus every time I type a letter.",
        "Why does my fetch run in an infinite loop?",
        "My list items get mixed up when I delete one of them.",
        "Why is my counter still the old value right after I set it?",
        "The screen freezes while I type in the search box.",
        "The old search results flash on screen before the new ones arrive.",
        "My effect runs again even though nothing changed.",
        "My child component re-renders even though its props did not change.",
        "My form clears itself whenever the parent updates.",
        "The tooltip appears in the wrong place for a split second, then jumps.",
        "My context value change does not update one of the consumers.",
        "The page shows a blank screen until all of the data has loaded.",
        "My click handler sees an old value of state.",
        "Changing a value in my object does not update the screen.",
    ),
    "concept": (
        "Why must components be defined at the top level, not inside others?",
        "What belongs in an effect's dependency array?",
        "How does React use keys to match list items between renders?",
        "Is a state update applied immediately or on the next render?",
        "How do I mark a state update as non-urgent?",
        "How do I ignore a stale fetch response in an effect?",
        "How does React compare dependencies between renders?",
        "When does a component re-render?",
        "When does React keep a component's state and when does it reset it?",
        "How do I measure layout before the browser paints?",
        "How does a component read and subscribe to context?",
        "How does Suspense show a fallback while something loads?",
        "What is a stale closure and how do event handlers capture state?",
        "Why must state be treated as immutable?",
    ),
}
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


def grade_classifier(title: str, cases: list[Case], positive: str) -> None:
    """The same grading for Jev. It prints the probability Jev gave each
    mistake, where the router printed a margin, and what each call cost in time."""
    positives = sum(1 for _, _, want in cases if want == positive)
    negatives = len(cases) - positives
    caught = alarms = 0
    mistakes: list[str] = []
    times: list[float] = []
    for case_id, text, want in cases:
        started = time.perf_counter()
        probability = symptom_probability(text)
        times.append((time.perf_counter() - started) * 1000)
        flagged = probability > SYMPTOM_THRESHOLD
        should_flag = want == positive
        if flagged and should_flag:
            caught += 1
        if flagged and not should_flag:
            alarms += 1
        if flagged != should_flag:
            mistakes.append(f"  {case_id:<4} p({positive}) {probability:.2f}  {text}")

    print(f"\n{title}   (positive = {positive})")
    print(f"  TPR {caught}/{positives}  of the {positive} questions, caught")
    print(f"  TNR {negatives - alarms}/{negatives}  of the others, left alone")
    print("\n".join(mistakes) if mistakes else "  no mistakes")
    print(f"  median time  {statistics.median(times):.0f} ms per question")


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

    style_cases: list[Case] = [
        (g.id, g.text, "symptom" if g.kind == "symptom" else "concept") for g in GOLDEN
    ]
    grade("style router (experiment)", STYLE_ROUTES, style_cases, "symptom", 0.0)
    grade_classifier("Jev classifier", style_cases, "symptom")


if __name__ == "__main__":
    main()
