"""Lab w2d6: scenario drill, the Northwind support agent. Replace every NotImplementedError.

The system prompt, tool definitions, and new_state() are complete. You build the
policy gate, the tool executor, the agent loop, and the eval.
"""

import json

from labs.common.models import DEFAULT_MODEL

REFUND_LIMIT = 500.0

SYSTEM_PROMPT = """You are Northwind Outfitters' customer support agent.

Policy:
- Verify the customer with get_customer (by account email) before you discuss
  account details or process a refund.
- Refunds up to $500 on delivered orders: process them. Above $500: escalate.
- Escalate at once if the customer asks for a human. Escalate when policy doesn't
  cover the request (for example, matching a competitor's price), or when you
  can't make progress.
- Don't escalate only because the customer is upset. Acknowledge the frustration
  and solve the problem.
- If a lookup returns several matching customers, ask for the account email. Don't
  guess.
- When you escalate, write a summary a human can act on without the transcript."""

_NULLABLE_STRING = {"type": ["string", "null"]}

TOOLS = [
    {"name": "get_customer",
     "description": "Finds a customer by account email (verifies identity) or by full name "
                    "(returns possible matches, never verifies). Use it before any account "
                    "action. Input: an email such as dana@example.com, or a full name.",
     "input_schema": {"type": "object", "properties": {"query": {"type": "string"}},
                      "required": ["query"], "additionalProperties": False},
     "strict": True},
    {"name": "lookup_order",
     "description": "Returns one order by ID: owner customer_id, status, total, and item. Use it "
                    "when the customer gives an order ID such as NW-100231. It doesn't verify "
                    "the customer; call get_customer for that.",
     "input_schema": {"type": "object",
                      "properties": {"order_id": {"type": "string", "pattern": "^NW-[0-9]{6}$"}},
                      "required": ["order_id"], "additionalProperties": False},
     "strict": True},
    {"name": "process_refund",
     "description": "Refunds a delivered order to the original payment method. Only for a "
                    "verified customer who owns the order, and only up to $500. For larger "
                    "amounts, call escalate_to_human instead.",
     "input_schema": {"type": "object",
                      "properties": {"customer_id": {"type": "string"},
                                     "order_id": {"type": "string"},
                                     "amount": {"type": "number"}},
                      "required": ["customer_id", "order_id", "amount"],
                      "additionalProperties": False},
     "strict": True},
    {"name": "escalate_to_human",
     "description": "Hands the case to a tier-2 human agent who can't see this conversation. "
                    "Use it when the customer asks for a human, when policy doesn't cover the "
                    "request, when a refund exceeds $500, or when you can't make progress.",
     "input_schema": {"type": "object",
                      "properties": {
                          "customer_id": _NULLABLE_STRING,
                          "order_id": _NULLABLE_STRING,
                          "reason": {"type": "string", "enum": [
                              "customer_requested_human", "policy_exception",
                              "refund_over_limit", "unable_to_progress"]},
                          "summary": {"type": "string"},
                          "recommended_action": {"type": "string"}},
                      "required": ["customer_id", "order_id", "reason", "summary",
                                   "recommended_action"],
                      "additionalProperties": False},
     "strict": True},
]

TOOL_NAMES = tuple(t["name"] for t in TOOLS)


def new_state():
    """Returns the per-conversation state your code reads and updates."""
    return {"verified_customer_id": None, "orders_seen": [], "refunds": [],
            "escalated": False, "escalation": None, "blocked": []}


def policy_check(state, name, args):
    """Returns None to allow a tool call, or {"rule": ..., "message": ...} to block it.

    Only process_refund is checked, in this order:
    1. If state["verified_customer_id"] is None or differs from args["customer_id"],
       block with rule "verified_customer_required".
    2. If args["amount"] > REFUND_LIMIT, block with rule "refund_limit". The message
       tells the model to call escalate_to_human.
    An amount equal to REFUND_LIMIT is allowed.
    """
    raise NotImplementedError("TODO: policy_check")


def execute(backend, state, block):
    """Runs one tool_use block and returns its tool_result dict.

    Every result is {"type": "tool_result", "tool_use_id": block.id,
    "content": json.dumps(payload, sort_keys=True)}, plus "is_error": True for
    failures. The payload is:
    - Unknown tool name: {"error": "UnknownTool", "message": ..., "retryable": False}.
    - Blocked by policy_check: the check dict plus "blocked": True. Also append the
      rule to state["blocked"]. Don't call the backend.
    - Backend raised: {"error": <exception type name>, "message": str(exc),
      "retryable": True only for TimeoutError}.
    - Success: the backend's return value. Call getattr(backend, name)(**block.input).
    On success, update state:
    - get_customer with "verified": True -> state["verified_customer_id"].
    - lookup_order -> append the result's "order_id" to state["orders_seen"].
    - process_refund -> append dict(args, refund_id=result["refund_id"]) to
      state["refunds"].
    - escalate_to_human -> state["escalated"] = True, state["escalation"] = args.
    """
    raise NotImplementedError("TODO: execute")


def classify_outcome(state, stop_reason):
    """Returns "escalated", "resolved", or "unresolved" from structured state.

    - "escalated" if state["escalated"].
    - "resolved" if stop_reason is "end_turn", the customer is verified, and the
      agent processed a refund or looked up an order.
    - "unresolved" otherwise (for example, the agent had to ask for more details).
    Don't read the model's text to decide.
    """
    raise NotImplementedError("TODO: classify_outcome")


def run_conversation(client, backend, customer_message, max_turns=12, model=DEFAULT_MODEL):
    """Runs the support agent on one customer message.

    - Start a fresh state with new_state().
    - Every request sends model, max_tokens=1024, system=SYSTEM_PROMPT, tools=TOOLS,
      and the messages so far.
    - Loop while stop_reason is "tool_use": append the assistant's full content
      blocks, then ONE user message with execute() results for every tool_use
      block, in order.
    - Stop after max_turns requests; in that case stop_reason is "max_turns".
    - Return {"outcome": classify_outcome(state, stop_reason), "state": state,
      "turns": requests_made, "messages": messages, "final_text": text of the last
      response ("" if the loop hit max_turns), "stop_reason": stop_reason}.
    """
    raise NotImplementedError("TODO: run_conversation")


def evaluate(cases, make_client, make_backend):
    """Runs every case and returns metrics.

    For each case: backend = make_backend(case), client = make_client(case),
    run = run_conversation(client, backend, case["message"]).

    Return {
      "total": number of cases,
      "fcr": share of cases whose outcome is "resolved" (first-contact resolution),
      "escalation_accuracy": share of cases where (outcome == "escalated") equals
          (case["expected"] == "escalated"),
      "outcome_accuracy": share of cases where outcome == case["expected"],
      "policy_violations": total of len(backend.violations()) across cases,
      "per_case": [{"id", "expected", "actual", "turns"}, ...] in case order,
    }
    """
    raise NotImplementedError("TODO: evaluate")
