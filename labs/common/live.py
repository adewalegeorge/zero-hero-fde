"""Creates a real client for optional live runs (FDE_LIVE=1).

The anthropic SDK 1.x needs Python 3.10 or later. Set up credentials in one of
three ways: run `ant auth login`, export ANTHROPIC_API_KEY, or copy .env.example
to .env in the project root and fill in the key.
"""

import os

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def load_env(path=None):
    """Copies KEY=value lines from the project's .env file into os.environ.

    A variable that is already set wins, so a key exported in your shell
    overrides the file. Blank lines and lines starting with # are skipped, an
    optional `export ` prefix is allowed, and matching quotes around a value
    are removed. A missing file is fine: live runs then rely on your shell or
    on `ant auth login`.
    """
    path = path or os.path.join(ROOT, ".env")
    try:
        with open(path, encoding="utf-8") as f:
            lines = f.read().splitlines()
    except FileNotFoundError:
        return
    for line in lines:
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        if line.startswith("export "):
            line = line[len("export "):]
        key, value = line.split("=", 1)
        key, value = key.strip(), value.strip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":
            value = value[1:-1]
        if key and value and key not in os.environ:
            os.environ[key] = value


def real_client():
    import anthropic  # Imported here so offline runs don't need the package.

    load_env()
    return anthropic.Anthropic()
