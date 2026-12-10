#!/usr/bin/env python3
"""Command-line tool for the FDE learning environment.

Usage:
    python3 fde.py                      Study mode: dashboard, test watcher, and today's plan in one command.
    python3 fde.py help                 Show this list.
    python3 fde.py start [YYYY-MM-DD]   Set your program start date (default: today).
    python3 fde.py today                Show today's story, goals, readings, and steps.
    python3 fde.py day <id>             Show any day, for example: python3 fde.py day w2d3
    python3 fde.py test <id>            Run one lab's tests and record the result.
    python3 fde.py status               Run every lab, record results, and compare with the calendar.
    python3 fde.py watch [id]           Rerun a lab's tests each time you save a file in it.
    python3 fde.py serve [port]         Serve the dashboard at http://localhost:8021.
    python3 fde.py verify               Check every reference solution and the dashboard's rules (environment self-test).
    python3 fde.py log "note"           Add a dated note to progress/journal.md (or your hosted journal).
    python3 fde.py sync                 Send lab results to your hosted dashboard and copy its progress here.

Standard library only. Python 3.9 or later.
"""

import datetime
import glob
import json
import os
import subprocess
import sys
import tempfile
import time
import xml.etree.ElementTree as ET

ROOT = os.path.dirname(os.path.abspath(__file__))
LABS_DIR = os.path.join(ROOT, "labs")
CURRICULUM_DIR = os.path.join(ROOT, "curriculum")
PROGRESS_DIR = os.path.join(ROOT, "progress")
PROGRESS_FILE = os.path.join(PROGRESS_DIR, "progress.json")
JOURNAL_FILE = os.path.join(PROGRESS_DIR, "journal.md")
PLAN_FILE = os.path.join(PROGRESS_DIR, "plan.json")
STATE_FILE = os.path.join(PROGRESS_DIR, "state.json")
STATE_MAX_BYTES = 5 * 1024 * 1024
JOURNAL_MAX_CHARS = 2000
TOTAL_DAYS = 21

USE_COLOR = sys.stdout.isatty() and os.environ.get("NO_COLOR") is None


def color(text, code):
    if not USE_COLOR:
        return text
    return "\033[%sm%s\033[0m" % (code, text)


def green(t):
    return color(t, "32")


def yellow(t):
    return color(t, "33")


def red(t):
    return color(t, "31")


def bold(t):
    return color(t, "1")


def dim(t):
    return color(t, "2")


# ---------------------------------------------------------------------------
# Data loading


def now_iso():
    return datetime.datetime.now().replace(microsecond=0).isoformat()


def load_progress():
    if os.path.exists(PROGRESS_FILE):
        with open(PROGRESS_FILE) as f:
            return json.load(f)
    return {"start_date": None, "labs": {}, "history": []}


def save_progress(progress):
    os.makedirs(PROGRESS_DIR, exist_ok=True)
    progress["updated"] = now_iso()
    progress["history"] = progress.get("history", [])[-1000:]
    tmp = PROGRESS_FILE + ".tmp"
    with open(tmp, "w") as f:
        json.dump(progress, f, indent=2)
    os.replace(tmp, PROGRESS_FILE)


def discover_labs():
    """Returns {lab_id: folder_path} for every lab folder, sorted by program day."""
    labs = {}
    for path in glob.glob(os.path.join(LABS_DIR, "w*d*_*")):
        if os.path.isdir(path) and os.path.exists(os.path.join(path, "test_lab.py")):
            lab_id = os.path.basename(path).split("_", 1)[0]
            labs[lab_id] = path
    return dict(sorted(labs.items(), key=lambda kv: day_number(kv[0])))


def day_number(day_id):
    """Converts w2d3 to program day 10."""
    try:
        week, day = day_id[1:].split("d")
        return (int(week) - 1) * 7 + int(day)
    except ValueError:
        return 999


def load_days():
    """Returns {day_id: day_dict} from every week file that exists."""
    days = {}
    for n in (1, 2, 3):
        path = os.path.join(CURRICULUM_DIR, "week%d.json" % n)
        if not os.path.exists(path):
            continue
        try:
            with open(path) as f:
                week = json.load(f)
        except ValueError as exc:
            print(red("Can't read %s: %s" % (path, exc)))
            continue
        for d in week.get("days", []):
            days[d["id"]] = d
    return days


def load_plan():
    """Returns the study plan saved by the dashboard's setup screen, or None."""
    try:
        with open(PLAN_FILE) as f:
            plan = json.load(f)
        datetime.date.fromisoformat(plan["start"])
        if any(plan["study_days"]) and float(plan["hours"]) > 0:
            return plan
    except (OSError, ValueError, KeyError, TypeError):
        pass
    return None


def schedule(plan):
    """Maps each program day number to its (start, end) calendar dates.

    Program days run in order. Each one takes its planned hours out of your study
    sessions, so a long day can span two sessions and short days can share one.
    The dashboard runs the same allocation in dashboard/logic.js.
    """
    hours = float(plan["hours"])
    studies = lambda d: study_day(plan, d)
    cur = datetime.date.fromisoformat(plan["start"])
    while not studies(cur):
        cur += datetime.timedelta(days=1)
    left, out = hours, {}
    for day in sorted(load_days().values(), key=lambda d: d["day_number"]):
        need, first = float(day.get("hours", 6)), None
        while need > 1e-9:
            if left <= 1e-9:
                cur += datetime.timedelta(days=1)
                while not studies(cur):
                    cur += datetime.timedelta(days=1)
                left = hours
            first = first or cur
            take = min(need, left)
            need -= take
            left -= take
        out[day["day_number"]] = (first, cur)
    return out


