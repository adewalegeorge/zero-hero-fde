"""Lab w3d2: hooks and CI. Replace every NotImplementedError.

This file doubles as the hook script. Claude Code runs it before each matching
tool call, sends the hook input as JSON on stdin, and reads the exit code:
0 allows the call, and 2 blocks it and shows stderr to Claude.
"""

import json
import os
import re
import shlex
import sys

PROTECTED_BRANCHES = ("main", "master")
ENV_TEMPLATES = (".env.example", ".env.sample", ".env.template")
SEVERITY_ORDER = {"low": 0, "medium": 1, "high": 2, "critical": 3}
DEFAULT_HOOK_COMMAND = 'python3 "$CLAUDE_PROJECT_DIR"/.claude/hooks/guard_hook.py'

# The prompt your CI job sends with `claude -p`. Precision comes from explicit
# criteria like these; the severity and confidence filter is only a backstop.
REVIEW_PROMPT = """Review the diff in this pull request.

Report only these issues:
- critical: data loss, security holes (secrets in code, injection, auth bypass),
  or money calculated with float in services/billing.
- high: a bug that a test would catch: wrong logic, unhandled None, off-by-one,
  or a broken public API contract.
- medium: missing tests for new behavior in a changed file.

Don't report style, naming, formatting, or patterns that match the surrounding
code. If you aren't sure an issue is real, leave it out.

For each finding, return file, line, severity, confidence (0 to 1), category,
message, and suggestion. Return {"findings": []} when nothing qualifies."""


class ReviewError(Exception):
    """Raised when the Claude Code run failed or returned unusable output."""


def decide(hook_input):
    """Returns (exit_code, stderr_message) for one PreToolUse hook input.

    hook_input is the parsed JSON Claude Code sends, for example:
        {"hook_event_name": "PreToolUse", "cwd": "/repo",
         "tool_name": "Bash", "tool_input": {"command": "rm -rf /"}}

    Return (2, reason) to block and (0, "") to allow. Block:
    - Bash: a recursive rm (-r, -R, -rf, -fr, --recursive) whose target is
      "/", "/*", "~", "~/", or "$HOME". Look at every segment of a chained
      command (split on ;, &&, ||, and |).
    - Bash: a force push (--force, -f, --force-with-lease, or a "+" refspec)
      to main or master, including "HEAD:main". When a force push names no
      branch, block it too: you can't prove it's safe.
    - Bash: piping curl or wget into a shell (sh, bash, zsh), such as
      "curl https://x | sh" or "curl -s x | sudo bash".
    - Bash: any token that names a .env file or a path through a secrets/
      folder, such as "cat .env" or "cp secrets/db.key /tmp". Reading a secret
      puts it in the transcript. A bare word like "grep secrets" is fine.
    - Edit, Write, MultiEdit: a file_path that is a .env file, or that has a
      "secrets" or "migrations" folder in it. Make an absolute path relative
      to hook_input["cwd"] first when it's inside cwd.
    .env.example, .env.sample, and .env.template are not secrets.
    Every reason must say what to do instead. Allow any other tool.
    """
    raise NotImplementedError("TODO: decide")


def main(stdin=None, stderr=None):
    """Reads hook JSON from stdin, writes any reason to stderr, returns the exit code.

    When stdin isn't valid JSON, fail closed: write a reason and return 2. A
    guard that allows everything when it breaks isn't a guard.
    """
    raise NotImplementedError("TODO: main")


def build_settings(command=DEFAULT_HOOK_COMMAND):
    """Returns the settings.json content that wires this hook into Claude Code.

    Shape:
        {"hooks": {"PreToolUse": [
            {"matcher": "Bash", "hooks": [{"type": "command", "command": ..., "timeout": 10}]},
            {"matcher": "Edit|Write|MultiEdit", "hooks": [ ...same hook... ]}
        ]}}
    """
    raise NotImplementedError("TODO: build_settings")


def parse_review(output):
    """Returns the list of findings from `claude -p --output-format json` output.

    output is the JSON text (or an already parsed dict) of the result envelope:
        {"type": "result", "subtype": "success", "is_error": false,
         "result": "<final text>", "structured_output": {...} (with --json-schema)}

    - Raise ReviewError when is_error is true or subtype isn't "success".
    - Read findings from structured_output when present. Otherwise parse the
      result text as JSON, after removing a ```json ... ``` fence if there is one.
      Raise ReviewError when it isn't JSON.
    - The payload is {"findings": [...]} or a bare list.
    - Normalize each finding to a dict with file (str), line (int), severity
      (lowercase, one of SEVERITY_ORDER), confidence (float 0-1), category (str,
      default "general"), message (str), and suggestion (str, default "").
    - Skip findings that are missing file, line, severity, or message, or whose
      severity or confidence is invalid. One bad finding must not sink the run.
    """
    raise NotImplementedError("TODO: parse_review")


def filter_findings(findings, min_severity="high", min_confidence=0.8, already_reported=None):
    """Returns the findings worth posting, most severe first.

    - Keep findings at or above min_severity and min_confidence.
    - Drop findings whose (file, line, category) matches a finding in
      already_reported, so re-runs after new commits don't repeat comments.
    - Sort by severity (critical first), then file, then line.
    """
    raise NotImplementedError("TODO: filter_findings")


def to_pr_comment(findings):
    """Returns a Markdown pull request comment.

    - Start with the line "<!-- claude-review -->" so the bot can update its own
      comment instead of adding a new one.
    - With no findings, the second line is "**Claude review:** no blocking issues found."
    - Otherwise the second line is "**Claude review:** N finding(s)" (use
      "1 finding" and "2 findings"), then one bullet per finding:
        - **HIGH** `path/to/file.py:42` (category, confidence 0.90): message
          Suggested fix: suggestion           (only when there is a suggestion)
    """
    raise NotImplementedError("TODO: to_pr_comment")


if __name__ == "__main__":
    sys.exit(main())
