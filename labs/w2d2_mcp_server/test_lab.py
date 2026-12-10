import io
import json

import pytest

from labs.common.loader import load_target

lab = load_target(__file__)


def rpc(server, method, params=None, id=1):
    request = {"jsonrpc": "2.0", "id": id, "method": method}
    if params is not None:
        request["params"] = params
    return server.handle(request)


def call_tool(server, name, arguments):
    response = rpc(server, "tools/call", {"name": name, "arguments": arguments})
    assert "result" in response, response
    return response["result"]


def payload(result):
    [block] = result["content"]
    assert block["type"] == "text"
    return json.loads(block["text"])


def test_initialize_advertises_capabilities_and_echoes_id():
    response = rpc(lab.OrderServer(), "initialize",
                   {"protocolVersion": "2025-11-25", "capabilities": {},
                    "clientInfo": {"name": "test", "version": "0"}}, id=7)
    assert response["jsonrpc"] == "2.0"
    assert response["id"] == 7
    result = response["result"]
    assert result["protocolVersion"] == "2025-11-25"
    assert set(result["capabilities"]) >= {"tools", "resources"}
    assert result["serverInfo"]["name"] == "northwind-orders"


def test_notifications_get_no_response():
    server = lab.OrderServer()
    assert server.handle({"jsonrpc": "2.0", "method": "notifications/initialized"}) is None


def test_tools_list_returns_described_tools_with_input_schemas():
    tools = rpc(lab.OrderServer(), "tools/list")["result"]["tools"]
    assert {t["name"] for t in tools} == {"lookup_order", "search_orders", "cancel_order"}
    for tool in tools:
        assert len(tool["description"]) > 50
        assert tool["inputSchema"]["required"]


def test_lookup_order_success():
    result = call_tool(lab.OrderServer(), "lookup_order", {"order_id": "NW-100245"})
    assert result["isError"] is False
    assert payload(result)["status"] == "shipped"
    assert result["structuredContent"]["total"] == 214.50


def test_validation_error_is_a_tool_result_not_a_protocol_error():
    result = call_tool(lab.OrderServer(), "lookup_order", {"order_id": "100245"})
    assert result["isError"] is True
    error = payload(result)
    assert error["errorCategory"] == "validation"
    assert error["isRetryable"] is False
    assert error["message"]
    missing = payload(call_tool(lab.OrderServer(), "lookup_order", {"order_id": "NW-999999"}))
    assert missing["errorCategory"] == "validation"


def test_backend_outage_is_transient_and_retryable():
    server = lab.OrderServer()
    server.backend_up = False
    result = call_tool(server, "lookup_order", {"order_id": "NW-100245"})
    assert result["isError"] is True
    assert payload(result) == {"errorCategory": "transient", "isRetryable": True,
                               "message": payload(result)["message"]}


def test_permission_and_business_errors_are_not_retryable():
    server = lab.OrderServer()
    permission = payload(call_tool(server, "lookup_order", {"order_id": "NW-100300"}))
    assert permission["errorCategory"] == "permission"
    assert permission["isRetryable"] is False
    business = payload(call_tool(server, "cancel_order", {"order_id": "NW-100245"}))
    assert business["errorCategory"] == "business"
    assert business["isRetryable"] is False
    assert "return" in business["customerMessage"].lower()


def test_cancel_processing_order_changes_only_this_server():
    server = lab.OrderServer()
    result = call_tool(server, "cancel_order", {"order_id": "NW-100231"})
    assert payload(result) == {"order_id": "NW-100231", "status": "cancelled"}
    fresh = lab.OrderServer()
    assert payload(call_tool(fresh, "lookup_order", {"order_id": "NW-100231"}))["status"] == "processing"


def test_empty_search_is_a_valid_result_not_an_error():
    result = call_tool(lab.OrderServer(), "search_orders", {"email": "nobody@example.com"})
    assert result["isError"] is False
    assert payload(result)["orders"] == []


def test_protocol_errors_use_json_rpc_codes():
    server = lab.OrderServer()
    assert rpc(server, "orders/delete")["error"]["code"] == -32601
    assert rpc(server, "tools/call", {"name": "refund_everything", "arguments": {}})["error"]["code"] == -32602
    assert rpc(server, "tools/call", {"name": "lookup_order"})["error"]["code"] == -32602
    assert server.handle({"id": 3, "method": "ping"})["error"]["code"] == -32600


def test_resources_list_and_read():
    server = lab.OrderServer()
    resources = rpc(server, "resources/list")["result"]["resources"]
    uris = {r["uri"] for r in resources}
    assert "northwind://policies/returns" in uris
    assert all("text" not in r for r in resources)
    contents = rpc(server, "resources/read", {"uri": "northwind://policies/returns"})["result"]["contents"]
    assert "$500" in contents[0]["text"]
    assert rpc(server, "resources/read", {"uri": "northwind://nope"})["error"]["code"] == -32002


def test_serve_speaks_newline_delimited_json():
    lines = [
        json.dumps({"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {}}),
        json.dumps({"jsonrpc": "2.0", "method": "notifications/initialized"}),
        "",
        "{not json",
        json.dumps({"jsonrpc": "2.0", "id": 2, "method": "tools/list"}),
    ]
    stdout = io.StringIO()
    written = lab.serve(io.StringIO("\n".join(lines) + "\n"), stdout)
    out = [json.loads(line) for line in stdout.getvalue().splitlines()]
    assert written == 3
    assert [r.get("id") for r in out] == [1, None, 2]
    assert out[1]["error"]["code"] == -32700
    assert len(out[2]["result"]["tools"]) == 3
