"""Lab w3d1: reference solution."""

import os
import re

MEMORY_FILE = "CLAUDE.md"
MAX_IMPORT_DEPTH = 5


def _unquote(value):
    value = value.strip()
    if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":
        return value[1:-1]
    return value


def parse_frontmatter(text):
    lines = text.splitlines()
    if not lines or lines[0].strip() != "---":
        return {}, text
    end = None
    for i in range(1, len(lines)):
        if lines[i].strip() == "---":
            end = i
            break
    if end is None:
        return {}, text
    data = {}
    current = None
    for raw in lines[1:end]:
        if not raw.strip():
            continue
        stripped = raw.strip()
        if stripped.startswith("- ") and current is not None:
            data[current].append(_unquote(stripped[2:]))
            continue
        if ":" not in raw:
            continue
        key, _, value = raw.partition(":")
        key = key.strip()
        value = value.strip()
        if not value:
            # A key with no value starts a block list on the following lines.
            data[key] = []
            current = key
        elif value.startswith("[") and value.endswith("]"):
            inner = value[1:-1].strip()
            data[key] = [_unquote(v) for v in inner.split(",") if v.strip()] if inner else []
            current = None
        else:
            data[key] = _unquote(value)
            current = None
    body = "\n".join(lines[end + 1:])
    return data, body


def _expand_braces(pattern):
    match = re.search(r"\{([^{}]*)\}", pattern)
    if not match:
        return [pattern]
    head, tail = pattern[:match.start()], pattern[match.end():]
    results = []
    for option in match.group(1).split(","):
        results.extend(_expand_braces(head + option + tail))
    return results


def _glob_regex(pattern):
    out = []
    i = 0
    while i < len(pattern):
        if pattern.startswith("**/", i):
            # "**/" may match no directories at all, so "**/*.py" matches "a.py".
            out.append("(?:.*/)?")
            i += 3
        elif pattern.startswith("**", i):
            out.append(".*")
            i += 2
        elif pattern[i] == "*":
            out.append("[^/]*")
            i += 1
        elif pattern[i] == "?":
            out.append("[^/]")
            i += 1
        else:
            out.append(re.escape(pattern[i]))
            i += 1
    return "^" + "".join(out) + "$"


def glob_match(path, pattern):
    path = path.replace(os.sep, "/")
    return any(re.match(_glob_regex(p), path) for p in _expand_braces(pattern))


def rules_for(file_path, rules_dir):
    file_path = file_path.replace(os.sep, "/")
    matched = []
    for folder, _dirs, files in os.walk(rules_dir):
        for name in files:
            if not name.endswith(".md"):
                continue
            full = os.path.join(folder, name)
            with open(full, encoding="utf-8") as handle:
                meta, _body = parse_frontmatter(handle.read())
            globs = meta.get("paths")
            if isinstance(globs, str):
                globs = [globs]
            # A rule without paths is a global rule. Scoped rules cost context
            # only when Claude touches a matching file.
            if not globs or any(glob_match(file_path, g) for g in globs):
                matched.append(os.path.relpath(full, rules_dir).replace(os.sep, "/"))
    return sorted(matched)


def resolve_memory_files(repo_root, file_path, user_home=None):
    root = os.path.abspath(repo_root)
    found = []
    if user_home is not None:
        found.append(os.path.join(user_home, ".claude", MEMORY_FILE))
    found.append(os.path.join(root, MEMORY_FILE))
    found.append(os.path.join(root, ".claude", MEMORY_FILE))
    # Walk from the root down to the file's folder. Folders that aren't on that
    # path (siblings) never contribute, which keeps billing rules out of dispatch.
    rel_dir = os.path.dirname(file_path.replace("/", os.sep))
    current = root
    for part in [p for p in rel_dir.split(os.sep) if p]:
        current = os.path.join(current, part)
        found.append(os.path.join(current, MEMORY_FILE))
    return [os.path.abspath(p) for p in found if os.path.isfile(p)]


_FENCE = re.compile(r"```.*?```", re.S)
_SPAN = re.compile(r"`[^`\n]*`")
_IMPORT = re.compile(r"(?<![\w`])@([~\w./-]+)")


def resolve_imports(memory_file, _depth=0, _seen=None):
    if _seen is None:
        _seen = {os.path.abspath(memory_file)}
    if _depth >= MAX_IMPORT_DEPTH:
        return []
    with open(memory_file, encoding="utf-8") as handle:
        text = handle.read()
    # Code is documentation, not configuration: an @path in an example must not
    # pull a file into every session.
    text = _SPAN.sub("", _FENCE.sub("", text))
    base = os.path.dirname(os.path.abspath(memory_file))
    result = []
    for raw in _IMPORT.findall(text):
        rel = raw.rstrip(".,):")
        target = os.path.abspath(os.path.join(base, os.path.expanduser(rel)))
        if target in _seen or not os.path.isfile(target):
            continue
        _seen.add(target)
        result.append(target)
        result.extend(resolve_imports(target, _depth + 1, _seen))
    return result


_PLAN_WORDS = ("migrat", "restructur", "redesign", "architect")


def choose_mode(task):
    description = task.get("description", "").lower()
    files = task.get("files", 1)
    approaches = task.get("approaches", 1)
    clear_fix = task.get("clear_fix", False)
    reasons = []
    if files >= 5:
        reasons.append("multi-file change (%d files)" % files)
    if approaches >= 2:
        reasons.append("%d viable approaches: decide before editing" % approaches)
    for word in _PLAN_WORDS:
        if word in description:
            reasons.append("architectural signal: '%s'" % word)
    if not clear_fix and files > 1:
        reasons.append("cause or fix unclear across several files")
    if reasons:
        return "plan", reasons
    return "direct", ["small, well-scoped change"]
