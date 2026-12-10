"""Tests for the rules in fde.py: day locks, the schedule, the journal, and the local server.

They also check that fde.py and dashboard/logic.js agree, because the terminal
and the dashboard must lock the same days and show the same dates.

Run them with: python3 -m pytest tests
"""

import datetime
import http.client
import json
import os
import shutil
import subprocess
import threading

import pytest

import fde

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


# ---------------------------------------------------------------------------
# Day locks


def fake_days():
    """Three days: two with a lab and a quiz, then a review with only a quiz."""
    return {
        "w1d1": {"id": "w1d1", "day_number": 1, "hours": 6, "lab": {"id": "w1d1"}, "quiz": [{}, {}]},
        "w1d2": {"id": "w1d2", "day_number": 2, "hours": 6, "lab": {"id": "w1d2"}, "quiz": [{}, {}]},
        "w1d3": {"id": "w1d3", "day_number": 3, "hours": 6, "quiz": [{}]},
    }


def progress(**labs):
    return {"labs": labs}


def browser(quiz=None, done=None):
    return {"quiz": quiz or {}, "quizDone": done or {}}


PASSED = {"status": "passed", "passed": 4, "total": 4, "first_passed": "2026-12-14T10:00:00"}
ANSWERED = {"0": 1, "1": 0}


def reason(day_id, prog, brow):
    days = fake_days()
    return fde.lock_reason(days[day_id], days, prog, brow)


def test_day_one_is_always_open():
    assert reason("w1d1", progress(), browser()) is None


def test_next_day_locks_until_the_lab_passes_and_the_quiz_is_answered():
    text = reason("w1d2", progress(), browser())
    assert "Day 2 is locked" in text
    assert "pass its lab tests" in text and "answer every quiz question" in text
    assert reason("w1d2", progress(w1d1=PASSED), browser()) is not None
    assert reason("w1d2", progress(), browser({"w1d1": ANSWERED})) is not None
    assert reason("w1d2", progress(w1d1=PASSED), browser({"w1d1": ANSWERED})) is None


def test_the_reason_names_the_first_incomplete_day():
    text = reason("w1d3", progress(), browser())
    assert "opens when day 2 is complete" in text
    assert "Day 1 isn't complete yet" in text


def test_the_reason_reports_test_and_answer_counts():
    failing = {"status": "in_progress", "passed": 3, "total": 8}
    text = reason("w1d2", progress(w1d1=failing), browser({"w1d1": {"0": 1}}))
    assert "3 of 8 pass" in text and "1 of 2 answered" in text


def test_clearing_a_finished_quiz_keeps_later_days_open():
    cleared = browser(quiz={}, done={"w1d1": True})
    assert reason("w1d2", progress(w1d1=PASSED), cleared) is None


def test_a_lab_that_passed_once_keeps_later_days_open_after_it_breaks():
    broken = {"status": "in_progress", "passed": 2, "total": 4, "first_passed": "2026-12-14T10:00:00"}
    assert reason("w1d2", progress(w1d1=broken), browser({"w1d1": ANSWERED})) is None


def test_a_lab_that_never_passed_keeps_the_next_day_locked():
    never = {"status": "in_progress", "passed": 3, "total": 4}
    assert reason("w1d2", progress(w1d1=never), browser({"w1d1": ANSWERED})) is not None


def test_a_day_without_a_lab_needs_only_its_quiz():
    prog = progress(w1d1=PASSED, w1d2=PASSED)
    answers = {"w1d1": ANSWERED, "w1d2": ANSWERED}
    days = fake_days()
    days["w1d4"] = {"id": "w1d4", "day_number": 4, "quiz": []}
    assert fde.lock_reason(days["w1d4"], days, prog, browser(answers)) is not None
    answers["w1d3"] = {"0": 0}
    assert fde.lock_reason(days["w1d4"], days, prog, browser(answers)) is None


def test_missing_or_damaged_state_file_counts_as_no_answers(tmp_path, monkeypatch):
    monkeypatch.setattr(fde, "STATE_FILE", str(tmp_path / "state.json"))
    assert fde.load_browser_state() == {"quiz": {}, "quizDone": {}}
    (tmp_path / "state.json").write_text("not json")
    assert fde.load_browser_state() == {"quiz": {}, "quizDone": {}}
    (tmp_path / "state.json").write_text(json.dumps({"quiz": {"w1d1": ANSWERED}, "quizDone": {"w1d1": True}}))
    assert fde.load_browser_state() == {"quiz": {"w1d1": ANSWERED}, "quizDone": {"w1d1": True}}


