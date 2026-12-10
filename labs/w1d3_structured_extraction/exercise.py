"""Lab w1d3: structured extraction. Replace every NotImplementedError."""

import json
import re

from labs.common.models import DEFAULT_MODEL

LOSS_TYPES = ["auto", "property", "theft", "water_damage", "liability", "other"]

# The schema you send to the API and validate against. Read it first: fields a
# document may not contain allow null, so the model has an honest way to say
# "not stated" instead of inventing a value.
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


def validate(instance, schema, path="$"):
    """Validates instance against a small subset of JSON Schema.

    Returns a list of error strings; an empty list means valid. Every error
    string starts with the JSON path of the bad value followed by ":", for
    example "$.loss_type: 'flood' is not one of [...]".

    Supported keywords:
    - type: a name or a list of names among "object", "array", "string",
      "number", "integer", "boolean", "null". A list such as ["string", "null"]
      makes a field nullable. A Python bool is NOT a number or an integer.
    - enum: the value must be in the list.
    - required: each listed key must be present. Error path is the object's path,
      and the message names the missing key.
    - properties: validate each present key at path + "." + key.
    - additionalProperties: when False, any key not in properties is an error
      reported at the object's path, naming the key.
    - items: validate each list element at path + "[i]".

    When the type check fails, return that one error and stop checking the value.
    """
    raise NotImplementedError("TODO: validate")


def semantic_errors(data):
    """Returns errors that the schema can't express, in the same "path: msg" style.

    - "$.incident_date": not null and not in YYYY-MM-DD format (use DATE_RE).
    - "$.estimated_amount": not null and negative.
    - "$.loss_type_detail": empty or null when loss_type is "other".
    """
    raise NotImplementedError("TODO: semantic_errors")


def build_request(document, schema=CLAIM_SCHEMA, model=DEFAULT_MODEL, max_tokens=1024):
    """Returns the request dict for client.messages.create(**request).

    - Keys: model, max_tokens, system (SYSTEM_PROMPT), messages, output_config.
    - messages holds one user message whose content wraps the document in
      <document> ... </document> tags, followed by the instruction.
    - output_config is {"format": {"type": "json_schema", "schema": schema}}.
    """
    raise NotImplementedError("TODO: build_request")


def feedback_message(errors):
    """Returns the retry message that tells the model what to fix.

    Include every error on its own line, and tell the model to use null for
    values the document doesn't state instead of guessing.
    """
    raise NotImplementedError("TODO: feedback_message")


def check(text):
    """Parses and validates one response text. Returns (data, errors).

    - If text isn't valid JSON, return (None, [one error starting with "$:"]).
    - Otherwise run validate() against CLAIM_SCHEMA. Only when that passes, run
      semantic_errors(). Return (data, errors).
    """
    raise NotImplementedError("TODO: check")


def extract_claim(client, document, max_retries=2, model=DEFAULT_MODEL):
    """Extracts a claim with retry-with-feedback. Returns (data, attempts).

    - Sends build_request(document, model=model).
    - Joins the text blocks of the response and runs check().
    - If there are no errors, returns (data, attempt_number), counting from 1.
    - Otherwise appends to the same messages list an assistant turn with the
      failed text, then a user turn with feedback_message(errors), and tries
      again. The first user message (with the document) stays in place.
    - Makes at most max_retries + 1 calls, then raises ExtractionFailed with the
      last errors and the number of attempts.
    """
    raise NotImplementedError("TODO: extract_claim")
