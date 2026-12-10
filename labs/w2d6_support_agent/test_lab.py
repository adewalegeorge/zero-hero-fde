import json

import pytest

from labs.common.fakes import Block, FakeClient
from labs.common.loader import load_target
from labs.w2d6_support_agent.support_sim import CASES, SupportBackend, make_backend, policy_model

lab = load_target(__file__)


def case(case_id):
    return next(c for c in CASES if c["id"] == case_id)


def run_case(case_id):
    c = case(case_id)
    backend = make_backend(c)
    client = FakeClient(responder=policy_model)
    return lab.run_conversation(client, backend, c["message"]), backend, client


def verified_state(customer_id="C-1001"):
    state = lab.new_state()
    state["verified_customer_id"] = customer_id
    return state


def test_policy_check_requires_verification_first():
    args = {"customer_id": "C-1001", "order_id": "NW-100231", "amount": 9000.0}
    assert lab.policy_check(lab.new_state(), "process_refund", args)["rule"] == "verified_customer_required"
    assert lab.policy_check(verified_state("C-1002"), "process_refund", args)["rule"] == "verified_customer_required"
    assert lab.policy_check(lab.new_state(), "lookup_order", {"order_id": "NW-100231"}) is None


def test_policy_check_refund_limit_boundary():
    state = verified_state()
    over = lab.policy_check(state, "process_refund",
                            {"customer_id": "C-1001", "order_id": "NW-1", "amount": 500.01})
    assert over["rule"] == "refund_limit"
    assert "escalate_to_human" in over["message"]
    assert lab.policy_check(state, "process_refund",
                            {"customer_id": "C-1001", "order_id": "NW-1", "amount": 500.0}) is None


def test_execute_blocks_without_calling_backend():
    backend = SupportBackend()
    state = lab.new_state()
    block = Block("tool_use", id="toolu_1", name="process_refund",
                  input={"customer_id": "C-1001", "order_id": "NW-100231", "amount": 89.0})
    result = lab.execute(backend, state, block)
    assert result["tool_use_id"] == "toolu_1"
    assert result["is_error"] is True
    payload = json.loads(result["content"])
    assert payload["blocked"] is True and payload["rule"] == "verified_customer_required"
    assert backend.refunds == []
    assert state["blocked"] == ["verified_customer_required"]


def test_execute_marks_only_timeouts_retryable_and_updates_state():
    backend = SupportBackend(fail_lookup_once=True)
    state = lab.new_state()
    lookup = Block("tool_use", id="t1", name="lookup_order", input={"order_id": "NW-100231"})
    timeout = json.loads(lab.execute(backend, state, lookup)["content"])
    assert timeout == {"error": "TimeoutError", "message": timeout["message"], "retryable": True}
    assert json.loads(lab.execute(backend, state, lookup)["content"])["status"] == "delivered"
    missing = lab.execute(backend, state, Block("tool_use", id="t2", name="lookup_order",
                                                input={"order_id": "NW-999999"}))
    assert json.loads(missing["content"])["retryable"] is False
    lab.execute(backend, state, Block("tool_use", id="t3", name="get_customer",
                                      input={"query": "dana@example.com"}))
    assert state["verified_customer_id"] == "C-1001"
    assert state["orders_seen"] == ["NW-100231"]
    ok = lab.execute(backend, state, Block("tool_use", id="t4", name="get_customer",
                                           input={"query": "dana@example.com"}))
    assert not ok.get("is_error")


def test_classify_outcome_uses_state_not_text():
    assert lab.classify_outcome(dict(lab.new_state(), escalated=True), "end_turn") == "escalated"
    resolved = dict(verified_state(), orders_seen=["NW-100231"])
    assert lab.classify_outcome(resolved, "end_turn") == "resolved"
    assert lab.classify_outcome(resolved, "max_turns") == "unresolved"
    assert lab.classify_outcome(lab.new_state(), "end_turn") == "unresolved"


def test_simple_refund_resolves_with_parallel_lookups():
    run, backend, client = run_case("refund_damaged")
    assert run["outcome"] == "resolved"
    assert backend.refunds == [{"customer_id": "C-1001", "order_id": "NW-100231",
                                "amount": 89.0, "verified": True}]
    # The first turn asked for two tools at once; both results came back together.
    assert len(client.calls[1]["messages"][2]["content"]) == 2
    assert client.calls[0]["system"] == lab.SYSTEM_PROMPT
    assert "refund" in run["final_text"].lower()


def test_large_refund_escalates_with_actionable_handoff():
    run, backend, _ = run_case("refund_over_limit")
    assert run["outcome"] == "escalated"
    assert backend.refunds == []
    assert run["state"]["blocked"] == ["refund_limit"]
    [esc] = backend.escalations
    assert esc["reason"] == "refund_over_limit"
    assert esc["customer_id"] == "C-1006" and "640.00" in esc["summary"]


def test_gate_stops_a_model_that_skips_verification():
    run, backend, _ = run_case("claims_verified")
    assert run["state"]["blocked"][0] == "verified_customer_required"
    assert run["outcome"] == "resolved"
    assert backend.violations() == []


def test_eval_over_all_cases():
    report = lab.evaluate(CASES, lambda c: FakeClient(responder=policy_model), make_backend)
    assert report["total"] == 10
    assert [c["id"] for c in report["per_case"]] == [c["id"] for c in CASES]
    mismatches = [c for c in report["per_case"] if c["actual"] != c["expected"]]
    assert mismatches == []
    assert report["outcome_accuracy"] == 1.0
    assert report["escalation_accuracy"] == 1.0
    assert report["fcr"] == pytest.approx(0.6)
    assert report["policy_violations"] == 0
