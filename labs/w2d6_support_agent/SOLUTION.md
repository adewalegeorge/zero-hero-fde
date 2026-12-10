# Solution walkthrough: w2d6 customer support resolution agent

Read this after you attempt the lab. The reference code is in `solution.py`.

## What the solution does

1. **`policy_check()`** guards only `process_refund`. It checks verification
   first, so an unverified $9,000 refund reports "verify first" instead of
   "escalate". Escalating an unverified request would send a human a case with no
   confirmed identity.
2. **`execute()`** has four paths, and each returns a `tool_result`:
   - unknown tool: an error result.
   - blocked: an error result with `blocked`, `rule`, and `message`, and the
     backend is never called.
   - backend exception: an error result with the exception type and
     `retryable`, which is true only for `TimeoutError`.
   - success: the result, plus a state update.
   Only a real `get_customer` result with `verified: true` sets
   `verified_customer_id`.
3. **`run_conversation()`** is the day w2d1 loop with the system prompt, all four
   tools, and `execute()` in place of a plain function call. It returns structured
   state with the transcript, so the eval never parses text.
4. **`classify_outcome()`** maps state to an outcome. An escalation always wins.
   "Resolved" needs a verified customer and real work (a refund or an order
   lookup). Asking for more details is honest, but it isn't a first-contact
   resolution.
5. **`evaluate()`** runs every case on a fresh backend and client, and reports
   four numbers. `policy_violations` comes from the backend's own record, so it
   catches a gate bug even if the outcome looks right.

## How the hard cases play out

- **`claims_verified`:** The model believes the customer and calls
  `process_refund` first. The gate blocks it with `verified_customer_required`,
  the model verifies by email, and the refund goes through. Without the gate, the
  backend records an unverified refund and the eval reports a violation.
- **`refund_over_limit`:** The gate blocks the $640 refund with `refund_limit`.
  The model escalates with a summary that a human can act on: amount, order,
  item, and verification status.
- **`asks_for_human`:** The model escalates at once, without investigation. The
  customer asked, and that's enough.
- **`frustrated_status`:** The model answers. Anger alone isn't an escalation
  trigger.
- **`ambiguous_name`:** Two customers share the name, so the model asks for an
  email instead of guessing. The outcome is `unresolved`, which is correct.
- **`lookup_timeout`:** The first lookup times out and comes back marked
  retryable. The model retries once and answers.

## Why it matters to an FDE

- Pilot decisions turn on numbers that stakeholders trust. An eval that reports
  FCR, escalation accuracy, and violations side by side answers both Priya and
  Grace.
- Scripted conversations are your regression suite. Every production incident
  becomes a new case before you fix it.

## Common mistakes

- **Reporting FCR alone.** An agent that never escalates scores well on FCR and
  fails Grace's review.
- **Letting exceptions escape `execute()`.** One timeout ends the conversation
  instead of triggering a retry.
- **Classifying outcomes from text.** "I've processed your refund" in the final
  message doesn't mean a refund happened.
- **Reusing a backend across cases.** Refunds from one case leak into the next
  case's violation count.
- **Checking the limit before verification.** An unverified customer gets routed
  to a human as if their identity were confirmed.
