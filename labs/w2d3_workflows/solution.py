"""Lab w2d3: reference solution."""

import json
from collections import Counter

from labs.common.models import DEFAULT_MODEL, FAST_MODEL

ROUTER_SYSTEM = (
    "You classify Northwind Outfitters support tickets. Reply with exactly one "
    "category name from this list and nothing else: {categories}."
)
GENERATOR_SYSTEM = "You write customer replies for Northwind Outfitters support."
EVALUATOR_SYSTEM = (
    "You review a draft customer reply against the task. Reply with JSON only: "
    '{"pass": true or false, "feedback": "what to fix"}.'
)


def _text(response):
    return "".join(b.text for b in response.content if b.type == "text")


def _ask(client, prompt, system=None, model=DEFAULT_MODEL, max_tokens=1024):
    params = {"model": model, "max_tokens": max_tokens,
              "messages": [{"role": "user", "content": prompt}]}
    if system is not None:
        params["system"] = system
    return _text(client.messages.create(**params))


def route(client, ticket, handlers):
    categories = sorted(c for c in handlers if c != "other")
    # Classification is a short, high-volume call, so it goes to the fast model.
    label = _ask(client, ticket, system=ROUTER_SYSTEM.format(categories=", ".join(categories)),
                 model=FAST_MODEL, max_tokens=20)
    label = label.strip().lower()
    # Never trust the label blindly: anything outside the list goes to the
    # catch-all handler instead of raising KeyError in production.
    category = label if label in categories else "other"
    return {"category": category, "result": handlers[category](ticket)}


def chain(client, steps, input_text, gate=None):
    outputs = []
    current = input_text
    for index, template in enumerate(steps):
        current = _ask(client, template.format(input=current))
        outputs.append(current)
        # The gate is plain code between steps. A failed check stops the chain
        # before a bad intermediate result feeds every later step.
        if gate is not None and not gate(index, current):
            return {"output": current, "outputs": outputs, "completed": False, "failed_step": index}
    return {"output": current, "outputs": outputs, "completed": True, "failed_step": None}


def vote(client, prompt, n, parse):
    labels = []
    for _ in range(n):
        label = parse(_ask(client, prompt))
        if label is not None:
            labels.append(label)
    counts = Counter(labels)
    winner = None
    if counts:
        ranked = counts.most_common()
        # A tie means the samples disagree. Returning None lets the caller escalate
        # instead of pretending one answer won.
        if len(ranked) == 1 or ranked[0][1] > ranked[1][1]:
            winner = ranked[0][0]
    return {"winner": winner, "counts": dict(counts), "n_valid": len(labels)}


def _evaluate(client, task, draft):
    # A fresh request with its own system prompt: the evaluator never sees the
    # generator's reasoning, so it judges the draft on its merits.
    raw = _ask(client, "Task:\n%s\n\nDraft:\n%s" % (task, draft), system=EVALUATOR_SYSTEM)
    try:
        verdict = json.loads(raw)
        return bool(verdict["pass"]), str(verdict.get("feedback", ""))
    except (ValueError, KeyError, TypeError):
        return False, "The evaluator's reply wasn't valid JSON; treat the draft as unreviewed."


def evaluator_optimizer(client, task, max_rounds=3):
    history = []
    draft = _ask(client, task, system=GENERATOR_SYSTEM)
    for round_number in range(1, max_rounds + 1):
        passed, feedback = _evaluate(client, task, draft)
        history.append({"draft": draft, "passed": passed, "feedback": feedback})
        if passed:
            return {"output": draft, "rounds": round_number, "passed": True, "history": history}
        if round_number == max_rounds:
            break
        draft = _ask(client, "Task:\n%s\n\nPrevious draft:\n%s\n\nReviewer feedback:\n%s\n\n"
                             "Write an improved draft." % (task, draft, feedback),
                     system=GENERATOR_SYSTEM)
    return {"output": draft, "rounds": max_rounds, "passed": False, "history": history}