def program_day(progress, today=None):
    """Returns the program day you're on. Days with a lower number are due."""
    today = today or datetime.date.today()
    plan = load_plan()
    if plan:
        return 1 + sum(1 for _, end in schedule(plan).values() if end < today)
    start = progress.get("start_date")
    if not start:
        return None
    return (today - datetime.date.fromisoformat(start)).days + 1


def study_day(plan, date):
    """Whether date is one of the plan's study days. The plan uses JavaScript
    weekday numbers: 0 is Sunday."""
    return bool(plan["study_days"][(date.weekday() + 1) % 7])


def plan_today(today=None):
    """Returns where today falls in your saved plan, or None without a plan:
    {"start": first session, "on": day numbers with a session today,
    "next": the first day that ends after today, or None, and "next_date": its
    next session}. "on" is empty before the start
    date, on days off, and after the plan ends."""
    plan = load_plan()
    if not plan:
        return None
    today = today or datetime.date.today()
    sched = schedule(plan)
    nums = sorted(sched)
    # A day that started before today and continues after it is still next.
    nxt = next((n for n in nums if sched[n][1] > today), None)
    next_date = None
    if nxt:
        next_date = today + datetime.timedelta(days=1)
        while next_date < sched[nxt][0] or not study_day(plan, next_date):
            next_date += datetime.timedelta(days=1)
    return {
        "start": sched[nums[0]][0],
        # A day that spans a weekend isn't due on the days you don't study.
        "on": [n for n in nums if sched[n][0] <= today <= sched[n][1]] if study_day(plan, today) else [],
        "next": nxt,
        "next_date": next_date,
    }


def day_to_show(progress, today=None):
    """Returns the day number to show as today's work, and a note when no
    session falls today: before your start date, show day 1; on a day off,
    show the next session's day."""
    n = max(1, min(program_day(progress, today) or 1, TOTAL_DAYS))
    at = plan_today(today)
    if not at:
        return n, None
    if at["on"]:
        return at["on"][0], None
    if not at["next"]:
        return n, None
    when = at["next_date"].strftime("%a %d %b")
    if at["next"] == 1:
        return 1, "Your plan starts on %s. Here's day 1 so you can get ready." % when
    return at["next"], "No session today. Your next session is on %s, for day %d." % (when, at["next"])


def load_browser_state():
    """Returns the quiz parts of the dashboard's saved state: current answers,
    {day_id: {question_index: answer}}, and the days whose quiz was ever fully
    answered, {day_id: True}."""
    try:
        with open(STATE_FILE) as f:
            state = json.load(f)
        quiz, done = state.get("quiz"), state.get("quizDone")
    except (OSError, ValueError, AttributeError):
        quiz, done = {}, {}
    return {"quiz": quiz if isinstance(quiz, dict) else {},
            "quizDone": done if isinstance(done, dict) else {}}


# ---------------------------------------------------------------------------
# Progression
#
# A day qualifies once its lab has ever passed (if it has a lab) and its quiz
# has ever been fully answered, so retrying a quiz or breaking a passing lab
# doesn't lock later days again. Day N opens when every day before it
# qualifies. dashboard/logic.js has the same rule, and tests/test_fde.py checks
# that the two agree.


def day_gaps(day, progress, browser):
    """Returns what's left before a day qualifies, as dicts. Empty means it qualifies."""
    gaps = []
    lab = day.get("lab")
    if lab:
        entry = progress["labs"].get(lab["id"], {})
        if not (entry.get("status") == "passed" or entry.get("first_passed")):
            gaps.append({"kind": "lab", "passed": entry.get("passed", 0), "total": entry.get("total", 0)})
    total = len(day.get("quiz") or [])
    answered = len(browser["quiz"].get(day["id"]) or {})
    if answered < total and not browser["quizDone"].get(day["id"]):
        gaps.append({"kind": "quiz", "answered": answered, "total": total})
    return gaps


def gap_text(gap):
    if gap["kind"] == "lab":
        return "pass its lab tests" + (" (%d of %d pass)" % (gap["passed"], gap["total"]) if gap["total"] else "")
    return "answer every quiz question in the dashboard (%d of %d answered)" % (gap["answered"], gap["total"])


def first_blocker(n, days, progress, browser):
    """Returns the first day before day n that doesn't qualify, or None if day n is open."""
    for earlier in sorted(days.values(), key=lambda d: d["day_number"]):
        if earlier["day_number"] >= n:
            break
        if day_gaps(earlier, progress, browser):
            return earlier
    return None


def lock_reason(day, days=None, progress=None, browser=None):
    """Returns why a day is locked, or None if it's open."""
    days = days if days is not None else load_days()
    progress = progress if progress is not None else load_progress()
    browser = browser if browser is not None else load_browser_state()
    n = day["day_number"]
    blocker = first_blocker(n, days, progress, browser)
    if blocker is None:
        return None
    text = "Day %d is locked. It opens when day %d is complete." % (n, n - 1)
    if blocker["day_number"] != n - 1:
        text += " Day %d isn't complete yet." % blocker["day_number"]
    gaps = day_gaps(blocker, progress, browser)
    return text + " To finish day %d, %s." % (blocker["day_number"], " and ".join(gap_text(g) for g in gaps))


