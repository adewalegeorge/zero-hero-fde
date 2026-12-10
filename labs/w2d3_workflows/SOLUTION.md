# Solution walkthrough: w2d3 workflows before agents

Read this after you attempt the lab. The reference code is in `solution.py`.

## What the solution does

1. **`route()`** builds the category list from the handler names, excluding the
   catch-all, and sends one short call to `FAST_MODEL` with `max_tokens=20`. It
   normalizes the reply and checks it against the list. An unexpected reply such
   as "I think this is about a refund" goes to `other` instead of raising
   `KeyError`. The router never acts on the ticket; it only decides who does.
2. **`chain()`** passes each step's output into the next template. After every
   step, plain code (the gate) checks the output. When the gate fails, the chain
   stops and reports which step failed, so you don't spend two more calls
   polishing a reply built on missing facts.
3. **`vote()`** samples the same prompt `n` times, discards unparseable replies,
   and counts the rest. It returns a winner only when one label has strictly the
   most votes. A tie means the model is genuinely unsure, which is exactly when a
   human should look.
4. **`evaluator_optimizer()`** separates the two roles. The generator writes a
   draft. The evaluator receives only the task and the draft, in a brand-new
   request with its own system prompt, and returns JSON. Invalid JSON counts as a
   failed review. Revisions include the previous draft and the feedback. The loop
   stops on a pass or after `max_rounds` evaluations.

## Why it matters to an FDE

- Customers often ask for "an agent" when a workflow is cheaper, faster, and
  easier to test. Your job is to match the architecture to the task, and to show
  the evidence: per-step accuracy, cost per ticket, and failure modes.
- Every function here is deterministic in structure. You can unit-test each step,
  log each output, and explain each failure to a compliance team.
- Agents earn their place when the steps can't be predicted in advance, such as
  open-ended investigation. That's tomorrow's topic.

## Common mistakes

- **Trusting the router's output.** Indexing `handlers[label]` without a check
  crashes on the first creative reply.
- **Routing with the most expensive model.** Classification at Northwind's volume
  on the default model costs many times more than the fast model, usually with no
  accuracy gain.
- **Checking only at the end of a chain.** A bad extraction in step 1 becomes a
  confident, wrong reply in step 3.
- **Breaking ties arbitrarily.** Picking the first label hides disagreement that
  should trigger review.
- **Self-review in the same conversation.** Asking the generator "are you sure?"
  in the same thread mostly produces agreement.
- **No round limit.** An evaluator that never passes turns the loop into an
  unbounded cost.
