"""Lab w1d4: reference solution."""

import json
from collections import Counter

from labs.common.models import DEFAULT_MODEL

ERROR_LABEL = "__error__"

# The judge writes its reasoning before the score and verdict, so the verdict
# follows from the evidence instead of the other way round.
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
    return " ".join(str(text).lower().split())


def exact_match(expected, output):
    return 1.0 if normalize(expected) == normalize(output) else 0.0


def contains(expected, output):
    return 1.0 if normalize(expected) in normalize(output) else 0.0


def _ratio(num, den):
    # An undefined metric is not zero. Reporting 0.0 when the model never
    # predicted the class hides the difference between "never right" and "never tried".
    return None if den == 0 else round(num / float(den), 6)


def run_eval(cases, predict_fn, grader=exact_match, target=None, pass_threshold=1.0):
    if not cases:
        raise ValueError("An eval needs at least one case.")
    results = []
    for case in cases:
        try:
            predicted = predict_fn(case["input"])
        except Exception:
            # One crashing case shouldn't hide the other results, and it must
            # count as a failure, not be skipped.
            predicted = ERROR_LABEL
        score = 0.0 if predicted == ERROR_LABEL else float(grader(case["expected"], predicted))
        results.append({
            "id": case["id"],
            "category": case.get("category", "all"),
            "expected": case["expected"],
            "predicted": predicted,
            "score": score,
            "passed": score >= pass_threshold,
        })

    per_category = {}
    for r in results:
        bucket = per_category.setdefault(r["category"], {"n": 0, "passed": 0})
        bucket["n"] += 1
        bucket["passed"] += int(r["passed"])
    per_category = {c: {"n": b["n"], "accuracy": _ratio(b["passed"], b["n"])}
                    for c, b in per_category.items()}

    confusion = {}
    for r in results:
        row = confusion.setdefault(normalize(r["expected"]), {})
        key = normalize(r["predicted"])
        row[key] = row.get(key, 0) + 1

    target_metrics = None
    if target is not None:
        t = normalize(target)
        tp = sum(1 for r in results if normalize(r["predicted"]) == t and normalize(r["expected"]) == t)
        fp = sum(1 for r in results if normalize(r["predicted"]) == t and normalize(r["expected"]) != t)
        fn = sum(1 for r in results if normalize(r["predicted"]) != t and normalize(r["expected"]) == t)
        target_metrics = {"label": target, "tp": tp, "fp": fp, "fn": fn,
                          "precision": _ratio(tp, tp + fp), "recall": _ratio(tp, tp + fn)}

    passed = sum(1 for r in results if r["passed"])
    return {
        "n": len(results),
        "accuracy": _ratio(passed, len(results)),
        "mean_score": round(sum(r["score"] for r in results) / len(results), 6),
        "per_category": per_category,
        "confusion": confusion,
        "target": target_metrics,
        "results": results,
        "failures": [r["id"] for r in results if not r["passed"]],
    }


def majority_baseline(cases):
    counts = Counter(normalize(c["expected"]) for c in cases)
    label, count = sorted(counts.items(), key=lambda kv: (-kv[1], kv[0]))[0]
    return {"label": label, "accuracy": _ratio(count, len(cases))}


def build_judge_request(rubric, output, reference=None, model=DEFAULT_MODEL, max_tokens=1024):
    sections = ["<rubric>\n%s\n</rubric>" % rubric]
    if reference is not None:
        sections.append("<reference>\n%s\n</reference>" % reference)
    sections.append("<output>\n%s\n</output>" % output)
    sections.append("Grade the output in <output> tags against the rubric.")
    return {
        "model": model,
        "max_tokens": max_tokens,
        "system": JUDGE_SYSTEM,
        "messages": [{"role": "user", "content": "\n\n".join(sections)}],
        "output_config": {"format": {"type": "json_schema", "schema": JUDGE_SCHEMA}},
    }


def parse_judge(text):
    try:
        data = json.loads(text)
    except ValueError:
        raise ValueError("Judge response is not JSON: %r" % text[:80])
    if not isinstance(data, dict):
        raise ValueError("Judge response must be a JSON object.")
    if data.get("verdict") not in ("pass", "fail"):
        raise ValueError("Bad verdict: %r" % data.get("verdict"))
    score = data.get("score")
    if isinstance(score, bool) or not isinstance(score, int) or not 1 <= score <= 5:
        raise ValueError("Bad score: %r" % (score,))
    return {"reasoning": data.get("reasoning", ""), "score": score, "verdict": data["verdict"]}


def judge_grader(client, rubric, model=DEFAULT_MODEL):
    def grade(expected, output):
        request = build_judge_request(rubric, output, reference=expected, model=model)
        response = client.messages.create(**request)
        text = "".join(b.text for b in response.content if b.type == "text")
        return 1.0 if parse_judge(text)["verdict"] == "pass" else 0.0
    return grade


def compare(baseline, candidate, tolerance=0.0):
    base = {r["id"]: r["passed"] for r in baseline["results"]}
    cand = {r["id"]: r["passed"] for r in candidate["results"]}
    shared = sorted(set(base) & set(cand))
    regressions = [i for i in shared if base[i] and not cand[i]]
    fixes = [i for i in shared if cand[i] and not base[i]]
    category_regressions = sorted(
        c for c in baseline["per_category"]
        if c in candidate["per_category"]
        and candidate["per_category"][c]["accuracy"] < baseline["per_category"][c]["accuracy"] - tolerance
    )
    delta = round(candidate["accuracy"] - baseline["accuracy"], 6)
    # A better average with a worse category is not a safe change: some team
    # downstream gets a worse tool.
    return {
        "accuracy_delta": delta,
        "regressions": regressions,
        "fixes": fixes,
        "category_regressions": category_regressions,
        "ship": delta >= 0 and not category_regressions,
    }
