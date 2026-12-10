# Lab w2d2: MCP: build a server

## Story

**Customer:** Northwind Outfitters (fictional), an outdoor-gear retailer with a
support organization of 120 agents.
**Your role:** Forward deployed engineer (FDE).

Yesterday's tools live inside one Python script. Northwind's platform lead,
Marcus Bell, wants the order system exposed once, through the Model Context
Protocol (MCP), so the support agent, the engineers' Claude Code sessions, and a
planned returns assistant all use the same integration. He has one hard
requirement: last quarter an internal bot retried a failed cancellation 40 times
because every error said "Operation failed". Your server must tell the agent
whether an error is worth retrying, and it must never report "no orders found"
when the real problem is that the order system is down.

## Goals

By the end of this lab, you can:

- Explain the roles of MCP hosts, clients, and servers, and the difference
  between tools, resources, and prompts.
- Handle the JSON-RPC 2.0 methods a basic server needs: `initialize`,
  `tools/list`, `tools/call`, `resources/list`, and `resources/read`.
- Separate protocol errors (JSON-RPC `error` objects) from tool execution errors
  (`result` with `isError: true`).
- Return structured error metadata: `errorCategory` (`transient`, `validation`,
  `permission`, or `business`) and `isRetryable`.
- Tell an access failure apart from a valid empty result.
- Run a server over the stdio transport with newline-delimited JSON.

## Steps

1. Read the MCP introduction and skim the tools and resources sections of the
   specification (links in the day plan).
2. Read `exercise.py`. The order data, `TOOLS`, and `RESOURCES` are complete.
3. Implement `tool_result()` and `tool_error()`. Decide which categories are
   retryable before you write code.
4. Implement `OrderServer.__init__()` and `handle()`. Start with the protocol
   checks (invalid request, notification, unknown method), then `initialize`,
   `ping`, and the list methods.
5. Implement `tools/call`. Write the protocol checks first, then the tool logic.
   Walk through the docstring's rules in order.
6. Implement `resources/read`, including the not-found error.
7. Implement `serve()` and run the tests:

   ```bash
   python3 fde.py test w2d2
   ```

8. Try the server by hand. Pipe a request into it:

   ```bash
   echo '{"jsonrpc":"2.0","id":1,"method":"tools/list"}' | \
     python3 -c "import sys; from labs.w2d2_mcp_server.solution import serve; serve(sys.stdin, sys.stdout)"
   ```

## Hints

- MCP tool definitions use `inputSchema` (camel case). The Claude Messages API
  uses `input_schema`. MCP clients translate between them.
- An unknown tool name is a protocol error: the client sent a bad request. A
  malformed `order_id` is a tool error: the model chose bad input and can fix it.
- A search that finds nothing succeeded. Return `isError: false` with an empty
  list. If you return an error, the agent retries a query that can't succeed. If
  you return an empty list when the backend is down, the agent tells the customer
  they have no orders.
- Copy the orders with `copy.deepcopy`. A shallow copy lets one test's
  cancellation leak into the next test.

## Stretch (optional)

- Port the server to the official MCP Python SDK with `FastMCP` (Python 3.10 or
  later: `pip install mcp`). Decorate one function per tool, keep your
  `tool_error` metadata, and compare the amount of code.
- Register the server in Claude Code with a project-scoped `.mcp.json`. Put any
  credentials in environment variables (for example `${NORTHWIND_API_TOKEN}`),
  never in the file.
- Add a prompt (`prompts/list`, `prompts/get`) that gives support agents a
  ready-made "summarize this order for a refund decision" template.

## Exam mapping

Claude Certified Architect – Foundations, Domain 2 (Task 2.2: structured error
responses for MCP tools; Task 2.4: integrating MCP servers and exposing content
catalogs as resources).
