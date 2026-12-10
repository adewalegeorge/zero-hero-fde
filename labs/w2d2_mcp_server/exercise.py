"""Lab w2d2: build an MCP-style server. Replace every NotImplementedError.

The data, tool definitions, and resources below are complete. You write the
protocol handling and the error contract.
"""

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

def tool_result(data):
    """Wraps a successful tool result in the MCP shape.

    Returns {"content": [{"type": "text", "text": json.dumps(data, sort_keys=True)}],
             "structuredContent": data, "isError": False}
    """
    raise NotImplementedError("TODO: tool_result")


def tool_error(category, message, customer_message=None):
    """Wraps a tool failure in the MCP shape, with structured metadata.

    - category is one of "transient", "validation", "permission", "business".
      Raise ValueError for anything else.
    - The error dict is {"errorCategory": category, "isRetryable": <bool>,
      "message": message}, plus "customerMessage" when customer_message isn't None.
    - Only transient errors are retryable.
    - Returns {"content": [{"type": "text", "text": json.dumps(error, sort_keys=True)}],
               "structuredContent": error, "isError": True}
    """
    raise NotImplementedError("TODO: tool_error")


class OrderServer(object):
    """An MCP-style server for Northwind orders, speaking JSON-RPC 2.0.

    Attributes:
    - orders: a deep copy of the orders passed in (default SAMPLE_ORDERS), so
      cancelling an order never changes the module-level data.
    - backend_up: True. Tests set it to False to simulate an order-system outage.
    """

    def __init__(self, orders=None):
        raise NotImplementedError("TODO: OrderServer.__init__")

    def handle(self, request):
        """Handles one JSON-RPC request dict and returns the response dict.

        Protocol rules:
        - A request must have "jsonrpc": "2.0" and a string "method". Otherwise
          return an error with code INVALID_REQUEST.
        - A request with no "id" is a notification (for example
          "notifications/initialized"). Return None.
        - A success response is {"jsonrpc": "2.0", "id": <id>, "result": {...}}.
        - An error response is {"jsonrpc": "2.0", "id": <id>,
          "error": {"code": <int>, "message": <str>}}.
        - Unknown method: METHOD_NOT_FOUND.

        Methods:
        - initialize: {"protocolVersion": PROTOCOL_VERSION,
          "capabilities": {"tools": {}, "resources": {}},
          "serverInfo": {"name": "northwind-orders", "version": "1.0.0"}}
        - ping: {}
        - tools/list: {"tools": TOOLS}
        - resources/list: {"resources": [...]}, one entry per RESOURCES item with
          uri, name, description, and mimeType (not the text).
        - resources/read: params {"uri": ...}. Returns {"contents": [{"uri",
          "mimeType", "text"}]}. Missing or non-string uri: INVALID_PARAMS.
          Unknown uri: RESOURCE_NOT_FOUND.
        - tools/call: params {"name": ..., "arguments": {...}}.
            * Unknown tool name, or arguments missing or not a dict: INVALID_PARAMS
              (a protocol error).
            * backend_up is False: tool_error("transient", ...).
            * search_orders: tool_result({"email": email, "orders": [matching
              orders]}). No matches is a valid empty result, not an error.
            * lookup_order and cancel_order:
                - order_id doesn't match ORDER_ID: tool_error("validation", ...)
                - order doesn't exist: tool_error("validation", ...)
                - order account_type is "corporate": tool_error("permission", ...)
                - lookup_order: tool_result(order)
                - cancel_order on an order whose status isn't "processing":
                  tool_error("business", ..., customer_message=...)
                - cancel_order otherwise: set status to "cancelled" and return
                  tool_result({"order_id": ..., "status": "cancelled"})
        """
        raise NotImplementedError("TODO: OrderServer.handle")


def serve(stdin, stdout, server=None):
    """Runs the stdio transport: newline-delimited JSON in, newline-delimited JSON out.

    - Read stdin line by line. Skip blank lines.
    - A line that isn't valid JSON gets an error response with code PARSE_ERROR
      and id None.
    - Otherwise pass the dict to server.handle() (create OrderServer() if server is
      None). Write nothing for notifications.
    - Write each response as json.dumps(response) + "\n" and flush stdout.
    - Return the number of responses written.
    """
    raise NotImplementedError("TODO: serve")