# ---------------------------------------------------------------------------
# Schedule


def test_a_long_day_spans_two_sessions_and_short_days_share_one(monkeypatch):
    days = {
        "a": {"id": "a", "day_number": 1, "hours": 6},
        "b": {"id": "b", "day_number": 2, "hours": 1},
        "c": {"id": "c", "day_number": 3, "hours": 1},
    }
    monkeypatch.setattr(fde, "load_days", lambda: days)
    # Monday 14 December 2026, 4 hours a day, weekdays only.
    plan = {"start": "2026-12-14", "hours": 4, "study_days": [False, True, True, True, True, True, False]}
    s = fde.schedule(plan)
    monday, tuesday = datetime.date(2026, 12, 14), datetime.date(2026, 12, 15)
    assert s[1] == (monday, tuesday)
    assert s[2] == (tuesday, tuesday)
    assert s[3] == (tuesday, tuesday)


def test_the_schedule_skips_days_you_dont_study(monkeypatch):
    monkeypatch.setattr(fde, "load_days", lambda: {"a": {"id": "a", "day_number": 1, "hours": 2}})
    # Saturday start, weekdays only: the first session is Monday.
    plan = {"start": "2026-12-12", "hours": 4, "study_days": [False, True, True, True, True, True, False]}
    assert fde.schedule(plan)[1] == (datetime.date(2026, 12, 14),) * 2


@pytest.fixture
def mon_wed_fri(monkeypatch):
    """Days 1 to 3 on Monday 14, Wednesday 16, and Friday 18 December 2026."""
    monkeypatch.setattr(fde, "load_days", fake_days)
    plan = {"start": "2026-12-14", "hours": 6, "study_days": [False, True, False, True, False, True, False]}
    monkeypatch.setattr(fde, "load_plan", lambda: plan)


def on(day):
    return datetime.date(2026, 12, day)


def test_nothing_is_due_before_the_start_date(mon_wed_fri):
    at = fde.plan_today(on(10))
    assert at["on"] == [] and at["next"] == 1 and at["next_date"] == on(14)
    n, note = fde.day_to_show({}, on(10))
    assert n == 1 and "starts on Mon 14 Dec" in note


def test_a_study_day_shows_its_own_day(mon_wed_fri):
    assert fde.plan_today(on(16))["on"] == [2]
    assert fde.day_to_show({}, on(16)) == (2, None)


def test_a_day_off_points_to_the_next_session(mon_wed_fri):
    assert fde.plan_today(on(15))["on"] == []
    n, note = fde.day_to_show({}, on(15))
    assert n == 2 and "Wed 16 Dec" in note


def test_a_day_off_inside_a_long_day_has_no_session(monkeypatch):
    monkeypatch.setattr(fde, "load_days", lambda: {"a": {"id": "a", "day_number": 1, "hours": 12}})
    # Friday 18 and Monday 21 December 2026, 6 hours a day, weekdays only.
    plan = {"start": "2026-12-18", "hours": 6, "study_days": [False, True, True, True, True, True, False]}
    monkeypatch.setattr(fde, "load_plan", lambda: plan)
    assert fde.plan_today(on(18))["on"] == [1]
    saturday = fde.plan_today(on(19))
    assert saturday["on"] == [] and saturday["next"] == 1 and saturday["next_date"] == on(21)
    assert fde.plan_today(on(21))["on"] == [1]


def test_nothing_is_due_today_after_the_plan_ends(mon_wed_fri):
    at = fde.plan_today(on(21))
    assert at["on"] == [] and at["next"] is None


# ---------------------------------------------------------------------------
# fde.py and dashboard/logic.js agree


def parity_cases():
    days = fde.load_days()
    order = sorted(days.values(), key=lambda d: d["day_number"])
    plans = []
    for start in ("2026-12-14", "2027-03-25", "2027-10-29"):  # The last two cross clock changes.
        for hours in (1.5, 4, 6, 7, 24):
            for study in ([0, 1, 1, 1, 1, 1, 0], [1, 0, 1, 0, 1, 0, 1], [1] * 7):
                plans.append({"start": start, "hours": hours, "study_days": [bool(x) for x in study]})
    progresses = []
    for k in range(0, len(order) + 1, 3):
        labs, quiz, done = {}, {}, {}
        for i, d in enumerate(order[:k]):
            if d.get("lab"):
                # Alternate between passing now and having passed before.
                labs[d["lab"]["id"]] = ({"status": "passed", "passed": 1, "total": 1} if i % 2 else
                                        {"status": "in_progress", "passed": 0, "total": 1, "first_passed": "x"})
            answers = {str(j): 0 for j in range(len(d.get("quiz") or []))}
            if i % 3 == 2:
                done[d["id"]] = True  # Answered once, then cleared.
            else:
                quiz[d["id"]] = answers
        if k < len(order) and order[k].get("lab"):
            labs[order[k]["lab"]["id"]] = {"status": "in_progress", "passed": 1, "total": 3}
        progresses.append({"labs": labs, "quiz": quiz, "quizDone": done})
    return list(days.values()), plans, progresses


