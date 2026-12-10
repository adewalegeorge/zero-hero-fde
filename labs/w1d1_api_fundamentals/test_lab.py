import pytest

from labs.common.fakes import Block, FakeClient, Message, Usage, refusal_message, text_message
from labs.common.loader import live_enabled, load_target

lab = load_target(__file__)


def test_extract_text_joins_text_blocks_and_skips_others():
    msg = Message([Block("thinking", thinking="hmm"), Block("text", text="Hello, "),
                   Block("text", text="world.")])
    assert lab.extract_text(msg) == "Hello, world."


def test_ask_sends_expected_request():
    client = FakeClient(["Paris."])
    answer = lab.ask(client, "Capital of France?", system="Be brief.")
    assert answer == "Paris."
    sent = client.calls[0]
    assert sent["model"] == "claude-opus-5-5"
    assert sent["max_tokens"] == 1024
    assert sent["system"] == "Be brief."
    assert sent["messages"] == [{"role": "user", "content": "Capital of France?"}]


def test_ask_omits_system_when_none():
    client = FakeClient(["ok"])
    lab.ask(client, "hi")
    assert "system" not in client.calls[0]


def test_ask_raises_on_max_tokens():
    client = FakeClient([text_message("The policy covers", stop_reason="max_tokens")])
    with pytest.raises(lab.TruncatedResponse):
        lab.ask(client, "Summarize the policy.")


def test_ask_raises_on_refusal():
    client = FakeClient([refusal_message()])
    with pytest.raises(lab.Refused):
        lab.ask(client, "something declined")


def test_conversation_resends_full_history():
    client = FakeClient(["Hi Ada.", "Your name is Ada."])
    convo = lab.Conversation(client, system="You are a helpful agent.")
    assert convo.send("My name is Ada.") == "Hi Ada."
    assert convo.send("What is my name?") == "Your name is Ada."
    second = client.calls[1]["messages"]
    assert [m["role"] for m in second] == ["user", "assistant", "user"]
    assert second[1]["content"] == [{"type": "text", "text": "Hi Ada."}]
    assert client.calls[1]["system"] == "You are a helpful agent."
    assert len(convo.history) == 4


def test_estimate_cost():
    msgs = [Message([], usage=Usage(1000000, 0)), Message([], usage=Usage(0, 100000)),
            Message([], usage=Usage(0, 0, cache_read_input_tokens=1000000))]
    # 1M input at $4 + 100K output at $20/M + 1M cache reads at $0.20/M
    assert lab.estimate_cost(msgs) == pytest.approx(4.0 + 2.0 + 0.2)


def test_estimate_cost_other_model():
    msgs = [Message([], usage=Usage(2000000, 1000000))]
    assert lab.estimate_cost(msgs, model="claude-haiku-5-5") == pytest.approx(0.2 + 0.5)


@pytest.mark.live
@pytest.mark.skipif(not live_enabled(), reason="set FDE_LIVE=1 to call the real API")
def test_live_ask():
    from labs.common.live import real_client

    answer = lab.ask(real_client(), "Reply with the single word: pong", max_tokens=2000)
    assert "pong" in answer.lower()