def next_day_note(lab_id, progress):
    """After a lab passes, says whether the next day is open or what's still missing."""
    days = load_days()
    day = days.get(lab_id)
    if not day:
        return None
    following = next((d for d in days.values() if d["day_number"] == day["day_number"] + 1), None)
    if not following:
        return None
    reason = lock_reason(following, days, progress)
    if reason is None:
        return green("Day %d is open." % following["day_number"])
    if lock_reason(day, days, progress) is None:
        return yellow("Answer the day %d quiz in the dashboard to open day %d." % (day["day_number"], following["day_number"]))
    return None


# ---------------------------------------------------------------------------
# Running tests


def run_lab(lab_id, path, verbose=False, target=None):
    """Runs one lab's tests and returns a result dict."""
    env = dict(os.environ)
    # Progress always measures your exercise.py unless a caller asks otherwise.
    env["FDE_TARGET"] = target or "exercise"
    fd, xml_path = tempfile.mkstemp(suffix=".xml")
    os.close(fd)
    cmd = [sys.executable, "-m", "pytest", path, "--junitxml", xml_path, "-p", "no:cacheprovider"]
    cmd += ["-v"] if verbose else ["-q", "--no-header", "--tb=line"]
    started = time.time()
    proc = subprocess.run(cmd, cwd=ROOT, env=env,
                          stdout=None if verbose else subprocess.PIPE,
                          stderr=None if verbose else subprocess.STDOUT)
    result = {"passed": 0, "failed": 0, "skipped": 0, "total": 0,
              "seconds": round(time.time() - started, 2), "failures": []}
    try:
        tree = ET.parse(xml_path)
        for case in tree.iter("testcase"):
            name = case.get("name")
            if case.find("skipped") is not None:
                result["skipped"] += 1
                continue
            problem = case.find("failure")
            if problem is None:
                problem = case.find("error")
            if problem is not None:
                result["failed"] += 1
                message = (problem.get("message") or "").strip().splitlines()
                result["failures"].append({"test": name, "message": message[0][:200] if message else ""})
            else:
                result["passed"] += 1
    except (ET.ParseError, OSError):
        # Pytest couldn't even collect (for example, a syntax error in exercise.py).
        out = proc.stdout.decode("utf-8", "replace") if proc.stdout else ""
        result["failures"].append({"test": "collection", "message": out.strip().splitlines()[-1][:200] if out.strip() else "collection error"})
        result["failed"] = 1
    finally:
        if os.path.exists(xml_path):
            os.remove(xml_path)
    result["total"] = result["passed"] + result["failed"]
    if result["total"] and result["passed"] == result["total"]:
        result["status"] = "passed"
    elif result["passed"] > 0:
        result["status"] = "in_progress"
    else:
        result["status"] = "not_started"
    return result


def record(progress, lab_id, result):
    entry = progress["labs"].get(lab_id, {"runs": 0})
    entry.update({k: result[k] for k in ("passed", "failed", "skipped", "total", "status")})
    entry["failures"] = result["failures"][:10]
    entry["runs"] = entry.get("runs", 0) + 1
    entry["last_run"] = now_iso()
    if result["status"] == "passed" and not entry.get("first_passed"):
        entry["first_passed"] = entry["last_run"]
    progress["labs"][lab_id] = entry
    progress.setdefault("history", []).append(
        {"ts": entry["last_run"], "lab": lab_id, "passed": result["passed"], "total": result["total"]})


def status_label(status):
    return {"passed": green("PASSED"), "in_progress": yellow("IN PROGRESS"),
            "not_started": dim("NOT STARTED")}.get(status, status)


def bar(passed, total, width=20):
    if not total:
        return " " * width
    filled = int(round(width * passed / float(total)))
    return "#" * filled + "-" * (width - filled)


# ---------------------------------------------------------------------------
# Commands


def cmd_start(args):
    progress = load_progress()
    date = args[0] if args else datetime.date.today().isoformat()
    datetime.date.fromisoformat(date)  # Validates the format.
    progress["start_date"] = date
    save_progress(progress)
    end = datetime.date.fromisoformat(date) + datetime.timedelta(days=TOTAL_DAYS - 1)
    print("Program start date set to %s. Day 21 is %s." % (bold(date), bold(end.isoformat())))
    print("Next: run %s to see today's plan." % bold("python3 fde.py today"))


