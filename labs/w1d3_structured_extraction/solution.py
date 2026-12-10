"""Lab w1d3: reference solution."""

import json
import re

from labs.common.models import DEFAULT_MODEL

LOSS_TYPES = ["auto", "property", "theft", "water_damage", "liability", "other"]

# Fields that a claim document may not contain are nullable. A required,
# non-nullable field pushes the model to invent a value to satisfy the schema.
CLAIM_SCHEMA = {
    "type": "object",
    "properties": {
        "policy_number": {"type": "string"},
        "claimant_name": {"type": ["string", "null"]},
        "incident_date": {"type": ["string", "null"]},
        "loss_type": {"type": "string", "enum": LOSS_TYPES},
        "loss_type_detail": {"type": ["string", "null"]},
        "estimated_amount": {"type": ["number", "null"]},
        "injuries_reported": {"type": "boolean"},
    },
    "required": ["policy_number", "claimant_name", "incident_date", "loss_type",
                 "loss_type_detail", "estimated_amount", "injuries_reported"],
    "additionalProperties": False,
}

SYSTEM_PROMPT = (
    "You extract claim details for Harbor Mutual Insurance. Copy values from the "
    "document; never infer or invent them. When the document doesn't state a "
    "value, use null. Write dates as YYYY-MM-DD. Write amounts as plain numbers "
    "without currency symbols or commas. When loss_type is \"other\", describe the "
    "loss in loss_type_detail; otherwise set loss_type_detail to null."
)

DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


class ExtractionFailed(Exception):
    """Raised when no attempt produced valid data. Carries errors and attempts."""

    def __init__(self, errors, attempts):
        Exception.__init__(self, "Extraction failed after %d attempts: %s" % (attempts, errors))
        self.errors = errors
        self.attempts = attempts


def _type_ok(value, name):
    # bool is a subclass of int in Python, so check it first. Otherwise True
    # passes as a number and a broken extraction slips through.
    if name == "null":
        return value is None
    if name == "boolean":
        return isinstance(value, bool)
    if name == "integer":
        return isinstance(value, int) and not isinstance(value, bool)
    if name == "number":
        return isinstance(value, (int, float)) and not isinstance(value, bool)
    if name == "string":
        return isinstance(value, str)
    if name == "object":
        return isinstance(value, dict)
    if name == "array":
        return isinstance(value, list)
    raise ValueError("Unsupported type in schema: %s" % name)


def validate(instance, schema, path="$"):
    errors = []
    if "type" in schema:
        allowed = schema["type"] if isinstance(schema["type"], list) else [schema["type"]]
        if not any(_type_ok(instance, t) for t in allowed):
            errors.append("%s: expected %s, got %s" % (path, " or ".join(allowed),
                                                       type(instance).__name__))
            # Deeper checks on a value of the wrong type only add noise.
            return errors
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
    if isinstance(instance, list) and "items" in schema:
        for i, item in enumerate(instance):
            errors.extend(validate(item, schema["items"], "%s[%d]" % (path, i)))
    return errors


def semantic_errors(data):
    # The schema can't express these rules. Structured outputs guarantee the
    # shape, not that the values make sense together.
    errors = []
    date = data.get("incident_date")
    if date is not None and not DATE_RE.match(date):
        errors.append("$.incident_date: %r is not in YYYY-MM-DD format" % date)
    amount = data.get("estimated_amount")
    if amount is not None and amount < 0:
        errors.append("$.estimated_amount: must not be negative")
    if data.get("loss_type") == "other" and not data.get("loss_type_detail"):
        errors.append("$.loss_type_detail: required when loss_type is \"other\"")
    return errors


def build_request(document, schema=CLAIM_SCHEMA, model=DEFAULT_MODEL, max_tokens=1024):
    return {
        "model": model,
        "max_tokens": max_tokens,
        "system": SYSTEM_PROMPT,
        "messages": [{"role": "user", "content":
                      "<document>\n%s\n</document>\n\nExtract the claim details from "
                      "the document." % document}],
        "output_config": {"format": {"type": "json_schema", "schema": schema}},
    }


def feedback_message(errors):
    lines = ["Your extraction failed validation:"]
    lines.extend("- " + e for e in errors)
    lines.append("Return the corrected JSON for the same document. If the document "
                 "doesn't state a value, use null instead of guessing.")
    return "\n".join(lines)


def check(text):
    try:
        data = json.loads(text)
    except ValueError as exc:
        return None, ["$: response is not valid JSON (%s)" % exc]
    errors = validate(data, CLAIM_SCHEMA)
    if not errors:
        errors = semantic_errors(data)
    return data, errors


def extract_claim(client, document, max_retries=2, model=DEFAULT_MODEL):
    request = build_request(document, model=model)
    messages = request["messages"]
    errors = []
    for attempt in range(1, max_retries + 2):
        response = client.messages.create(**request)
        text = "".join(b.text for b in response.content if b.type == "text")
        data, errors = check(text)
        if not errors:
            return data, attempt
        # Keep the original document and the failed answer in the conversation,
        # then name the exact errors. Vague "try again" retries repeat mistakes.
        messages.append({"role": "assistant", "content": text})
        messages.append({"role": "user", "content": feedback_message(errors)})
    raise ExtractionFailed(errors, max_retries + 1)
