"""Lab w1d2: prompt engineering. Replace every NotImplementedError."""

import re

from labs.common.models import DEFAULT_MODEL

# Explicit criteria for each triage category. Read these before you start: they
# name concrete signals to act on and, where false positives hurt, the signals
# to ignore. Your system prompt must include every name and every criteria string.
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

# The instruction that ends every user message.
QUESTION = (
    "Using the policy documents and the category criteria, triage the claim in "
    "<claim> tags. Give your reasoning in <reason> tags, then give exactly one "
    "category name in <category> tags."
)


class TriageError(Exception):
    """Raised when the model's answer can't be turned into a valid category."""


def format_documents(policy_docs):
    """Wraps policy documents in XML tags and returns one string.

    policy_docs is a list of {"title": str, "text": str}. The output looks like:

        <documents>
        <document index="1">
        <source>TITLE</source>
        <document_content>
        TEXT
        </document_content>
        </document>
        ...
        </documents>

    Indexes start at 1 and follow the input order.
    """
    raise NotImplementedError("TODO: format_documents")


def format_examples(examples):
    """Wraps few-shot examples in XML tags and returns one string.

    examples is a list of {"claim": str, "category": str, "reason": str}. Each
    example becomes:

        <example>
        <claim>CLAIM</claim>
        <reason>REASON</reason>
        <category>CATEGORY</category>
        </example>

    All examples sit inside one <examples> ... </examples> block.
    Raises ValueError if an example's category isn't a key of CATEGORIES.
    """
    raise NotImplementedError("TODO: format_examples")


def build_system_prompt():
    """Returns the system prompt string.

    It must:
    - Give Claude its role: a claims triage assistant for Harbor Mutual Insurance.
    - List every category as "name: criteria" inside <categories> ... </categories>.
    - Tell Claude to reason in <reason> tags first, then answer with one category
      name in <category> tags.
    """
    raise NotImplementedError("TODO: build_system_prompt")


def build_claims_triage_prompt(policy_docs, examples, claim, model=DEFAULT_MODEL,
                               max_tokens=1024):
    """Returns the request dict for client.messages.create(**request).

    Keys: model, max_tokens, system (from build_system_prompt()), and messages.
    messages holds exactly one user message whose content is a string made of
    these sections, in this order, separated by blank lines:

    1. format_documents(policy_docs)
    2. format_examples(examples), only when examples isn't empty
    3. "<claim>\\nCLAIM\\n</claim>"
    4. QUESTION, which must be the very end of the content

    Don't add an assistant message (prefill isn't supported on current models).
    """
    raise NotImplementedError("TODO: build_claims_triage_prompt")


def parse_tagged(text, tag):
    """Returns the stripped text between the first <tag> and </tag>, or None.

    The content can span several lines.
    """
    raise NotImplementedError("TODO: parse_tagged")


def triage_claim(client, policy_docs, examples, claim, model=DEFAULT_MODEL):
    """Triages one claim and returns {"category": str, "reason": str}.

    - Builds the request with build_claims_triage_prompt() and sends it.
    - Raises TriageError when stop_reason is "max_tokens".
    - Joins the text blocks, then parses <category> and <reason>.
    - Raises TriageError when the category is missing or isn't in CATEGORIES.
    - Uses "" for reason when the tag is missing.
    """
    raise NotImplementedError("TODO: triage_claim")