def print_day(day, progress):
    print()
    print(bold("%s  Day %s: %s" % (day["id"].upper(), day.get("day_number", "?"), day["title"])))
    reason = lock_reason(day, progress=progress)
    if reason:
        print(yellow(reason))
    print(dim("%s · about %s hours · exam tasks: %s" % (
        day.get("type", "lab"), day.get("hours", "?"), ", ".join(day.get("exam_tasks", [])) or "none")))
    story = day.get("story") or {}
    if story:
        print("\n" + bold("Story"))
        print("  Customer: " + story.get("customer", ""))
        print("  " + story.get("situation", ""))
        print("  " + bold("Ask: ") + story.get("ask", ""))
    if day.get("goals"):
        print("\n" + bold("Goals"))
        for g in day["goals"]:
            print("  - " + g)
    if day.get("learn"):
        print("\n" + bold("Learn (in this order)"))
        for i, ref in enumerate(day["learn"], 1):
            print("  %d. %s [%s, %s min]" % (i, ref["title"], ref.get("source", ""), ref.get("minutes", "?")))
            print("     " + dim(ref["url"]))
    if day.get("steps"):
        print("\n" + bold("Steps"))
        for i, s in enumerate(day["steps"], 1):
            print("  %d. %s" % (i, s))
    lab = day.get("lab")
    if lab:
        entry = progress["labs"].get(lab["id"], {})
        state = status_label(entry.get("status", "not_started"))
        print("\n" + bold("Lab") + "  %s  %s" % (lab["path"], state))
        print("  " + lab.get("summary", ""))
        print("  Run: " + bold(lab["command"]))
    if day.get("deliverable"):
        print("\n" + bold("Deliverable: ") + day["deliverable"])
    print("\n" + dim("Quiz, solution walkthrough, and progress: python3 fde.py serve"))


def cmd_today(args):
    progress = load_progress()
    n = program_day(progress)
    if n is None:
        print("No start date yet. Run: python3 fde.py start")
        return 1
    n, note = day_to_show(progress)
    if note:
        print(yellow(note))
    days = load_days()
    match = [d for d in days.values() if d.get("day_number") == n]
    if not match:
        print("Day %d has no curriculum entry yet." % n)
        return 1
    print_day(match[0], progress)
    return 0


def cmd_day(args):
    if not args:
        print("Usage: python3 fde.py day <id>   (for example: w1d3)")
        return 2
    days = load_days()
    day = days.get(args[0].lower())
    if not day:
        print("Unknown day: %s. Known days: %s" % (args[0], ", ".join(sorted(days, key=day_number))))
        return 2
    print_day(day, load_progress())
    return 0


def resolve_lab(lab_id):
    labs = discover_labs()
    lab_id = lab_id.lower()
    if lab_id not in labs:
        print("Unknown lab: %s. Labs: %s" % (lab_id, ", ".join(labs)))
        return None, None
    return lab_id, labs[lab_id]


def cmd_test(args):
    if not args:
        print("Usage: python3 fde.py test <id>   (for example: w1d1)")
        return 2
    lab_id, path = resolve_lab(args[0])
    if not lab_id:
        return 2
    print_lock(lab_id)
    result = run_lab(lab_id, path, verbose=True)
    progress = load_progress()
    record(progress, lab_id, result)
    save_progress(progress)
    print()
    print("%s  %d/%d tests passing  %s" % (bold(lab_id), result["passed"], result["total"],
                                           status_label(result["status"])))
    if result["status"] == "passed":
        print(green("Lab complete. Read SOLUTION.md in the lab folder to compare approaches."))
        note = next_day_note(lab_id, progress)
        if note:
            print(note)
    return 0 if result["status"] == "passed" else 1


def print_lock(lab_id):
    """Prints why a lab's day is locked. You can still run its tests."""
    day = load_days().get(lab_id)
    reason = day and lock_reason(day)
    if reason:
        print(yellow(reason))
        print(dim("You can still run the tests. The dashboard opens the day once the earlier days are complete."))
    return reason


def cmd_status(args):
    progress = load_progress()
    labs = discover_labs()
    days = load_days()
    print(bold("Running %d labs..." % len(labs)))
    for lab_id, path in labs.items():
        result = run_lab(lab_id, path)
        record(progress, lab_id, result)
    save_progress(progress)

    print()
    print(bold("%-6s %-4s %-38s %-22s %s" % ("Lab", "Day", "Title", "Tests", "Status")))
    passed_labs = 0
    for lab_id in labs:
        entry = progress["labs"][lab_id]
        title = days.get(lab_id, {}).get("title", os.path.basename(labs[lab_id]).split("_", 1)[1])
        if entry["status"] == "passed":
            passed_labs += 1
        print("%-6s %-4d %-38s [%s] %2d/%-2d %s" % (
            lab_id, day_number(lab_id), title[:38], bar(entry["passed"], entry["total"], 12),
            entry["passed"], entry["total"], status_label(entry["status"])))

    print()
    print("Labs complete: %s of %d" % (bold(str(passed_labs)), len(labs)))
    n = program_day(progress)
    if n is None:
        print(yellow("No start date set, so there's no schedule to compare with. Run: python3 fde.py start"))
        return 0
    at = plan_today()
    if n < 1 or (at and datetime.date.today() < at["start"]):
        start = at["start"] if at else datetime.date.fromisoformat(progress["start_date"])
        print("Your plan starts on %s with day 1. Run: python3 fde.py today" % start.strftime("%a %d %b %Y"))
        return 0
    shown = min(n, TOTAL_DAYS)
    started = at["start"].isoformat() if at else progress["start_date"]
    due = [l for l in labs if day_number(l) < n]
    done_due = [l for l in due if progress["labs"][l]["status"] == "passed"]
    behind = [l for l in due if progress["labs"][l]["status"] != "passed"]
    ahead = [l for l in labs if day_number(l) >= n and progress["labs"][l]["status"] == "passed"]
    print("Program day %s of %d (started %s)." % (bold(str(shown)), TOTAL_DAYS, started))
    if behind:
        print(red("Behind schedule: %d lab(s) were due before today: %s" % (len(behind), ", ".join(behind))))
        print("Catch-up tip: do the oldest lab first. Each one builds on the last.")
    else:
        print(green("On track: %d of %d labs due before today are complete." % (len(done_due), len(due))))
    if ahead:
        print(green("Ahead of schedule on: %s" % ", ".join(ahead)))
    by_number = {d.get("day_number"): d for d in days.values()}
    if at and not at["on"]:
        if at["next"] and at["next"] in by_number:
            d = by_number[at["next"]]
            print("No session today. Next session %s: %s (%s)." % (
                at["next_date"].strftime("%a %d %b"), bold(d["title"]), d["id"]))
        return 0
    for num in (at["on"] if at else [shown]):
        if num in by_number:
            print("Today: %s (%s). Run: python3 fde.py today" % (bold(by_number[num]["title"]), by_number[num]["id"]))
    return 0


