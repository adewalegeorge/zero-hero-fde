# Lab w1d1: API fundamentals

## Story

**Customer:** Harbor Mutual Insurance (fictional), a mid-size insurer.
**Your role:** Forward deployed engineer (FDE), first week on site.

Harbor Mutual's platform team built a quick prototype that calls Claude, but it
breaks in ways nobody can explain: answers stop mid-sentence, follow-up questions
"forget" the earlier conversation, and finance can't tell what the pilot costs.
Your first task is to replace the prototype's call layer with a small, correct
wrapper the team can build on.

## Goals

By the end of this lab, you can:

- Send a Messages API request with a system prompt, and read every text block in
  the response.
- Treat `stop_reason` as the source of truth for how a response ended.
- Keep a multi-turn conversation by resending the full history, including the
  assistant's own content blocks.
- Turn `usage` into a cost estimate that finance can read.

## Steps

1. Read `exercise.py`. Each function has a docstring that states the contract the
   tests check.
2. Implement `extract_text()`. Join the text of every `text` block. Skip other
   block types, such as `thinking`.
3. Implement `ask()`. Check `stop_reason` before you return text:
   - `max_tokens`: raise `TruncatedResponse`.
   - `refusal`: raise `Refused`.
4. Implement the `Conversation` class. The API is stateless, so each `send()`
   call must include every earlier turn.
5. Implement `estimate_cost()` with the prices in `labs/common/models.py`.
6. Run the tests until they pass:

   ```bash
   python3 fde.py test w1d1
   ```

## Hints

- The response `content` is a list. A model can return a `thinking` block before
  the `text` block, so `response.content[0].text` is a bug waiting to happen.
- Append the assistant turn as the content blocks the model returned, not only the
  text. This habit matters on day w2d1, when responses contain `tool_use` blocks.
- Prices are per million tokens.

## Stretch (optional, uses the real API)

With Python 3.10 or later, run `pip install anthropic`, sign in with
`ant auth login` (or export `ANTHROPIC_API_KEY`), and then run:

```bash
FDE_LIVE=1 python3 fde.py test w1d1
```

## Exam mapping

Claude Certified Architect – Foundations, Domain 1 (Task 1.1: inspecting
`stop_reason`, appending results to history) and Domain 5 (Task 5.1: preserving
context across long interactions).
