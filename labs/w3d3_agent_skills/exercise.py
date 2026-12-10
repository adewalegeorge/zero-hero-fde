"""Lab w3d3: Agent Skills and the Agent SDK. Replace every NotImplementedError."""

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


def validate_skill(skill_dir):
    """Returns a list of problems with the skill in skill_dir. [] means valid.

    Start every problem with the part it concerns, followed by a colon:
    "file:", "frontmatter:", "name:", "description:", "body:", or "link:".
    Check, in this order:
    - file: SKILL.md exists in skill_dir. If not, return that one problem.
    - frontmatter: the file starts with a --- block. If not, return that one problem.
    - name: present; only lowercase letters, numbers, and hyphens; at most 64
      characters; doesn't contain "anthropic" or "claude"; equals the folder name.
    - description: present and non-empty; at most 1024 characters; contains the
      word "when" (case-insensitive) so Claude knows when to use the skill.
    - name and description: no XML tags, such as "<tool>" (report under the
      field's own prefix).
    - body: not empty; fewer than 500 lines. Long detail belongs in linked files.
    - body: no "TODO" anywhere in SKILL.md (frontmatter or body).
    - link: every relative Markdown link, such as [guide](severity.md), points
      to a file that exists in the skill folder. Ignore http(s):, mailto:, and
      "#anchor" links, and drop any "#anchor" suffix before you check.
    """
    raise NotImplementedError("TODO: validate_skill")


def pick_mechanism(need):
    """Recommends where a piece of team knowledge or behavior should live.

    need is a dict of booleans (missing keys are False):
        must_always_happen       it must run every time, with no model judgment
        needs_external_system    Claude must read or act on a system it can't reach today
        isolated_context         verbose or parallel work that would flood the main context
        applies_to_every_session a short convention that is true for all work in the repo
        repeatable_procedure     a multi-step workflow people run on demand

    Return (mechanism, reasons). Check in this priority order and return the
    first match: "hook", "mcp", "subagent", "claude_md", "skill".
    reasons is a list of strings: the first explains the choice; add one more
    for each other flag that is set, naming the mechanism that complements it.
    Raise ValueError when no flag is set.
    """
    raise NotImplementedError("TODO: pick_mechanism")


def choose_session(prior_context_valid, changed_files=(), compare_approaches=False):
    """Chooses how to continue earlier Agent SDK or Claude Code work.

    Return (action, note):
    - ("fork", ...) when compare_approaches is True: fork_session branches from
      the shared analysis so each approach gets its own history.
    - ("fresh_with_summary", ...) when prior_context_valid is False: the old tool
      results are stale, so start a new session and inject a structured summary.
    - ("resume", note) otherwise. When changed_files is not empty, the note names
      every changed file so the resumed session re-reads only those.
    """
    raise NotImplementedError("TODO: choose_session")