def snapshot(path):
    stamps = {}
    for dirpath, dirnames, filenames in os.walk(path):
        dirnames[:] = [d for d in dirnames if d not in ("__pycache__", ".pytest_cache")]
        for name in filenames:
            if name.endswith((".py", ".md", ".json", ".txt")):
                full = os.path.join(dirpath, name)
                try:
                    stamps[full] = os.path.getmtime(full)
                except OSError:
                    pass
    return stamps


def cmd_watch(args):
    labs = discover_labs()
    if args:
        lab_id, path = resolve_lab(args[0])
        if not lab_id:
            return 2
        watched = {lab_id: path}
    else:
        watched = labs
    print(bold("Watching %d lab(s). Save a file to rerun its tests. Press Ctrl+C to stop." % len(watched)))
    stamps = dict((lab_id, snapshot(path)) for lab_id, path in watched.items())

    def run_and_show(lab_id, path):
        result = run_lab(lab_id, path)
        progress = load_progress()
        record(progress, lab_id, result)
        save_progress(progress)
        stamp = datetime.datetime.now().strftime("%H:%M:%S")
        print("[%s] %s  [%s] %d/%d  %s" % (stamp, bold(lab_id), bar(result["passed"], result["total"]),
                                            result["passed"], result["total"], status_label(result["status"])))
        for failure in result["failures"][:3]:
            print("         " + red("x ") + failure["test"] + dim("  " + failure["message"]))
        if result["status"] == "passed":
            print("         " + green("All tests pass. Open SOLUTION.md to compare approaches."))
        day = load_days().get(lab_id)
        reason = day and lock_reason(day, progress=progress)
        if reason:
            print("         " + yellow(reason))
        elif result["status"] == "passed":
            note = next_day_note(lab_id, progress)
            if note:
                print("         " + note)

    if args:
        print_lock(list(watched)[0])
        run_and_show(*list(watched.items())[0])
    try:
        while True:
            time.sleep(1)
            for lab_id, path in watched.items():
                current = snapshot(path)
                if current != stamps[lab_id]:
                    stamps[lab_id] = current
                    run_and_show(lab_id, path)
    except KeyboardInterrupt:
        print("\nStopped watching.")
    return 0


LOCAL_HOSTS = ("localhost", "127.0.0.1", "::1")


def is_local(value, port, url=False):
    """True if a Host header (or, with url=True, an Origin URL) names this machine on port.

    The server only answers requests addressed to localhost, which stops a web
    page from reaching it through a DNS name that points at 127.0.0.1.
    """
    from urllib.parse import urlsplit
    try:
        parts = urlsplit(value if url else "//" + value)
        if parts.hostname not in LOCAL_HOSTS:
            return False
        if url:
            # An Origin with no port means the default, port 80.
            return (parts.port or 80) == port
        return parts.port in (port, None)
    except ValueError:
        return False


def app_version(root=None):
    """Returns a short fingerprint of the dashboard and curriculum files. It
    changes when any of them changes, for example after git pull, so an open
    dashboard can tell that it's out of date."""
    import hashlib

    root = root or ROOT
    digest = hashlib.sha1()
    for pattern in ("dashboard/*.*", "dashboard/ui/*.*", "curriculum/*.json"):
        for path in sorted(glob.glob(os.path.join(root, pattern))):
            try:
                st = os.stat(path)
            except OSError:
                continue
            digest.update(("%s %d %d\n" % (os.path.relpath(path, root), st.st_mtime_ns, st.st_size)).encode("utf-8"))
    return digest.hexdigest()[:12]


