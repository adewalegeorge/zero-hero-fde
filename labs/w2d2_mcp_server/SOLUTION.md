# Solution walkthrough: w2d2 MCP server

Read this after you attempt the lab. The reference code is in `solution.py`.

## What the solution does

1. **`tool_result()` and `tool_error()`** produce the two shapes a tool call can
   return. Both put a JSON string in a `text` content block, because every MCP
   client can read text, and repeat the data in `structuredContent` for clients
   that read structured output. `tool_error()` derives `isRetryable` from the
   category: only `transient` errors are worth retrying.
2. **`handle()`** checks the envelope first. A missing `jsonrpc: "2.0"` or
   `method` is an invalid request. A missing `id` marks a notification, which
   gets no response. A table maps each method to a handler; anything else is
   "method not found".
3. **Two kinds of errors.** The handler raises `_InvalidParams` for problems with
   the request itself (unknown tool, missing `arguments`, missing `uri`), and
   `handle()` turns them into JSON-RPC `error` objects. Problems the model can act
   on (bad order ID, outage, permission, business rule) come back as `result`
   objects with `isError: true`, so the client passes them to the model.
4. **The order of checks in `tools/call`** matters. The outage check runs first,
   so a down backend never looks like "order not found". `search_orders` returns
   an empty list as a success. The `permission` and `business` errors include a
   `customerMessage` the agent can relay without inventing policy.
5. **`serve()`** reads one JSON object per line, writes one per line, flushes
   after each write, and stays alive after a malformed line by answering with a
   parse error.

## Why it matters to an FDE

- Customers often have a legacy system with inconsistent errors. Your MCP server
  is where you translate that mess into a contract the agent can reason about.
  The four categories map to four different agent actions: retry, fix input,
  stop and explain, or escalate.
- An MCP server built once serves every host: Claude Code, Claude Desktop, the
  Agent SDK, and the API's MCP connector. That reuse is often the argument that
  wins the platform team.
- Resources such as the return policy let the agent read context without
  spending tool calls to explore.

## Common mistakes

- **One generic error.** "Operation failed" for everything, so the agent retries
  permission errors and gives up on timeouts.
- **Swallowing outages.** Returning `{"orders": []}` when the backend times out.
  The agent confidently tells the customer they have no orders.
- **Protocol errors for tool failures.** Returning a JSON-RPC `error` for a bad
  order ID. Many clients surface that to the host instead of the model, so the
  model never gets a chance to correct its input.
- **Answering notifications.** Writing a response to
  `notifications/initialized` confuses clients that match responses by `id`.
- **Forgetting to flush.** Over stdio, an unflushed response sits in a buffer and
  the client times out.
