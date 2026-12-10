"""Lab w2d1: reference solution."""

import json

from labs.common.models import DEFAULT_MODEL


class MaxTurnsExceeded(Exception):
    """Raised when the model still wants tools after max_turns requests."""


class AgentResult(object):
    def __init__(self, text, messages, turns, stop_reason):
        self.text = text
        self.messages = messages
        self.turns = turns
        self.stop_reason = stop_reason


def define_tools():
    # The description is the main signal the model uses to pick a tool. Each one
    # says what it returns, when to use it, and when to use the other tool instead,
    # so two tools that both touch "customers" never look interchangeable.
    return [
        {
            "name": "get_customer",
            "description": (
                "Looks up a Northwind Outfitters customer by the email address on "
                "their account and returns customer_id, name, loyalty tier, and "
                "whether the identity is verified. Use this first whenever a customer "
                "contacts support, before you discuss any order or refund. Don't use "
                "it to find orders; call lookup_order with an order ID for that. "
                "Input: a full email address, for example dana@example.com."
            ),
            "input_schema": {
                "type": "object",
                "properties": {
                    "email": {
                        "type": "string",
                        "description": "The customer's account email, for example dana@example.com.",
                    }
                },
                "required": ["email"],
                "additionalProperties": False,
            },
            "strict": True,
        },
        {
            "name": "lookup_order",
            "description": (
                "Returns one order by its order ID: status, items, total in US "
                "dollars, order date, and the customer_id that owns it. Use this when "
                "the customer gives an order number or asks about shipping, returns, "
                "or refunds for a specific order. Don't use it to identify the "
                "customer; call get_customer for that. Input: an order ID in the "
                "form NW-123456. If the customer gives no order ID, ask for it "
                "instead of guessing."
            ),
            "input_schema": {
                "type": "object",
                "properties": {
                    "order_id": {
                        "type": "string",
                        "pattern": "^NW-[0-9]{6}$",
                        "description": "Order ID in the form NW-123456.",
                    }
                },
                "required": ["order_id"],
                "additionalProperties": False,
            },
            "strict": True,
        },
    ]


def _block_dict(block):
    if hasattr(block, "model_dump"):
        return block.model_dump()
    return block.to_dict()


def execute_tool_calls(blocks, impl):
    results = []
    for block in blocks:
        if block.type != "tool_use":
            continue
        func = impl.get(block.name)
        if func is None:
            # Tell the model what went wrong so it can pick a real tool, instead of
            # crashing the whole loop on one bad call.
            results.append({"type": "tool_result", "tool_use_id": block.id,
                            "content": "Unknown tool: %s" % block.name, "is_error": True})
            continue
        try:
            value = func(**(block.input or {}))
        except Exception as exc:
            results.append({"type": "tool_result", "tool_use_id": block.id,
                            "content": "%s failed: %s" % (block.name, exc), "is_error": True})
            continue
        content = value if isinstance(value, str) else json.dumps(value, sort_keys=True)
        results.append({"type": "tool_result", "tool_use_id": block.id, "content": content})
    return results


def _text(response):
    return "".join(b.text for b in response.content if b.type == "text")


def run_agent(client, user_msg, tools_impl, max_turns=10, system=None, model=DEFAULT_MODEL,
              max_tokens=1024):
    messages = [{"role": "user", "content": user_msg}]
    tools = define_tools()
    turns = 0
    while True:
        if turns >= max_turns:
            raise MaxTurnsExceeded("Model still asked for tools after %d requests." % max_turns)
        params = {"model": model, "max_tokens": max_tokens, "messages": messages, "tools": tools}
        if system is not None:
            params["system"] = system
        response = client.messages.create(**params)
        turns += 1
        # The full blocks go back, including tool_use, so each tool_result has a
        # matching tool_use id in the previous assistant turn.
        messages.append({"role": "assistant",
                         "content": [_block_dict(b) for b in response.content]})
        # stop_reason is the only termination signal. Text such as "I'm done" can
        # sit next to tool_use blocks, so reading the text would end the loop early.
        if response.stop_reason != "tool_use":
            return AgentResult(_text(response), messages, turns, response.stop_reason)
        # Every result for this turn goes in ONE user message. Splitting parallel
        # results across messages breaks the pairing the API expects.
        messages.append({"role": "user", "content": execute_tool_calls(response.content, tools_impl)})
