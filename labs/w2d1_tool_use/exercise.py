"""Lab w2d1: tool use and the agent loop. Replace every NotImplementedError."""

import json

from labs.common.models import DEFAULT_MODEL


class MaxTurnsExceeded(Exception):
    """Raised when the model still wants tools after max_turns requests."""


class AgentResult(object):
    """What run_agent returns.

    text        -- the text of the final assistant message
    messages    -- the full conversation history you sent and received
    turns       -- how many API requests the loop made
    stop_reason -- the stop_reason of the final response
    """

    def __init__(self, text, messages, turns, stop_reason):
        self.text = text
        self.messages = messages
        self.turns = turns
        self.stop_reason = stop_reason


def define_tools():
    """Returns two tool definitions: get_customer and lookup_order.

    Each definition is a dict with these keys:
    - name: "get_customer" or "lookup_order".
    - description: at least 3 sentences. Say what the tool returns, when to use it,
      and when not to use it (point to the other tool). Mention the input format.
    - input_schema: a JSON Schema object with "type": "object", "properties",
      "required" (every property), and "additionalProperties": False.
    - strict: True, so the API validates the model's input against the schema.

    get_customer takes one property, "email" (string).
    lookup_order takes one property, "order_id" (string, pattern "^NW-[0-9]{6}$").
    """
    raise NotImplementedError("TODO: define_tools")


def execute_tool_calls(blocks, impl):
    """Runs every tool_use block in blocks and returns a list of tool_result dicts.

    - blocks is response.content. Skip blocks whose type isn't "tool_use".
    - impl maps a tool name to a Python function. Call it as impl[name](**block.input).
    - Return one result per tool_use block, in the same order:
      {"type": "tool_result", "tool_use_id": block.id, "content": <string>}
    - If the function returns a string, use it as content. Otherwise use
      json.dumps(value, sort_keys=True).
    - If the tool name isn't in impl, or the function raises, don't stop. Return
      {"type": "tool_result", "tool_use_id": ..., "content": <error text>,
       "is_error": True}. The error text must include the tool name for unknown
      tools, and the exception message for failures.
    """
    raise NotImplementedError("TODO: execute_tool_calls")


def run_agent(client, user_msg, tools_impl, max_turns=10, system=None, model=DEFAULT_MODEL,
              max_tokens=1024):
    """Runs the agent loop until the model stops asking for tools.

    - Start with messages = [{"role": "user", "content": user_msg}].
    - Send model, max_tokens, messages, and tools=define_tools() on every request.
      Send system only when it isn't None.
    - While stop_reason == "tool_use":
        1. Append the assistant turn with ALL its content blocks, as dicts
           (block.to_dict() on the fake, block.model_dump() on the real SDK).
        2. Run execute_tool_calls() and append ONE user message whose content is
           the full list of tool_result blocks.
        3. Call the API again.
    - Any other stop_reason ends the loop. Append the final assistant turn and
      return AgentResult(text, messages, turns, stop_reason), where text joins the
      text blocks of the final response.
    - If the loop has made max_turns requests and the model still asks for tools,
      raise MaxTurnsExceeded. The cap is a safety net, not the way the loop ends.
    """
    raise NotImplementedError("TODO: run_agent")
