# Solution walkthrough: w3d6 capstone

Read this after you attempt the lab. The reference code is in `solution.py`.

## What the solution does

1. **`redact()`** removes emails, phone numbers, MRNs, and dates of birth.
   Symptoms stay, because triage needs them and they aren't identifiers on
   their own.
2. **`build_request()`** redacts, escapes any closing tag inside the message, and
   wraps the result in `<patient_message>` tags. The system prompt says the
   tagged text is data and lists the output schema.
3. **`parse_classification()`** validates every field, including that the route
   matches the category. Each error message names the field, because that text
   goes back to the model.
4. **`classify()`** sends the request, checks for a refusal first, and retries
   once with the invalid reply and the validation error. If nothing valid comes
   back, it returns the fallback: urgency `soon`, routed to the nurse line. An
   unclassified message reaches a clinician, never a queue nobody reads.
5. **`apply_guard()`** runs red-flag patterns over the original message. When one
   matches and the model didn't already escalate, code overrides the model. This
   is what catches message m01 (the fake model misses "chest feels tight") and
   message m06 (the fake model obeys the injected instruction).
6. **`triage()`** flags likely injections for human review. The guard already
   neutralized m06's effect; the flag makes sure someone sees the attempt.
7. **`evaluate()`** reports urgent recall separately. With the guard, recall is
   4 of 4. Without it, recall is 2 of 4, even though overall urgency accuracy
   still looks respectable. That gap is the whole argument for the guard.
8. **`forecast_cost()`** and **`readiness_report()`** turn the evaluation into a
   decision with explicit thresholds. At 1,800 messages a day on the fast model,
   the forecast is about $5.40 a month, well inside the $50 budget.

## Why it matters to an FDE

- In regulated work, the customer's non-negotiable rule must be enforced in
  code and proven by an evaluation, not promised by a prompt. "The prompt tells
  it to escalate chest pain" doesn't pass a clinical safety review.
- Aggregate accuracy hides the failure that matters. Report the metric the
  sponsor cares about (urgent recall) on its own line.
- Defense in depth is easier to explain than any single clever defense:
  redaction, tags, schema validation, a guard, a fallback, and human review each
  cover a different failure.
- A readiness report with pass or fail checks turns a demo into a decision.

## Common mistakes

- Trusting the model's urgency for red-flag symptoms.
- Running the guard on redacted text, so a future redaction rule could hide a
  symptom.
- Retrying without telling the model what was wrong.
- Defaulting to `routine` when classification fails. The safe default sends the
  message to a human.
- Reporting only overall accuracy.
- Sending phone numbers and MRNs to the model because "it's a trusted vendor".
  Compliance asked for minimization, and it costs nothing here.
