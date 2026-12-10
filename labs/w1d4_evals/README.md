# Lab w1d4: Evaluations

## Story

**Customer:** Harbor Mutual Insurance (fictional), a mid-size insurer.
**Your role:** Forward deployed engineer (FDE), day four on site.

Your new triage prompt from day w1d2 looks better in demos, but Harbor Mutual's
VP of claims, Marcus Bell, won't approve a rollout on demos. He wants three
numbers before the steering meeting on Friday: how often the triage is right,
how many SIU referrals are real (the SIU manager's precision target is 80%), and
proof that the new prompt doesn't make any claim line worse than the old one.
The claims team labelled 240 historical claims for you. You need a harness that
turns those labels into numbers that Marcus, the SIU manager, and you can trust.

## Goals

By the end of this lab, you can:

- Turn a vague goal ("triage well") into specific, measurable success criteria:
  accuracy, per-category accuracy, and precision and recall for one class.
- Build an eval harness that runs every case, survives crashes, and reports
  where the errors are, not only how many.
- Choose between code-graded checks and a model-graded judge, and build the
  judge with a rubric and a structured verdict.
- Compare a candidate against a baseline and catch regressions that a better
  average hides.

## Steps

1. Implement `exact_match()` and `contains()`. Both normalize case and spaces.
2. Implement `run_eval()`. Record every result, count exceptions as failures,
   and compute per-category accuracy, the confusion counts, and target-class
   precision and recall.
3. Implement `majority_baseline()`. It tells you what "always guess the most
   common label" scores, which is the floor any prompt must beat.
4. Implement `build_judge_request()`, `parse_judge()`, and `judge_grader()`.
5. Implement `compare()`. Ship only when overall accuracy doesn't drop and no
   category gets worse.
6. Run the tests until they pass:

   ```bash
   python3 fde.py test w1d4
   ```

## Hints

- Prefer code-graded checks whenever the answer has a right label or value.
  They're fast, cheap, and deterministic. Use a judge for qualities such as
  "the reason cites the right policy section".
- Precision for `siu_referral` answers "of the claims we referred, how many were
  real?". Recall answers "of the real ones, how many did we catch?". The SIU
  manager cares about precision; the fraud director cares about recall.
- Return `None` for an undefined metric. A precision of 0.0 and "the model never
  predicted this class" lead to different fixes.
- Ask the judge for its reasoning before its verdict, and give it a reference
  answer when you have one.

## Stretch (optional, uses the real API)

With Python 3.10 or later, run `pip install anthropic`, sign in with
`ant auth login` (or export `ANTHROPIC_API_KEY`), and then run:

```bash
FDE_LIVE=1 python3 fde.py test w1d4
```

Then calibrate the judge: grade 20 outputs by hand, run the judge on the same
outputs, and count how often you agree. Don't trust a judge you haven't checked
against people.

## Exam mapping

Claude Certified Architect – Foundations, Domain 4 (Task 4.4: feedback loops for
extraction quality) and Domain 5 (Task 5.5: aggregate metrics that hide weak
segments, per-segment accuracy, and human review calibration).
