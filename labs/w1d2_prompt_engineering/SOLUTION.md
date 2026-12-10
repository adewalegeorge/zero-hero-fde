# Solution walkthrough: w1d2 prompt engineering

Read this after you attempt the lab. The reference code is in `solution.py`.

## What the solution does

1. **`CATEGORIES`** holds the criteria, not the code. Each category names the
   concrete signals that put a claim in it. `siu_referral` also names the
   signals that must not, on their own, trigger a referral. That second list is
   what cuts false positives. "Be conservative" gives the model nothing to act
   on; "don't refer because of claim size alone" does.
2. **`format_documents()`** wraps each policy document in `<document>` tags with
   an `index` and a `<source>`. Tags keep policy text separate from
   instructions, and the source lets an adjuster check which document the
   reasoning used.
3. **`format_examples()`** wraps each example in `<example>` tags and uses the
   same `<reason>` then `<category>` layout that the answer must use. The
   examples show format and judgment together. It rejects unknown categories
   because a bad example teaches the wrong rule.
4. **`build_system_prompt()`** sets the role, lists the criteria inside
   `<categories>`, and states the output format. Stable rules live in the system
   prompt so they apply to every claim.
5. **`build_claims_triage_prompt()`** orders the user message as documents,
   examples, claim, and question. With long inputs, putting the query at the end
   improves answer quality. There's one user message and no assistant prefill.
6. **`parse_tagged()`** uses a non-greedy, `DOTALL` regex so it reads multi-line
   content and stops at the first closing tag.
7. **`triage_claim()`** checks `stop_reason`, parses the tags, and rejects any
   category that isn't in `CATEGORIES`. Routing code never sees a free-text
   label such as "probably fraud".

## Why it matters to an FDE

- The first complaint you hear about a pilot is usually about false positives:
  "it flags everything". The fix is almost always sharper criteria and two or
  three targeted examples, not a bigger model.
- Adjusters trust a tool when they can check its reasoning. The `<reason>` tag
  gives them something to check, and it gives you material for error analysis.
- A prompt with tagged sections lets you change one part at a time, which you
  need on day w1d4 when you start measuring changes.

## Common mistakes

- Writing "only flag high-confidence fraud" and expecting precision to improve.
  Confidence instructions don't define what fraud looks like.
- Putting the question before a long document. The model reads the question,
  then thousands of tokens of policy text, and loses track of the task.
- Writing examples in a different format from the one you parse.
- Using only typical examples. Spend your examples on the boundary cases that the
  model gets wrong.
- Trusting the category string without checking it against the allowed list.