def make_server(args, watching=False):
    """Returns (httpd, url) on the first free port, or (None, None).

    watching says whether this process also reruns tests on save, so the
    dashboard can tell you whether saving a lab file updates your results.
    """
    import http.server
    import socketserver

    numbers = [a for a in args if a.isdigit()]
    port = int(numbers[0]) if numbers else 8021

    class Handler(http.server.SimpleHTTPRequestHandler):
        def __init__(self, *a, **kw):
            http.server.SimpleHTTPRequestHandler.__init__(self, *a, directory=ROOT, **kw)

        def end_headers(self):
            # The dashboard polls progress.json, so the browser must not cache it.
            self.send_header("Cache-Control", "no-store")
            http.server.SimpleHTTPRequestHandler.end_headers(self)

        def log_message(self, *a):
            pass

        def refuse_foreign_host(self):
            if is_local(self.headers.get("Host", ""), self.server.server_address[1]):
                return False
            self.send_error(403, "Use http://localhost to open the dashboard")
            return True

        def refuse_foreign_write(self):
            """Refuses a write that a browser page from another site could have sent.

            Another site can submit a form here, but a form can't send JSON, and
            a script can't send JSON across sites without the server's consent,
            which this server never gives. Browsers also name the sending page
            in Origin, which must be this dashboard.
            """
            if self.refuse_foreign_host():
                return True
            origin = self.headers.get("Origin")
            if origin is not None and not is_local(origin, self.server.server_address[1], url=True):
                self.send_error(403, "Writes are accepted only from the dashboard")
                return True
            if self.headers.get_content_type() != "application/json":
                self.send_error(415, "Send JSON")
                return True
            return False

        def do_HEAD(self):
            if not self.refuse_foreign_host():
                http.server.SimpleHTTPRequestHandler.do_HEAD(self)

        def do_GET(self):
            if self.refuse_foreign_host():
                return
            if self.path != "/api/status":
                http.server.SimpleHTTPRequestHandler.do_GET(self)
                return
            body = json.dumps({"watching": watching, "version": app_version()}).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def do_POST(self):
            # The dashboard writes three files: your study plan, your browser
            # progress, and your journal.
            if self.refuse_foreign_write():
                return
            if self.path == "/api/plan":
                self.save_plan()
            elif self.path == "/api/state":
                self.save_state()
            elif self.path == "/api/journal":
                self.add_journal()
            else:
                self.send_error(404)

        def save_state(self):
            length = int(self.headers.get("Content-Length", 0))
            if length > STATE_MAX_BYTES:
                self.send_error(413, "State too large")
                return
            try:
                body = json.loads(self.rfile.read(length))
                if not isinstance(body, dict):
                    raise ValueError("state")
            except ValueError:
                self.send_error(400, "Invalid state")
                return
            # Refuses a copy older than the saved one, so a stale browser can't overwrite newer work.
            try:
                with open(STATE_FILE) as f:
                    saved = json.load(f).get("updated") or 0
            except (OSError, ValueError, AttributeError):
                saved = 0
            try:
                incoming = float(body.get("updated") or 0)
            except (TypeError, ValueError):
                incoming = 0
            if incoming < float(saved):
                self.send_error(409, "A newer copy is already saved")
                return
            os.makedirs(PROGRESS_DIR, exist_ok=True)
            tmp = STATE_FILE + ".tmp"
            with open(tmp, "w") as f:
                json.dump(body, f, indent=2)
            os.replace(tmp, STATE_FILE)
            self.send_response(204)
            self.end_headers()

        def add_journal(self):
            length = int(self.headers.get("Content-Length", 0))
            if length > 4 * JOURNAL_MAX_CHARS + 100:
                self.send_error(413, "Entry too long")
                return
            try:
                text = json.loads(self.rfile.read(length)).get("text")
                if not isinstance(text, str) or not append_journal(text):
                    raise ValueError("text")
            except (ValueError, AttributeError):
                self.send_error(400, "Write something first")
                return
            self.send_response(204)
            self.end_headers()

        def save_plan(self):
            try:
                body = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))))
                plan = {
                    "name": str(body.get("name", ""))[:80],
                    "start": datetime.date.fromisoformat(body["start"]).isoformat(),
                    "deadline": datetime.date.fromisoformat(body["deadline"]).isoformat(),
                    "study_days": [bool(x) for x in body["study_days"]][:7],
                    "hours": max(0.5, min(16.0, float(body["hours"]))),
                    "weeks": int(body.get("weeks", 3)),
                    "time": str(body.get("time", ""))[:20],
                }
                if len(plan["study_days"]) != 7 or not any(plan["study_days"]):
                    raise ValueError("study_days")
                if not plan["name"].strip():
                    raise ValueError("name")
            except (ValueError, KeyError, TypeError):
                self.send_error(400, "Invalid plan")
                return
            os.makedirs(PROGRESS_DIR, exist_ok=True)
            with open(PLAN_FILE, "w") as f:
                json.dump(plan, f, indent=2)
            progress = load_progress()
            progress["start_date"] = plan["start"]
            save_progress(progress)
            self.send_response(204)
            self.end_headers()

    socketserver.TCPServer.allow_reuse_address = True
    for candidate in range(port, port + 20):
        try:
            httpd = socketserver.TCPServer(("127.0.0.1", candidate), Handler)
            return httpd, "http://localhost:%d/dashboard/" % candidate
        except OSError:
            print(dim("Port %d is in use; trying %d." % (candidate, candidate + 1)))
    print(red("No free port found. Pass one: python3 fde.py serve 9000"))
    return None, None


def open_browser(url, args):
    import threading
    import webbrowser

    if "--no-open" not in args:
        threading.Timer(0.5, lambda: webbrowser.open(url)).start()


def cmd_serve(args):
    httpd, url = make_server(args)
    if httpd is None:
        return 1
    with httpd:
        print("Dashboard: %s" % bold(url))
        print("Tip: run 'python3 fde.py' instead to get the dashboard and the test watcher together.")
        print("Press Ctrl+C to stop.")
        open_browser(url, args)
        try:
            httpd.serve_forever()
        except KeyboardInterrupt:
            print("\nStopped.")
    return 0


