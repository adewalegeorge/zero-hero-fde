"""Lab w3d1: Claude Code configuration. Replace every NotImplementedError."""

import os
import re

MEMORY_FILE = "CLAUDE.md"
MAX_IMPORT_DEPTH = 5


def parse_frontmatter(text):
    """Splits a Markdown file into (frontmatter dict, body string).

    - Frontmatter is the block between a first line that is exactly "---" and the
      next line that is exactly "---". With no such block, return ({}, text).
    - Support three value forms and strip matching quotes from every string:
        key: value
        key: ["a", "b"]          (an inline list)
        key:                     (a block list)
          - "a"
          - "b"
    - Values are strings or lists of strings. Ignore blank lines.
    """
    raise NotImplementedError("TODO: parse_frontmatter")


def glob_match(path, pattern):
    """Returns True when the repo-relative path matches the glob pattern.

    - path uses forward slashes, such as "services/billing/api/invoices.py".
    - "*" matches any characters except "/".
    - "?" matches one character except "/".
    - "**/" matches zero or more whole directories, so "**/*.py" matches
      "a.py" and "a/b/c.py". A "**" anywhere else matches anything.
    - "{a,b}" matches either alternative, such as "*.{yaml,yml}".
    - The whole path must match, not a prefix.
    """
    raise NotImplementedError("TODO: glob_match")


def rules_for(file_path, rules_dir):
    """Returns the rule files that apply when Claude works on file_path.

    - file_path is relative to the repo root, such as "legacy/src/Main.java".
    - Read every *.md file under rules_dir (including subfolders).
    - A rule with no `paths` frontmatter applies to every file.
    - A rule with `paths` applies when any of its globs matches file_path.
    - Return the matching rule paths relative to rules_dir, with forward
      slashes, sorted alphabetically, such as ["java-legacy.md", "security.md"].
    """
    raise NotImplementedError("TODO: rules_for")


def resolve_memory_files(repo_root, file_path, user_home=None):
    """Returns the CLAUDE.md files that apply to file_path, in load order.

    Order, broadest first:
    1. <user_home>/.claude/CLAUDE.md, when user_home is given and the file exists.
    2. <repo_root>/CLAUDE.md, then <repo_root>/.claude/CLAUDE.md, when they exist.
    3. A CLAUDE.md in each directory from the repo root down to the directory
       that contains file_path, when it exists. Sibling folders never apply.

    file_path is relative to repo_root. The file itself doesn't need to exist.
    Return absolute, normalized paths (os.path.abspath).
    """
    raise NotImplementedError("TODO: resolve_memory_files")


def resolve_imports(memory_file, _depth=0, _seen=None):
    """Returns every file that memory_file pulls in with @path imports, in order.

    - An import is "@" followed by a path, such as "@docs/architecture.md". The
      "@" must not follow a letter, digit, or underscore, so email addresses
      aren't imports. Strip trailing "." "," ")" ":" from the path.
    - Resolve each path relative to the folder of the file that contains it.
    - Ignore imports inside fenced code blocks (```) and inline code spans (`...`).
    - Follow imports depth first: an imported file's own imports come right
      after it. Stop at MAX_IMPORT_DEPTH hops.
    - Skip paths that aren't files, and never list a file twice (cycles happen).
    - Don't include memory_file itself. Return absolute, normalized paths.
    """
    raise NotImplementedError("TODO: resolve_imports")


def choose_mode(task):
    """Recommends "plan" or "direct" execution for a Claude Code task.

    task is a dict:
        description (str)   what the developer asked for
        files (int)         estimated number of files touched, default 1
        approaches (int)    number of viable approaches, default 1
        clear_fix (bool)    True when the cause and the fix are already known

    Return (mode, reasons), where reasons is a list of short strings.
    Recommend "plan" when any of these hold:
    - files >= 5 (a multi-file change)
    - approaches >= 2 (a design decision to make first)
    - the description mentions migrating, restructuring, redesigning, or
      architecture (match "migrat", "restructur", "redesign", "architect",
      case-insensitive)
    - clear_fix is False and files > 1 (unclear scope)
    Otherwise recommend "direct" with the reason "small, well-scoped change".
    """
    raise NotImplementedError("TODO: choose_mode")
