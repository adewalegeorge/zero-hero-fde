# Lab w2d1: Tool use and the agent loop

## Story

**Customer:** Northwind Outfitters (fictional), an outdoor-gear retailer with a
support organization of 120 agents.
**Your role:** Forward deployed engineer (FDE), week two of the engagement.

Northwind's support director, Priya Raman, wants Claude to answer "where is my
order?" and "can I return this?" tickets, which make up 41% of the 9,000 tickets
the team handles each week. An internal developer wired up a prototype, but it
calls the order system with a single generic `query_backend` tool, and the loop
stops whenever the model writes the word "done". In testing, it answered about
the wrong customer twice and dropped one of two parallel lookups. Before you add
refunds or escalation, you replace the prototype with two well-described tools
and a correct agent loop.

## Goals

By the end of this lab, you can:

- Write tool definitions whose descriptions tell the model what each tool
  returns, when to use it, and when to use the other tool instead.
- Use strict input schemas (`required`, `additionalProperties: false`,
  `strict: true`) so malformed inputs fail at the API, not in your backend.
- Run the agent loop on `stop_reason`: continue on `tool_use`, stop on anything
  else.
- Return every result from a parallel tool turn in one user message.
- Turn tool failures into `is_error` results the model can recover from.

## Steps

1. Read `exercise.py`. Each docstring states the contract that the tests check.
2. Implement `define_tools()`. Write the `get_customer` and `lookup_order`
   descriptions first, then the schemas. Read each description aloud and ask:
   could a new support agent tell which tool to use from this text alone?
3. Implement `execute_tool_calls()`. Return one `tool_result` per `tool_use`
   block, in order. Catch unknown tools and exceptions and return them with
   `"is_error": True`.
4. Implement `run_agent()`. Append the assistant turn as full content blocks, then
   one user message with all tool results. Loop while `stop_reason` is
   `tool_use`.
5. Add the `max_turns` check last, and confirm that it only fires when the model
   keeps asking for tools.
6. Run the tests until they pass:

   ```bash
   python3 fde.py test w2d1
   ```

## Hints

- A response can hold a `text` block and several `tool_use` blocks. Loop over
  all of them; don't assume the tool call is `content[0]`.
- `tool_result` content is a string. Serialize dicts with `json.dumps`.
- On `claude-opus-5-5`, a forced `tool_choice` (`any` or a named `tool`) returns
  an HTTP 400 error. Leave `tool_choice` at `auto` and rely on strict schemas
  and clear descriptions.
- An unknown tool name is a bug in your tool list or your prompt, but the loop
  must survive it. Return an error result and let the model try again.

## Stretch (optional)

- Add a third tool, `search_orders(email)`, and write descriptions that keep the
  model from using it when the customer gives an order ID.
- With Python 3.10 or later and the `anthropic` package installed, run the live
  test against the real API:

  ```bash
  FDE_LIVE=1 python3 fde.py test w2d1
  ```

## Exam mapping

Claude Certified Architect – Foundations, Domain 1 (Task 1.1: agentic loop
control flow on `stop_reason`) and Domain 2 (Task 2.1: tool descriptions and
boundaries; Task 2.3: tool sets and `tool_choice`).
