"""Lab w1d5: reference solution."""

import copy
import re

from labs.common.models import BALANCED_MODEL, DEFAULT_MODEL, FAST_MODEL, PRICES

BATCH_DISCOUNT = 0.5
COMPLEXITIES = ("low", "medium", "high")
EPHEMERAL = {"type": "ephemeral"}


def forecast_monthly_cost(volume, avg_in, avg_out, model=DEFAULT_MODEL,
                          cache_hit_ratio=0.0, batch_share=0.0):
    for name, value in (("cache_hit_ratio", cache_hit_ratio), ("batch_share", batch_share)):
        if not 0.0 <= value <= 1.0:
            raise ValueError("%s must be between 0 and 1" % name)
    if volume < 0 or avg_in < 0 or avg_out < 0:
        raise ValueError("volume and token counts must not be negative")
    p = PRICES[model]
    cached_in = avg_in * cache_hit_ratio
    fresh_in = avg_in - cached_in
    per_request = (fresh_in * p["input"] + cached_in * p["cache_read"]
                   + avg_out * p["output"]) / 1000000.0
    # The batch discount applies on top of cache pricing, so the two stack.
    factor = (1.0 - batch_share) + batch_share * BATCH_DISCOUNT
    monthly = volume * per_request * factor
    baseline = volume * (avg_in * p["input"] + avg_out * p["output"]) / 1000000.0
    return {
        "model": model,
        "monthly_usd": round(monthly, 2),
        "baseline_usd": round(baseline, 2),
        "savings_usd": round(baseline - monthly, 2),
    }


def choose_model(requirements):
    complexity = requirements.get("task_complexity")
    if complexity not in COMPLEXITIES:
        raise ValueError("task_complexity must be one of %s" % (COMPLEXITIES,))
    if requirements.get("needs_best_quality") or complexity == "high":
        return DEFAULT_MODEL, ("Complex reasoning or top quality is required; start with "
                               "the most capable model and tune effort for cost.")
    if complexity == "low":
        return FAST_MODEL, ("A simple, well-defined task: the fast model gives the "
                            "lowest cost and latency.")
    if requirements.get("latency_sensitive") and requirements.get("monthly_volume", 0) >= 1000000:
        # Medium tasks at very high real-time volume: try the fast model first,
        # and let the eval decide whether it holds up.
        return FAST_MODEL, ("Real-time and over a million requests a month: try the "
                            "fast model first and confirm it with the eval set.")
    return BALANCED_MODEL, "An everyday workload: the balanced model trades quality for cost."


def build_cached_request(system, tools, history, question, volatile_context=None,
                         model=DEFAULT_MODEL, max_tokens=1024):
    if history and history[-1]["role"] != "assistant":
        raise ValueError("history must end with an assistant turn")
    # The cache is a prefix match in the order tools -> system -> messages. One
    # breakpoint on the system block caches the tools and the system prompt.
    request = {
        "model": model,
        "max_tokens": max_tokens,
        "tools": copy.deepcopy(tools),
        "system": [{"type": "text", "text": system, "cache_control": dict(EPHEMERAL)}],
    }
    messages = copy.deepcopy(history)
    if messages:
        last = messages[-1]
        if isinstance(last["content"], str):
            last["content"] = [{"type": "text", "text": last["content"]}]
        # A second breakpoint at the end of the earlier turns lets the next
        # request reuse the whole conversation so far.
        last["content"][-1]["cache_control"] = dict(EPHEMERAL)
    text = question
    if volatile_context:
        # Anything that changes per request (dates, user ids) goes after every
        # breakpoint. In the system prompt, it would break the cache every time.
        text = "<context>\n%s\n</context>\n\n%s" % (volatile_context, question)
    messages.append({"role": "user", "content": [{"type": "text", "text": text}]})
    request["messages"] = messages
    return request


def _custom_id(raw):
    return re.sub(r"[^A-Za-z0-9_-]", "_", str(raw))[:64]


def build_batch_requests(items, system, model=DEFAULT_MODEL, max_tokens=1024):
    requests = []
    seen = set()
    for item in items:
        cid = _custom_id(item["id"])
        # Results come back keyed only by custom_id. A collision would make two
        # claims indistinguishable.
        if cid in seen:
            raise ValueError("Duplicate custom_id after cleaning: %r" % cid)
        seen.add(cid)
        requests.append({
            "custom_id": cid,
            "params": {
                "model": model,
                "max_tokens": max_tokens,
                "system": system,
                "messages": [{"role": "user", "content": item["text"]}],
            },
        })
    return requests


def join_batch_results(results, expected_ids=None):
    succeeded = {}
    failed = {}
    for line in results:
        cid = line["custom_id"]
        result = line["result"]
        if result["type"] == "succeeded":
            content = result["message"]["content"]
            succeeded[cid] = "".join(b["text"] for b in content if b["type"] == "text")
        else:
            failed[cid] = result["type"]
    for cid in expected_ids or []:
        if cid not in succeeded and cid not in failed:
            failed[cid] = "missing"
    # Resubmit only what failed, never the whole batch.
    return {"succeeded": succeeded, "failed": failed, "retry": sorted(failed)}
