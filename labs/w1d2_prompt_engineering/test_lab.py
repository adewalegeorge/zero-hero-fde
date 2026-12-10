import pytest

from labs.common.fakes import FakeClient, text_message
from labs.common.loader import live_enabled, load_target

lab = load_target(__file__)

DOCS = [
    {"title": "Homeowners policy HO-3, section I", "text": "We cover sudden and accidental water discharge."},
    {"title": "Auto policy PAP-2, collision", "text": "We cover collision damage less the deductible."},
]
EXAMPLES = [
    {"claim": "Rear-ended at a stop light. Repair estimate $2,100. Police report attached.",
     "category": "fast_track", "reason": "Auto damage under $5,000 with a police report and no injuries."},
    {"claim": "Laptop stolen 12 days after the policy started. Receipt dated after the loss.",
     "category": "siu_referral", "reason": "Loss within 30 days of policy start, and the receipt contradicts the account."},
]
CLAIM = "Burst pipe flooded the basement. Estimate $18,000. No police report."


def test_format_documents_wraps_each_document_with_index_and_source():
    out = lab.format_documents(DOCS)
    assert out.startswith("<documents>") and out.rstrip().endswith("</documents>")
    assert '<document index="1">' in out and '<document index="2">' in out
    assert "<source>Homeowners policy HO-3, section I</source>" in out
    assert out.index("water discharge") < out.index("collision damage")
    assert out.count("<document_content>") == 2


def test_format_examples_wraps_each_example():
    out = lab.format_examples(EXAMPLES)
    assert out.count("<example>") == 2 and out.count("</example>") == 2
    assert "<category>fast_track</category>" in out
    assert out.index("<reason>") < out.index("<category>")
    assert out.strip().startswith("<examples>") and out.strip().endswith("</examples>")


def test_format_examples_rejects_unknown_category():
    bad = [{"claim": "x", "category": "suspicious", "reason": "y"}]
    with pytest.raises(ValueError):
        lab.format_examples(bad)


def test_system_prompt_states_every_category_and_its_criteria():
    system = lab.build_system_prompt()
    assert "Harbor Mutual" in system
    assert "<categories>" in system and "</categories>" in system
    for name, criteria in lab.CATEGORIES.items():
        assert "%s: %s" % (name, criteria) in system
    assert "<category>" in system and "<reason>" in system


def test_request_puts_documents_first_and_question_last():
    req = lab.build_claims_triage_prompt(DOCS, EXAMPLES, CLAIM)
    assert req["model"] == "claude-opus-5-5"
    assert req["max_tokens"] == 1024
    assert req["system"] == lab.build_system_prompt()
    content = req["messages"][0]["content"]
    order = [content.index("<documents>"), content.index("<examples>"),
             content.index("<claim>\n" + CLAIM + "\n</claim>"), content.index(lab.QUESTION)]
    assert order == sorted(order)
    assert content.endswith(lab.QUESTION)


def test_request_has_one_user_message_and_no_prefill_or_temperature():
    req = lab.build_claims_triage_prompt(DOCS, EXAMPLES, CLAIM)
    assert [m["role"] for m in req["messages"]] == ["user"]
    assert "temperature" not in req


def test_request_skips_examples_section_when_empty():
    req = lab.build_claims_triage_prompt(DOCS, [], CLAIM)
    assert "<examples>" not in req["messages"][0]["content"]


def test_parse_tagged_handles_multiline_and_missing():
    text = "<reason>\n  Burst pipe is covered.\n  Amount is large.\n</reason>\n<category> standard </category>"
    assert lab.parse_tagged(text, "category") == "standard"
    assert lab.parse_tagged(text, "reason") == "Burst pipe is covered.\n  Amount is large."
    assert lab.parse_tagged(text, "severity") is None


def test_triage_claim_returns_category_and_reason():
    reply = "<reason>Covered water loss over $5,000, no SIU indicator.</reason><category>standard</category>"
    client = FakeClient([reply])
    result = lab.triage_claim(client, DOCS, EXAMPLES, CLAIM)
    assert result == {"category": "standard",
                      "reason": "Covered water loss over $5,000, no SIU indicator."}
    assert client.calls[0]["messages"][0]["content"].endswith(lab.QUESTION)


def test_triage_claim_rejects_unknown_or_missing_category():
    with pytest.raises(lab.TriageError):
        lab.triage_claim(FakeClient(["<category>probably fraud</category>"]), DOCS, EXAMPLES, CLAIM)
    with pytest.raises(lab.TriageError):
        lab.triage_claim(FakeClient(["I think this one is standard."]), DOCS, EXAMPLES, CLAIM)


def test_triage_claim_raises_on_truncation():
    client = FakeClient([text_message("<reason>The policy says", stop_reason="max_tokens")])
    with pytest.raises(lab.TriageError):
        lab.triage_claim(client, DOCS, EXAMPLES, CLAIM)


@pytest.mark.live
@pytest.mark.skipif(not live_enabled(), reason="set FDE_LIVE=1 to call the real API")
def test_live_triage():
    from labs.common.live import real_client

    result = lab.triage_claim(real_client(), DOCS, EXAMPLES, CLAIM)
    assert result["category"] in lab.CATEGORIES
