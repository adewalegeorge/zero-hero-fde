"""Model IDs and prices used across the labs.

Check these against the models overview page before you rely on them:
https://platform.claude.com/docs/en/about-claude/models/overview
"""

# The default model for quality-sensitive work.
DEFAULT_MODEL = "claude-opus-5-5"
# The everyday-workload model.
BALANCED_MODEL = "claude-sonnet-5-5"
# The fast, low-cost model for high-volume or sub-agent work.
FAST_MODEL = "claude-haiku-5-5"

# US dollars per million tokens, first-party Claude API rates (November 2026).
PRICES = {
    "claude-opus-5-5": {"input": 4.00, "output": 20.00, "cache_read": 0.20},
    "claude-sonnet-5-5": {"input": 2.00, "output": 10.00, "cache_read": 0.10},
    "claude-haiku-5-5": {"input": 0.10, "output": 0.50, "cache_read": 0.01},
}
