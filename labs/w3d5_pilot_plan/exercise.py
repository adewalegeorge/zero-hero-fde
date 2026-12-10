"""Lab w3d5: Delivery methodology and adoption. Replace every NotImplementedError."""

import re

CRITERIA = ("value", "feasibility", "data_access", "risk", "measurability")
# Risk counts inverted: a 5 (high risk) scores like a 1.
WEIGHTS = {"value": 0.30, "feasibility": 0.20, "data_access": 0.20,
           "measurability": 0.20, "risk": 0.10}
REQUIRED_SECTIONS = ("Use case", "Stakeholders", "Baseline", "Success measures",
                     "First slice", "Rollout waves", "Risks")
MAX_MEASURES = 3


def score_use_case(candidate):
    """Scores a candidate use case for a pilot.

    candidate is a dict: name (str); value, feasibility, data_access, risk, and
    measurability (ints 1-5, where risk 5 is the riskiest); exec_sponsor (bool,
    default False); human_review (bool, default True).

    - Raise ValueError when a criterion is missing or outside 1-5.
    - score = round(100 * sum(weight * points) / 5), where points is the
      criterion value, except risk, which uses 6 - risk.
    - Disqualifiers (each adds a reason): data_access == 1 ("no access to the
      data"), measurability == 1 ("no way to measure success"), no exec_sponsor
      ("no executive sponsor"), and risk == 5 without human_review
      ("high-risk decisions without human review").
    - recommendation: "reject" when disqualified; otherwise "pilot" for a score
      of 70 or more, "backlog" for 50-69, and "reject" below 50.

    Return {"name", "score", "disqualified", "reasons", "recommendation"}.
    """
    raise NotImplementedError("TODO: score_use_case")


def build_pilot_plan(use_case, baseline, measures, first_slice, population, risks):
    """Builds and validates a pilot plan. Raise ValueError on any rule below.

    - baseline: dict of metric name -> number, measured before you build. It
      must not be empty.
    - measures: 1 to MAX_MEASURES dicts with metric, target, and direction
      ("increase" or "decrease"). Each metric must be in baseline, and the
      target must improve on the baseline in that direction.
    - first_slice: dict with workflow (one string, not a list), team, and users
      (an int from 1 to max(25, population // 10)).
    - risks: a list of dicts, each with non-empty risk, owner, and mitigation.

    Return a dict with:
        use_case, baseline (a copy),
        success_measures: [{"metric", "baseline", "target", "direction",
                            "change_pct"}], where change_pct is
                            round(100 * (target - baseline) / baseline, 1),
                            or None when the baseline is 0,
        first_slice (a copy),
        rollout_waves: three dicts with wave (1-3), name, users, and gate:
            1 "pilot": first_slice users,
              gate "Baseline captured and success measures agreed"
            2 "expansion": max(first_slice users, round(population * 0.25)),
              gate "Wave 1 met every success measure"
            3 "general availability": population,
              gate "Wave 2 met every success measure"
        risks (a copy).
    """
    raise NotImplementedError("TODO: build_pilot_plan")


def lint_pilot_doc(markdown):
    """Returns a list of problems with a pilot plan document. [] means it's ready.

    Each problem starts with a prefix and a colon:
    - "section:" for each REQUIRED_SECTIONS entry with no "## " heading that
      starts with it (case-insensitive), and for each required section with no
      text before the next "## " heading.
    - "baseline:" when the Baseline section contains no digit.
    - "measures:" when the Success measures section has no bullets ("- " or
      "* "), has more than MAX_MEASURES bullets, or has a bullet with no digit.
    - "risks:" when the Risks section has no bullets, or a bullet doesn't
      contain the word "owner" (case-insensitive).
    - "placeholder:" when the document contains "TODO" or "TBD".
    An indented line right after a bullet continues that bullet, so a wrapped
    "Owner: ..." on the next line still counts.
    """
    raise NotImplementedError("TODO: lint_pilot_doc")
