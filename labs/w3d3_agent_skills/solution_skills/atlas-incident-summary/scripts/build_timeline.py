"""Builds a sorted, de-duplicated Markdown timeline from incident notes.

Usage: python3 build_timeline.py NOTES_FILE [NOTES_FILE ...]

Accepts lines that start with an ISO 8601 UTC time, such as
"2026-11-03T14:02Z dispatch-api 5xx rate above 20%" or
"2026-11-03 14:02 UTC rollback started". Other lines are ignored.
"""

import re
import sys

LINE = re.compile(r"^(\d{4}-\d{2}-\d{2})[T ](\d{2}:\d{2})(?::\d{2})?\s*(?:Z|UTC)?\s+(.*)$")


def build_timeline(lines):
    entries = set()
    for raw in lines:
        match = LINE.match(raw.strip())
        if match:
            day, time, text = match.groups()
            entries.add(("%s %s" % (day, time), text.strip()))
    return ["- %s UTC: %s" % (stamp, text) for stamp, text in sorted(entries)]


def main(paths):
    lines = []
    for path in paths:
        with open(path, encoding="utf-8") as handle:
            lines.extend(handle.read().splitlines())
    print("\n".join(build_timeline(lines)))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
