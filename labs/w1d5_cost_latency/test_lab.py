import copy

import pytest

from labs.common.loader import live_enabled, load_target

lab = load_target(__file__)

TOOLS = [{"name": "lookup_policy", "description": "Look up a policy by number.",
          "input_schema": {"type": "object", "properties": {"policy_number": {"type": "string"}},
                           "required": ["policy_number"]}}]
SYSTEM = "You answer adjusters' questions about Harbor Mutual policies. " * 20
HISTORY = [{"role": "user", "content": "Does HO-3 cover burst pipes?"},
           {"role": "assistant", "content": "Yes, sudden and accidental discharge is covered."}]


def test_forecast_baseline_cache_and_batch():
    # 100K requests, 5,000 in and 500 out on claude-opus-5-5: $0.03 each.
    plain = lab.forecast_monthly_cost(100000, 5000, 500)
    assert plain["monthly_usd"] == pytest.approx(3000.0)
    assert plain["baseline_usd"] == pytest.approx(3000.0) and plain["savings_usd"] == 0
    cached = lab.forecast_monthly_cost(100000, 5000, 500, cache_hit_ratio=0.8)
    assert cached["monthly_usd"] == pytest.approx(1480.0)
    both = lab.forecast_monthly_cost(100000, 5000, 500, cache_hit_ratio=0.8, batch_share=0.5)
    assert both["monthly_usd"] == pytest.approx(1110.0)
    assert both["savings_usd"] == pytest.approx(1890.0)


def test_forecast_other_model_and_bad_input():
    haiku = lab.forecast_monthly_cost(1000000, 1000, 100, model="claude-haiku-5-5", batch_share=1.0)
    assert haiku["monthly_usd"] == pytest.approx(75.0)
    assert haiku["model"] == "claude-haiku-5-5"
    with pytest.raises(ValueError):
        lab.forecast_monthly_cost(10, 10, 10, cache_hit_ratio=1.2)
    with pytest.raises(ValueError):
        lab.forecast_monthly_cost(-1, 10, 10)


def test_choose_model_rules():
    assert lab.choose_model({"task_complexity": "high"})[0] == "claude-opus-5-5"
    assert lab.choose_model({"task_complexity": "low", "needs_best_quality": True})[0] == "claude-opus-5-5"
    assert lab.choose_model({"task_complexity": "low"})[0] == "claude-haiku-5-5"
    assert lab.choose_model({"task_complexity": "medium"})[0] == "claude-sonnet-5-5"
    assert lab.choose_model({"task_complexity": "medium", "latency_sensitive": True,
                             "monthly_volume": 2000000})[0] == "claude-haiku-5-5"
    assert lab.choose_model({"task_complexity": "medium", "latency_sensitive": True,
                             "monthly_volume": 5000})[0] == "claude-sonnet-5-5"
    model, reason = lab.choose_model({"task_complexity": "medium"})
    assert isinstance(reason, str) and reason
    with pytest.raises(ValueError):
        lab.choose_model({"task_complexity": "extreme"})


def test_cached_request_puts_breakpoint_on_system_and_keeps_tools_first():
    req = lab.build_cached_request(SYSTEM, TOOLS, [], "Is mould covered?")
    assert req["tools"] == TOOLS
    assert req["system"] == [{"type": "text", "text": SYSTEM, "cache_control": {"type": "ephemeral"}}]
    assert req["messages"] == [{"role": "user", "content": [{"type": "text", "text": "Is mould covered?"}]}]
    assert "cache_control" not in str(req["tools"])


def test_cached_request_caches_history_and_keeps_volatile_last():
    req = lab.build_cached_request(SYSTEM, TOOLS, HISTORY, "What about slow leaks?",
                                   volatile_context="Today is 2026-12-08. Adjuster: A-1142.")
    msgs = req["messages"]
    assert [m["role"] for m in msgs] == ["user", "assistant", "user"]
    assert msgs[1]["content"] == [{"type": "text", "text": HISTORY[1]["content"],
                                   "cache_control": {"type": "ephemeral"}}]
    final = msgs[-1]["content"]
    assert final == [{"type": "text", "text": "<context>\nToday is 2026-12-08. Adjuster: A-1142.\n"
                                              "</context>\n\nWhat about slow leaks?"}]
    assert "2026-12-08" not in req["system"][0]["text"]
    assert str(req).count("cache_control") == 2


def test_cached_request_does_not_mutate_inputs_and_checks_history():
    history, tools = copy.deepcopy(HISTORY), copy.deepcopy(TOOLS)
    lab.build_cached_request(SYSTEM, tools, history, "q")
    assert history == HISTORY and tools == TOOLS
    with pytest.raises(ValueError):
        lab.build_cached_request(SYSTEM, TOOLS, HISTORY[:1], "q")


def test_build_batch_requests_cleans_ids_and_rejects_duplicates():
    items = [{"id": "CLM-2026/0001", "text": "claim one"}, {"id": "CLM-2026-0002", "text": "claim two"}]
    reqs = lab.build_batch_requests(items, "Summarize the claim.")
    assert [r["custom_id"] for r in reqs] == ["CLM-2026_0001", "CLM-2026-0002"]
    assert reqs[0]["params"] == {"model": "claude-opus-5-5", "max_tokens": 1024,
                                 "system": "Summarize the claim.",
                                 "messages": [{"role": "user", "content": "claim one"}]}
    assert len(lab.build_batch_requests([{"id": "x" * 80, "text": "t"}], "s")[0]["custom_id"]) == 64
    with pytest.raises(ValueError):
        lab.build_batch_requests([{"id": "a/1", "text": "t"}, {"id": "a 1", "text": "t"}], "s")


def test_join_batch_results_out_of_order_with_failures():
    results = [
        {"custom_id": "c3", "result": {"type": "expired"}},
        {"custom_id": "c2", "result": {"type": "succeeded", "message": {"content": [
            {"type": "thinking", "thinking": "..."}, {"type": "text", "text": "Water "},
            {"type": "text", "text": "damage."}]}}},
        {"custom_id": "c1", "result": {"type": "errored", "error": {"type": "invalid_request_error"}}},
        {"custom_id": "c4", "result": {"type": "succeeded", "message": {"content": [
            {"type": "text", "text": "Theft."}]}}},
    ]
    joined = lab.join_batch_results(results, expected_ids=["c1", "c2", "c3", "c4", "c5"])
    assert joined["succeeded"] == {"c2": "Water damage.", "c4": "Theft."}
    assert joined["failed"] == {"c1": "errored", "c3": "expired", "c5": "missing"}
    assert joined["retry"] == ["c1", "c3", "c5"]


@pytest.mark.live
@pytest.mark.skipif(not live_enabled(), reason="set FDE_LIVE=1 to call the real API")
def test_live_cached_request():
    from labs.common.live import real_client

    req = lab.build_cached_request(SYSTEM * 40, TOOLS, HISTORY, "Reply with the word: ok",
                                   model="claude-haiku-5-5")
    client = real_client()
    client.messages.create(**req)
    second = client.messages.create(**req)
    assert (second.usage.cache_read_input_tokens or 0) > 0
