"""Lab w1d6: reference solution."""

import json
import os
import re

from labs.common.models import DEFAULT_MODEL, PRICES

LAB_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.path.join(LAB_DIR, "data")

FIELDS = ["policy_number", "claimant_name", "incident_date", "loss_type", "estimated_amount"]
LOSS_TYPES = ["auto", "property", "theft", "water_damage", "liability", "other"]
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")

PILOT_SCHEMA = {
    "type": "object",
    "properties": {
        "policy_number": {"type": ["string", "null"]},
        "claimant_name": {"type": ["string", "null"]},
        "incident_date": {"type": ["string", "null"]},
        "loss_type": {"type": "string", "enum": LOSS_TYPES},
        "estimated_amount": {"type": ["number", "null"]},
        "field_confidence": {
            "type": "object",
            "properties": dict((f, {"type": "number"}) for f in FIELDS),
            "required": list(FIELDS),
            "additionalProperties": False,
        },
    },
    "required": FIELDS + ["field_confidence"],
    "additionalProperties": False,
}

SYSTEM_PROMPT = (
    "You extract first notice of loss details for Harbor Mutual Insurance. Copy "
    "values from the document; never infer them. Use null when the document "
    "doesn't state a value or the value is illegible. Write dates as YYYY-MM-DD. "
    "Write amounts as plain numbers. estimated_amount is the claimant's estimate "
    "or repair quote, never a deductible. For each field, give a confidence from "
    "0 to 1 in field_confidence."
)


def _type_ok(value, name):
    if name == "null":
        return value is None
    if name == "boolean":
        return isinstance(value, bool)
    if name == "number":
        return isinstance(value, (int, float)) and not isinstance(value, bool)
    if name == "string":
        return isinstance(value, str)
    if name == "object":
        return isinstance(value, dict)
    raise ValueError("Unsupported type: %s" % name)


def validate(instance, schema, path="$"):
    """Provided: the w1d3 validator, trimmed to the keywords PILOT_SCHEMA uses."""
    errors = []
    allowed = schema["type"] if isinstance(schema["type"], list) else [schema["type"]]
    if not any(_type_ok(instance, t) for t in allowed):
        return ["%s: expected %s, got %s" % (path, " or ".join(allowed), type(instance).__name__)]
    if "enum" in schema and instance not in schema["enum"]:
        errors.append("%s: %r is not one of %s" % (path, instance, schema["enum"]))
    if isinstance(instance, dict):
        props = schema.get("properties", {})
        for key in schema.get("required", []):
            if key not in instance:
                errors.append("%s: missing required field %r" % (path, key))
        for key, value in instance.items():
            if key in props:
                errors.extend(validate(value, props[key], "%s.%s" % (path, key)))
            elif schema.get("additionalProperties") is False:
                errors.append("%s: unexpected field %r" % (path, key))
    return errors


def load_documents(data_dir=DATA_DIR):
    claims_dir = os.path.join(data_dir, "claims")
    docs = []
    for name in sorted(os.listdir(claims_dir)):
        if name.endswith(".txt"):
            with open(os.path.join(claims_dir, name)) as fh:
                docs.append({"id": name[:-4], "text": fh.read()})
    return docs


def load_gold(data_dir=DATA_DIR):
    """Provided: returns {doc id: {field: true value}} from data/gold.json."""
    with open(os.path.join(data_dir, "gold.json")) as fh:
        return json.load(fh)


def build_extraction_request(document_text, model=DEFAULT_MODEL, max_tokens=1024):
    return {
        "model": model,
        "max_tokens": max_tokens,
        "system": SYSTEM_PROMPT,
        "messages": [{"role": "user", "content":
                      "<document>\n%s\n</document>\n\nExtract the claim details from "
                      "the document." % document_text}],
        "output_config": {"format": {"type": "json_schema", "schema": PILOT_SCHEMA}},
    }


def check_extraction(text):
    """Provided: parses one response and returns (data, errors), as in w1d3."""
    try:
        data = json.loads(text)
    except ValueError as exc:
        return None, ["$: response is not valid JSON (%s)" % exc]
    errors = validate(data, PILOT_SCHEMA)
    if not errors and data["incident_date"] is not None and not DATE_RE.match(data["incident_date"]):
        errors.append("$.incident_date: %r is not in YYYY-MM-DD format" % data["incident_date"])
    return data, errors


