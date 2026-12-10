# Lab w1d2: Prompt engineering

## Story

**Customer:** Harbor Mutual Insurance (fictional), a mid-size insurer.
**Your role:** Forward deployed engineer (FDE), day two on site.

Harbor Mutual's claims operations lead, Dana Ortiz, runs a team of 14 adjusters
who triage about 1,800 new claims a week into four queues. A pilot prompt that
reads "Classify this claim. Flag anything suspicious." sent 22% of claims to the
Special Investigations Unit (SIU). The SIU can investigate about 40 claims a
week, and its manager says most of the referrals were large but ordinary claims.
Dana wants a triage prompt that follows the written criteria her adjusters
already use, gives a reason adjusters can check, and returns a category her
routing code can read without guessing.

## Goals

By the end of this lab, you can:

- Turn vague instructions ("flag anything suspicious") into explicit category
  criteria that say what counts and what doesn't.
- Structure a long prompt with XML tags: documents first, examples next, the
  claim after that, and the question last.
- Write few-shot examples, wrapped in `<example>` tags, that show the output
  format and the reasoning for a hard case.
- Parse a tagged answer and reject anything that isn't a known category.

## Steps

1. Read `CATEGORIES` in `exercise.py`. Notice that `siu_referral` lists concrete
   indicators and names the signals to ignore: size, tone, and late reporting.
2. Implement `format_documents()` and `format_examples()`. Follow the exact tag
   layout in each docstring.
3. Implement `build_system_prompt()`. Give Claude its role, list every category
   with its criteria, and state the output format.
4. Implement `build_claims_triage_prompt()`. Put the documents first and the
   question at the very end of the user message. Don't add an assistant turn.
5. Implement `parse_tagged()` and `triage_claim()`. Validate the category against
   `CATEGORIES` before you return it.
6. Run the tests until they pass:

   ```bash
   python3 fde.py test w1d2
   ```

## Hints

- `re.search(r"<tag>(.*?)</tag>", text, re.DOTALL)` matches across lines. The
  `?` makes the match stop at the first closing tag.
- Ask for `<reason>` before `<category>`. The model then commits to a category
  after it has written down the evidence, not before.
- Few-shot examples teach more strongly than instructions. One mislabelled
  example can undo a paragraph of careful criteria, so `format_examples()`
  rejects unknown categories.
- Current models don't support prefilling the assistant turn. Use format
  instructions and tags, or structured outputs (day w1d3), instead.

## Stretch (optional, uses the real API)

With Python 3.10 or later, run `pip install anthropic`, sign in with
`ant auth login` (or export `ANTHROPIC_API_KEY`), and then run:

```bash
FDE_LIVE=1 python3 fde.py test w1d2
```

Then write five claims of your own that sit near the `siu_referral` boundary,
such as a large claim filed late with no other indicator, and check whether the
prompt keeps them out of the SIU queue.

## Exam mapping

Claude Certified Architect – Foundations, Domain 4 (Task 4.1: explicit criteria
to improve precision and reduce false positives; Task 4.2: few-shot examples for
consistent output and ambiguous cases).
