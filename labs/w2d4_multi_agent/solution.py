"""Lab w2d4: reference solution."""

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


def _text(response):
    return "".join(b.text for b in response.content if b.type == "text")


def build_subagent_prompt(question, subtask, context=None):
    # The subagent starts with an empty context. Everything it needs (the goal,
    # its slice of the work, prior facts, the output contract) goes in the prompt.
    parts = ["Research goal: %s" % question,
             "Your subtask (%s): %s" % (subtask["id"], subtask["query"])]
    if context:
        parts.append("Context from earlier work:\n" + "\n".join("- %s" % c for c in context))
    parts.append(OUTPUT_FORMAT)
    return "\n\n".join(parts)


def _parse_findings(raw, subtask_id):
    data = json.loads(raw)
    findings = []
    for item in data["findings"]:
        source = item.get("source")
        location = item.get("location")
        confidence = item.get("confidence")
        # A claim without provenance can't be checked or cited, so it isn't a
        # finding. Drop it here rather than let it leak into the report.
        if not source or not location or not isinstance(confidence, (int, float)):
            continue
        findings.append(Finding(item.get("topic", ""), item.get("claim", ""), source, location,
                                float(confidence), subtask_id))
    return findings


def detect_conflicts(findings):
    groups = OrderedDict()
    for f in findings:
        groups.setdefault(f.topic.strip().lower(), []).append(f)
    conflicts = []
    for topic, group in groups.items():
        distinct = {f.claim.strip().lower() for f in group}
        # Two sources agreeing is corroboration. Two sources disagreeing is a
        # conflict: keep both, with attribution, and let a human or the synthesis
        # step decide.
        if len(distinct) > 1:
            conflicts.append({"topic": topic, "claims": [
                {"claim": f.claim, "source": f.source, "location": f.location,
                 "confidence": f.confidence} for f in group]})
    return conflicts


class Coordinator(object):
    def __init__(self, client, model=DEFAULT_MODEL, subagent_model=FAST_MODEL, max_attempts=2):
        self.client = client
        self.model = model
        self.subagent_model = subagent_model
        self.max_attempts = max_attempts

    def plan(self, question):
        response = self.client.messages.create(
            model=self.model, max_tokens=1024, system=PLANNER_SYSTEM,
            messages=[{"role": "user", "content": question}])
        subtasks = json.loads(_text(response))["subtasks"]
        for s in subtasks:
            if s.get("agent") not in SUBAGENT_SYSTEMS:
                raise ValueError("Planner chose an unknown agent: %r" % s.get("agent"))
        return subtasks

    def dispatch(self, question, subtask, context=None):
        prompt = build_subagent_prompt(question, subtask, context)
        last_error = None
        # Local recovery: a subagent retries its own transient failures and only
        # reports up when it can't resolve them.
        for _ in range(self.max_attempts):
            try:
                response = self.client.messages.create(
                    model=self.subagent_model, max_tokens=2048,
                    system=SUBAGENT_SYSTEMS[subtask["agent"]],
                    messages=[{"role": "user", "content": prompt}])
                return _parse_findings(_text(response), subtask["id"])
            except Exception as exc:
                last_error = "%s: %s" % (type(exc).__name__, exc)
        raise SubagentError(last_error)

    def run(self, question, context=None):
        subtasks = self.plan(question)
        findings, gaps = [], []
        # In production these dispatches run concurrently (threads, asyncio, or
        # several Task calls in one coordinator turn). Sequential keeps tests
        # deterministic; the data flow is the same.
        for subtask in subtasks:
            try:
                findings.extend(self.dispatch(question, subtask, context))
            except SubagentError as exc:
                gaps.append({"subtask_id": subtask["id"], "agent": subtask["agent"],
                             "query": subtask["query"], "error": str(exc),
                             "attempts": self.max_attempts})
        completed = len(subtasks) - len(gaps)
        return {"question": question, "findings": findings,
                "conflicts": detect_conflicts(findings), "gaps": gaps,
                "coverage": completed / float(len(subtasks)) if subtasks else 0.0}
