# Lab w2d5: Guarantees, not hopes

## Story

**Customer:** Northwind Outfitters (fictional), an outdoor-gear retailer with a
support organization of 120 agents.
**Your role:** Forward deployed engineer (FDE).

Northwind's head of risk, Grace Mbeki, reviewed the support agent design and
found three problems. First, the system prompt says "always verify the customer
before a refund", and in 2 of 400 test conversations the model didn't. Second,
finance requires a supervisor for any refund over $500, and today that rule exists
only as a sentence in the prompt. Third, the order system returns Unix epoch
times, the returns system returns ISO 8601 strings with local offsets, and one
legacy service returns numeric status codes, so the model once told a customer
their order "shipped in 1970". Grace's position: rules that cost money must be
enforced in code. You build the enforcement layer.

## Goals

By the end of this lab, you can:

- Explain why prompt instructions give probabilistic compliance and code gives
  deterministic compliance, and choose between them.
- Build a gate that runs pre-tool hooks (block or redirect) and post-tool hooks
  (transform results) around every tool call.
- Enforce a prerequisite: no refund until `get_customer` has verified the same
  customer.
- Block refunds over $500 and redirect the agent to human escalation.
- Normalize timestamps and status codes before the model reads them.
- Write a structured handoff for a human who can't see the transcript, and a
  case facts block that keeps exact values across a long conversation.

## Steps

1. Read the hooks guide in the Claude Code docs, focusing on `PreToolUse` and
   `PostToolUse`. The hook pattern in this lab mirrors it.
2. Read `exercise.py`. Each docstring states the contract.
3. Implement `ToolGate.__init__()` and `call()`. Get the order right: pre-hooks,
   tool, post-hooks, state update, log.
4. Implement `require_verified_customer()` and `refund_limit()`.
5. Implement `normalize_record()`. Start with the timestamp helper and test it on
   the four timestamp formats in the tests.
6. Implement `build_handoff()` and `case_facts_block()`.
7. Run the tests:

   ```bash
   python3 fde.py test w2d5
   ```

8. Write three escalation rules for Northwind's system prompt, each with one
   example: the customer asks for a human; the policy is silent on the request;
   the agent can't make progress. Note that anger alone isn't on the list.

## Hints

- Only the gate sets `verified_customer_id`, and only from a real
  `get_customer` result. Nothing the model writes can set it.
- A blocked call returns a reason the model can act on, plus a `redirect` that
  names the tool to use instead. Blocking without a next step leaves the agent
  stuck.
- Python treats `True` as an `int`. Check for `bool` before you treat a value as
  an epoch time or a status code.
- Put the case facts block at the top of every request, outside the summarized
  history, so compaction or summarization never rewrites the numbers.

## Stretch (optional)

- Add a `trim_order` post-hook that keeps only the five fields the agent needs
  from a 40-field order record, and measure the token savings with token
  counting.
- Configure a real `PreToolUse` hook in Claude Code that blocks a shell command
  pattern, and compare it with this gate.

## Exam mapping

Claude Certified Architect – Foundations, Domain 1 (Task 1.4: prerequisite gates
and structured handoffs; Task 1.5: hooks for interception and normalization) and
Domain 5 (Task 5.1: case facts outside summarized history; Task 5.2: escalation
triggers).