@pytest.mark.skipif(shutil.which("node") is None, reason="Node.js isn't installed")
def test_python_and_javascript_agree_on_schedules_and_locks(tmp_path):
    days, plans, progresses = parity_cases()
    case_file = tmp_path / "cases.json"
    case_file.write_text(json.dumps({"days": days, "plans": plans, "progress": progresses}))
    out = subprocess.run(["node", os.path.join(ROOT, "tests", "parity.js"), str(case_file)],
                         capture_output=True, text=True, check=True)
    js = json.loads(out.stdout)

    by_id = {d["id"]: d for d in days}
    for plan, js_schedule in zip(plans, js["schedules"]):
        py = {str(n): [a.isoformat(), b.isoformat()] for n, (a, b) in fde.schedule(plan).items()}
        assert py == js_schedule, plan

    # Each day's sessions add up to its hours, run from its start to its end,
    # and fall only on study days.
    hours = {d["day_number"]: float(d.get("hours", 6)) for d in days}
    for plan, js_schedule, js_sessions in zip(plans, js["schedules"], js["sessions"]):
        for n, parts in js_sessions.items():
            assert abs(sum(h for _, h in parts) - hours[int(n)]) < 1e-6, (plan, n)
            assert parts[0][0] == js_schedule[n][0] and parts[-1][0] == js_schedule[n][1], (plan, n)
            assert all(fde.study_day(plan, datetime.date.fromisoformat(d)) for d, _ in parts), (plan, n)

    for p, js_blockers in zip(progresses, js["blockers"]):
        brow = {"quiz": p["quiz"], "quizDone": p["quizDone"]}
        prog = {"labs": p["labs"]}
        for d in days:
            b = fde.first_blocker(d["day_number"], by_id, prog, brow)
            assert (b["day_number"] if b else None) == js_blockers[str(d["day_number"])], (d["id"], p)


# ---------------------------------------------------------------------------
# Journal


@pytest.fixture
def journal(tmp_path, monkeypatch):
    monkeypatch.setattr(fde, "PROGRESS_DIR", str(tmp_path))
    monkeypatch.setattr(fde, "PROGRESS_FILE", str(tmp_path / "progress.json"))
    monkeypatch.setattr(fde, "JOURNAL_FILE", str(tmp_path / "journal.md"))
    monkeypatch.setattr(fde, "load_plan", lambda: None)
    return tmp_path / "journal.md"


def test_journal_writes_each_date_heading_once(journal):
    fde.append_journal("First", datetime.datetime(2026, 12, 14, 9, 5))
    fde.append_journal("Second", datetime.datetime(2026, 12, 14, 17, 30))
    fde.append_journal("Next day", datetime.datetime(2026, 12, 15, 8, 0))
    assert journal.read_text() == (
        "# Learning journal\n\n## 2026-12-14\n\n- 09:05 First\n- 17:30 Second\n\n"
        "## 2026-12-15\n\n- 08:00 Next day\n")


def test_journal_entries_are_one_line(journal):
    fde.append_journal("  two\nlines  ", datetime.datetime(2026, 12, 14, 9, 0))
    assert journal.read_text().endswith("- 09:00 two lines\n")
    assert not fde.append_journal(" \n ")
    assert len(fde.journal_text("x" * 5000)) == fde.JOURNAL_MAX_CHARS


# ---------------------------------------------------------------------------
# Local server


@pytest.fixture
def server(tmp_path, monkeypatch):
    """Starts the dashboard server on a free port, writing to a temporary progress folder."""
    monkeypatch.setattr(fde, "PROGRESS_DIR", str(tmp_path))
    monkeypatch.setattr(fde, "PROGRESS_FILE", str(tmp_path / "progress.json"))
    monkeypatch.setattr(fde, "PLAN_FILE", str(tmp_path / "plan.json"))
    monkeypatch.setattr(fde, "STATE_FILE", str(tmp_path / "state.json"))
    monkeypatch.setattr(fde, "JOURNAL_FILE", str(tmp_path / "journal.md"))
    httpd, _ = fde.make_server(["0"])
    thread = threading.Thread(target=httpd.serve_forever, daemon=True)
    thread.start()
    yield httpd.server_address[1], tmp_path
    httpd.shutdown()
    httpd.server_close()


