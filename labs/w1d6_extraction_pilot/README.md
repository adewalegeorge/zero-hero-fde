# Lab w1d6: Extraction pilot (scenario drill)

## Story

**Customer:** Harbor Mutual Insurance (fictional), a mid-size insurer.
**Your role:** Forward deployed engineer (FDE), end of week one.
**Exam scenario:** Structured Data Extraction.

Harbor Mutual's steering group meets on Monday to decide whether to fund a
three-month claims-intake pilot. In the room: Dana Ortiz (claims operations),
Raj Patel (claims API owner), Helen Cho (finance), and Marcus Bell (VP of
claims). They each want one thing from you:

- **Dana:** how many first notice of loss (FNOL) emails still need a person.
- **Raj:** proof that nothing invalid reaches the claims API.
- **Helen:** the monthly cost at 18,000 emails.
- **Marcus:** how often an automated record is wrong.

You have eight anonymized sample emails in `data/claims/` and gold labels from a
senior adjuster in `data/gold.json`. Build a pilot pipeline that extracts,
validates, retries, routes uncertain records to people, scores itself against
the gold labels, and produces one report that answers all four questions.

## Goals

By the end of this lab, you can:

- Combine the week's pieces (tagged prompts, structured outputs, validation
  with retry, routing, evals, and cost) into one pipeline.
- Route records with missing values or low field confidence to a human-review
  queue, and say why each one went there.
- Score extractions per field and per document against gold labels.
- Explain why accuracy on auto-routed records matters more than overall
  accuracy when you decide what to automate.

## Steps

1. Read the eight emails in `data/claims/` and `data/gold.json`. Before you
   write code, predict which emails will be hard and why.
2. Read the provided code in `exercise.py`: `PILOT_SCHEMA`, `SYSTEM_PROMPT`,
   `validate()`, `load_gold()`, and `check_extraction()`.
3. Implement `load_documents()` and `build_extraction_request()`.
4. Implement `extract()` with retry-with-feedback, and sum the tokens of every
   attempt.
5. Implement `route()`, `values_match()`, and `score_against_gold()`.
6. Implement `estimate_cost()` and `run_pilot()`.
7. Run the tests until they pass:

   ```bash
   python3 fde.py test w1d6
   ```

8. Write a five-line summary of the report for the steering group. Lead with
   the auto-routed accuracy, not the overall accuracy.

## Hints

- The tests use a fake model that extracts with regular expressions, so the
  results are the same every run. It makes two realistic mistakes on purpose:
  it copies `12,400.00 USD` as a string on the first try, and it reads a
  deductible as the estimate when the estimate has no label.
- A `null` that matches the gold label is a correct extraction, but the record
  still needs a person to chase the missing value.
- Self-reported confidence isn't proof of correctness. The deductible mistake
  comes back with confidence 0.85, above the threshold. That's why you sample
  auto-routed records for review, too.
- Count failed attempts in the cost. Retries are part of the real bill.

## Stretch (optional, uses the real API)

With Python 3.10 or later, run `pip install anthropic`, sign in with
`ant auth login` (or export `ANTHROPIC_API_KEY`), and then run:

```bash
FDE_LIVE=1 python3 fde.py test w1d6
```

Compare the real model's report with the fake one. Then add two emails of your
own that break the pipeline, label them in `gold.json`, and rerun.

## Exam mapping

Claude Certified Architect – Foundations, scenario "Structured Data
Extraction": Domain 4 (Tasks 4.3 and 4.4: schemas, nullable fields, and
validation with retry) and Domain 5 (Task 5.5: human review routing,
per-field accuracy, and the risk of aggregate metrics).
