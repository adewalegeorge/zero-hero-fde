# Solution walkthrough: w1d4 evaluations

Read this after you attempt the lab. The reference code is in `solution.py`.

## What the solution does

1. **`exact_match()` and `contains()`** normalize case and whitespace before
   comparing. Without normalization, `"Standard "` fails against `"standard"`,
   and you end up measuring formatting instead of judgment.
2. **`run_eval()`** keeps one result row per case. Every metric is computed
   from those rows, so you can always drill from a number to the cases behind
   it. A crash in `predict_fn` becomes `ERROR_LABEL` with score 0. Skipping
   crashed cases would inflate accuracy on exactly the inputs that break you.
3. **Per-category accuracy and the confusion counts** show where the errors
   are. In the test data, the over-flagging model scores 67% overall, but
   property claims score 33%, and the confusion counts show why: two standard
   claims went to SIU.
4. **Target-class metrics** compute true positives, false positives, and false
   negatives for one label. Precision and recall return `None` when undefined.
5. **`majority_baseline()`** is your floor. If the prompt can't beat "always
   say standard", it isn't ready, however good the demo looked.
6. **`build_judge_request()`** wraps the rubric, an optional reference, and the
   output in tags, and asks for a structured verdict through
   `output_config.format`. The schema puts `reasoning` first. **`parse_judge()`**
   still validates the result, because a judge is a model too.
7. **`judge_grader()`** returns a function with the same signature as
   `exact_match`, so code-graded and model-graded checks plug into the same
   harness.
8. **`compare()`** reports fixes and regressions by case id and flags any
   category that got worse. In the test, the candidate fixes two cases and
   improves accuracy, but it breaks a theft case, so `ship` is `False`.

## Why it matters to an FDE

- Evals turn opinions into decisions. "It seems better" doesn't survive a
  steering meeting; "precision went from 50% to 86% with no category
  regression" does.
- Customers trust per-segment numbers. A 95% average that hides a 60% segment
  is how pilots fail in production.
- The eval set is a product you leave behind. The customer's team reruns it
  every time they change the prompt or the model.

## Common mistakes

- Reporting only overall accuracy.
- Testing only clean, typical cases. Include edge cases: late filings, missing
  fields, ambiguous coverage, and inputs that crashed before.
- Using a judge where a string comparison works, which adds cost and noise.
- Trusting a judge without checking its agreement with human graders.
- Comparing two prompts on different case sets, or without a baseline.