def request(port, method, path, body=None, headers=None):
    conn = http.client.HTTPConnection("127.0.0.1", port, timeout=5)
    sent = {"Host": "localhost:%d" % port}
    if body is not None:
        sent["Content-Type"] = "application/json"
    sent.update(headers or {})
    conn.request(method, path, body=json.dumps(body) if body is not None else None, headers=sent)
    status = conn.getresponse().status
    conn.close()
    return status


PLAN = {"name": "Test", "start": "2026-12-14", "deadline": "2027-01-17",
        "study_days": [False, True, True, True, True, True, False], "hours": 6, "weeks": 5}


def test_server_saves_a_valid_plan(server):
    port, folder = server
    assert request(port, "POST", "/api/plan", PLAN) == 204
    assert json.loads((folder / "plan.json").read_text())["name"] == "Test"


@pytest.mark.parametrize("change", [{"name": "  "}, {"study_days": [False] * 7}, {"start": "14/12/2026"}])
def test_server_rejects_an_invalid_plan(server, change):
    port, _ = server
    assert request(port, "POST", "/api/plan", dict(PLAN, **change)) == 400


def test_server_keeps_the_newer_copy_of_browser_progress(server):
    port, folder = server
    assert request(port, "POST", "/api/state", {"updated": 2000, "quiz": {"w1d1": {"0": 1}}}) == 204
    assert request(port, "POST", "/api/state", {"updated": 1000, "quiz": {}}) == 409
    assert json.loads((folder / "state.json").read_text())["updated"] == 2000
    assert request(port, "POST", "/api/state", {"updated": 3000, "quiz": {}}) == 204


def test_server_refuses_writes_from_other_sites(server):
    port, folder = server
    assert request(port, "POST", "/api/state", {"updated": 1}, {"Origin": "https://example.com"}) == 403
    assert request(port, "POST", "/api/state", {"updated": 1}, {"Origin": "http://localhost:%d" % port}) == 204
    assert not (folder / "plan.json").exists()


def test_server_refuses_writes_that_arent_json(server):
    port, _ = server
    # An HTML form on another site can only send form or text content types.
    assert request(port, "POST", "/api/state", {"updated": 1}, {"Content-Type": "text/plain"}) == 415


def test_server_refuses_requests_for_other_host_names(server):
    port, _ = server
    # A site whose DNS name points at 127.0.0.1 still sends its own name as Host.
    assert request(port, "GET", "/api/status", headers={"Host": "attacker.example:%d" % port}) == 403
    assert request(port, "GET", "/api/status") == 200
    assert request(port, "GET", "/api/status", headers={"Host": "127.0.0.1:%d" % port}) == 200



def test_server_adds_journal_entries(server):
    port, folder = server
    assert request(port, "POST", "/api/journal", {"text": "Learned about stop_reason"}) == 204
    assert "Learned about stop_reason" in (folder / "journal.md").read_text()
    assert request(port, "POST", "/api/journal", {"text": "   "}) == 400
    assert request(port, "POST", "/api/journal", {"text": 5}) == 400
    assert request(port, "POST", "/api/journal", ["text"]) == 400
    assert request(port, "POST", "/api/journal", {"text": "x"}, {"Origin": "https://attacker.example"}) == 403


def test_app_version_changes_when_a_dashboard_file_changes(tmp_path):
    (tmp_path / "dashboard").mkdir()
    (tmp_path / "curriculum").mkdir()
    css = tmp_path / "dashboard" / "app.css"
    css.write_text("a {}")
    before = fde.app_version(str(tmp_path))
    assert fde.app_version(str(tmp_path)) == before
    css.write_text("a { color: red; }")
    assert fde.app_version(str(tmp_path)) != before


def test_server_reports_the_app_version(server):
    port, _ = server
    conn = http.client.HTTPConnection("127.0.0.1", port, timeout=5)
    conn.request("GET", "/api/status", headers={"Host": "localhost:%d" % port})
    body = json.loads(conn.getresponse().read())
    conn.close()
    assert body["version"] == fde.app_version() and body["watching"] is False


# ---------------------------------------------------------------------------
# Hosted dashboard


