# Lab w2d6: Scenario drill: customer support resolution agent

## Story

**Customer:** Northwind Outfitters (fictional), an outdoor-gear retailer with a
support organization of 120 agents.
**Your role:** Forward deployed engineer (FDE), pilot readiness review.

It's Friday of week two. Priya Raman (support director) and Grace Mbeki (head of
risk) meet on Monday to decide whether the support agent goes to a 10% traffic
pilot. Priya's success bar is 80% first-contact resolution (FCR) on the pilot's
ticket mix. Grace's bar is zero policy violations: no refund without
verification and no refund over $500 without a human. You assemble the week's
pieces (tools, the agent loop, the policy gate, and escalation) into one agent,
and you run it against ten scripted conversations that include the hard cases:
a customer who asks for a human, a competitor price match the policy doesn't
cover, two customers with the same name, a backend timeout, and a model that
tries to skip verification.

## Goals

By the end of this lab, you can:

- Combine tools, the agent loop, and a policy gate into one support agent.
- Return gate blocks and backend failures as `is_error` tool results the model
  can act on.
- Decide the outcome of a conversation from structured state, not from the
  model's wording.
- Run an eval that reports FCR, escalation accuracy, outcome accuracy, and
  policy violations, and explain each number to a stakeholder.

## Steps

1. Read `support_sim.py`. Don't edit it. Note what `policy_model` checks about
   your loop (all four tools on every request, one user message per tool turn)
   and how the ten `CASES` differ.
2. Read `exercise.py`. `SYSTEM_PROMPT`, `TOOLS`, and `new_state()` are complete.
   Compare the tool descriptions with the ones you wrote on day w2d1.
3. Implement `policy_check()`. Verification comes before the amount limit.
4. Implement `execute()`. Every path returns a `tool_result`; none raises.
5. Implement `classify_outcome()` and `run_conversation()`.
6. Implement `evaluate()`.
7. Run the tests:

   ```bash
   python3 fde.py test w2d6
   ```

8. Write the Monday readout: a table of the ten cases with expected and actual
   outcomes, the four metrics, and two sentences on why FCR is 60% on this set
   and what that does and doesn't predict for the pilot.

## Hints

- If `policy_model` raises `AssertionError`, read its message. It means your loop
  broke the tool-use contract the real API enforces with an HTTP 400 error.
- The gate's `rule` names (`verified_customer_required`, `refund_limit`) are part
  of the contract: the model reads them to decide its next step.
- A `TimeoutError` is retryable. A `LookupError` or `PermissionError` isn't.
  Retrying those wastes turns and annoys the customer.
- This eval set is deliberately hard: three of ten cases should escalate and one
  needs more information. Report FCR together with escalation accuracy; FCR alone
  rewards an agent that never escalates.

## Stretch (optional)

- Add a case where the customer asks a status question and then, in the same
  message, asks for a refund on a second order. Decide whether the agent should
  handle both or escalate one.
- Add a `normalize_record` post-hook from day w2d5 and change the backend to
  return epoch timestamps and numeric statuses.
- Swap `policy_model` for the real API (`labs.common.live.real_client()`) and run
  the eval with `FDE_LIVE=1`. Compare the numbers, and read the transcripts of any
  case that changes.

## Exam mapping

Claude Certified Architect – Foundations, exam scenario "Customer Support
Resolution Agent": Domain 1 (Tasks 1.1, 1.4, 1.5), Domain 2 (Tasks 2.1, 2.2), and
Domain 5 (Tasks 5.1, 5.2).
