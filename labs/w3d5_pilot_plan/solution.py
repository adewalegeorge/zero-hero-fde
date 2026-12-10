"""Lab w3d5: reference solution."""

import re

CRITERIA = ("value", "feasibility", "data_access", "risk", "measurability")
WEIGHTS = {"value": 0.30, "feasibility": 0.20, "data_access": 0.20,
           "measurability": 0.20, "risk": 0.10}
REQUIRED_SECTIONS = ("Use case", "Stakeholders", "Baseline", "Success measures",
                     "First slice", "Rollout waves", "Risks")
MAX_MEASURES = 3


def score_use_case(candidate):
    for key in CRITERIA:
        value = candidate.get(key)
        if not isinstance(value, int) or not 1 <= value <= 5:
            raise ValueError("%s must be an integer from 1 to 5" % key)
    points = dict((k, candidate[k]) for k in CRITERIA)
    points["risk"] = 6 - candidate["risk"]
    score = int(round(100 * sum(WEIGHTS[k] * points[k] for k in CRITERIA) / 5))
    # Disqualifiers override the score: a high average can hide a fatal gap.
    reasons = []
    if candidate["data_access"] == 1:
        reasons.append("no access to the data")
    if candidate["measurability"] == 1:
        reasons.append("no way to measure success")
    if not candidate.get("exec_sponsor", False):
        reasons.append("no executive sponsor")
    if candidate["risk"] == 5 and not candidate.get("human_review", True):
        reasons.append("high-risk decisions without human review")
    if reasons:
        recommendation = "reject"
    elif score >= 70:
        recommendation = "pilot"
    elif score >= 50:
        recommendation = "backlog"
    else:
        recommendation = "reject"
    return {"name": candidate.get("name", ""), "score": score, "disqualified": bool(reasons),
            "reasons": reasons, "recommendation": recommendation}


def _improves(direction, baseline, target):
    if direction == "increase":
        return target > baseline
    if direction == "decrease":
        return target < baseline
    raise ValueError("direction must be 'increase' or 'decrease'")


def build_pilot_plan(use_case, baseline, measures, first_slice, population, risks):
    if not baseline:
        raise ValueError("Capture the baseline before you build.")
    if not 1 <= len(measures) <= MAX_MEASURES:
        raise ValueError("Agree on 1 to %d success measures." % MAX_MEASURES)
    success = []
    for m in measures:
        metric = m["metric"]
        if metric not in baseline:
            raise ValueError("No baseline for %s: you can't prove a change." % metric)
        before, target = baseline[metric], m["target"]
        if not _improves(m["direction"], before, target):
            raise ValueError("Target for %s doesn't improve on the baseline." % metric)
        change = round(100.0 * (target - before) / before, 1) if before else None
        success.append({"metric": metric, "baseline": before, "target": target,
                        "direction": m["direction"], "change_pct": change})
    if not isinstance(first_slice.get("workflow"), str):
        raise ValueError("The first slice is one workflow.")
    users = first_slice.get("users", 0)
    if not 1 <= users <= max(25, population // 10):
        raise ValueError("Keep the first slice small enough to support closely.")
    for r in risks:
        if not (r.get("risk") and r.get("owner") and r.get("mitigation")):
            raise ValueError("Every risk needs an owner and a mitigation.")
    waves = [
        {"wave": 1, "name": "pilot", "users": users,
         "gate": "Baseline captured and success measures agreed"},
        {"wave": 2, "name": "expansion", "users": max(users, int(round(population * 0.25))),
         "gate": "Wave 1 met every success measure"},
        {"wave": 3, "name": "general availability", "users": population,
         "gate": "Wave 2 met every success measure"},
    ]
    return {"use_case": use_case, "baseline": dict(baseline), "success_measures": success,
            "first_slice": dict(first_slice), "rollout_waves": waves,
            "risks": [dict(r) for r in risks]}


def _sections(markdown):
    sections = {}
    current = None
    for line in markdown.splitlines():
        if line.startswith("## "):
            current = line[3:].strip()
            sections[current] = []
        elif current is not None:
            sections[current].append(line)
    return sections


def _find(sections, name):
    for heading, lines in sections.items():
        if heading.lower().startswith(name.lower()):
            return lines
    return None


def _bullets(lines):
    bullets = []
    for line in lines:
        stripped = line.strip()
        if stripped.startswith(("- ", "* ")):
            bullets.append(stripped)
        elif bullets and bullets[-1] and stripped and line[:1] in (" ", "\t"):
            # Wrapped text belongs to the bullet above it.
            bullets[-1] += " " + stripped
        elif not stripped and bullets:
            bullets.append(None)
    return [b for b in bullets if b]


def lint_pilot_doc(markdown):
    problems = []
    sections = _sections(markdown)
    found = {}
    for name in REQUIRED_SECTIONS:
        lines = _find(sections, name)
        if lines is None:
            problems.append("section: missing '## %s'" % name)
        elif not "\n".join(lines).strip():
            problems.append("section: '%s' is empty" % name)
        else:
            found[name] = lines
    if "Baseline" in found and not re.search(r"\d", "\n".join(found["Baseline"])):
        problems.append("baseline: include measured numbers")
    if "Success measures" in found:
        bullets = _bullets(found["Success measures"])
        if not bullets:
            problems.append("measures: list each measure as a bullet")
        if len(bullets) > MAX_MEASURES:
            problems.append("measures: keep to %d or fewer" % MAX_MEASURES)
        for b in bullets:
            if not re.search(r"\d", b):
                problems.append("measures: '%s' has no number" % b[:40])
    if "Risks" in found:
        bullets = _bullets(found["Risks"])
        if not bullets:
            problems.append("risks: list each risk as a bullet")
        for b in bullets:
            if "owner" not in b.lower():
                problems.append("risks: '%s' has no owner" % b[:40])
    if re.search(r"\b(TODO|TBD)\b", markdown):
        problems.append("placeholder: replace TODO and TBD")
    return problems
