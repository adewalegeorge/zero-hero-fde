# Solution walkthrough: w1d1 API fundamentals

Read this after you attempt the lab. The reference code is in `solution.py`.

## What the solution does

1. **`extract_text()`** loops over `message.content` and joins only blocks whose
   `type` is `text`. Responses can start with a `thinking` block, so indexing
   `content[0]` is fragile.
2. **`ask()`** builds the request, adds `system` only when you pass one, and then
   checks `stop_reason` before it reads any text. A response that hit
   `max_tokens` looks like a normal answer that stops early. Raising an exception
   forces the caller to decide: raise the limit, or ask for less.
3. **`Conversation`** keeps a `history` list and sends all of it on every call.
   The Messages API is stateless. The model "remembers" only what you resend.
   The assistant turn is stored as content blocks, not a string, so the same
   class keeps working when responses contain `tool_use` blocks.
4. **`estimate_cost()`** multiplies token counts by per-million-token prices.

## Why it matters to an FDE

- Customers' first bugs are almost always in this layer: truncated output,
  lost context, and surprise bills.
- Cost estimates turn into the business case. Build the habit of logging `usage`
  on every call from day one.

## Common mistakes

- Reading `response.content[0].text` directly.
- Treating a `max_tokens` stop as success.
- Appending only the text of the assistant turn to history.
- Forgetting that prices are per **million** tokens.
