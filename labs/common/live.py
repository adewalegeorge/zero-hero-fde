"""Creates a real client for optional live runs (FDE_LIVE=1).

The anthropic SDK 1.x needs Python 3.10 or later. Set up credentials with
`ant auth login`, or export ANTHROPIC_API_KEY.
"""


def real_client():
    import anthropic  # Imported here so offline runs don't need the package.

    return anthropic.Anthropic()
