# Lab w1d5: Model choice, cost, and latency

## Story

**Customer:** Harbor Mutual Insurance (fictional), a mid-size insurer.
**Your role:** Forward deployed engineer (FDE), day five on site.

Harbor Mutual's finance partner, Helen Cho, has a budget of $6,000 a month for
the claims pilot and asks one question: what will it cost at full volume? The
plan has three workloads:

- **Adjuster assistant:** about 90,000 questions a month, answered while an
  adjuster waits, each with a 6,000-token system prompt and tool list.
- **Intake extraction:** about 18,000 first notice of loss (FNOL) emails a
  month. Records must land in the claims system within 48 hours.
- **Nightly summaries:** about 40,000 claim-file summaries, read the next
  morning.

You need a cost forecast that Helen can check, a model choice for each workload
with a reason, and request builders that get the caching and batching savings
your forecast assumes.

## Goals

By the end of this lab, you can:

- Forecast monthly cost from volume, token counts, cache hit ratio, and batch
  share, and explain each saving.
- Choose a model per workload with a rule and a reason, not a habit.
- Lay out a request so the stable prefix (tools, then system, then earlier
  turns) is cached, and volatile content comes after the last breakpoint.
- Build batch requests with unique `custom_id` values and join results that
  come back in any order.

## Steps

1. Implement `forecast_monthly_cost()`. Price cached input at the cache-read
   rate and apply the batch discount to the batched share of requests.
2. Implement `choose_model()` with the rules in its docstring.
3. Implement `build_cached_request()`. Put `cache_control` on the system block
   and on the last block of the earlier turns, and keep dates and user IDs in
   the final user message.
4. Implement `build_batch_requests()` and `join_batch_results()`.
5. Run the tests until they pass:

   ```bash
   python3 fde.py test w1d5
   ```

## Hints

- The cache matches the prompt prefix in the order tools, system, messages. A
  timestamp at the top of the system prompt changes the prefix on every
  request, so nothing after it is ever read from the cache.
- Batch results don't come back in the order you sent them. Always join on
  `custom_id`.
- Batch processing suits latency-tolerant work, such as nightly summaries or a
  48-hour intake SLA. It doesn't suit an adjuster waiting for an answer.
- Before you pick a smaller model for cost, run the w1d4 eval on it. A cheaper
  model that fails a category isn't cheaper once people redo the work.

## Stretch (optional, uses the real API)

With Python 3.10 or later, run `pip install anthropic`, sign in with
`ant auth login` (or export `ANTHROPIC_API_KEY`), and then run:

```bash
FDE_LIVE=1 python3 fde.py test w1d5
```

The live test sends the same cached request twice and checks that the second
response reports `cache_read_input_tokens`. Then extend the forecast to include
the cache-write premium described on the prompt caching page.

## Exam mapping

Claude Certified Architect – Foundations, Domain 4 (Task 4.5: batch processing,
the 50% discount, `custom_id` correlation, and resubmitting only failures) and
Domain 5 (Task 5.1: managing context across long interactions).
