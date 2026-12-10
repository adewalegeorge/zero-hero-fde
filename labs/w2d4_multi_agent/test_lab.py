import json

import pytest

from labs.common.fakes import FakeClient, FakeOverloadedError, last_user_text
from labs.common.loader import load_target

lab = load_target(__file__)

QUESTION = "How large is European demand for repairable outdoor gear, and what drives it?"

PLAN = {"subtasks": [
    {"id": "s1", "agent": "web_search", "query": "EU repairable outdoor gear market size 2026"},
    {"id": "s2", "agent": "doc_analysis", "query": "Repair requests in the client's 2025 survey"},
    {"id": "s3", "agent": "web_search", "query": "EU right-to-repair regulation timeline"},
]}

FINDINGS = {
    "s1": [{"topic": "Market size", "claim": "EUR 2.1 billion in 2026",
            "source": "https://example.org/outdoor-report", "location": "p. 4", "confidence": 0.8},
           {"topic": "market size ", "claim": "EUR 1.6 billion in 2026",
            "source": "https://example.net/industry-brief", "location": "table 2", "confidence": 0.6}],
    "s2": [{"topic": "Repair demand", "claim": "38% of respondents repaired gear in 2025",
            "source": "client-survey-2025.pdf", "location": "section 3.2", "confidence": 0.9},
           {"topic": "Repair demand", "claim": "unsourced rumor", "source": "",
            "location": "", "confidence": 0.9}],
    "s3": [{"topic": "Regulation", "claim": "Repair rules apply from 2027",
            "source": "https://example.eu/repair-rules", "location": "article 5", "confidence": 0.7}],
}


def responder(fail=None, flaky=None):
    """Answers planner and subagent calls. fail: subtask ids that always fail.
    flaky: subtask ids that fail once, then succeed."""
    fail = set(fail or [])
    flaky = set(flaky or [])

    def respond(kwargs):
        if kwargs["system"] == lab.PLANNER_SYSTEM:
            return json.dumps(PLAN)
        prompt = last_user_text(kwargs)
        for subtask in PLAN["subtasks"]:
            sid, items = subtask["id"], FINDINGS[subtask["id"]]
            if subtask["query"] in prompt:
                if sid in fail:
                    return FakeOverloadedError()
                if sid in flaky:
                    flaky.discard(sid)
                    return "Sorry, here are some findings: ..."
                return json.dumps({"findings": items})
        raise AssertionError("Subagent prompt doesn't name its subtask: " + prompt)
    return respond


def test_subagent_prompt_is_self_contained():
    prompt = lab.build_subagent_prompt(QUESTION, PLAN["subtasks"][1],
                                       context=["Client sells in 6 EU countries"])
    assert QUESTION in prompt
    assert "s2" in prompt and PLAN["subtasks"][1]["query"] in prompt
    assert "Client sells in 6 EU countries" in prompt
    assert lab.OUTPUT_FORMAT in prompt


def test_plan_parses_subtasks_and_rejects_unknown_agents():
    coordinator = lab.Coordinator(FakeClient(responder=responder()))
    assert [s["id"] for s in coordinator.plan(QUESTION)] == ["s1", "s2", "s3"]
    call = coordinator.client.calls[0]
    assert call["system"] == lab.PLANNER_SYSTEM
    assert call["model"] == "claude-opus-5-5"
    bad = lab.Coordinator(FakeClient([json.dumps({"subtasks": [
        {"id": "s1", "agent": "email_ceo", "query": "x"}]})]))
    with pytest.raises(ValueError):
        bad.plan(QUESTION)


def test_dispatch_sends_only_a_fresh_self_contained_prompt():
    client = FakeClient(responder=responder())
    findings = lab.Coordinator(client).dispatch(QUESTION, PLAN["subtasks"][1])
    [call] = client.calls
    assert call["model"] == "claude-haiku-5-5"
    assert call["system"] == lab.SUBAGENT_SYSTEMS["doc_analysis"]
    assert len(call["messages"]) == 1
    assert QUESTION in last_user_text(call)
    # The finding with no source is dropped.
    assert [f.claim for f in findings] == ["38% of respondents repaired gear in 2025"]
    assert findings[0].source == "client-survey-2025.pdf"
    assert findings[0].location == "section 3.2"
    assert findings[0].subtask_id == "s2"


def test_detect_conflicts_keeps_both_sides_with_attribution():
    findings = [lab.Finding(**dict(item, subtask_id="s1")) for item in FINDINGS["s1"]]
    findings.append(lab.Finding("Regulation", "Repair rules apply from 2027", "a", "b", 0.5, "s3"))
    findings.append(lab.Finding("regulation", "repair rules apply from 2027 ", "c", "d", 0.5, "s3"))
    [conflict] = lab.detect_conflicts(findings)
    assert conflict["topic"] == "market size"
    assert {c["source"] for c in conflict["claims"]} == {
        "https://example.org/outdoor-report", "https://example.net/industry-brief"}
    assert all(set(c) == {"claim", "source", "location", "confidence"} for c in conflict["claims"])


def test_run_aggregates_findings_with_provenance():
    report = lab.Coordinator(FakeClient(responder=responder())).run(QUESTION)
    assert report["question"] == QUESTION
    assert [f.subtask_id for f in report["findings"]] == ["s1", "s1", "s2", "s3"]
    assert all(f.source and f.location for f in report["findings"])
    assert len(report["conflicts"]) == 1
    assert report["gaps"] == []
    assert report["coverage"] == 1.0


def test_failed_subagent_becomes_a_gap_not_a_crash():
    client = FakeClient(responder=responder(fail=["s3"]))
    report = lab.Coordinator(client).run(QUESTION)
    [gap] = report["gaps"]
    assert gap["subtask_id"] == "s3"
    assert gap["agent"] == "web_search"
    assert gap["query"] == PLAN["subtasks"][2]["query"]
    assert gap["attempts"] == 2
    assert "FakeOverloadedError" in gap["error"]
    assert {f.subtask_id for f in report["findings"]} == {"s1", "s2"}
    assert report["coverage"] == pytest.approx(2 / 3.0)
    # 1 planner call + s1 + s2 + two attempts for s3.
    assert len(client.calls) == 5


def test_subagent_recovers_locally_from_one_bad_reply():
    client = FakeClient(responder=responder(flaky=["s2"]))
    report = lab.Coordinator(client).run(QUESTION)
    assert report["gaps"] == []
    assert any(f.subtask_id == "s2" for f in report["findings"])


def test_empty_findings_are_success_not_gaps():
    plan = {"subtasks": [{"id": "s1", "agent": "web_search", "query": "q"}]}
    client = FakeClient([json.dumps(plan), json.dumps({"findings": []})])
    report = lab.Coordinator(client).run(QUESTION)
    assert report["findings"] == [] and report["gaps"] == []
    assert report["coverage"] == 1.0
