"""Lab w3d3: reference solution."""

import os
import re

NAME_PATTERN = re.compile(r"^[a-z0-9-]+$")
RESERVED_WORDS = ("anthropic", "claude")
MAX_NAME = 64
MAX_DESCRIPTION = 1024
MAX_BODY_LINES = 500
MECHANISMS = ("hook", "mcp", "subagent", "claude_md", "skill")


def _unquote(value):
    value = value.strip()
    if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":
        return value[1:-1]
    return value


def parse_frontmatter(text):
    """Splits Markdown into (frontmatter dict, body). Provided: you wrote it on w3d1.

    Returns (None, text) when the file has no frontmatter block, so callers can
    tell "missing" apart from "empty".
    """
    lines = text.splitlines()
    if not lines or lines[0].strip() != "---":
        return None, text
    end = None
    for i in range(1, len(lines)):
        if lines[i].strip() == "---":
            end = i
            break
    if end is None:
        return None, text
    data = {}
    current = None
    for raw in lines[1:end]:
        stripped = raw.strip()
        if not stripped:
            continue
        if stripped.startswith("- ") and current is not None:
            data[current].append(_unquote(stripped[2:]))
            continue
        if ":" not in raw:
            continue
        key, _, value = raw.partition(":")
        key, value = key.strip(), value.strip()
        if not value:
            data[key] = []
            current = key
        elif value.startswith("[") and value.endswith("]"):
            data[key] = [_unquote(v) for v in value[1:-1].split(",") if v.strip()]
            current = None
        else:
            data[key] = _unquote(value)
            current = None
    return data, "\n".join(lines[end + 1:])


_LINK = re.compile(r"\[[^\]]*\]\(([^)\s]+)\)")
_XML = re.compile(r"<[A-Za-z/][^>]*>")
_WHEN = re.compile(r"\bwhen\b", re.I)


def _check_name(name, folder):
    if not name:
        return ["name: missing"]
    problems = []
    if not NAME_PATTERN.match(name):
        problems.append("name: use only lowercase letters, numbers, and hyphens")
    if len(name) > MAX_NAME:
        problems.append("name: longer than %d characters" % MAX_NAME)
    for word in RESERVED_WORDS:
        if word in name:
            problems.append("name: contains the reserved word '%s'" % word)
    if _XML.search(name):
        problems.append("name: contains an XML tag")
    if name != folder:
        problems.append("name: '%s' doesn't match the folder name '%s'" % (name, folder))
    return problems


def _check_description(description):
    if not description or not description.strip():
        return ["description: missing"]
    problems = []
    if len(description) > MAX_DESCRIPTION:
        problems.append("description: longer than %d characters" % MAX_DESCRIPTION)
    # Claude picks skills from their descriptions alone, before it reads any
    # body. Without a "when", the skill rarely triggers at the right moment.
    if not _WHEN.search(description):
        problems.append("description: say when to use the skill (include 'when')")
    if _XML.search(description):
        problems.append("description: contains an XML tag")
    return problems


def validate_skill(skill_dir):
    path = os.path.join(skill_dir, "SKILL.md")
    if not os.path.isfile(path):
        return ["file: SKILL.md not found in %s" % skill_dir]
    with open(path, encoding="utf-8") as handle:
        text = handle.read()
    meta, body = parse_frontmatter(text)
    if meta is None:
        return ["frontmatter: SKILL.md must start with a --- frontmatter block"]
    folder = os.path.basename(os.path.normpath(skill_dir))
    name = meta.get("name") if isinstance(meta.get("name"), str) else ""
    description = meta.get("description") if isinstance(meta.get("description"), str) else ""
    problems = _check_name(name, folder) + _check_description(description)
    if not body.strip():
        problems.append("body: empty; write the procedure Claude follows")
    elif len(body.splitlines()) >= MAX_BODY_LINES:
        problems.append("body: %d lines; move detail into linked files" % len(body.splitlines()))
    if "TODO" in text:
        problems.append("body: remove the TODO placeholders")
    for target in _LINK.findall(body):
        if target.startswith(("http://", "https://", "mailto:", "#")):
            continue
        rel = target.split("#", 1)[0]
        if not os.path.isfile(os.path.join(skill_dir, rel)):
            problems.append("link: %s not found" % rel)
    return problems


_RULES = [
    ("must_always_happen", "hook",
     "It must happen every time: a hook enforces it; instructions only ask."),
    ("needs_external_system", "mcp",
     "Claude can't reach that system yet: an MCP server gives it tools and data."),
    ("isolated_context", "subagent",
     "A subagent keeps verbose or parallel work out of the main context and returns a summary."),
    ("applies_to_every_session", "claude_md",
     "A short, always-true convention belongs in CLAUDE.md, which loads every session."),
    ("repeatable_procedure", "skill",
     "An on-demand workflow belongs in a skill: only its description loads until it's needed."),
]


def pick_mechanism(need):
    hits = [(m, why) for flag, m, why in _RULES if need.get(flag)]
    if not hits:
        raise ValueError("Describe the need: set at least one flag.")
    chosen, why = hits[0]
    reasons = [why]
    for other, _ in hits[1:]:
        reasons.append("Also consider %s for the rest of the need." % other)
    return chosen, reasons


def choose_session(prior_context_valid, changed_files=(), compare_approaches=False):
    if compare_approaches:
        return "fork", ("Fork the session so each approach starts from the same "
                        "analysis without polluting the other.")
    if not prior_context_valid:
        # Resuming would replay stale tool results as if they were still true.
        return "fresh_with_summary", ("Start a new session and inject a structured "
                                      "summary of the findings that still hold.")
    if changed_files:
        return "resume", ("Resume, and tell the session these files changed so it "
                          "re-reads them: " + ", ".join(changed_files))
    return "resume", "Resume: the earlier context is still accurate."
