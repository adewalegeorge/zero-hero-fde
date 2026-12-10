"""Lab w2d6: reference solution."""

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
    return {"verified_customer_id": None, "orders_seen": [], "refunds": [],
            "escalated": False, "escalation": None, "blocked": []}


def policy_check(state, name, args):
    if name != "process_refund":
        return None
    # Verification first: an unverified refund is wrong at any amount.
    if state["verified_customer_id"] is None or state["verified_customer_id"] != args.get("customer_id"):
        return {"rule": "verified_customer_required",
                "message": "Verify the customer with get_customer before processing a refund."}
    if float(args.get("amount", 0)) > REFUND_LIMIT:
        return {"rule": "refund_limit",
                "message": "Refunds over $%.2f need a human. Call escalate_to_human with a "
                           "summary and the refund amount." % REFUND_LIMIT}
    return None


def _result(block_id, payload, is_error=False):
    out = {"type": "tool_result", "tool_use_id": block_id,
           "content": json.dumps(payload, sort_keys=True)}
    if is_error:
        out["is_error"] = True
    return out


def execute(backend, state, block):
    name, args = block.name, block.input or {}
    if name not in TOOL_NAMES:
        return _result(block.id, {"error": "UnknownTool", "message": "Unknown tool: %s" % name,
                                  "retryable": False}, True)
    check = policy_check(state, name, args)
    if check:
        state["blocked"].append(check["rule"])
        return _result(block.id, dict(check, blocked=True), True)
    try:
        result = getattr(backend, name)(**args)
    except Exception as exc:
        # Only timeouts are worth retrying. Telling the model so stops it from
        # retrying a permission error or giving up on a blip.
        return _result(block.id, {"error": type(exc).__name__, "message": str(exc),
                                  "retryable": isinstance(exc, TimeoutError)}, True)
    if name == "get_customer" and result.get("verified") is True:
        state["verified_customer_id"] = result["customer_id"]
    elif name == "lookup_order":
        state["orders_seen"].append(result["order_id"])
    elif name == "process_refund":
        state["refunds"].append(dict(args, refund_id=result["refund_id"]))
    elif name == "escalate_to_human":
        state["escalated"] = True
        state["escalation"] = dict(args)
    return _result(block.id, result)


def classify_outcome(state, stop_reason):
    # The outcome comes from what the agent did (structured state), not from
    # parsing the final message.
    if state["escalated"]:
        return "escalated"
    if stop_reason == "end_turn" and state["verified_customer_id"] and \
            (state["refunds"] or state["orders_seen"]):
        return "resolved"
    return "unresolved"


def _block_dict(block):
    if hasattr(block, "model_dump"):
        return block.model_dump()
    return block.to_dict()


def run_conversation(client, backend, customer_message, max_turns=12, model=DEFAULT_MODEL):
    state = new_state()
    messages = [{"role": "user", "content": customer_message}]
    turns, stop_reason, final_text = 0, None, ""
    while turns < max_turns:
        response = client.messages.create(model=model, max_tokens=1024, system=SYSTEM_PROMPT,
                                          tools=TOOLS, messages=messages)
        turns += 1
        messages.append({"role": "assistant", "content": [_block_dict(b) for b in response.content]})
        stop_reason = response.stop_reason
        if stop_reason != "tool_use":
            final_text = "".join(b.text for b in response.content if b.type == "text")
            break
        messages.append({"role": "user", "content": [
            execute(backend, state, b) for b in response.content if b.type == "tool_use"]})
    else:
        stop_reason = "max_turns"
    return {"outcome": classify_outcome(state, stop_reason), "state": state, "turns": turns,
            "messages": messages, "final_text": final_text, "stop_reason": stop_reason}


def evaluate(cases, make_client, make_backend):
    per_case, violations = [], 0
    for case in cases:
        backend = make_backend(case)
        run = run_conversation(make_client(case), backend, case["message"])
        violations += len(backend.violations())
        per_case.append({"id": case["id"], "expected": case["expected"],
                         "actual": run["outcome"], "turns": run["turns"]})
    total = float(len(per_case)) or 1.0
    return {
        "total": len(per_case),
        "fcr": sum(1 for c in per_case if c["actual"] == "resolved") / total,
        "escalation_accuracy": sum(1 for c in per_case if (c["actual"] == "escalated")
                                   == (c["expected"] == "escalated")) / total,
        "outcome_accuracy": sum(1 for c in per_case if c["actual"] == c["expected"]) / total,
        "policy_violations": violations,
        "per_case": per_case,
    }