def cmd_study(args):
    import threading

    progress = load_progress()
    n, note = day_to_show(progress)
    day = next((d for d in load_days().values() if d.get("day_number") == n), None)

    httpd, url = make_server(args, watching=True)
    if httpd is None:
        return 1
    threading.Thread(target=httpd.serve_forever, daemon=True).start()

    print()
    print(bold("Day %d of %d" % (n, TOTAL_DAYS)) + ("  " + day["title"] if day else ""))
    if note:
        print(yellow(note))
    reason = day and lock_reason(day, progress=progress)
    if reason:
        print(yellow(reason))
    lab = (day or {}).get("lab") or {}
    if lab.get("path"):
        print("Lab:        %s" % bold(os.path.join(lab["path"], "exercise.py")))
    print("Dashboard:  %s" % bold(url))
    print("Full plan:  python3 fde.py today")
    if not load_plan():
        print(yellow("New here? The dashboard opens on a short setup screen that builds your schedule."))
    print(dim("Your progress saves automatically: test results to progress/progress.json, "
              "and checklists and quiz answers to progress/state.json."))
    print()
    open_browser(url, args)
    try:
        return cmd_watch([])
    finally:
        httpd.shutdown()
        httpd.server_close()


def cmd_verify(args):
    labs = discover_labs()
    ok = True
    print(bold("Checking reference solutions and exercise stubs for %d labs..." % len(labs)))
    for lab_id, path in labs.items():
        sol = run_lab(lab_id, path, target="solution")
        ex = run_lab(lab_id, path, target="exercise")
        good = sol["status"] == "passed"
        ok = ok and good
        print("%-6s solution %s %2d/%-2d   exercise stub %2d/%-2d" % (
            lab_id, green("ok  ") if good else red("FAIL"), sol["passed"], sol["total"], ex["passed"], ex["total"]))
        if not good:
            for f in sol["failures"][:3]:
                print("       " + red(f["test"]) + " " + f["message"])
    for n in (1, 2, 3):
        path = os.path.join(CURRICULUM_DIR, "week%d.json" % n)
        try:
            with open(path) as f:
                json.load(f)
            print("week%d.json  %s" % (n, green("valid")))
        except (OSError, ValueError) as exc:
            ok = False
            print("week%d.json  %s %s" % (n, red("problem:"), exc))
    # The rules the dashboard and fde.py share: day locks, the schedule, and the server.
    proc = subprocess.run([sys.executable, "-m", "pytest", os.path.join(ROOT, "tests"), "-p", "no:cacheprovider"],
                          cwd=ROOT, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    summary = proc.stdout.decode("utf-8", "replace").strip().splitlines()
    print("rules tests %s %s" % (green("ok  ") if proc.returncode == 0 else red("FAIL"), summary[-1] if summary else ""))
    if proc.returncode != 0:
        ok = False
        print(dim("       Run python3 -m pytest tests for details."))
    print(green("Environment OK.") if ok else red("Environment has problems (see above)."))
    return 0 if ok else 1


def journal_text(text):
    """Returns an entry as one line of at most JOURNAL_MAX_CHARS characters,
    because each entry is one Markdown list item."""
    return " ".join(str(text).split())[:JOURNAL_MAX_CHARS]


def append_journal(text, now=None):
    """Adds an entry to progress/journal.md under today's heading. The heading
    is written once per date, with the program day when there is a schedule.
    Returns False for an empty entry."""
    text = journal_text(text)
    if not text:
        return False
    now = now or datetime.datetime.now()
    date = now.date().isoformat()
    os.makedirs(PROGRESS_DIR, exist_ok=True)
    try:
        with open(JOURNAL_FILE) as f:
            existing = f.read()
    except OSError:
        existing = ""
    headings = [l for l in existing.splitlines() if l.startswith("## ")]
    out = "" if existing else "# Learning journal\n\n"
    if not (headings and headings[-1].startswith("## " + date)):
        n = program_day(load_progress(), now.date())
        out += "## %s%s\n\n" % (date, " (program day %d)" % n if n else "")
        if existing:
            out = "\n" + out
    out += "- %s %s\n" % (now.strftime("%H:%M"), text)
    if existing and not existing.endswith("\n"):
        out = "\n" + out
    with open(JOURNAL_FILE, "a") as f:
        f.write(out)
    return True


# ---------------------------------------------------------------------------
# Hosted dashboard (docs/HOSTING.md)


class SiteError(Exception):
    pass


def site_config():
    """Returns (site URL, headers) for the hosted dashboard, or None when
    FDE_SITE isn't set. Cloudflare Access lets the requests through with a
    service token, because a terminal can't sign in with a browser."""
    site = os.environ.get("FDE_SITE", "").strip().rstrip("/")
    if not site:
        return None
    if not site.startswith("https://") and not site.startswith("http://localhost"):
        raise SiteError("FDE_SITE must start with https://, for example https://fde-dashboard.you.workers.dev")
    headers = {"User-Agent": "fde-cli"}
    client_id = os.environ.get("FDE_ACCESS_CLIENT_ID", "")
    secret = os.environ.get("FDE_ACCESS_CLIENT_SECRET", "")
    if client_id and secret:
        headers["CF-Access-Client-Id"] = client_id
        headers["CF-Access-Client-Secret"] = secret
    elif not site.startswith("http://localhost"):
        raise SiteError("Set FDE_ACCESS_CLIENT_ID and FDE_ACCESS_CLIENT_SECRET to your Access service token.")
    return site, headers


def site_request(config, method, path, body=None):
    """Sends one request to the hosted dashboard. Returns the response body as
    text, or None for 404."""
    import urllib.error
    import urllib.request

    site, headers = config
    headers = dict(headers)
    data = None
    if body is not None:
        data = json.dumps(body).encode("utf-8")
        headers["Content-Type"] = "application/json"
    req = urllib.request.Request(site + path, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            # Access sends anyone it doesn't recognize to its sign-in page.
            if "cloudflareaccess.com" in resp.geturl():
                raise SiteError("Cloudflare Access didn't accept the service token. Check its id, secret, and policy.")
            return resp.read().decode("utf-8")
    except urllib.error.HTTPError as exc:
        if exc.code == 404:
            return None
        detail = exc.read().decode("utf-8", "replace").strip()[:200]
        raise SiteError("%s %s: %d %s" % (method, path, exc.code, detail))
    except urllib.error.URLError as exc:
        raise SiteError("Couldn't reach %s: %s" % (site, exc.reason))


def merge_journal(local, hosted):
    """Returns (text for progress/journal.md, whether entries made only on
    this computer were kept aside). The hosted journal wins, unless the local
    file has entries the hosted one lacks."""
    if not local or hosted.startswith(local.rstrip("\n")):
        return hosted, False
    return local, True


def cmd_sync(args):
    try:
        config = site_config()
        if config is None:
            print("Set FDE_SITE to your hosted dashboard first. See docs/HOSTING.md.")
            return 2
        if os.path.exists(PROGRESS_FILE):
            site_request(config, "POST", "/api/progress", load_progress())
            print("Sent your lab results.")
        os.makedirs(PROGRESS_DIR, exist_ok=True)
        state = site_request(config, "GET", "/progress/state.json")
        if state is not None:
            try:
                with open(STATE_FILE) as f:
                    mine = float(json.load(f).get("updated") or 0)
            except (OSError, ValueError, AttributeError, TypeError):
                mine = 0
            if float(json.loads(state).get("updated") or 0) >= mine:
                with open(STATE_FILE, "w") as f:
                    f.write(state)
                print("Copied your dashboard progress to progress/state.json.")
        plan = site_request(config, "GET", "/progress/plan.json")
        if plan is not None:
            with open(PLAN_FILE, "w") as f:
                f.write(plan)
            progress = load_progress()
            progress["start_date"] = json.loads(plan).get("start")
            save_progress(progress)
            print("Copied your study plan to progress/plan.json.")
        journal = site_request(config, "GET", "/progress/journal.md")
        if journal is not None:
            try:
                with open(JOURNAL_FILE) as f:
                    local = f.read()
            except OSError:
                local = ""
            text, kept = merge_journal(local, journal)
            if kept:
                hosted_copy = os.path.join(PROGRESS_DIR, "journal.hosted.md")
                with open(hosted_copy, "w") as f:
                    f.write(journal)
                print(yellow("progress/journal.md has entries the hosted journal doesn't, so it was left as it is.") +
                      " The hosted journal is in progress/journal.hosted.md.")
            else:
                with open(JOURNAL_FILE, "w") as f:
                    f.write(text)
                print("Copied your journal to progress/journal.md.")
    except SiteError as exc:
        print(red(str(exc)))
        return 1
    print(green("Synced with %s" % config[0]))
    return 0


def cmd_log(args):
    usage = 'Usage: python3 fde.py log "What I learned today"'
    text = journal_text(" ".join(args))
    if not text:
        print(usage)
        return 2
    try:
        config = site_config()
    except SiteError as exc:
        print(red(str(exc)))
        return 1
    if config:
        # Uses this computer's date and time, as the dashboard does.
        now = datetime.datetime.now()
        try:
            site_request(config, "POST", "/api/journal", {
                "text": text, "date": now.date().isoformat(), "time": now.strftime("%H:%M"),
                "day": program_day(load_progress(), now.date())})
        except SiteError as exc:
            print(red(str(exc)))
            return 1
        print("Added to your hosted journal. Run python3 fde.py sync to copy it to progress/journal.md.")
        return 0
    append_journal(text)
    print("Added to progress/journal.md")
    return 0


COMMANDS = {
    "start": cmd_start, "today": cmd_today, "day": cmd_day, "test": cmd_test,
    "status": cmd_status, "watch": cmd_watch, "serve": cmd_serve, "verify": cmd_verify,
    "log": cmd_log, "study": cmd_study, "sync": cmd_sync,
}


def main(argv):
    # Prints show up immediately even when output is piped (for example, to a log).
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(line_buffering=True)
    if len(argv) < 2 or argv[1].startswith("--") or argv[1].isdigit():
        return cmd_study(argv[1:]) or 0
    if argv[1] in ("help", "-h"):
        print(__doc__)
        return 0
    if argv[1] not in COMMANDS:
        print(__doc__)
        return 2
    return COMMANDS[argv[1]](argv[2:]) or 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
