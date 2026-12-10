# Solution walkthrough: w1d5 model choice, cost, and latency

Read this after you attempt the lab. The reference code is in `solution.py`.

## What the solution does

1. **`forecast_monthly_cost()`** splits input tokens into cached and fresh
   tokens, prices each at its own rate, and adds output tokens. It then blends
   the standard price and the batch price by `batch_share`. Returning
   `baseline_usd` and `savings_usd` next to the forecast lets finance see what
   each optimization is worth. In the test, caching cuts $3,000 to $1,480, and
   batching half the traffic brings it to $1,110.
2. **`choose_model()`** is an ordered set of rules. Quality needs come first,
   then simple tasks, then the high-volume real-time case, then the default.
   Each branch returns a sentence you can put in a design document. Rules
   aren't a replacement for evals; they decide which model you evaluate first.
3. **`build_cached_request()`** places one breakpoint on the system block,
   which caches the tools and the system prompt because the cache is a prefix
   match in the order tools, system, messages. A second breakpoint on the last
   earlier turn caches the conversation so far. The new question and any
   volatile context come last, after every breakpoint. The function deep-copies
   its inputs so callers can reuse their history list.
4. **`build_batch_requests()`** cleans IDs to the allowed characters and length,
   and refuses collisions. Two claims with the same `custom_id` would be
   impossible to tell apart in the results.
5. **`join_batch_results()`** builds dictionaries keyed by `custom_id`, never by
   position. It records why each failure happened and adds `missing` for any
   expected ID with no result, so the retry list holds only what needs
   resubmitting.

## Why it matters to an FDE

- Cost is often the deciding question in a pilot review. A forecast with clear
  assumptions, and the request code that makes those assumptions true, builds
  trust with finance.
- Caching and batching are the two biggest levers that don't change output
  quality. Model choice and effort are the next levers, and they need evals.
- Latency requirements decide the API: synchronous calls for people who wait,
  batch for work that can finish overnight.

## Common mistakes

- Putting a date, request ID, or user name in the system prompt, which breaks
  the cache on every request.
- Forecasting with list prices only, then discovering that the real bill
  depends on cache hit rate and output length.
- Sending latency-sensitive work through the batch API to save money.
- Matching batch results by list position.
- Resubmitting the whole batch when a few requests fail.
- Choosing the smallest model before measuring its accuracy on the eval set.
