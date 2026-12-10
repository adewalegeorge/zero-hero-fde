import json
import re

import pytest

from labs.common.fakes import FakeClient, json_message, text_message
from labs.common.loader import live_enabled, load_target

lab = load_target(__file__)

MONTHS = ["january", "february", "march", "april", "may", "june", "july", "august",
          "september", "october", "november", "december"]
LOSS_KEYWORDS = [  # Checked in order; the first match wins.
    ("water_damage", ["burst pipe", "flooded"]),
    ("theft", ["stolen", "break-in"]),
    ("liability", ["slipped"]),
    ("property", ["hail", "fire", "roof"]),
    ("auto", ["rear-ended", "vehicle", "car "]),
]


def fake_extract(document, retry):
    """Imitates Claude with regexes, so the pilot runs offline and deterministically.

    It makes the same kinds of mistakes a real model can: it copies a raw
    amount string on the first try, and it takes the first dollar figure (a
    deductible) when the estimate has no label.
    """
    out, conf = {}, {}
    m = re.search(r"Policy number:\s*(HM-\d{4}-\d{4})", document)
    out["policy_number"], conf["policy_number"] = (m.group(1), 0.98) if m else (None, 0.3)

    m = re.search(r"Claimant:\s*(.+)", document)
    name = m.group(1).strip() if m else ""
    out["claimant_name"], conf["claimant_name"] = (None, 0.2) if not name or name.startswith("[") else (name, 0.95)

    m = re.search(r"Date of loss:\s*(.+)", document)
    raw = m.group(1).strip() if m else ""
    iso = re.match(r"\d{4}-\d{2}-\d{2}$", raw)
    long_form = re.match(r"([A-Za-z]+) (\d{1,2}), (\d{4})$", raw)
    if iso:
        out["incident_date"], conf["incident_date"] = raw, 0.95
    elif long_form and long_form.group(1).lower() in MONTHS:
        month = MONTHS.index(long_form.group(1).lower()) + 1
        out["incident_date"] = "%s-%02d-%02d" % (long_form.group(3), month, int(long_form.group(2)))
        conf["incident_date"] = 0.85
    else:
        out["incident_date"], conf["incident_date"] = None, 0.3

    lower = document.lower()
    out["loss_type"] = "other"
    for loss_type, words in LOSS_KEYWORDS:
        if any(w in lower for w in words):
            out["loss_type"] = loss_type
            break
    conf["loss_type"] = 0.9

    m = re.search(r"Estimated (?:amount|repair cost):\s*\$?([\d,]+(?:\.\d+)?)(\s*USD)?", document)
    if m and m.group(2) and not retry:
        out["estimated_amount"] = m.group(1) + m.group(2)  # A string: fails validation.
    elif m:
        out["estimated_amount"] = float(m.group(1).replace(",", ""))
    else:
        first = re.search(r"\$([\d,]+(?:\.\d+)?)", document)
        out["estimated_amount"] = float(first.group(1).replace(",", "")) if first else None
    conf["estimated_amount"] = 0.95 if m else 0.85

    out["field_confidence"] = conf
    return out


def responder(kwargs):
    first = kwargs["messages"][0]["content"]
    document = re.search(r"<document>\n(.*)\n</document>", first, re.DOTALL).group(1)
    data = fake_extract(document, retry=len(kwargs["messages"]) > 1)
    return json_message(data, input_tokens=1000, output_tokens=200)


def pilot_client():
    return FakeClient(responder=responder)


def test_load_documents_reads_all_claims_sorted():
    docs = lab.load_documents()
    assert [d["id"] for d in docs] == ["HM-CLM-%03d" % i for i in range(1, 9)]
    assert "Marisol Vega" in docs[0]["text"]


def test_build_extraction_request():
    req = lab.build_extraction_request("Policy number: HM-0000-0000")
    assert req["output_config"] == {"format": {"type": "json_schema", "schema": lab.PILOT_SCHEMA}}
    assert "<document>\nPolicy number: HM-0000-0000\n</document>" in req["messages"][0]["content"]
    assert req["system"] == lab.SYSTEM_PROMPT and "temperature" not in req


