"""Lab w1d6: extraction pilot. Replace every NotImplementedError."""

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
    """Returns [{"id", "text"}] for every .txt file in DATA_DIR/claims, sorted by name.

    id is the file name without ".txt", for example "HM-CLM-001".
    """
    raise NotImplementedError("TODO: load_documents")


def load_gold(data_dir=DATA_DIR):
    """Provided: returns {doc id: {field: true value}} from data/gold.json."""
    with open(os.path.join(data_dir, "gold.json")) as fh:
        return json.load(fh)


def build_extraction_request(document_text, model=DEFAULT_MODEL, max_tokens=1024):
    """Returns the request dict for one document.

    Keys: model, max_tokens, system (SYSTEM_PROMPT), messages, and output_config.
    messages holds one user message whose content wraps the document in
    <document>\n...\n</document> tags, followed by the instruction.
    output_config is {"format": {"type": "json_schema", "schema": PILOT_SCHEMA}}.
    """
    raise NotImplementedError("TODO: build_extraction_request")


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
    """Extracts one document with retry-with-feedback and returns a result dict.

    Result keys: "data" (the parsed dict, or None if every attempt failed),
    "attempts", "errors" (the last errors; [] on success), "input_tokens", and
    "output_tokens" (summed over every attempt, including failed ones).

    Join the text blocks of each response and pass them to check_extraction();
    an attempt fails when it returns errors.
    On failure, append the failed text as an assistant turn and a user turn
    listing every error, then try again. Make at most max_retries + 1 calls.
    """
    raise NotImplementedError("TODO: extract")


def route(extraction, threshold=0.8):
    """Decides whether a record can skip human review. Returns (queue, reasons).

    - extraction["data"] is None: ("review", ["extraction failed"]).
    - For each field in FIELDS, in order: a None value adds "missing FIELD";
      otherwise a field_confidence below threshold adds "low confidence FIELD".
    - queue is "review" when there are reasons, else "auto".
    """
    raise NotImplementedError("TODO: route")


def values_match(predicted, expected):
    """Returns True when a predicted value matches the gold value.

    - None matches only None.
    - When gold is a number, predicted must be a number (not bool) within 0.01.
    - Otherwise compare as strings, stripped and lowercased.
    """
    raise NotImplementedError("TODO: values_match")


def score_against_gold(extracted, gold):
    """Scores extractions against gold labels.

    extracted maps doc id to the extracted dict, or None when extraction failed
    (a None record gets every field wrong). gold maps doc id to the true values
    of every field in FIELDS. Returns:
    - "field_accuracy": {field: share of documents correct}, rounded to 6.
    - "accuracy": correct fields / (documents x fields), rounded to 6.
    - "document_accuracy": share of documents with every field correct, rounded to 6.
    - "wrong": {doc id: [wrong fields in FIELDS order]} for documents with errors.
    """
    raise NotImplementedError("TODO: score_against_gold")


def estimate_cost(input_tokens, output_tokens, model=DEFAULT_MODEL):
    """Returns the US dollar cost of the tokens with PRICES (per million tokens). Don't round."""
    raise NotImplementedError("TODO: estimate_cost")


def run_pilot(client, documents, gold, monthly_volume=18000, threshold=0.8,
              model=DEFAULT_MODEL, max_retries=1):
    """Runs the pilot over documents and returns the report dict.

    For each document, in order: extract(), add its cost, route() it, and keep
    the data for scoring. Then score_against_gold(). The report keys are:
    model, documents (count), accuracy, document_accuracy, field_accuracy,
    wrong, auto_count, review_count, review_rate (rounded to 6), review_queue
    ([{"id", "reasons"}] in document order), auto_accuracy (share of
    auto-routed documents with no wrong field, rounded to 6, or None when
    nothing was auto-routed), avg_attempts (rounded to 6), pilot_cost_usd
    (rounded to 6), cost_per_document_usd (rounded to 6), and
    est_monthly_cost_usd (cost per document x monthly_volume, rounded to 2).
    """
    raise NotImplementedError("TODO: run_pilot")
