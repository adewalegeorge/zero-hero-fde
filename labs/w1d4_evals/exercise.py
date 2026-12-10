"""Lab w1d4: evaluations. Replace every NotImplementedError."""

import json
from collections import Counter

from labs.common.models import DEFAULT_MODEL

# The predicted label recorded when predict_fn raises an exception.
ERROR_LABEL = "__error__"

# The structured verdict the judge must return. reasoning comes first on purpose.
JUDGE_SCHEMA = {
    "type": "object",
    "properties": {
        "reasoning": {"type": "string"},
        "score": {"type": "integer", "enum": [1, 2, 3, 4, 5]},
        "verdict": {"type": "string", "enum": ["pass", "fail"]},
    },
    "required": ["reasoning", "score", "verdict"],
    "additionalProperties": False,
}

JUDGE_SYSTEM = (
    "You grade outputs from a claims assistant. Grade only against the rubric. "
    "Don't reward length or confident tone. Explain your reasoning first, then "
    "give a score from 1 to 5 and a pass or fail verdict."
)


def normalize(text):
    """Lowercases text and collapses runs of whitespace to single spaces."""
    return " ".join(str(text).lower().split())


def exact_match(expected, output):
    """Returns 1.0 when normalize(expected) == normalize(output), else 0.0."""
    raise NotImplementedError("TODO: exact_match")


def contains(expected, output):
    """Returns 1.0 when normalize(expected) is a substring of normalize(output), else 0.0."""
    raise NotImplementedError("TODO: contains")


def run_eval(cases, predict_fn, grader=exact_match, target=None, pass_threshold=1.0):
    """Runs every case and returns a report dict.

    cases is a list of {"id", "input", "expected", "category"}; category is
    optional and defaults to "all". Raises ValueError when cases is empty.

    For each case, call predict_fn(case["input"]). If it raises, record
    ERROR_LABEL as the prediction with score 0.0 (don't call the grader).
    Otherwise score = float(grader(expected, predicted)). A case passes when
    score >= pass_threshold.

    The report has these keys:
    - "n": number of cases.
    - "accuracy": passed / n, rounded to 6 places.
    - "mean_score": mean score, rounded to 6 places.
    - "per_category": {category: {"n": int, "accuracy": float}}.
    - "confusion": {normalize(expected): {normalize(predicted): count}}.
    - "target": None when target is None. Otherwise {"label", "tp", "fp", "fn",
      "precision", "recall"}, comparing normalized labels with normalize(target).
      precision and recall are None (not 0.0) when their denominator is 0.
    - "results": one dict per case, in order, with keys id, category, expected,
      predicted, score, passed.
    - "failures": ids of cases that didn't pass, in order.
    """
    raise NotImplementedError("TODO: run_eval")


def majority_baseline(cases):
    """Returns {"label", "accuracy"} for always predicting the most common expected label.

    Labels are normalized. Break ties by choosing the alphabetically first label.
    accuracy is rounded to 6 places.
    """
    raise NotImplementedError("TODO: majority_baseline")


def build_judge_request(rubric, output, reference=None, model=DEFAULT_MODEL, max_tokens=1024):
    """Returns a request dict that asks Claude to grade output against rubric.

    - Keys: model, max_tokens, system (JUDGE_SYSTEM), messages, output_config.
    - One user message containing, in order: <rubric>...</rubric>, then
      <reference>...</reference> only when reference isn't None, then
      <output>...</output>, then the grading instruction.
    - output_config is {"format": {"type": "json_schema", "schema": JUDGE_SCHEMA}}.
    """
    raise NotImplementedError("TODO: build_judge_request")


def parse_judge(text):
    """Parses a judge response and returns {"reasoning", "score", "verdict"}.

    Raises ValueError when the text isn't a JSON object, the verdict isn't
    "pass" or "fail", or the score isn't an integer from 1 to 5 (bool doesn't count).
    """
    raise NotImplementedError("TODO: parse_judge")


def judge_grader(client, rubric, model=DEFAULT_MODEL):
    """Returns a grader function grade(expected, output) for run_eval.

    The grader sends build_judge_request(rubric, output, reference=expected),
    parses the joined text blocks with parse_judge(), and returns 1.0 for
    "pass" and 0.0 for "fail".
    """
    raise NotImplementedError("TODO: judge_grader")


def compare(baseline, candidate, tolerance=0.0):
    """Compares two run_eval reports and returns a decision dict.

    - "accuracy_delta": candidate accuracy minus baseline accuracy, rounded to 6.
    - "regressions": sorted ids that passed in baseline and fail in candidate.
    - "fixes": sorted ids that failed in baseline and pass in candidate.
    - "category_regressions": sorted categories present in both reports whose
      candidate accuracy is below baseline accuracy minus tolerance.
    - "ship": True only when accuracy_delta >= 0 and there are no category
      regressions.
    """
    raise NotImplementedError("TODO: compare")
