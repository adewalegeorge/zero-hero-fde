import json

import pytest

from labs.common.fakes import Block, FakeClient, text_message, tool_use_message
from labs.common.loader import live_enabled, load_target

lab = load_target(__file__)

CUSTOMERS = {"dana@example.com": {"customer_id": "C-1001", "name": "Dana Ortiz", "verified": True}}
ORDERS = {"NW-100231": {"order_id": "NW-100231", "status": "delivered", "total": 89.0,
                        "customer_id": "C-1001"}}


def get_customer(email):
    if email not in CUSTOMERS:
        raise LookupError("no customer with email " + email)
    return CUSTOMERS[email]


def lookup_order(order_id):
    return ORDERS[order_id]


IMPL = {"get_customer": get_customer, "lookup_order": lookup_order}


def _tools_by_name():
    return {t["name"]: t for t in lab.define_tools()}


def test_define_tools_has_strict_well_formed_schemas():
    tools = _tools_by_name()
    assert set(tools) == {"get_customer", "lookup_order"}
    for tool in tools.values():
        assert set(tool) >= {"name", "description", "input_schema"}
        assert tool.get("strict") is True
        schema = tool["input_schema"]
        assert schema["type"] == "object"
        assert schema["additionalProperties"] is False
        assert sorted(schema["required"]) == sorted(schema["properties"])
    assert list(tools["get_customer"]["input_schema"]["properties"]) == ["email"]
    assert list(tools["lookup_order"]["input_schema"]["properties"]) == ["order_id"]
    assert tools["lookup_order"]["input_schema"]["properties"]["order_id"]["pattern"] == "^NW-[0-9]{6}$"


def test_descriptions_are_detailed_and_point_to_each_other():
    tools = _tools_by_name()
    for name, other in (("get_customer", "lookup_order"), ("lookup_order", "get_customer")):
        desc = tools[name]["description"]
        assert len(desc) >= 150, "Write at least three full sentences."
        assert other in desc, "Say when to use %s instead." % other


def test_execute_returns_one_result_per_tool_use_in_order():
    msg = tool_use_message([("get_customer", {"email": "dana@example.com"}),
                            ("lookup_order", {"order_id": "NW-100231"})], text="Checking both.")
    results = lab.execute_tool_calls(msg.content, IMPL)
    ids = [b.id for b in msg.content if b.type == "tool_use"]
    assert [r["tool_use_id"] for r in results] == ids
    assert all(r["type"] == "tool_result" for r in results)
    assert json.loads(results[0]["content"])["customer_id"] == "C-1001"
    assert json.loads(results[1]["content"])["status"] == "delivered"
    assert not any(r.get("is_error") for r in results)


def test_execute_reports_unknown_tool_as_error():
    msg = tool_use_message(("delete_account", {"email": "dana@example.com"}))
    [result] = lab.execute_tool_calls(msg.content, IMPL)
    assert result["is_error"] is True
    assert "delete_account" in result["content"]


def test_execute_catches_exceptions_and_keeps_going():
    msg = tool_use_message([("get_customer", {"email": "nobody@example.com"}),
                            ("lookup_order", {"order_id": "NW-100231"})])
    results = lab.execute_tool_calls(msg.content, IMPL)
    assert len(results) == 2
    assert results[0]["is_error"] is True
    assert "nobody@example.com" in results[0]["content"]
    assert not results[1].get("is_error")


def test_run_agent_returns_text_when_no_tools_needed():
    client = FakeClient(["Our store opens at 9 a.m."])
    result = lab.run_agent(client, "When do you open?", IMPL)
    assert result.text == "Our store opens at 9 a.m."
    assert result.turns == 1
    assert result.stop_reason == "end_turn"
    assert [t["name"] for t in client.calls[0]["tools"]] == ["get_customer", "lookup_order"]


def test_run_agent_appends_assistant_blocks_then_tool_results():
    first = tool_use_message(("lookup_order", {"order_id": "NW-100231"}), text="Let me check.")
    client = FakeClient([first, "Your order was delivered."])
    result = lab.run_agent(client, "Where is NW-100231?", IMPL, system="You are Northwind support.")
    assert result.text == "Your order was delivered."
    second = client.calls[1]
    assert second["system"] == "You are Northwind support."
    assert [m["role"] for m in second["messages"]] == ["user", "assistant", "user"]
    assistant = second["messages"][1]["content"]
    assert assistant[0] == {"type": "text", "text": "Let me check."}
    assert assistant[1]["type"] == "tool_use"
    [tool_result] = second["messages"][2]["content"]
    assert tool_result["tool_use_id"] == assistant[1]["id"]
    assert result.messages[-1]["role"] == "assistant"


def test_parallel_calls_return_in_one_user_message():
    first = tool_use_message([("get_customer", {"email": "dana@example.com"}),
                              ("lookup_order", {"order_id": "NW-100231"})])
    client = FakeClient([first, "Refund eligible."])
    lab.run_agent(client, "dana@example.com, order NW-100231 is broken", IMPL)
    messages = client.calls[1]["messages"]
    assert len(messages) == 3, "All results for one turn belong in one user message."
    assert len(messages[2]["content"]) == 2


def test_loop_ignores_text_and_follows_stop_reason():
    # The text says "done", but stop_reason says the model wants a tool.
    first = tool_use_message(("get_customer", {"email": "dana@example.com"}), text="I'm done.")
    client = FakeClient([first, "Verified."])
    result = lab.run_agent(client, "Verify me: dana@example.com", IMPL)
    assert result.turns == 2
    assert result.text == "Verified."


def test_non_tool_stop_reason_ends_loop():
    client = FakeClient([text_message("The order", stop_reason="max_tokens")])
    result = lab.run_agent(client, "Tell me everything", IMPL)
    assert result.stop_reason == "max_tokens"
    assert result.turns == 1


def test_max_turns_is_a_safety_net():
    def always_tools(kwargs):
        return tool_use_message(("lookup_order", {"order_id": "NW-100231"}))

    client = FakeClient(responder=always_tools)
    with pytest.raises(lab.MaxTurnsExceeded):
        lab.run_agent(client, "loop forever", IMPL, max_turns=3)
    assert len(client.calls) == 3


@pytest.mark.live
@pytest.mark.skipif(not live_enabled(), reason="set FDE_LIVE=1 to call the real API")
def test_live_agent_uses_lookup_order():
    from labs.common.live import real_client

    result = lab.run_agent(real_client(), "What is the status of order NW-100231?", IMPL,
                           max_tokens=2000)
    tool_names = [b.get("name") for m in result.messages if m["role"] == "assistant"
                  for b in m["content"] if b.get("type") == "tool_use"]
    assert "lookup_order" in tool_names
    assert "delivered" in result.text.lower()
