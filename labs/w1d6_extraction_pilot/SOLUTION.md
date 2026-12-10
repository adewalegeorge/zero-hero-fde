# Solution walkthrough: w1d6 extraction pilot

Read this after you attempt the lab. The reference code is in `solution.py`.

## What the solution does

1. **`load_documents()`** reads the claim files in sorted order, so the report
   and the review queue are stable from run to run.
2. **`build_extraction_request()`** reuses the w1d3 pattern: the document in
   `<document>` tags, normalization rules in the system prompt, and the schema
   in `output_config.format`. The prompt names the deductible trap explicitly,
   because criteria that name the confusing case work better than "be careful".
3. **`extract()`** retries with the exact validation errors and sums tokens
   across every attempt. On `HM-CLM-005`, the first answer copies
   `"12,400.00 USD"` as a string; the feedback names `$.estimated_amount`, and
   the second attempt returns `12400.0`. When every attempt fails, it returns
   `data: None` instead of raising, so one bad email can't stop the batch.
4. **`route()`** sends a record to people when a value is missing or a field's
   confidence is under the threshold, and it records the reason. Reasons turn
   the queue into a work list: "missing incident_date" tells the reviewer what
   to chase.
5. **`values_match()`** compares numbers with a tolerance, rejects a string
   where gold has a number, and treats `None` as a real answer.
6. **`score_against_gold()`** reports field accuracy, overall accuracy,
   document accuracy, and the exact wrong fields per document.
7. **`run_pilot()`** puts it together and adds `auto_accuracy`: the share of
   records that skip review and are fully right.

## Reading the report

- Overall field accuracy is 97.5%. That sounds ready.
- Two of eight records go to review (25%), both for honest reasons: a vague
  date and an illegible name. Both nulls match the gold labels.
- Six records skip review, and one of them (`HM-CLM-006`) has the deductible
  as the estimate, at confidence 0.85. So **one in six automated records is
  wrong**, which is the number Marcus asked for.
- The cost is $0.009 per email, about $162 a month at 18,000 emails, including
  one retry.

A senior FDE presents this as: "Extraction is accurate on the fields that
matter, except estimates without a label. Before we automate, we add two
few-shot examples for unlabelled amounts, rerun this eval on 200 labelled
emails, and sample 5% of auto-routed records for review during the pilot."

## Why it matters to an FDE

- The steering group doesn't buy a model; it buys a process with known error
  rates, a review queue, and a cost. This report is that process in one page.
- Confidence thresholds route attention, but they don't guarantee correctness.
  Sampling auto-routed records is how you find the errors that confidence hides.
- The eval set and the report become the acceptance test for every later change.

## Common mistakes

- Leading with overall accuracy and hiding the per-field and auto-routed numbers.
- Counting a correct `null` as an error, or a fabricated value as a success.
- Forgetting retry tokens in the cost forecast.
- Letting one failed extraction raise and stop the whole run.
- Trusting confidence scores without checking them against labelled data.
