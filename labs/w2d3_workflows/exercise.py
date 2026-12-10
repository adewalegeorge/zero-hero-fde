"""Lab w2d3: workflows before agents. Replace every NotImplementedError.

Every function makes single-turn calls: messages is always one user message. Use
the system prompts below exactly; the tests tell calls apart by them.
"""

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


def route(client, ticket, handlers):
    """Classifies a ticket with one model call and runs the matching handler.

    - handlers maps a category name to a function handler(ticket). It always has
      an "other" key, the catch-all.
    - Make one call with model=FAST_MODEL, max_tokens=20, the ticket as the user
      message, and system=ROUTER_SYSTEM.format(categories=", ".join(names)), where
      names is the sorted list of handler names without "other".
    - Normalize the reply with .strip().lower(). If it isn't one of the names,
      use "other".
    - Return {"category": category, "result": handlers[category](ticket)}.
    """
    raise NotImplementedError("TODO: route")


def chain(client, steps, input_text, gate=None):
    """Runs a prompt chain: each step's output is the next step's input.

    - steps is a list of prompt templates containing "{input}".
    - For step i, send template.format(input=previous_output) (the first step uses
      input_text) with model=DEFAULT_MODEL and no system prompt.
    - After each step, if gate is not None, call gate(i, output). If it returns
      False, stop at once and return
      {"output": output, "outputs": [...], "completed": False, "failed_step": i}.
    - If every step runs, return
      {"output": last_output, "outputs": [...], "completed": True, "failed_step": None}.
    """
    raise NotImplementedError("TODO: chain")


def vote(client, prompt, n, parse):
    """Asks the same prompt n times and returns the majority answer.

    - Make n calls with the same prompt (model=DEFAULT_MODEL, no system prompt).
    - parse(text) turns each reply into a label, or None if it can't. Ignore None.
    - Return {"winner": label, "counts": {label: count}, "n_valid": number of
      non-None labels}.
    - winner is the label with strictly the most votes. If two or more labels tie
      for the most votes, or there are no valid votes, winner is None.
    """
    raise NotImplementedError("TODO: vote")


def evaluator_optimizer(client, task, max_rounds=3):
    """Drafts, reviews, and revises until the reviewer passes the draft.

    1. Generate a draft: user message = task, system=GENERATOR_SYSTEM.
    2. Evaluate it in a NEW request: system=EVALUATOR_SYSTEM, one user message
       "Task:\\n<task>\\n\\nDraft:\\n<draft>". Parse the reply as JSON with keys
       "pass" and "feedback". If it isn't valid JSON, treat it as a fail with
       non-empty feedback.
    3. If it passed, stop. Otherwise, if rounds remain, generate a new draft with
       system=GENERATOR_SYSTEM and a user message that contains the task, the
       previous draft, and the feedback, then go back to step 2.
    - A round is one evaluation. Run at most max_rounds evaluations.
    - Return {"output": final_draft, "rounds": evaluations_run, "passed": bool,
      "history": [{"draft": ..., "passed": ..., "feedback": ...}, ...]}.
    """
    raise NotImplementedError("TODO: evaluator_optimizer")