def test_extract_retries_bad_amount_and_counts_tokens():
    docs = dict((d["id"], d["text"]) for d in lab.load_documents())
    client = pilot_client()
    result = lab.extract(client, docs["HM-CLM-005"])
    assert result["attempts"] == 2 and result["errors"] == []
    assert result["data"]["estimated_amount"] == 12400.0
    assert result["input_tokens"] == 2000 and result["output_tokens"] == 400
    assert "$.estimated_amount" in client.calls[1]["messages"][2]["content"]


def test_extract_gives_up_and_returns_none():
    client = FakeClient([text_message("not json")] * 2)
    result = lab.extract(client, "anything", max_retries=1)
    assert result["data"] is None and result["attempts"] == 2 and result["errors"]
    assert lab.route(result) == ("review", ["extraction failed"])


def test_route_missing_and_low_confidence():
    conf = dict((f, 0.95) for f in lab.FIELDS)
    data = {"policy_number": "HM-1", "claimant_name": None, "incident_date": "2026-01-01",
            "loss_type": "auto", "estimated_amount": 100.0, "field_confidence": dict(conf, loss_type=0.5)}
    assert lab.route({"data": data}) == ("review", ["missing claimant_name", "low confidence loss_type"])
    data.update(claimant_name="A", field_confidence=conf)
    assert lab.route({"data": data}) == ("auto", [])
    assert lab.route({"data": data}, threshold=0.99)[0] == "review"


def test_values_match():
    assert lab.values_match(None, None) and not lab.values_match(None, "x")
    assert lab.values_match(3250.004, 3250) and not lab.values_match(500.0, 3250)
    assert not lab.values_match("3250", 3250) and not lab.values_match(True, 1)
    assert lab.values_match(" Grace Liu", "grace liu")


def test_score_against_gold_counts_failed_records_as_wrong():
    gold = {"a": {"policy_number": "P1", "claimant_name": "X", "incident_date": None,
                  "loss_type": "auto", "estimated_amount": 10}}
    gold["b"] = dict(gold["a"])
    scores = lab.score_against_gold({"a": dict(gold["a"]), "b": None}, gold)
    assert scores["accuracy"] == 0.5 and scores["document_accuracy"] == 0.5
    assert scores["wrong"] == {"b": list(lab.FIELDS)}


def test_estimate_cost():
    assert lab.estimate_cost(1000000, 100000) == pytest.approx(4.0 + 2.0)
    assert lab.estimate_cost(1000000, 0, model="claude-haiku-5-5") == pytest.approx(0.1)


def test_run_pilot_report():
    client = pilot_client()
    report = lab.run_pilot(client, lab.load_documents(), lab.load_gold())
    assert report["documents"] == 8 and report["model"] == "claude-opus-5-5"
    # One wrong field out of 40: the deductible read as the estimate.
    assert report["accuracy"] == 0.975
    assert report["wrong"] == {"HM-CLM-006": ["estimated_amount"]}
    assert report["field_accuracy"]["estimated_amount"] == 0.875
    assert report["document_accuracy"] == 0.875
    assert [r["id"] for r in report["review_queue"]] == ["HM-CLM-004", "HM-CLM-007"]
    assert report["review_queue"][0]["reasons"] == ["missing incident_date"]
    assert report["review_rate"] == 0.25 and report["auto_count"] == 6
    # 97.5% overall, but one in six records that skip review is wrong.
    assert report["auto_accuracy"] == pytest.approx(5 / 6.0, abs=1e-6)
    assert report["avg_attempts"] == 1.125
    # 9 calls x (1,000 in x $4/M + 200 out x $20/M) = $0.072.
    assert report["pilot_cost_usd"] == pytest.approx(0.072)
    assert report["cost_per_document_usd"] == pytest.approx(0.009)
    assert report["est_monthly_cost_usd"] == pytest.approx(162.0)
    assert len(client.calls) == 9


@pytest.mark.live
@pytest.mark.skipif(not live_enabled(), reason="set FDE_LIVE=1 to call the real API")
def test_live_pilot():
    from labs.common.live import real_client

    report = lab.run_pilot(real_client(), lab.load_documents(), lab.load_gold())
    print(json.dumps(report, indent=2))
    assert report["accuracy"] >= 0.9
