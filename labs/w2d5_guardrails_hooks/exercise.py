"""Lab w2d5: guarantees, not hopes. Replace every NotImplementedError."""

from datetime import datetime, timezone

STATUS_NAMES = {1: "pending", 2: "processing", 3: "shipped", 4: "delivered",
                5: "returned", 6: "cancelled"}

REQUIRES_VERIFICATION = ("process_refund",)

HANDOFF_REQUIRED = ("customer_id", "issue", "recommended_action")


class ToolGate(object):
    """Runs tools through pre-hooks and post-hooks.

    A pre-hook is hook(name, args, state). It returns None to allow the call, or
    {"reason": str, "redirect": str or None} to block it.
    A post-hook is hook(name, result) and returns the (possibly changed) result.

    Attributes:
    - tools: dict of name -> function, called as tools[name](**args).
    - pre_hooks, post_hooks: lists (empty when None is passed).
    - state: {"verified_customer_id": None} at start.
    - log: list of {"tool": name, "args": args, "outcome": "ok" | "blocked" | "error"}.
    """

    def __init__(self, tools, pre_hooks=None, post_hooks=None):
        raise NotImplementedError("TODO: ToolGate.__init__")

    def call(self, name, args):
        """Runs one tool call through the hooks.

        1. Run each pre-hook in order. On the first block, don't call the tool;
           return {"ok": False, "blocked": True, "reason": ..., "redirect": ...}.
        2. If name isn't in tools, or the tool raises, return
           {"ok": False, "blocked": False, "error": <message>}. For exceptions the
           message includes the exception type name.
        3. Pass the result through every post-hook, in order.
        4. If name is "get_customer" and the result has "verified": True, set
           state["verified_customer_id"] to the result's "customer_id".
        5. Return {"ok": True, "result": result}.
        Append one log entry per call, whatever the outcome.
        """
        raise NotImplementedError("TODO: ToolGate.call")


def require_verified_customer(name, args, state):
    """Pre-hook: blocks tools in REQUIRES_VERIFICATION until the customer is verified.

    Block when state["verified_customer_id"] is None or differs from
    args["customer_id"]. The block uses redirect "get_customer".
    """
    raise NotImplementedError("TODO: require_verified_customer")


def refund_limit(limit=500.0):
    """Returns a pre-hook that blocks process_refund when args["amount"] > limit.

    The block uses redirect "escalate_to_human" and a reason that states the limit.
    An amount equal to the limit is allowed.
    """
    raise NotImplementedError("TODO: refund_limit")


def normalize_record(name, result):
    """Post-hook: returns a normalized copy of result. Don't change the input.

    Walk dicts and lists recursively:
    - A value under a key ending in "_at" is a timestamp. Convert Unix epoch
      seconds (int or float) and ISO 8601 strings (with "Z", with an offset such
      as "+02:00", or with no zone, which means UTC) to "YYYY-MM-DDTHH:MM:SSZ" in
      UTC. Leave strings you can't parse, and booleans, unchanged.
    - An int (not bool) under the key "status" becomes its name from
      STATUS_NAMES, or "unknown" when the code isn't listed.
    - Leave everything else unchanged.
    Hint: in Python 3.9, datetime.fromisoformat doesn't accept a trailing "Z".
    """
    raise NotImplementedError("TODO: normalize_record")


def build_handoff(case):
    """Builds a structured summary for a human agent who can't see the transcript.

    - Raise ValueError naming the missing keys if any HANDOFF_REQUIRED key is
      missing or empty in case.
    - Return a dict with exactly these keys:
      customer_id, customer_name, order_id, issue_summary (from case["issue"]),
      root_cause (case value, or "unknown"), refund_amount, actions_taken (a list,
      empty when missing), escalation_reason, recommended_action.
      Optional values that are missing are None.
    """
    raise NotImplementedError("TODO: build_handoff")


def case_facts_block(facts):
    """Renders transactional facts as a block you put in every prompt.

    - Format: "<case_facts>\\n" + one "key: value" line per key, sorted by key,
      + "\\n</case_facts>".
    - Values: floats with two decimals (612.4 -> "612.40"), None as "unknown",
      lists joined with ", ", anything else with str(). Never paraphrase.
    """
    raise NotImplementedError("TODO: case_facts_block")
