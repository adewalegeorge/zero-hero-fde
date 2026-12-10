import json

from labs.common.fakes import FakeClient, last_user_text
from labs.common.loader import load_target

lab = load_target(__file__)


def handlers(log):
    def make(name):
        def handle(ticket):
            log.append(name)
            return "%s handled" % name
        return handle
    return {name: make(name) for name in ("returns", "shipping", "billing", "other")}


def test_route_uses_fast_model_and_lists_categories():
    log = []
    client = FakeClient(["shipping"])
    out = lab.route(client, "My tent hasn't arrived.", handlers(log))
    assert out == {"category": "shipping", "result": "shipping handled"}
    call = client.calls[0]
    assert call["model"] == "claude-haiku-5-5"
    assert "billing, returns, shipping" in call["system"]
    assert "other" not in call["system"].split(":")[-1]
    assert call["messages"] == [{"role": "user", "content": "My tent hasn't arrived."}]


def test_route_normalizes_label_and_falls_back_to_other():
    log = []
    assert lab.route(FakeClient(["  Returns\n"]), "t", handlers(log))["category"] == "returns"
    out = lab.route(FakeClient(["I think this is about a refund."]), "t", handlers(log))
    assert out["category"] == "other"
    assert log == ["returns", "other"]


def test_chain_feeds_each_output_into_the_next_step():
    client = FakeClient(["FACTS: tent pole broke", "DRAFT: sorry about the pole", "FINAL: sorry"])
    steps = ["Extract facts from: {input}", "Draft a reply using: {input}", "Polish: {input}"]
    out = lab.chain(client, steps, "Customer email text")
    assert out["completed"] is True
    assert out["output"] == "FINAL: sorry"
    assert out["outputs"] == ["FACTS: tent pole broke", "DRAFT: sorry about the pole", "FINAL: sorry"]
    assert client.calls[0]["messages"][0]["content"] == "Extract facts from: Customer email text"
    assert client.calls[1]["messages"][0]["content"] == "Draft a reply using: FACTS: tent pole broke"


def test_chain_stops_when_gate_fails():
    client = FakeClient(["no facts found", "should never be requested"])
    steps = ["Extract facts from: {input}", "Draft a reply using: {input}"]
    out = lab.chain(client, steps, "email", gate=lambda i, text: text.startswith("FACTS"))
    assert out == {"output": "no facts found", "outputs": ["no facts found"],
                   "completed": False, "failed_step": 0}
    assert len(client.calls) == 1


def test_vote_returns_majority_and_ignores_unparseable():
    client = FakeClient(["refund", "refund", "garbled ###", "replace", "refund"])
    parse = lambda text: text if text in ("refund", "replace") else None
    out = lab.vote(client, "Refund or replace?", 5, parse)
    assert out == {"winner": "refund", "counts": {"refund": 3, "replace": 1}, "n_valid": 4}
    assert len(client.calls) == 5
    assert all(c["messages"][0]["content"] == "Refund or replace?" for c in client.calls)


def test_vote_tie_returns_none():
    client = FakeClient(["refund", "replace", "refund", "replace"])
    out = lab.vote(client, "Refund or replace?", 4, lambda t: t)
    assert out["winner"] is None
    assert lab.vote(FakeClient(["?", "?"]), "p", 2, lambda t: None)["winner"] is None


def _eo_responder(verdicts, drafts):
    def respond(kwargs):
        if kwargs.get("system") == lab.EVALUATOR_SYSTEM:
            return json.dumps(verdicts.pop(0)) if isinstance(verdicts[0], dict) else verdicts.pop(0)
        return drafts.pop(0)
    return respond


def test_evaluator_optimizer_revises_with_feedback_until_pass():
    client = FakeClient(responder=_eo_responder(
        [{"pass": False, "feedback": "Mention the 60-day window."}, {"pass": True, "feedback": ""}],
        ["Draft one", "Draft two with 60-day window"]))
    out = lab.evaluator_optimizer(client, "Reply to a return request.")
    assert out["passed"] is True
    assert out["rounds"] == 2
    assert out["output"] == "Draft two with 60-day window"
    revise = [c for c in client.calls if c.get("system") == lab.GENERATOR_SYSTEM][1]
    text = last_user_text(revise)
    assert "Mention the 60-day window." in text and "Draft one" in text
    assert [h["passed"] for h in out["history"]] == [False, True]


def test_evaluator_runs_in_fresh_context():
    client = FakeClient(responder=_eo_responder([{"pass": True, "feedback": ""}], ["Draft"]))
    lab.evaluator_optimizer(client, "Reply to a return request.")
    review = [c for c in client.calls if c.get("system") == lab.EVALUATOR_SYSTEM]
    assert len(review) == 1
    assert len(review[0]["messages"]) == 1
    assert "Draft" in last_user_text(review[0])


def test_evaluator_optimizer_stops_at_max_rounds():
    client = FakeClient(responder=_eo_responder(
        ["not json", {"pass": False, "feedback": "Too long."}],
        ["Draft one", "Draft two"]))
    out = lab.evaluator_optimizer(client, "Reply.", max_rounds=2)
    assert out["passed"] is False
    assert out["rounds"] == 2
    assert out["output"] == "Draft two"
    assert out["history"][0]["feedback"]
    assert len(client.calls) == 4