def extract(client, document_text, max_retries=1, model=DEFAULT_MODEL):
    request = build_extraction_request(document_text, model=model)
    result = {"data": None, "attempts": 0, "errors": [], "input_tokens": 0, "output_tokens": 0}
    for _ in range(max_retries + 1):
        response = client.messages.create(**request)
        result["attempts"] += 1
        # Count tokens on failed attempts too: retries are part of the real cost.
        result["input_tokens"] += response.usage.input_tokens
        result["output_tokens"] += response.usage.output_tokens
        text = "".join(b.text for b in response.content if b.type == "text")
        data, errors = check_extraction(text)
        if not errors:
            result["data"] = data
            result["errors"] = []
            return result
        result["errors"] = errors
        request["messages"].append({"role": "assistant", "content": text})
        request["messages"].append({"role": "user", "content":
                                    "Your extraction failed validation:\n"
                                    + "\n".join("- " + e for e in errors)
                                    + "\nReturn corrected JSON. Use null for values the "
                                      "document doesn't state."})
    return result


def route(extraction, threshold=0.8):
    data = extraction["data"]
    if data is None:
        return "review", ["extraction failed"]
    reasons = []
    for field in FIELDS:
        if data[field] is None:
            reasons.append("missing " + field)
        elif data["field_confidence"][field] < threshold:
            reasons.append("low confidence " + field)
    # A null is the right answer when the document lacks the value, but a
    # person still has to chase it before the claim can move.
    return ("review" if reasons else "auto"), reasons


def values_match(predicted, expected):
    if predicted is None or expected is None:
        return predicted is None and expected is None
    if isinstance(expected, (int, float)) and not isinstance(expected, bool):
        if isinstance(predicted, bool) or not isinstance(predicted, (int, float)):
            return False
        return abs(predicted - expected) < 0.01
    return str(predicted).strip().lower() == str(expected).strip().lower()


def score_against_gold(extracted, gold):
    field_correct = dict((f, 0) for f in FIELDS)
    wrong = {}
    for doc_id in sorted(gold):
        data = extracted.get(doc_id)
        for field in FIELDS:
            ok = data is not None and values_match(data.get(field), gold[doc_id][field])
            if ok:
                field_correct[field] += 1
            else:
                wrong.setdefault(doc_id, []).append(field)
    n = len(gold)
    return {
        "field_accuracy": dict((f, round(c / float(n), 6)) for f, c in field_correct.items()),
        "accuracy": round(sum(field_correct.values()) / float(n * len(FIELDS)), 6),
        "document_accuracy": round((n - len(wrong)) / float(n), 6),
        "wrong": wrong,
    }


def estimate_cost(input_tokens, output_tokens, model=DEFAULT_MODEL):
    p = PRICES[model]
    return (input_tokens * p["input"] + output_tokens * p["output"]) / 1000000.0


def run_pilot(client, documents, gold, monthly_volume=18000, threshold=0.8,
              model=DEFAULT_MODEL, max_retries=1):
    extracted = {}
    review_queue = []
    auto_ids = []
    attempts = 0
    cost = 0.0
    for doc in documents:
        result = extract(client, doc["text"], max_retries=max_retries, model=model)
        attempts += result["attempts"]
        cost += estimate_cost(result["input_tokens"], result["output_tokens"], model)
        extracted[doc["id"]] = result["data"]
        queue, reasons = route(result, threshold)
        if queue == "review":
            review_queue.append({"id": doc["id"], "reasons": reasons})
        else:
            auto_ids.append(doc["id"])
    scores = score_against_gold(extracted, gold)
    n = len(documents)
    # The number that decides automation: how often a record that skips human
    # review is wrong. Overall accuracy includes records a person checks anyway.
    auto_correct = sum(1 for i in auto_ids if i not in scores["wrong"])
    per_doc = cost / n
    return {
        "model": model,
        "documents": n,
        "accuracy": scores["accuracy"],
        "document_accuracy": scores["document_accuracy"],
        "field_accuracy": scores["field_accuracy"],
        "wrong": scores["wrong"],
        "auto_count": len(auto_ids),
        "review_count": len(review_queue),
        "review_rate": round(len(review_queue) / float(n), 6),
        "review_queue": review_queue,
        "auto_accuracy": round(auto_correct / float(len(auto_ids)), 6) if auto_ids else None,
        "avg_attempts": round(attempts / float(n), 6),
        "pilot_cost_usd": round(cost, 6),
        "cost_per_document_usd": round(per_doc, 6),
        "est_monthly_cost_usd": round(per_doc * monthly_volume, 2),
    }
