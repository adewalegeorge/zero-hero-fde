import os

import pytest

from labs.common.loader import load_target

lab = load_target(__file__)

HERE = os.path.dirname(os.path.abspath(__file__))
# You write my_pilot_plan.md. The solution target lints the reference plan instead.
if os.environ.get("FDE_TARGET", "exercise") == "solution":
    PLAN_DOC = os.path.join(HERE, "reference_pilot_plan.md")
else:
    PLAN_DOC = os.path.join(HERE, "my_pilot_plan.md")

GOOD = {"name": "Billing bug fixes", "value": 4, "feasibility": 4, "data_access": 5,
        "risk": 2, "measurability": 4, "exec_sponsor": True}


def candidate(**changes):
    c = dict(GOOD)
    c.update(changes)
    return c


def test_score_use_case_weights():
    result = lab.score_use_case(GOOD)
    # 0.3*4 + 0.2*4 + 0.2*5 + 0.2*4 + 0.1*(6-2) = 4.2 -> 84
    assert result["score"] == 84
    assert result["recommendation"] == "pilot"
    assert result["disqualified"] is False and result["reasons"] == []


@pytest.mark.parametrize("changes,reason", [
    ({"data_access": 1}, "no access to the data"),
    ({"measurability": 1}, "no way to measure success"),
    ({"exec_sponsor": False}, "no executive sponsor"),
    ({"risk": 5, "human_review": False}, "high-risk decisions without human review"),
])
def test_disqualifiers_override_the_score(changes, reason):
    result = lab.score_use_case(candidate(**changes))
    assert result["disqualified"] is True
    assert reason in result["reasons"]
    assert result["recommendation"] == "reject"


def test_backlog_and_validation():
    middling = candidate(value=3, feasibility=3, data_access=3, measurability=3, risk=3)
    assert lab.score_use_case(middling)["recommendation"] == "backlog"
    assert lab.score_use_case(candidate(risk=5))["disqualified"] is False
    with pytest.raises(ValueError):
        lab.score_use_case(candidate(value=7))
    bad = dict(GOOD)
    del bad["feasibility"]
    with pytest.raises(ValueError):
        lab.score_use_case(bad)


BASELINE = {"cycle_time_days": 3.4, "tickets_per_engineer_week": 1.1, "tests_added_pct": 41}
MEASURES = [
    {"metric": "cycle_time_days", "target": 2.4, "direction": "decrease"},
    {"metric": "tests_added_pct", "target": 75, "direction": "increase"},
]
SLICE = {"workflow": "billing bug tickets", "team": "Billing", "users": 8}
RISKS = [{"risk": "Unreviewed fixes", "owner": "Tomas Ruiz", "mitigation": "Mandatory review"}]


def test_build_pilot_plan():
    plan = lab.build_pilot_plan("Billing fixes", BASELINE, MEASURES, SLICE, 300, RISKS)
    first = plan["success_measures"][0]
    assert first == {"metric": "cycle_time_days", "baseline": 3.4, "target": 2.4,
                     "direction": "decrease", "change_pct": -29.4}
    assert plan["success_measures"][1]["change_pct"] == 82.9
    assert [w["users"] for w in plan["rollout_waves"]] == [8, 75, 300]
    assert [w["name"] for w in plan["rollout_waves"]] == [
        "pilot", "expansion", "general availability"]
    assert all(w["gate"] for w in plan["rollout_waves"])
    assert plan["baseline"] == BASELINE and plan["baseline"] is not BASELINE


@pytest.mark.parametrize("kwargs", [
    {"baseline": {}},
    {"measures": [{"metric": "nps", "target": 50, "direction": "increase"}]},
    {"measures": [{"metric": "cycle_time_days", "target": 4.0, "direction": "decrease"}]},
    {"measures": MEASURES + [
        {"metric": "tickets_per_engineer_week", "target": 1.5, "direction": "increase"},
        {"metric": "tickets_per_engineer_week", "target": 1.6, "direction": "increase"}]},
    {"first_slice": {"workflow": ["bugs", "features"], "team": "Billing", "users": 8}},
    {"first_slice": {"workflow": "bugs", "team": "All", "users": 120}},
    {"risks": [{"risk": "Usage fades", "owner": "", "mitigation": "Office hours"}]},
])
def test_build_pilot_plan_rejects_weak_plans(kwargs):
    args = {"use_case": "Billing fixes", "baseline": BASELINE, "measures": MEASURES,
            "first_slice": SLICE, "population": 300, "risks": RISKS}
    args.update(kwargs)
    with pytest.raises(ValueError):
        lab.build_pilot_plan(**args)


def prefixes(problems):
    return set(p.split(":", 1)[0] for p in problems)


GOOD_DOC = """# Pilot
## Use case
Billing bug fixes.
## Stakeholders
Sponsor: Lena Fischer.
## Baseline
Cycle time 3.4 days.
## Success measures
- Cycle time from 3.4 to 2.4 days.
## First slice
8 Billing engineers.
## Rollout waves
Pilot, then 75, then 300.
## Risks
- Unreviewed fixes. Owner: Tomas Ruiz.
"""


def test_lint_accepts_a_complete_doc():
    assert lab.lint_pilot_doc(GOOD_DOC) == []


def test_lint_finds_each_problem():
    assert prefixes(lab.lint_pilot_doc(GOOD_DOC.replace("## Stakeholders\nSponsor: Lena Fischer.\n",
                                                        ""))) == {"section"}
    assert prefixes(lab.lint_pilot_doc(GOOD_DOC.replace("Cycle time 3.4 days.",
                                                        "Slow."))) == {"baseline"}
    assert prefixes(lab.lint_pilot_doc(GOOD_DOC.replace("- Cycle time from 3.4 to 2.4 days.",
                                                        "- Faster fixes."))) == {"measures"}
    assert prefixes(lab.lint_pilot_doc(GOOD_DOC.replace(" Owner: Tomas Ruiz.", ""))) == {"risks"}
    assert prefixes(lab.lint_pilot_doc(GOOD_DOC + "\nTBD: budget\n")) == {"placeholder"}
    assert "section" in prefixes(lab.lint_pilot_doc(GOOD_DOC.replace("8 Billing engineers.", "")))


def test_your_pilot_plan_passes_the_linter():
    with open(PLAN_DOC, encoding="utf-8") as handle:
        assert lab.lint_pilot_doc(handle.read()) == []
