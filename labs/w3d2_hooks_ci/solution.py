"""Lab w3d2: reference solution.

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

_DANGEROUS_RM_TARGETS = ("/", "/*", "~", "~/", "$HOME", "${HOME}")
_SEGMENT_SPLIT = re.compile(r"&&|\|\||;|\|")
_PIPE_TO_SHELL = re.compile(r"\b(curl|wget)\b[^|]*\|\s*(sudo\s+)?(ba|z|da)?sh\b")
_SHELL_FROM_CURL = re.compile(r"\b(ba|z)?sh\s+<\(\s*(curl|wget)\b")


class ReviewError(Exception):
    """Raised when the Claude Code run failed or returned unusable output."""


def _tokens(segment):
    try:
        return shlex.split(segment)
    except ValueError:
        # Unbalanced quotes: fall back to whitespace so the check still runs.
        return segment.split()


def _is_secret_path(path):
    parts = [p for p in path.replace("\\", "/").split("/") if p]
    if not parts:
        return False
    name = parts[-1]
    if name in ENV_TEMPLATES:
        return False
    if name == ".env" or name.startswith(".env."):
        return True
    return "secrets" in parts


def _check_rm(tokens):
    if not tokens or tokens[0] != "rm":
        return None
    flags = [t for t in tokens[1:] if t.startswith("-")]
    targets = [t for t in tokens[1:] if not t.startswith("-")]
    recursive = "--recursive" in flags or any(
        not f.startswith("--") and ("r" in f or "R" in f) for f in flags)
    if recursive and any(t in _DANGEROUS_RM_TARGETS for t in targets):
        return ("Blocked: recursive delete of the root or home folder. "
                "Delete the specific build or temp folder you mean instead.")
    return None


def _check_push(tokens):
    if len(tokens) < 2 or tokens[0] != "git" or "push" not in tokens:
        return None
    args = tokens[tokens.index("push") + 1:]
    flags = [a for a in args if a.startswith("-")]
    positional = [a for a in args if not a.startswith("-")]
    refspecs = positional[1:]
    force = any(f in ("--force", "-f") or f.startswith("--force-with-lease") for f in flags)
    force = force or any(r.startswith("+") for r in refspecs)
    if not force:
        return None
    if not refspecs:
        # The branch depends on local state the hook can't see, so fail closed.
        return ("Blocked: force push without an explicit branch. Name a feature "
                "branch, for example `git push --force-with-lease origin my-branch`.")
    for ref in refspecs:
        dest = ref.lstrip("+").split(":")[-1].replace("refs/heads/", "")
        if dest in PROTECTED_BRANCHES:
            return ("Blocked: force push to %s rewrites shared history. Push to a "
                    "feature branch and open a pull request." % dest)
    return None


def _check_bash(command):
    if _PIPE_TO_SHELL.search(command) or _SHELL_FROM_CURL.search(command):
        return ("Blocked: piping a download into a shell runs unreviewed code. "
                "Download the script, show it for review, and run it only if asked.")
    for segment in _SEGMENT_SPLIT.split(command):
        tokens = _tokens(segment.strip())
        if tokens and tokens[0] == "sudo":
            tokens = tokens[1:]
        for check in (_check_rm, _check_push):
            reason = check(tokens)
            if reason:
                return reason
        for token in tokens:
            token = token.lstrip("<>")
            # A bare word such as `grep secrets` isn't a path; only check folders
            # when the token contains a slash.
            if _is_secret_path(token) and ("/" in token or token.startswith(".env")):
                return ("Blocked: %s is a secret. Use .env.example for the variable "
                        "names, and ask a human for the values." % token)
    return None


def _check_edit(tool_input, cwd):
    path = tool_input.get("file_path") or tool_input.get("notebook_path") or ""
    if cwd and os.path.isabs(path):
        root = cwd.rstrip("/") + "/"
        if path.startswith(root):
            # Judge the repo-relative path, so a checkout folder that happens to
            # be called "migrations" doesn't block every edit.
            path = path[len(root):]
    if _is_secret_path(path):
        return "Blocked: %s holds secrets. Edit .env.example instead." % path
    if "migrations" in path.replace("\\", "/").split("/"):
        return ("Blocked: %s is a database migration. Migrations need DBA review; "
                "describe the schema change you need instead." % path)
    return None


def decide(hook_input):
    tool = hook_input.get("tool_name", "")
    tool_input = hook_input.get("tool_input") or {}
    reason = None
    if tool == "Bash":
        reason = _check_bash(tool_input.get("command", ""))
    elif tool in ("Edit", "Write", "MultiEdit", "NotebookEdit"):
        reason = _check_edit(tool_input, hook_input.get("cwd", ""))
    if reason:
        return 2, reason
    return 0, ""


def main(stdin=None, stderr=None):
    stdin = stdin or sys.stdin
    stderr = stderr or sys.stderr
    try:
        hook_input = json.loads(stdin.read())
    except ValueError:
        stderr.write("Blocked: the guard hook couldn't read its input.\n")
        return 2
    code, reason = decide(hook_input)
    if reason:
        stderr.write(reason + "\n")
    return code


def build_settings(command=DEFAULT_HOOK_COMMAND):
    hook = {"type": "command", "command": command, "timeout": 10}
    return {"hooks": {"PreToolUse": [
        {"matcher": "Bash", "hooks": [dict(hook)]},
        {"matcher": "Edit|Write|MultiEdit", "hooks": [dict(hook)]},
    ]}}


def _strip_fence(text):
    match = re.search(r"```(?:json)?\s*(.*?)```", text, re.S)
    return match.group(1) if match else text


def _normalize(raw):
    if not isinstance(raw, dict):
        return None
    try:
        severity = str(raw["severity"]).lower()
        finding = {
            "file": str(raw["file"]),
            "line": int(raw["line"]),
            "severity": severity,
            "confidence": float(raw.get("confidence", 0)),
            "category": str(raw.get("category") or "general"),
            "message": str(raw["message"]),
            "suggestion": str(raw.get("suggestion") or ""),
        }
    except (KeyError, TypeError, ValueError):
        return None
    if severity not in SEVERITY_ORDER or not 0 <= finding["confidence"] <= 1:
        return None
    return finding


def parse_review(output):
    envelope = json.loads(output) if isinstance(output, str) else output
    if envelope.get("is_error") or envelope.get("subtype", "success") != "success":
        raise ReviewError("Claude Code run failed: %s" % envelope.get("subtype"))
    payload = envelope.get("structured_output")
    if payload is None:
        try:
            payload = json.loads(_strip_fence(envelope.get("result", "")))
        except ValueError:
            raise ReviewError("Review output isn't JSON. Use --json-schema.")
    raw = payload.get("findings", []) if isinstance(payload, dict) else payload
    return [f for f in (_normalize(r) for r in raw or []) if f is not None]


def _key(finding):
    return (finding.get("file"), finding.get("line"), finding.get("category", "general"))


def filter_findings(findings, min_severity="high", min_confidence=0.8, already_reported=None):
    floor = SEVERITY_ORDER[min_severity]
    seen = set(_key(f) for f in (already_reported or []))
    kept = [f for f in findings
            if SEVERITY_ORDER[f["severity"]] >= floor
            and f["confidence"] >= min_confidence
            and _key(f) not in seen]
    return sorted(kept, key=lambda f: (-SEVERITY_ORDER[f["severity"]], f["file"], f["line"]))


def to_pr_comment(findings):
    lines = ["<!-- claude-review -->"]
    if not findings:
        lines.append("**Claude review:** no blocking issues found.")
        return "\n".join(lines)
    noun = "finding" if len(findings) == 1 else "findings"
    lines.append("**Claude review:** %d %s" % (len(findings), noun))
    lines.append("")
    for f in findings:
        lines.append("- **%s** `%s:%d` (%s, confidence %.2f): %s" % (
            f["severity"].upper(), f["file"], f["line"], f["category"], f["confidence"],
            f["message"]))
        if f.get("suggestion"):
            lines.append("  Suggested fix: %s" % f["suggestion"])
    return "\n".join(lines)


if __name__ == "__main__":
    sys.exit(main())
