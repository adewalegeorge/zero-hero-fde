# Solution walkthrough: w2d1 tool use and the agent loop

Read this after you attempt the lab. The reference code is in `solution.py`.

## What the solution does

1. **`define_tools()`** returns two purpose-specific tools instead of one generic
   `query_backend`. Each description has four parts: what the tool returns, when
   to use it, when to use the other tool instead, and the input format with an
   example. The schemas list every property in `required`, set
   `additionalProperties` to `false`, and set `strict: true`, so the API rejects
   an input such as `{"order": "100231"}` before your code sees it. The
   `pattern` on `order_id` documents the format and enforces it.
2. **`execute_tool_calls()`** walks every block, skips non-tool blocks, and
   returns one `tool_result` per `tool_use`, in order. An unknown tool or an
   exception becomes a result with `is_error: true` and a message that names the
   tool or quotes the exception. The loop keeps going, and the model reads the
   error and decides what to do next: ask the customer for a correct email,
   retry, or apologize.
3. **`run_agent()`** sends the request, appends the assistant turn as full
   content blocks, and checks `stop_reason`. On `tool_use`, it runs the tools and
   appends **one** user message that holds every result. On any other stop
   reason, it returns. The `max_turns` check runs before each request, so it only
   stops a model that keeps asking for tools.

## Why it matters to an FDE

- Most "the agent picked the wrong tool" bugs are description bugs. When you can
  show a customer a before-and-after description and the routing fix that
  followed, you earn trust fast.
- The loop is the same in every agent you build, including ones that the Claude
  Agent SDK runs for you. When an SDK agent misbehaves, you debug it by reasoning
  about this loop.
- Error results are a product decision. A model that sees "no customer with email
  x" can ask for the right email. A model that sees a stack trace, or nothing,
  guesses.

## Common mistakes

- **Stopping on text.** Treating "I'm done" or "Let me check" as a signal. Text
  and `tool_use` blocks can share a response; only `stop_reason` is reliable.
- **Splitting parallel results.** Sending each `tool_result` in its own user
  message. The API expects all results for one assistant turn in the next user
  message.
- **Appending only the text of the assistant turn.** The `tool_result` blocks
  then point to `tool_use` ids that no longer exist in the history.
- **Letting one exception kill the loop.** A timeout in `lookup_order` becomes a
  500 error for the customer instead of a recoverable error result.
- **Using the iteration cap as the stop condition.** A cap of 3 that "usually
  works" cuts off legitimate multi-step tasks and hides loops that need fixing.
- **Vague descriptions.** "Gets data" for two different tools makes selection a
  coin toss.
