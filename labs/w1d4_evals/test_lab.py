import json

import pytest

from labs.common.fakes import FakeClient, json_message
from labs.common.loader import live_enabled, load_target

lab = load_target(__file__)

# A small triage eval set. The expected labels follow the w1d2 criteria.
CASES = [
    {"id": "c1", "input": "rear-ended, $2,100, police report", "expected": "fast_track", "category": "auto"},
    {"id": "c2", "input": "hail on roof, $14,000", "expected": "standard", "category": "property"},
    {"id": "c3", "input": "laptop stolen 9 days after policy start", "expected": "siu_referral", "category": "theft"},
    {"id": "c4", "input": "burst pipe, $22,000, filed 40 days late", "expected": "standard", "category": "property"},
    {"id": "c5", "input": "same TV claimed in 2025", "expected": "siu_referral", "category": "theft"},
    {"id": "c6", "input": "mould from slow leak", "expected": "coverage_question", "category": "property"},
]

# An over-flagging model: anything large or late goes to SIU.
OVERFLAG = {"c1": "fast_track", "c2": "siu_referral", "c3": "siu_referral",
            "c4": "siu_referral", "c5": "siu_referral", "c6": "Coverage_Question "}


def predict_from(table):
    by_input = {c["input"]: table[c["id"]] for c in CASES}
    return lambda text: by_input[text]


def test_graders_normalize_case_and_whitespace():
    assert lab.exact_match("SIU_referral", "  siu_referral\n") == 1.0
    assert lab.exact_match("standard", "standard claim") == 0.0
    assert lab.contains("Water Damage", "Loss type:  water   damage.") == 1.0
    assert lab.contains("theft", "auto") == 0.0


def test_run_eval_accuracy_and_per_category():
    report = lab.run_eval(CASES, predict_from(OVERFLAG))
    assert report["n"] == 6
    assert report["accuracy"] == pytest.approx(4 / 6.0, abs=1e-6)
    assert report["per_category"]["theft"] == {"n": 2, "accuracy": 1.0}
    assert report["per_category"]["property"]["accuracy"] == pytest.approx(1 / 3.0, abs=1e-6)
    assert report["failures"] == ["c2", "c4"]
    assert [r["id"] for r in report["results"]] == [c["id"] for c in CASES]


def test_run_eval_precision_recall_for_target_class():
    report = lab.run_eval(CASES, predict_from(OVERFLAG), target="siu_referral")
    t = report["target"]
    assert (t["tp"], t["fp"], t["fn"]) == (2, 2, 0)
    assert t["precision"] == 0.5 and t["recall"] == 1.0


def test_run_eval_confusion_counts():
    report = lab.run_eval(CASES, predict_from(OVERFLAG))
    assert report["confusion"]["standard"] == {"siu_referral": 2}
    assert report["confusion"]["coverage_question"] == {"coverage_question": 1}


def test_run_eval_counts_exceptions_as_failures():
    def flaky(text):
        if "mould" in text:
            raise RuntimeError("timeout")
        return predict_from(OVERFLAG)(text)

    report = lab.run_eval(CASES, flaky)
    assert "c6" in report["failures"]
    assert report["results"][5]["predicted"] == lab.ERROR_LABEL


def test_precision_is_none_when_class_never_predicted():
    report = lab.run_eval(CASES, lambda text: "standard", target="siu_referral")
    assert report["target"]["precision"] is None
    assert report["target"]["recall"] == 0.0
    with pytest.raises(ValueError):
        lab.run_eval([], lambda text: "x")


def test_majority_baseline():
    assert lab.majority_baseline(CASES) == {"label": "siu_referral", "accuracy": pytest.approx(1 / 3.0, abs=1e-6)}


def test_build_judge_request_and_parse_judge():
    req = lab.build_judge_request("Pass if the reason cites a policy section.", "Covered under HO-3 I.",
                                  reference="Cites HO-3 section I.")
    content = req["messages"][0]["content"]
    assert content.index("<rubric>") < content.index("<reference>") < content.index("<output>")
    assert req["output_config"]["format"]["schema"] == lab.JUDGE_SCHEMA
    assert req["system"] == lab.JUDGE_SYSTEM
    no_ref = lab.build_judge_request("r", "o")
    assert "<reference>" not in no_ref["messages"][0]["content"]
    good = json.dumps({"reasoning": "Cites HO-3.", "score": 4, "verdict": "pass"})
    assert lab.parse_judge(good)["verdict"] == "pass"
    for bad in ["not json", json.dumps({"reasoning": "", "score": 6, "verdict": "pass"}),
                json.dumps({"reasoning": "", "score": True, "verdict": "pass"}),
                json.dumps({"reasoning": "", "score": 3, "verdict": "maybe"})]:
        with pytest.raises(ValueError):
            lab.parse_judge(bad)


def test_judge_grader_plugs_into_run_eval():
    verdicts = [json_message({"reasoning": "ok", "score": 5, "verdict": "pass"}),
                json_message({"reasoning": "no citation", "score": 2, "verdict": "fail"})]
    client = FakeClient(verdicts)
    cases = [{"id": "a", "input": "q1", "expected": "cites HO-3"},
             {"id": "b", "input": "q2", "expected": "cites PAP-2"}]
    report = lab.run_eval(cases, lambda text: "answer to " + text,
                          grader=lab.judge_grader(client, "Pass if it cites the policy."))
    assert report["accuracy"] == 0.5 and report["failures"] == ["b"]
    assert "<reference>\ncites HO-3\n</reference>" in client.calls[0]["messages"][0]["content"]


def test_compare_flags_category_regression_even_when_accuracy_improves():
    baseline = lab.run_eval(CASES, predict_from(OVERFLAG))
    better = dict((c["id"], c["expected"]) for c in CASES)
    better["c5"] = "standard"
    candidate = lab.run_eval(CASES, predict_from(better))
    result = lab.compare(baseline, candidate)
    assert result["accuracy_delta"] == pytest.approx(1 / 6.0, abs=1e-6)
    assert result["fixes"] == ["c2", "c4"] and result["regressions"] == ["c5"]
    assert result["category_regressions"] == ["theft"]
    assert result["ship"] is False
    assert lab.compare(baseline, lab.run_eval(CASES, predict_from(dict((c["id"], c["expected"]) for c in CASES))))["ship"] is True


@pytest.mark.live
@pytest.mark.skipif(not live_enabled(), reason="set FDE_LIVE=1 to call the real API")
def test_live_judge():
    from labs.common.live import real_client

    grade = lab.judge_grader(real_client(), "Pass only if the output names a policy section.")
    assert grade("HO-3 section I", "This loss is covered under HO-3 section I.") == 1.0
