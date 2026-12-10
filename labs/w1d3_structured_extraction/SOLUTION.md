# Solution walkthrough: w1d3 structured extraction

Read this after you attempt the lab. The reference code is in `solution.py`.

## What the solution does

1. **`CLAIM_SCHEMA`** makes `claimant_name`, `incident_date`, and
   `estimated_amount` nullable with type lists such as `["string", "null"]`. Every field is still
   required, so the model must address each one, but it can answer `null`. A
   non-nullable required date is exactly how the vendor tool ended up inventing
   loss dates.
2. **`validate()`** walks the schema recursively and returns errors that start
   with a JSON path, such as `$.estimated_amount`. Paths make the errors useful
   twice: the model can find what to fix, and you can count errors per field.
   It checks `bool` before numbers because Python treats `True` as `1`.
3. **`semantic_errors()`** checks rules that live outside the schema: the date
   format, a non-negative amount, and the `other` plus detail pattern. This is
   the layer that structured outputs can't replace.
4. **`build_request()`** sends the schema through
   `output_config.format` with `type: json_schema`. The document sits in
   `<document>` tags, and the system prompt holds the normalization rules.
5. **`check()`** runs the parser, then the schema validator, then the semantic
   checks. It skips semantic checks when the shape is wrong, because they'd
   only add noise.
6. **`extract_claim()`** keeps one conversation. After a failure it appends the
   failed answer as an assistant turn and a user turn that lists the exact
   errors. The model sees its own mistake next to the source document. The loop
   stops after `max_retries + 1` calls and raises `ExtractionFailed` with the
   last errors, so the caller can route the record to a person.

## Why it matters to an FDE

- Integration owners like Raj care about one thing: never send their system bad
  data. A validator plus a bounded retry loop gives you a clear contract to
  promise.
- The errors you collect are your error analysis. If `$.incident_date` fails on
  40% of first attempts, fix the prompt or add an example; don't add retries.
- Knowing what retries can't fix keeps costs down. If a value isn't in the
  document, the right answer is `null` and a human, not a third attempt.

## Common mistakes

- Retrying with "That was wrong, try again" and no error details.
- Dropping the document from the retry request to save tokens.
- Making every field required and non-nullable, which invites fabrication.
- Treating structured outputs as validation. They guarantee shape, not truth.
- Retrying forever, or catching `ExtractionFailed` and writing the bad record
  anyway.