@pytest.mark.skipif(shutil.which("node") is None, reason="Node.js isn't installed")
def test_the_cloudflare_worker_passes_its_tests():
    out = subprocess.run(["node", "--test", "--no-warnings", os.path.join(ROOT, "tests", "cloudflare.test.mjs")],
                         cwd=ROOT, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    text = out.stdout.decode("utf-8", "replace")
    if "node:sqlite" in text and "ERR_UNKNOWN_BUILTIN_MODULE" in text:
        pytest.skip("This Node.js version has no node:sqlite. Use Node.js 22.5 or later.")
    assert out.returncode == 0, text[-3000:]


@pytest.fixture
def site(tmp_path, monkeypatch):
    """A stand-in for the hosted dashboard that records what fde.py sends."""
    import http.server

    for name, file in (("PROGRESS_DIR", ""), ("PROGRESS_FILE", "progress.json"), ("PLAN_FILE", "plan.json"),
                       ("STATE_FILE", "state.json"), ("JOURNAL_FILE", "journal.md")):
        monkeypatch.setattr(fde, name, str(tmp_path / file) if file else str(tmp_path))
    hosted = {"files": {}, "posts": []}

    class Handler(http.server.BaseHTTPRequestHandler):
        def log_message(self, *a):
            pass

        def do_GET(self):
            body = hosted["files"].get(self.path)
            if body is None:
                self.send_error(404)
                return
            self.send_response(200)
            self.end_headers()
            self.wfile.write(body.encode("utf-8"))

        def do_POST(self):
            length = int(self.headers.get("Content-Length", 0))
            hosted["posts"].append((self.path, json.loads(self.rfile.read(length))))
            self.send_response(204)
            self.end_headers()

    httpd = http.server.HTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    monkeypatch.setenv("FDE_SITE", "http://localhost:%d" % httpd.server_address[1])
    yield hosted, tmp_path
    httpd.shutdown()
    httpd.server_close()


def test_sync_sends_lab_results_and_copies_hosted_progress(site):
    hosted, folder = site
    (folder / "progress.json").write_text(json.dumps({"start_date": None, "labs": {"w1d1": {"passed": 8}}, "history": []}))
    (folder / "state.json").write_text(json.dumps({"updated": 100}))
    hosted["files"] = {
        "/progress/state.json": json.dumps({"updated": 200, "steps": {"x": True}}),
        "/progress/plan.json": json.dumps(PLAN),
        "/progress/journal.md": "# Learning journal\n\n## 2026-12-14\n\n- 09:00 hosted\n",
    }
    assert fde.cmd_sync([]) == 0
    assert hosted["posts"][0][0] == "/api/progress"
    assert hosted["posts"][0][1]["labs"]["w1d1"]["passed"] == 8
    assert json.loads((folder / "state.json").read_text())["updated"] == 200
    assert json.loads((folder / "plan.json").read_text())["start"] == PLAN["start"]
    assert json.loads((folder / "progress.json").read_text())["start_date"] == PLAN["start"]
    assert "- 09:00 hosted" in (folder / "journal.md").read_text()


def test_sync_keeps_newer_local_progress_and_local_only_journal_entries(site):
    hosted, folder = site
    (folder / "state.json").write_text(json.dumps({"updated": 300}))
    (folder / "journal.md").write_text("# Learning journal\n\n## 2026-12-13\n\n- 08:00 only here\n")
    hosted["files"] = {
        "/progress/state.json": json.dumps({"updated": 200}),
        "/progress/journal.md": "# Learning journal\n\n## 2026-12-14\n\n- 09:00 hosted\n",
    }
    assert fde.cmd_sync([]) == 0
    assert json.loads((folder / "state.json").read_text())["updated"] == 300
    assert "only here" in (folder / "journal.md").read_text()
    assert "hosted" in (folder / "journal.hosted.md").read_text()


def test_log_adds_to_the_hosted_journal_when_a_site_is_set(site):
    hosted, folder = site
    assert fde.cmd_log(["Learned", "about", "tools"]) == 0
    path, body = hosted["posts"][0]
    assert path == "/api/journal" and body["text"] == "Learned about tools"
    assert body["date"] == datetime.date.today().isoformat()
    assert not (folder / "journal.md").exists()


def test_a_hosted_site_needs_a_service_token(monkeypatch):
    monkeypatch.setenv("FDE_SITE", "https://fde.example.workers.dev")
    monkeypatch.delenv("FDE_ACCESS_CLIENT_ID", raising=False)
    with pytest.raises(fde.SiteError):
        fde.site_config()
    monkeypatch.setenv("FDE_ACCESS_CLIENT_ID", "id")
    monkeypatch.setenv("FDE_ACCESS_CLIENT_SECRET", "secret")
    assert fde.site_config()[1]["CF-Access-Client-Id"] == "id"
