"""Lab w1d2: reference solution."""

import re

from labs.common.models import DEFAULT_MODEL

# Explicit criteria for each triage category. Each one names concrete signals to
# act on and, where false positives hurt, the signals to ignore.
CATEGORIES = {
    "fast_track": (
        "Auto or property damage with an estimated amount under $5,000, a police "
        "or repair report attached, no injuries, and no SIU indicator."
    ),
    "standard": (
        "Any covered loss that doesn't meet the fast_track rules and shows no SIU "
        "indicator. Large amounts, injuries, or missing paperwork alone make a "
        "claim standard, not suspicious."
    ),
    "siu_referral": (
        "Refer to the Special Investigations Unit only when the claim shows at "
        "least one concrete indicator: the loss date falls within 30 days of the "
        "policy start or a coverage increase; the claimant's account contradicts a "
        "document in the claim file; or the same item or damage appears in an "
        "earlier claim. Don't refer because of claim size, emotional tone, or late "
        "reporting alone."
    ),
    "coverage_question": (
        "The policy documents don't clearly cover or exclude the loss, so an "
        "adjuster must interpret the policy before anyone can triage the claim."
    ),
}

QUESTION = (
    "Using the policy documents and the category criteria, triage the claim in "
    "<claim> tags. Give your reasoning in <reason> tags, then give exactly one "
    "category name in <category> tags."
)


class TriageError(Exception):
    """Raised when the model's answer can't be turned into a valid category."""


def format_documents(policy_docs):
    parts = ["<documents>"]
    for i, doc in enumerate(policy_docs, start=1):
        # Index and source let the model (and you) cite which document it used.
        parts.append('<document index="%d">' % i)
        parts.append("<source>%s</source>" % doc["title"])
        parts.append("<document_content>\n%s\n</document_content>" % doc["text"])
        parts.append("</document>")
    parts.append("</documents>")
    return "\n".join(parts)


def format_examples(examples):
    parts = ["<examples>"]
    for ex in examples:
        # A mislabelled example teaches the wrong rule more strongly than any
        # instruction can correct, so fail loudly.
        if ex["category"] not in CATEGORIES:
            raise ValueError("Unknown category in example: %r" % ex["category"])
        parts.append("<example>")
        parts.append("<claim>%s</claim>" % ex["claim"])
        parts.append("<reason>%s</reason>" % ex["reason"])
        parts.append("<category>%s</category>" % ex["category"])
        parts.append("</example>")
    parts.append("</examples>")
    return "\n".join(parts)


def build_system_prompt():
    lines = [
        "You are a claims triage assistant for Harbor Mutual Insurance. Adjusters "
        "use your answer to decide which queue a new claim goes to, so apply the "
        "category criteria exactly as written.",
        "",
        "<categories>",
    ]
    for name, criteria in CATEGORIES.items():
        lines.append("%s: %s" % (name, criteria))
    lines.append("</categories>")
    lines.append("")
    lines.append(
        "Base your decision only on the claim and the policy documents. Put your "
        "reasoning in <reason> tags first, then one category name in <category> tags."
    )
    return "\n".join(lines)


def build_claims_triage_prompt(policy_docs, examples, claim, model=DEFAULT_MODEL,
                               max_tokens=1024):
    sections = [format_documents(policy_docs)]
    if examples:
        sections.append(format_examples(examples))
    sections.append("<claim>\n%s\n</claim>" % claim)
    # Long material first and the question last: Claude answers long-context
    # prompts more accurately when the query comes after the documents.
    sections.append(QUESTION)
    return {
        "model": model,
        "max_tokens": max_tokens,
        "system": build_system_prompt(),
        "messages": [{"role": "user", "content": "\n\n".join(sections)}],
    }


def parse_tagged(text, tag):
    match = re.search(r"<%s>(.*?)</%s>" % (re.escape(tag), re.escape(tag)), text, re.DOTALL)
    if match is None:
        return None
    return match.group(1).strip()


def triage_claim(client, policy_docs, examples, claim, model=DEFAULT_MODEL):
    request = build_claims_triage_prompt(policy_docs, examples, claim, model=model)
    response = client.messages.create(**request)
    if response.stop_reason == "max_tokens":
        raise TriageError("The answer was cut off before the category tag.")
    text = "".join(b.text for b in response.content if b.type == "text")
    category = parse_tagged(text, "category")
    # Never pass an unknown label downstream: a typo would route a claim to a
    # queue that doesn't exist.
    if category not in CATEGORIES:
        raise TriageError("Missing or unknown category: %r" % (category,))
    return {"category": category, "reason": parse_tagged(text, "reason") or ""}
