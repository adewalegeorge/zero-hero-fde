"""Lab w2d4: multi-agent orchestration. Replace every NotImplementedError.

The prompts, SubagentError, and Finding are complete. You write the prompt
builder, the conflict detector, and the Coordinator.
"""

import json
from collections import OrderedDict

from labs.common.models import DEFAULT_MODEL, FAST_MODEL

PLANNER_SYSTEM = (
    "You are the research coordinator. Split the question into 2-5 subtasks that "
    "don't overlap. Assign each to one agent: web_search (public web sources) or "
    "doc_analysis (the client's uploaded documents). Reply with JSON only: "
    '{"subtasks": [{"id": "s1", "agent": "web_search", "query": "..."}]}'
)

SUBAGENT_SYSTEMS = {
    "web_search": "You research public web sources and report findings with exact sources.",
    "doc_analysis": "You analyze the client's documents and report findings with exact locations.",
}

OUTPUT_FORMAT = (
    'Reply with JSON only: {"findings": [{"topic": "short-topic-key", "claim": "...", '
    '"source": "URL or document name", "location": "page, section, or paragraph", '
    '"confidence": 0.0-1.0}]}. Every finding needs a source and a location. If you '
    'find nothing, return {"findings": []}.'
)


class SubagentError(Exception):
    """Raised when a subagent fails on every attempt."""


class Finding(object):
    """One claim with its provenance."""

    def __init__(self, topic, claim, source, location, confidence, subtask_id):
        self.topic = topic
        self.claim = claim
        self.source = source
        self.location = location
        self.confidence = confidence
        self.subtask_id = subtask_id

    def to_dict(self):
        return {"topic": self.topic, "claim": self.claim, "source": self.source,
                "location": self.location, "confidence": self.confidence,
                "subtask_id": self.subtask_id}

    def __repr__(self):
        return "Finding(%r)" % (self.to_dict(),)


def build_subagent_prompt(question, subtask, context=None):
    """Returns a self-contained prompt for one subagent.

    The subagent sees nothing but this prompt, so it must contain:
    - the research goal (question),
    - the subtask id and query,
    - each context item, if context (a list of strings) is given,
    - OUTPUT_FORMAT, word for word.
    """
    raise NotImplementedError("TODO: build_subagent_prompt")


def detect_conflicts(findings):
    """Finds topics where sources disagree.

    - Group findings by topic, normalized with .strip().lower(). Keep first-seen
      order.
    - A group is a conflict when it holds two or more different claims (compare
      claims with .strip().lower()). Identical claims from several sources are
      corroboration, not conflict.
    - Return a list of {"topic": normalized_topic, "claims": [{"claim", "source",
      "location", "confidence"}, ...]} with every finding in the group, so both
      sides keep their attribution.
    """
    raise NotImplementedError("TODO: detect_conflicts")


class Coordinator(object):
    """A hub-and-spoke coordinator. Every subagent call goes through it."""

    def __init__(self, client, model=DEFAULT_MODEL, subagent_model=FAST_MODEL, max_attempts=2):
        raise NotImplementedError("TODO: Coordinator.__init__")

    def plan(self, question):
        """Asks the model for subtasks and returns them as a list of dicts.

        - One call: model=self.model, max_tokens=1024, system=PLANNER_SYSTEM, and
          the question as the only user message.
        - Parse the reply as JSON and return its "subtasks" list.
        - Raise ValueError if any subtask's "agent" isn't a key of SUBAGENT_SYSTEMS.
        """
        raise NotImplementedError("TODO: Coordinator.plan")

    def dispatch(self, question, subtask, context=None):
        """Runs one subagent and returns its findings as a list of Finding.

        - Each attempt is one call: model=self.subagent_model, max_tokens=2048,
          system=SUBAGENT_SYSTEMS[subtask["agent"]], and messages containing ONLY
          one user message: build_subagent_prompt(question, subtask, context).
          Don't send the coordinator's own history.
        - Parse the reply as JSON. Turn each item of "findings" into a Finding with
          subtask_id=subtask["id"]. Drop items with no source, no location, or a
          confidence that isn't a number.
        - If the call raises or the reply can't be parsed, try again, up to
          self.max_attempts attempts in total. After the last failure, raise
          SubagentError with a message that includes the exception type.
        """
        raise NotImplementedError("TODO: Coordinator.dispatch")

    def run(self, question, context=None):
        """Plans, dispatches every subtask, and aggregates a report.

        - A SubagentError for one subtask must not stop the others. Record it as a
          gap: {"subtask_id", "agent", "query", "error": str(exc),
          "attempts": self.max_attempts}.
        - Return {"question": question, "findings": [all Findings, in subtask
          order], "conflicts": detect_conflicts(findings), "gaps": [...],
          "coverage": completed_subtasks / total_subtasks as a float}.
        """
        raise NotImplementedError("TODO: Coordinator.run")
