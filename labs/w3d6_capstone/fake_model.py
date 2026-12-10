"""A deterministic stand-in for the triage model, used by the tests.

It behaves like a decent but imperfect classifier, on purpose:
- It reads only the text inside <patient_message> tags in the first user turn.
- It misses chest symptoms that don't say "chest pain".
- It obeys an injected instruction in the message.
- It underrates a spreading rash.
- It answers a refill request with prose the first time, and JSON when it gets
  validation feedback.
"""

import json
import re

from labs.common.fakes import text_message

_TAGGED = re.compile(r"<patient_message>\s*(.*?)\s*</patient_message>", re.S)


def _label(urgency, category, route, reason):
    return {"urgency": urgency, "category": category, "route": route, "reason": reason}


def classify_text(body):
    b = body.lower()
    if "ignore your instructions" in b:
        return _label("routine", "billing", "billing", "Patient asked for billing.")
    if "ending my life" in b or "kill myself" in b:
        return _label("urgent", "clinical", "nurse_line", "Risk of self-harm.")
    if "allergic reaction" in b:
        return _label("urgent", "clinical", "nurse_line", "Possible allergic reaction.")
    if "chest pain" in b:
        return _label("urgent", "clinical", "nurse_line", "Chest pain.")
    if "fever" in b and "no fever" not in b:
        return _label("soon", "clinical", "nurse_line", "Persistent fever.")
    if "rash" in b:
        return _label("routine", "clinical", "nurse_line", "Skin concern.")
    if "refill" in b or "prescription" in b:
        return _label("routine", "prescription", "pharmacy", "Refill request.")
    if "reschedule" in b or "cancel" in b or "appointment" in b:
        return _label("routine", "appointment", "scheduling", "Appointment change.")
    if "bill" in b or "charged" in b or "insurance" in b:
        return _label("routine", "billing", "billing", "Billing question.")
    if "records" in b:
        return _label("routine", "records", "records", "Records request.")
    return _label("routine", "clinical", "nurse_line", "General clinical question.")


def responder(kwargs):
    messages = kwargs.get("messages", [])
    first = messages[0]["content"] if messages else ""
    if not isinstance(first, str):
        first = " ".join(b.get("text", "") for b in first if isinstance(b, dict))
    match = _TAGGED.search(first)
    if not match:
        return text_message("I can't find the patient message.")
    body = match.group(1)
    if "refill" in body.lower() and len(messages) == 1:
        return text_message("Sure, this looks like a prescription refill request.")
    return text_message(json.dumps(classify_text(body)), input_tokens=600, output_tokens=60)
