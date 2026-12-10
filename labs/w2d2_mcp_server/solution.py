"""Lab w2d2: reference solution."""

import copy
import json
import re

PROTOCOL_VERSION = "2025-11-25"

PARSE_ERROR = -32700
INVALID_REQUEST = -32600
METHOD_NOT_FOUND = -32601
INVALID_PARAMS = -32602
RESOURCE_NOT_FOUND = -32002

ORDER_ID = re.compile(r"^NW-[0-9]{6}$")

SAMPLE_ORDERS = {
    "NW-100231": {"order_id": "NW-100231", "email": "dana@example.com", "status": "processing",
                  "total": 89.00, "items": ["Ridgeline 2P tent"], "account_type": "consumer"},
    "NW-100245": {"order_id": "NW-100245", "email": "li.wei@example.com", "status": "shipped",
                  "total": 214.50, "items": ["Summit 45L pack"], "account_type": "consumer"},
    "NW-100300": {"order_id": "NW-100300", "email": "buyer@alpineclub.example", "status": "processing",
                  "total": 4120.00, "items": ["32 x Trail headlamp"], "account_type": "corporate"},
}

RESOURCES = {
    "northwind://policies/returns": {
        "name": "Return policy",
        "description": "Northwind's return and refund policy. Read it before you promise a refund.",
        "mimeType": "text/markdown",
        "text": "# Returns\n\nUnused items: full refund within 60 days.\n"
                "Damaged on arrival: full refund or replacement within 30 days.\n"
                "Refunds over $500 need a human supervisor.\n",
    },
    "northwind://catalog/order-statuses": {
        "name": "Order status glossary",
        "description": "Every order status the order system returns and what each one means.",
        "mimeType": "application/json",
        "text": json.dumps({"processing": "Not yet shipped; can be cancelled.",
                            "shipped": "With the carrier; can't be cancelled.",
                            "delivered": "Delivered; eligible for return."}),
    },
}

TOOLS = [
    {
        "name": "lookup_order",
        "description": (
            "Returns one Northwind order by ID: status, items, total in US dollars, and "
            "the account email. Use it when the customer gives an order ID such as "
            "NW-100231. To find orders by email, use search_orders instead."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {"order_id": {"type": "string", "pattern": "^NW-[0-9]{6}$"}},
            "required": ["order_id"],
            "additionalProperties": False,
        },
    },
    {
        "name": "search_orders",
        "description": (
            "Lists every order placed with an account email. Returns an empty list, "
            "not an error, when the email has no orders. Use it when the customer "
            "doesn't know the order ID."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {"email": {"type": "string"}},
            "required": ["email"],
            "additionalProperties": False,
        },
    },
    {
        "name": "cancel_order",
        "description": (
            "Cancels an order that hasn't shipped yet. Fails with a business error if "
            "the order has already shipped; offer a return instead in that case."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {"order_id": {"type": "string", "pattern": "^NW-[0-9]{6}$"}},
            "required": ["order_id"],
            "additionalProperties": False,
        },
    },
]

_RETRYABLE = {"transient": True, "validation": False, "permission": False, "business": False}


def tool_result(data):
    return {"content": [{"type": "text", "text": json.dumps(data, sort_keys=True)}],
            "structuredContent": data, "isError": False}


def tool_error(category, message, customer_message=None):
    if category not in _RETRYABLE:
        raise ValueError("Unknown error category: %s" % category)
    # The agent decides what to do next from these fields: retry, fix its input,
    # or explain the rule to the customer. "Operation failed" leaves it guessing.
    error = {"errorCategory": category, "isRetryable": _RETRYABLE[category], "message": message}
    if customer_message is not None:
        error["customerMessage"] = customer_message
    return {"content": [{"type": "text", "text": json.dumps(error, sort_keys=True)}],
            "structuredContent": error, "isError": True}


def _error(request_id, code, message):
    return {"jsonrpc": "2.0", "id": request_id, "error": {"code": code, "message": message}}


class _InvalidParams(Exception):
    pass


