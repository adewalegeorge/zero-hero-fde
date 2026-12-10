import json

import pytest

from labs.common.fakes import FakeClient, json_message
from labs.common.loader import live_enabled, load_target

lab = load_target(__file__)

GOOD = {
    "policy_number": "HM-2291-0457",
    "claimant_name": "Priya Raman",
    "incident_date": "2026-10-14",
    "loss_type": "water_damage",
    "loss_type_detail": None,
    "estimated_amount": 8400.0,
    "injuries_reported": False,
}
DOC = ("Policy HM-2291-0457. Claimant Priya Raman reports that a supply line burst "
       "on 14 October 2026 and flooded the kitchen. Contractor estimate: $8,400. "
       "Nobody was hurt.")


def with_changes(**changes):
    data = dict(GOOD)
    data.update(changes)
    return data


def paths(errors):
    return [e.split(":")[0] for e in errors]


def test_validate_accepts_good_record_and_nulls():
    assert lab.validate(GOOD, lab.CLAIM_SCHEMA) == []
    assert lab.validate(with_changes(incident_date=None, estimated_amount=None),
                        lab.CLAIM_SCHEMA) == []


def test_validate_reports_type_enum_and_required_errors():
    bad = with_changes(estimated_amount="8,400", loss_type="flood")
    del bad["claimant_name"]
    errors = lab.validate(bad, lab.CLAIM_SCHEMA)
    assert "$.estimated_amount" in paths(errors)
    assert "$.loss_type" in paths(errors)
    assert any("claimant_name" in e for e in errors)


def test_validate_rejects_bool_as_number_and_extra_fields():
    errors = lab.validate(with_changes(estimated_amount=True, fraud_score=0.9), lab.CLAIM_SCHEMA)
    assert "$.estimated_amount" in paths(errors)
    assert any("fraud_score" in e for e in errors)


def test_validate_handles_arrays_and_integers():
    schema = {"type": "array", "items": {"type": "integer"}}
    assert lab.validate([1, 2, 3], schema) == []
    assert paths(lab.validate([1, 2.5, False], schema)) == ["$[1]", "$[2]"]


def test_semantic_errors_catch_what_the_schema_allows():
    assert lab.semantic_errors(GOOD) == []
    errors = lab.semantic_errors(with_changes(incident_date="10/14/2026", estimated_amount=-5,
                                              loss_type="other", loss_type_detail=None))
    assert sorted(paths(errors)) == ["$.estimated_amount", "$.incident_date", "$.loss_type_detail"]


def test_build_request_uses_output_config_json_schema():
    req = lab.build_request(DOC)
    assert req["output_config"] == {"format": {"type": "json_schema", "schema": lab.CLAIM_SCHEMA}}
    assert "output_format" not in req and "temperature" not in req
    assert req["system"] == lab.SYSTEM_PROMPT
    content = req["messages"][0]["content"]
    assert "<document>\n" + DOC + "\n</document>" in content
    assert req["model"] == "claude-opus-5-5"


def test_check_reports_invalid_json():
    data, errors = lab.check("{not json")
    assert data is None and len(errors) == 1 and errors[0].startswith("$:")


def test_extract_claim_succeeds_first_time():
    client = FakeClient([json_message(GOOD)])
    data, attempts = lab.extract_claim(client, DOC)
    assert data == GOOD and attempts == 1
    assert len(client.calls) == 1


def test_extract_claim_retries_with_specific_feedback():
    bad = with_changes(incident_date="October 14, 2026")
    client = FakeClient([json_message(bad), json_message(GOOD)])
    data, attempts = lab.extract_claim(client, DOC)
    assert data == GOOD and attempts == 2
    retry = client.calls[1]["messages"]
    assert [m["role"] for m in retry] == ["user", "assistant", "user"]
    assert DOC in retry[0]["content"]
    assert json.loads(retry[1]["content"]) == bad
    assert "$.incident_date" in retry[2]["content"]
    assert "null" in retry[2]["content"]
    assert client.calls[1]["output_config"] == client.calls[0]["output_config"]


def test_extract_claim_gives_up_after_max_retries():
    client = FakeClient([json_message(with_changes(estimated_amount=-1))] * 3)
    with pytest.raises(lab.ExtractionFailed) as info:
        lab.extract_claim(client, DOC, max_retries=2)
    assert info.value.attempts == 3
    assert "$.estimated_amount" in paths(info.value.errors)
    assert len(client.calls) == 3


@pytest.mark.live
@pytest.mark.skipif(not live_enabled(), reason="set FDE_LIVE=1 to call the real API")
def test_live_extract():
    from labs.common.live import real_client

    data, _ = lab.extract_claim(real_client(), DOC)
    assert data["policy_number"] == "HM-2291-0457"
    assert data["incident_date"] == "2026-10-14"
