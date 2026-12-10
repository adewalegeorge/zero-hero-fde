# Solution walkthrough: w2d5 guarantees, not hopes

Read this after you attempt the lab. The reference code is in `solution.py`.

## What the solution does

1. **`ToolGate.call()`** runs every pre-hook first. The first hook that returns a
   decision blocks the call, and the tool function never runs. Unknown tools and
   exceptions come back as error results instead of exceptions, so the agent
   loop can pass them to the model. Post-hooks transform the result. Only then
   does the gate update its state, so the state reflects normalized data. Every
   call gets a log entry, which gives Grace an audit trail.
2. **`require_verified_customer()`** compares the refund's `customer_id` with the
   id the gate recorded from a verified `get_customer` result. Verifying a
   different customer doesn't unlock the refund, and neither does a
   `get_customer` result with `verified: false`.
3. **`refund_limit()`** is a factory, so finance can change the limit without a
   code change to the hook. The block redirects to `escalate_to_human`, which
   turns a dead end into a next step.
4. **`normalize_record()`** walks the result recursively and returns a new object.
   Timestamps under `*_at` keys become UTC ISO 8601 strings. Numeric status codes
   become names. Values it can't parse stay as they were, because guessing would
   be worse than leaving them.
5. **`build_handoff()`** refuses to build a handoff without a customer, an issue,
   and a recommended action. A human who gets "customer upset, needs help" has
   to start over, which is what the handoff exists to prevent.
6. **`case_facts_block()`** renders facts in a fixed, sorted format with exact
   values. It never summarizes.

## Why it matters to an FDE

- Risk and compliance teams don't accept "the prompt tells it not to". A gate in
  code, with tests and a log, is something they can sign off on.
- Hooks are where you absorb backend inconsistency. The model reasons better
  when every tool speaks the same format.
- Good handoffs decide whether escalation helps or hurts. If the human has to
  re-ask every question, the customer experiences the agent as a waste of time.

## Common mistakes

- **Enforcing money rules in the prompt only.** Even a 0.5% failure rate means
  dozens of unapproved refunds a month at Northwind's volume.
- **Trusting the model's claim of verification.** Setting the verified flag
  because the assistant wrote "I've verified the customer".
- **Blocking without redirecting.** The agent retries the same refund, or
  apologizes and gives up, instead of escalating.
- **Mutating tool results in place.** Other code holding the original object sees
  changed data.
- **Escalating on sentiment.** An angry customer with a simple tracking question
  needs an answer, not a queue. Escalate when the customer asks for a human, when
  policy is silent, or when the agent can't make progress.
- **Summarizing the facts.** "A refund of around $600 soon" loses the amount, the
  date, and the customer's expectation.