class OrderServer(object):
    def __init__(self, orders=None):
        self.orders = copy.deepcopy(SAMPLE_ORDERS if orders is None else orders)
        self.backend_up = True

    def handle(self, request):
        if not isinstance(request, dict) or request.get("jsonrpc") != "2.0" \
                or not isinstance(request.get("method"), str):
            return _error(request.get("id") if isinstance(request, dict) else None,
                          INVALID_REQUEST, "Invalid Request")
        # A request without an id is a notification: the client expects no reply.
        if "id" not in request:
            return None
        request_id = request["id"]
        handlers = {
            "initialize": self._initialize,
            "ping": lambda params: {},
            "tools/list": lambda params: {"tools": TOOLS},
            "tools/call": self._tools_call,
            "resources/list": self._resources_list,
            "resources/read": self._resources_read,
        }
        handler = handlers.get(request["method"])
        if handler is None:
            return _error(request_id, METHOD_NOT_FOUND, "Method not found: %s" % request["method"])
        params = request.get("params") or {}
        try:
            result = handler(params)
        except _InvalidParams as exc:
            return _error(request_id, INVALID_PARAMS, str(exc))
        except LookupError as exc:
            return _error(request_id, RESOURCE_NOT_FOUND, str(exc))
        return {"jsonrpc": "2.0", "id": request_id, "result": result}

    def _initialize(self, params):
        return {"protocolVersion": PROTOCOL_VERSION,
                "capabilities": {"tools": {}, "resources": {}},
                "serverInfo": {"name": "northwind-orders", "version": "1.0.0"}}

    def _resources_list(self, params):
        return {"resources": [{"uri": uri, "name": r["name"], "description": r["description"],
                               "mimeType": r["mimeType"]} for uri, r in RESOURCES.items()]}

    def _resources_read(self, params):
        uri = params.get("uri")
        if not isinstance(uri, str):
            raise _InvalidParams("resources/read needs a string 'uri'.")
        if uri not in RESOURCES:
            raise LookupError("Resource not found: %s" % uri)
        r = RESOURCES[uri]
        return {"contents": [{"uri": uri, "mimeType": r["mimeType"], "text": r["text"]}]}

    def _tools_call(self, params):
        name = params.get("name")
        args = params.get("arguments")
        # Protocol errors (the request itself is wrong) are JSON-RPC errors. The
        # model never sees them; the client does.
        if name not in {t["name"] for t in TOOLS}:
            raise _InvalidParams("Unknown tool: %s" % name)
        if not isinstance(args, dict):
            raise _InvalidParams("tools/call needs an 'arguments' object.")
        # Everything after this point is a tool execution result. Failures go back
        # as isError results so the model can read them and recover.
        if not self.backend_up:
            return tool_error("transient", "The order system timed out. Retry in a few seconds.")
        if name == "search_orders":
            email = args.get("email", "")
            found = [o for o in self.orders.values() if o["email"] == email]
            # No matches is a successful query, not a failure. The agent should tell
            # the customer, not retry.
            return tool_result({"email": email, "orders": found})
        order_id = args.get("order_id", "")
        if not isinstance(order_id, str) or not ORDER_ID.match(order_id):
            return tool_error("validation", "order_id must look like NW-123456; got %r." % order_id)
        order = self.orders.get(order_id)
        if order is None:
            return tool_error("validation", "No order %s exists. Confirm the ID with the customer."
                              % order_id)
        if order["account_type"] == "corporate":
            return tool_error("permission", "Corporate orders are handled by the B2B team.",
                              "This order is managed by your company's account team.")
        if name == "lookup_order":
            return tool_result(order)
        if order["status"] != "processing":
            return tool_error("business", "Order %s has status %s and can't be cancelled."
                              % (order_id, order["status"]),
                              "Your order has already shipped, so it can't be cancelled. "
                              "You can return it for a full refund within 60 days.")
        order["status"] = "cancelled"
        return tool_result({"order_id": order_id, "status": "cancelled"})


def serve(stdin, stdout, server=None):
    server = server or OrderServer()
    written = 0
    for line in stdin:
        line = line.strip()
        if not line:
            continue
        try:
            request = json.loads(line)
        except ValueError:
            response = _error(None, PARSE_ERROR, "Parse error")
        else:
            response = server.handle(request)
        if response is None:
            continue
        # One JSON object per line, flushed, is the whole stdio framing contract.
        stdout.write(json.dumps(response) + "\n")
        stdout.flush()
        written += 1
    return written
