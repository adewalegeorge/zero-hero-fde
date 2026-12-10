import copy

import pytest

from labs.common.loader import load_target

lab = load_target(__file__)

CUSTOMERS = {
    "dana@example.com": {"customer_id": "C-1001", "verified": True},
    "guest@example.com": {"customer_id": "C-2002", "verified": False},
    "li.wei@example.com": {"customer_id": "C-1002", "verified": True},
}


def make_gate(refunds, post_hooks=None):
    def process_refund(customer_id, order_id, amount):
        refunds.append((customer_id, order_id, amount))
        return {"refund_id": "R-%d" % len(refunds), "amount": amount}

    tools = {
        "get_customer": lambda email: CUSTOMERS[email],
        "process_refund": process_refund,
        "lookup_order": lambda order_id: {"order_id": order_id, "status": 4,
                                          "delivered_at": 1762178700},
    }
    return lab.ToolGate(tools, pre_hooks=[lab.require_verified_customer, lab.refund_limit(500)],
                        post_hooks=post_hooks)


REFUND = {"customer_id": "C-1001", "order_id": "NW-100231", "amount": 89.0}


def test_unprotected_tool_runs_and_is_logged():
    gate = make_gate([])
    out = gate.call("lookup_order", {"order_id": "NW-100231"})
    assert out["ok"] is True
    assert out["result"]["order_id"] == "NW-100231"
    assert gate.log == [{"tool": "lookup_order", "args": {"order_id": "NW-100231"}, "outcome": "ok"}]


def test_refund_blocked_until_customer_verified():
    refunds = []
    gate = make_gate(refunds)
    out = gate.call("process_refund", REFUND)
    assert out["ok"] is False and out["blocked"] is True
    assert out["redirect"] == "get_customer"
    assert refunds == [], "A blocked call must never reach the backend."
    assert gate.call("get_customer", {"email": "dana@example.com"})["ok"] is True
    assert gate.state["verified_customer_id"] == "C-1001"
    assert gate.call("process_refund", REFUND)["ok"] is True
    assert refunds == [("C-1001", "NW-100231", 89.0)]
    assert [e["outcome"] for e in gate.log] == ["blocked", "ok", "ok"]


def test_verification_is_per_customer_and_must_be_real():
    refunds = []
    gate = make_gate(refunds)
    gate.call("get_customer", {"email": "guest@example.com"})
    assert gate.state["verified_customer_id"] is None
    gate.call("get_customer", {"email": "li.wei@example.com"})
    assert gate.call("process_refund", REFUND)["blocked"] is True
    assert refunds == []


def test_refund_limit_redirects_to_escalation():
    refunds = []
    gate = make_gate(refunds)
    gate.call("get_customer", {"email": "dana@example.com"})
    big = gate.call("process_refund", dict(REFUND, amount=500.01))
    assert big["blocked"] is True
    assert big["redirect"] == "escalate_to_human"
    assert "500" in big["reason"]
    assert gate.call("process_refund", dict(REFUND, amount=500))["ok"] is True
    assert len(refunds) == 1


def test_first_blocking_hook_wins():
    gate = make_gate([])
    out = gate.call("process_refund", dict(REFUND, amount=9000))
    assert out["redirect"] == "get_customer"


def test_tool_errors_are_returned_not_raised():
    gate = make_gate([])
    out = gate.call("get_customer", {"email": "nobody@example.com"})
    assert out["ok"] is False and out["blocked"] is False
    assert "KeyError" in out["error"]
    assert gate.call("delete_customer", {})["ok"] is False
    assert [e["outcome"] for e in gate.log] == ["error", "error"]


def test_normalize_record_timestamps_and_status_codes():
    raw = {
        "order_id": "NW-100231",
        "status": 3,
        "created_at": 1762178700,
        "updated_at": "2025-11-03T16:05:00+02:00",
        "shipped_at": "2025-11-03T14:05:00Z",
        "paid_at": "2025-11-03T14:05:00",
        "note_at": "next Tuesday",
        "is_gift_at": True,
        "events": [{"status": 4, "logged_at": 1762178700.0}, {"status": 99}],
        "total": 89.0,
    }
    before = copy.deepcopy(raw)
    out = lab.normalize_record("lookup_order", raw)
    assert raw == before, "Return a new object; don't mutate the tool's result."
    for key in ("created_at", "updated_at", "shipped_at", "paid_at"):
        assert out[key] == "2025-11-03T14:05:00Z", key
    assert out["status"] == "shipped"
    assert out["note_at"] == "next Tuesday"
    assert out["is_gift_at"] is True
    assert out["events"] == [{"status": "delivered", "logged_at": "2025-11-03T14:05:00Z"},
                             {"status": "unknown"}]
    assert out["total"] == 89.0


def test_post_hooks_run_before_the_result_is_returned():
    gate = make_gate([], post_hooks=[lab.normalize_record])
    result = gate.call("lookup_order", {"order_id": "NW-100231"})["result"]
    assert result == {"order_id": "NW-100231", "status": "delivered",
                      "delivered_at": "2025-11-03T14:05:00Z"}


def test_build_handoff_is_complete_and_strict():
    handoff = lab.build_handoff({
        "customer_id": "C-1001", "customer_name": "Dana Ortiz", "order_id": "NW-100231",
        "issue": "Tent arrived with two broken poles; wants a full refund of $612.40.",
        "refund_amount": 612.40, "actions_taken": ["Verified identity", "Confirmed order"],
        "escalation_reason": "Refund over $500 limit",
        "recommended_action": "Approve full refund; carrier claim already filed.",
    })
    assert set(handoff) == {"customer_id", "customer_name", "order_id", "issue_summary",
                            "root_cause", "refund_amount", "actions_taken",
                            "escalation_reason", "recommended_action"}
    assert handoff["root_cause"] == "unknown"
    assert handoff["refund_amount"] == 612.40
    with pytest.raises(ValueError) as err:
        lab.build_handoff({"customer_id": "C-1001", "issue": "x"})
    assert "recommended_action" in str(err.value)


def test_case_facts_block_keeps_exact_values():
    block = lab.case_facts_block({
        "refund_amount": 612.4,
        "order_ids": ["NW-100231", "NW-100245"],
        "customer_expectation": "Refund before 12 December 2026",
        "root_cause": None,
    })
    assert block == ("<case_facts>\n"
                     "customer_expectation: Refund before 12 December 2026\n"
                     "order_ids: NW-100231, NW-100245\n"
                     "refund_amount: 612.40\n"
                     "root_cause: unknown\n"
                     "</case_facts>")
