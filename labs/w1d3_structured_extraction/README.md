# Lab w1d3: Structured extraction

## Story

**Customer:** Harbor Mutual Insurance (fictional), a mid-size insurer.
**Your role:** Forward deployed engineer (FDE), day three on site.

Harbor Mutual's intake team keys 600 first notice of loss (FNOL) emails a day
into the claims system by hand. Raj Patel, the integration engineer who owns the
claims API, will accept automated records on one condition: every record must
pass the claims system's schema, and a wrong value is worse than an empty one.
Last quarter a vendor tool "filled in" missing loss dates with the email date,
and 300 claims had to be reopened. Raj wants an extractor that returns valid
JSON every time, says `null` when the email doesn't state a value, and fixes its
own mistakes before anything reaches his API.

## Goals

By the end of this lab, you can:

- Request schema-conformant JSON with
  `output_config={"format": {"type": "json_schema", "schema": ...}}`.
- Design a schema with nullable fields so the model has an honest way to say
  "not stated".
- Write a validator for the schema subset you use, and separate it from
  semantic checks that no schema can express.
- Build a retry loop that sends the specific validation errors back to the
  model, and stops after a fixed number of attempts.

## Steps

1. Read `CLAIM_SCHEMA` and `SYSTEM_PROMPT` in `exercise.py`. Find the nullable
   fields and the format rules in the prompt.
2. Implement `validate()`. Support `type` (including lists such as
   `["string", "null"]`), `enum`, `required`, `properties`,
   `additionalProperties: false`, and `items`.
3. Implement `semantic_errors()` for the rules the schema can't express: date
   format, non-negative amount, and a detail when the loss type is `other`.
4. Implement `build_request()`, `feedback_message()`, and `check()`.
5. Implement `extract_claim()`. On failure, append the failed answer and a
   feedback message to the conversation, and try again.
6. Run the tests until they pass:

   ```bash
   python3 fde.py test w1d3
   ```

## Hints

- `isinstance(True, int)` is `True` in Python. Check for `bool` before you
  accept a value as a number.
- Structured outputs remove syntax errors: the JSON always parses and matches
  the schema. They don't stop semantic errors, such as a date in the wrong
  format inside a valid string, or a value copied into the wrong field.
- Keep the original document in the first user message on every retry. The
  model needs the source to correct itself.
- A retry can fix a format mistake. It can't conjure a value the document
  doesn't contain. That's why nullable fields come first and retries second.

## Stretch (optional, uses the real API)

With Python 3.10 or later, run `pip install anthropic`, sign in with
`ant auth login` (or export `ANTHROPIC_API_KEY`), and then run:

```bash
FDE_LIVE=1 python3 fde.py test w1d3
```

Then add `"stated_total"` and `"line_items"` fields to a copy of the schema, and
write a semantic check that flags a record when the line items don't add up to
the stated total.

## Exam mapping

Claude Certified Architect – Foundations, Domain 4 (Task 4.3: enforce structured
output with JSON schemas, nullable fields, and enums; Task 4.4: validation,
retry, and feedback loops, and the limits of retry).
