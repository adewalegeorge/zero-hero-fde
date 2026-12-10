/* FDE learning environment dashboard. Plain JavaScript, no build step.
 *
 * Data sources:
 *   ../curriculum/program.json and week1-3.json   The curriculum (read-only).
 *   ../progress/progress.json                     Lab test results written by fde.py.
 *   On the hosted version, the Cloudflare Worker in cloudflare/api.mjs serves the same files.
 *   localStorage["fde.v1"] (on the hosted version, "fde.v1:" + your email address)                         Your checklists, quiz answers, scenario
 *                                                  answers, mock exams, bookmarks, and settings.
 *                                                  Mirrored to progress/state.json, so fde.py
 *                                                  can apply the day locks too.
 *
 * Views are built from the components in ui/components.js. docs/design/DESIGN.md
 * describes the layout and the route table.
 */
(function () {
  "use strict";

  var STORE_KEY = "fde.v1";
  var TOTAL_DAYS = 21;
  var POLL_MS = 5000;
  var HOSTED_POLL_MS = 15000; // Each check is a paid request on the hosted version, so it checks less often.
  var DAY_TABS = [
    { id: "brief", label: "Brief" }, { id: "learn", label: "Learn" }, { id: "lab", label: "Lab" },
    { id: "quiz", label: "Quiz" }, { id: "solution", label: "Solution" }, { id: "notes", label: "Notes" }
  ];

  var program = null;
  var weeks = [];
  var days = [];          // Every day, in program order.
  var dayById = {};
  var labResults = {};    // From progress.json.
  var serverStart = null; // Start date from progress.json, if set.
  var syncText = "";
  var watching = null;    // Whether the server also reruns tests on save; null if unknown.
  var hosted = false;     // Whether this is the Cloudflare version rather than python3 fde.py.
  var profile = null;     // On the hosted version, the email address you signed in with.
  var appVersion = null;  // The server's fingerprint of the dashboard and curriculum files at load.
  var examState = null;   // The mock exam in progress.
  var homeFilter = "all";
  var reviewFilter = "all";
  var reviewOpen = {}; // Mistake cards whose answer stays shown after a wrong retry.
  var plan = null;        // From progress/plan.json, written by the setup screen.
  var sched = null;       // Program day number -> {start, end} dates.
  var esc = UI.esc;

  // ---------------------------------------------------------------- state

  function emptyState() {
    return { startDate: null, steps: {}, reads: {}, quiz: {}, scenarios: {}, exams: [],
             examAnswers: {}, examPicks: {}, courses: {}, solutionsSeen: {}, notes: {}, visited: {},
             bookmarks: {}, settings: { name: "" }, quizDone: {}, updated: 0 };
  }
  function loadState() {
    try {
      var s = Object.assign(emptyState(), JSON.parse(localStorage.getItem(STORE_KEY) || "{}"));
      s.settings = Object.assign({ name: "" }, s.settings);
      return s;
    } catch (e) {
      return emptyState();
    }
  }
  var state = loadState();
  var pushTimer = null;
  var lastStamp = state.updated || 0; // The newest save time this page has seen.
  // Every save carries a timestamp, so the newer of the browser copy and
  // progress/state.json always wins and an old copy never overwrites new work.
  function save() {
    // Always later than any copy this page has seen, so a reset or an import is
    // never mistaken for an old copy, even if a clock was wrong.
    state.updated = lastStamp = Math.max(Date.now(), lastStamp + 1, (state.updated || 0) + 1);
    localStorage.setItem(STORE_KEY, JSON.stringify(state));
    clearTimeout(pushTimer);
    pushTimer = setTimeout(pushState, 800);
  }
  function adoptState(s) {
    state = Object.assign(emptyState(), s);
    state.settings = Object.assign({ name: "" }, state.settings);
    state.quizDone = state.quizDone || {};
    lastStamp = Math.max(lastStamp, state.updated || 0);
    localStorage.setItem(STORE_KEY, JSON.stringify(state));
  }
  // Sends your browser progress to the local server, which writes progress/state.json.
  // The server refuses a copy older than its own (409): another window saved since,
  // so this one takes the newer copy instead.
  function pushState() {
    fetch("../api/state", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(state) })
      .then(function (r) {
        if (r.status !== 409) return;
        return fetchJSON("../progress/state.json").then(function (s) {
          adoptState(s); toast("Loaded newer progress saved in another window"); render();
        });
      })
      .catch(function () {});
  }

  // ---------------------------------------------------------------- helpers

  // Renders the small markup subset the curriculum uses: **bold** and `code`.
  function rich(s) {
    return esc(s)
      .replace(/`([^`]+)`/g, "<code>$1</code>")
      .replace(/\*\*([^*]+)\*\*/g, "<strong>$1</strong>");
  }
  function pct(n, d) { return d ? Math.round((100 * n) / d) : 0; }
  function list(items, ordered) {
    var tag = ordered ? "ol" : "ul";
    return "<" + tag + ">" + (items || []).map(function (x) { return "<li>" + rich(x) + "</li>"; }).join("") + "</" + tag + ">";
  }
  function toast(msg) {
    var t = document.createElement("div");
    t.className = "toast"; t.setAttribute("role", "status"); t.textContent = msg;
    document.body.appendChild(t);
    setTimeout(function () { t.remove(); }, 2200);
  }
  function fetchJSON(url) {
    return fetch(url, { cache: "no-store" }).then(function (r) {
      if (!r.ok) throw new Error(url + ": " + r.status);
      return r.json();
    });
  }
  function startDate() { return plan ? plan.start : serverStart || state.startDate; }
  function midnight(d) { var x = new Date(d); x.setHours(0, 0, 0, 0); return x; }
  function parseDay(s) { return new Date(s + "T00:00:00"); }
  function isoDay(d) { return d.getFullYear() + "-" + String(d.getMonth() + 1).padStart(2, "0") + "-" + String(d.getDate()).padStart(2, "0"); }
  function addDays(d, n) { var x = new Date(d); x.setDate(x.getDate() + n); return x; }
  function fmt(d, year) { return d.toLocaleDateString(undefined, { weekday: "short", day: "numeric", month: "short", year: year ? "numeric" : undefined }); }
  function totalHours() { return days.reduce(function (a, d) { return a + (d.hours || 6); }, 0); }

  // logic.js holds the schedule, so fde.py, the dashboard, and the tests agree on what's due.
  function buildSchedule(p) { return FDELogic.buildSchedule(days, p); }
  function refreshSchedule() {
    var s = startDate();
    if (plan) sched = buildSchedule(plan);
    else if (s) sched = buildSchedule({ start: s, study_days: [1, 1, 1, 1, 1, 1, 1], hours: 24 });
    else sched = null;
  }
  // The program day you're on: every day with a lower number is due.
  function programDay() {
    if (!sched) return null;
    var today = midnight(new Date());
    return 1 + days.filter(function (d) { return sched[d.day_number].end < today; }).length;
  }
  // Days with a session today. Short days can share a session, so there can be
  // more than one. Empty before your start date, on days off, and after the
  // plan ends.
  function scheduledToday() {
    if (!sched) return [];
    var today = midnight(new Date());
    // A day that spans a weekend isn't due on the days you don't study.
    if (plan && !plan.study_days[today.getDay()]) return [];
    return days.filter(function (d) { var s = sched[d.day_number]; return s.start <= today && today <= s.end; });
  }
  function todayNumber() {
    var on = scheduledToday();
    var d = on.filter(function (x) { return !dayDone(x); })[0] || on[0];
    return d ? d.day_number : null;
  }
  // The first day that ends after today, and the date of its next session. A day
  // that started before today and continues after it is still next.
  function nextScheduled() {
    if (!sched) return null;
    var today = midnight(new Date());
    var d = days.filter(function (x) { return sched[x.day_number].end > today; })[0];
    if (!d) return null;
    var on = addDays(today, 1);
    while (on < sched[d.day_number].start || (plan && !plan.study_days[on.getDay()])) on = addDays(on, 1);
    return { day: d, date: on };
  }
  function planNotStarted() { return !!sched && midnight(new Date()) < sched[1].start; }
  function dateForDay(n) {
    if (!sched || !sched[n]) return null;
    var a = sched[n].start, b = sched[n].end;
    return +a === +b ? fmt(a) : fmt(a) + " to " + fmt(b);
  }
  function scheduleLabel() {
    if (!sched) return "Not started";
    var today = midnight(new Date()), first = sched[1].start, last = sched[TOTAL_DAYS].end;
    if (today < first) return "Starts " + fmt(first);
    if (today > last) return "Plan complete";
    var on = days.filter(function (d) { return sched[d.day_number].start <= today && today <= sched[d.day_number].end; })[0];
    if (on) return "Day " + on.day_number + " of " + TOTAL_DAYS;
    var nx = days.filter(function (d) { return sched[d.day_number].start > today; })[0];
    return nx ? "Next session " + fmt(nx.start || sched[nx.day_number].start) : "Plan complete";
  }
  function typeLabel(t) {
    return { lab: "Lab", scenario: "Scenario drill", capstone: "Capstone", review: "Review" }[t] || "Lab";
  }
  function typeTag(t) {
    return UI.tag(typeLabel(t), { scenario: "purple", capstone: "yellow", review: "blue" }[t]);
  }
  function weekTag(n) { return UI.tag("Week " + n, n === 1 ? "ink" : n === 2 ? "yellow" : "purple"); }
  function domainName(n) {
    var d = (program.exam.domains || []).filter(function (x) { return x.n === n; })[0];
    return d ? d.name : "Domain " + n;
  }
  function dayDomains(d) {
    var seen = {};
    (d.exam_tasks || []).forEach(function (t) { seen[parseInt(String(t).split(".")[0], 10)] = true; });
    return Object.keys(seen).map(Number).sort();
  }
  function customer(d) { return ((d.story || {}).customer || "").replace(/\s*\(fictional\)/i, ""); }
  function dayHref(d, tab) { return "#/day/" + d.id + (tab ? "/" + tab : ""); }

  // ---------------------------------------------------------------- scoring

  function labStatus(day) {
    if (!day.lab) return null;
    return labResults[day.lab.id] || null;
  }
  function labPassed(day) { var r = labStatus(day); return !!(r && r.status === "passed"); }
  function counts(day) {
    var st = state.steps[day.id] || [], rd = state.reads[day.id] || [], qz = state.quiz[day.id] || {};
    var r = labStatus(day) || {};
    return {
      steps: (day.steps || []).filter(function (_, i) { return st[i]; }).length, stepsTotal: (day.steps || []).length,
      reads: (day.learn || []).filter(function (_, i) { return rd[i]; }).length, readsTotal: (day.learn || []).length,
      quiz: Object.keys(qz).length, quizTotal: (day.quiz || []).length,
      quizCorrect: (day.quiz || []).filter(function (q, i) { return qz[i] === q.answer; }).length,
      tests: r.passed || 0, testsTotal: r.total || 0
    };
  }
  function dayScore(day) {
    var c = counts(day), parts = [];
    if (c.stepsTotal) parts.push({ w: day.lab ? 20 : 40, v: c.steps / c.stepsTotal });
    if (c.readsTotal) parts.push({ w: 20, v: c.reads / c.readsTotal });
    if (c.quizTotal) parts.push({ w: day.lab ? 20 : 40, v: c.quiz / c.quizTotal });
    if (day.lab) parts.push({ w: 40, v: c.testsTotal ? c.tests / c.testsTotal : 0 });
    var tw = parts.reduce(function (a, p) { return a + p.w; }, 0);
    if (!tw) return 0;
    return Math.round((100 * parts.reduce(function (a, p) { return a + p.w * p.v; }, 0)) / tw);
  }
  function dayDone(d) { return dayScore(d) >= 80 && (!d.lab || labPassed(d)); }
  function dayState(d) {
    if (dayDone(d)) return "done";
    return dayScore(d) > 0 || d.day_number === todayNumber() ? "active" : "todo";
  }
  function tabDone(d, id) {
    var c = counts(d);
    if (id === "brief") return !!state.visited[d.id];
    if (id === "learn") return c.readsTotal > 0 && c.reads === c.readsTotal;
    if (id === "lab") return (!c.stepsTotal || c.steps === c.stepsTotal) && (!d.lab || labPassed(d));
    if (id === "quiz") return c.quizTotal > 0 && c.quiz === c.quizTotal;
    if (id === "solution") return !d.solution || !!state.solutionsSeen[d.id];
    if (id === "notes") return !!(state.notes[d.id] || "").trim();
    return false;
  }
  // The first unfinished tab, skipping notes, which are optional.
  function firstOpenTab(d) {
    if (isLocked(d)) return "brief";
    var t = DAY_TABS.filter(function (x) { return x.id !== "notes" && !tabDone(d, x.id); })[0];
    return t ? t.id : "notes";
  }
  // ---------------------------------------------------------------- progression

  // The rule lives in logic.js: a day qualifies once its lab has ever passed and
  // its quiz has ever been fully answered. Day N opens when every day before it
  // qualifies. fde.py applies the same rule, using progress/state.json.
  function gaps(d) { return FDELogic.dayGaps(d, labResults, state.quiz, state.quizDone); }
  function qualified(d) { return !gaps(d).length; }
  // The first day before day n that doesn't qualify, or null if day n is open.
  function firstBlocker(n) { return FDELogic.firstBlocker(days, n, labResults, state.quiz, state.quizDone); }
  // Records each fully answered quiz, so clearing it to try again keeps later days open.
  function markQuizzesDone() {
    var changed = false;
    state.quizDone = state.quizDone || {};
    days.forEach(function (d) {
      var total = (d.quiz || []).length;
      if (total && !state.quizDone[d.id] && Object.keys(state.quiz[d.id] || {}).length >= total) {
        state.quizDone[d.id] = true; changed = true;
      }
    });
    return changed;
  }
  function isLocked(d) { return !!firstBlocker(d.day_number); }
  function openAfter(n) { return !firstBlocker(n + 1); }
  // Explains a lock. lead names what's locked; gate is the day that must be complete.
  function lockReason(lead, gate) {
    var b = firstBlocker(gate + 1);
    if (!b) return "";
    var need = gaps(b).map(function (g) {
      return g.kind === "lab" ? "pass its lab tests" + (g.total ? " (" + g.passed + " of " + g.total + " pass)" : "") :
        "answer every quiz question (" + g.answered + " of " + g.total + " answered)";
    });
    return lead + (b.day_number === gate ? "" : " Day " + b.day_number + " isn't complete yet.") +
      " To finish day " + b.day_number + ", " + need.join(" and ") + ".";
  }
  function dayLockReason(d) {
    return lockReason("Day " + d.day_number + " opens when day " + (d.day_number - 1) + " is complete.", d.day_number - 1);
  }
  // A week's scenarios open with its review day, once the week's labs are done.
  function scenarioGate(week) {
    var r = days.filter(function (d) { return d.week === week && d.type === "review"; })[0];
    var wd = days.filter(function (d) { return d.week === week; });
    return (r ? r.day_number : wd.length ? wd[wd.length - 1].day_number : 1) - 1;
  }
  function scenarioLockReason(week) {
    var g = scenarioGate(week);
    return lockReason("Week " + week + " scenarios open with day " + (g + 1) + ", when day " + g + " is complete.", g);
  }
  var EXAM_GATE = 7;
  function lockNotice(reason, d) {
    return '<div class="locked">' + UI.icon("lock", "Locked") + "<p>" + esc(reason) + "</p>" +
      (d ? UI.button("Go to day " + d.day_number, { href: dayHref(d, firstOpenTab(d)), icon: "arrow" }) : "") + "</div>";
  }
  function behindDays() {
    var n = programDay();
    return n == null ? [] : days.filter(function (d) { return d.day_number < n && !qualified(d); });
  }
  function scheduleStatus() {
    if (!sched) return { text: "No plan yet" };
    if (planNotStarted()) return { text: "Starts " + fmt(sched[1].start) };
    var b = behindDays().length;
    if (b) return { text: b + (b === 1 ? " day" : " days") + " behind", variant: "warning" };
    if (days.every(qualified)) return { text: "All days complete", variant: "success" };
    return { text: "On track", variant: "success" };
  }

  function nextDay(weekFilter) {
    var pool = days.filter(function (d) { return weekFilter === "all" || d.week === weekFilter; });
    return pool.filter(function (d) { return !dayDone(d) || !qualified(d); })[0] || pool[pool.length - 1];
  }
  function continueHref(weekFilter) {
    var d = nextDay(weekFilter);
    return d ? dayHref(d, firstOpenTab(d)) : "#/";
  }
  function quizStats() {
    var answered = 0, correct = 0, total = 0;
    days.forEach(function (d) { var c = counts(d); answered += c.quiz; correct += c.quizCorrect; total += c.quizTotal; });
    return { answered: answered, correct: correct, total: total };
  }
  function allExamQuestions() {
    var qs = [];
    weeks.forEach(function (w) {
      (w.exam_questions || []).forEach(function (q, i) {
        qs.push(Object.assign({ qid: "w" + w.week + "-" + i, week: w.week }, q));
      });
    });
    return qs;
  }
  function domainReadiness() {
    var by = {};
    (program.exam.domains || []).forEach(function (d) { by[d.n] = { c: 0, t: 0 }; });
    allExamQuestions().forEach(function (q) {
      var a = state.examAnswers[q.qid];
      if (a == null || !by[q.domain]) return;
      by[q.domain].t++; if (a) by[q.domain].c++;
    });
    // Day quizzes count toward the domains of the day's exam tasks.
    days.forEach(function (d) {
      var doms = dayDomains(d);
      (d.quiz || []).forEach(function (q, i) {
        var a = (state.quiz[d.id] || {})[i];
        if (a == null) return;
        doms.forEach(function (k) { if (by[k]) { by[k].t++; if (a === q.answer) by[k].c++; } });
      });
    });
    return by;
  }
  function alerts() {
    var n = programDay(), out = [];
    if (n == null) return [{ text: "Set up your study plan to turn on the schedule.", href: "#/welcome" }];
    behindDays().forEach(function (d) {
      out.push({ text: "Day " + d.day_number + " was due before today: " + d.title, href: dayHref(d, firstOpenTab(d)), tag: UI.tag("Behind", "warning") });
    });
    days.filter(function (d) { var r = labStatus(d); return r && r.status === "in_progress" && d.day_number >= n; }).forEach(function (d) {
      var r = labStatus(d);
      out.push({ text: "Day " + d.day_number + " lab: " + r.passed + " of " + r.total + " tests pass", href: dayHref(d, "lab"), tag: UI.tag("In progress", "warning") });
    });
    var due = scheduledToday().filter(function (d) { return !dayDone(d); });
    due.forEach(function (t) {
      out.push({ text: "Today: day " + t.day_number + ", " + t.title, href: dayHref(t, firstOpenTab(t)), tag: UI.tag("Due today", "blue") });
    });
    var nx = nextScheduled();
    if (!due.length && nx) {
      out.push({ text: (planNotStarted() ? "Your plan starts " : "Next session ") + fmt(nx.date) + ": day " + nx.day.day_number + ", " + nx.day.title,
        href: dayHref(nx.day, firstOpenTab(nx.day)), tag: UI.tag("Upcoming") });
    }
    return out;
  }

  // ---------------------------------------------------------------- shell

  function renderShell(view) {
    var w = view === "day" || view === "week";
    if (view === "review") view = "progress";
    document.getElementById("rail").outerHTML = UI.rail([
      { href: "#/", icon: "grid", label: "Overview", current: view === "home" },
      { href: "#/week/" + ((nextDay("all") || {}).week || 1), icon: "folder", label: "Curriculum", current: w },
      { href: "#/scenarios", icon: "pencil", label: "Scenarios", current: view === "scenarios" },
      { href: "#/exam", icon: "target", label: "Mock exam", current: view === "exam" },
      { href: "#/references", icon: "book", label: "References", current: view === "references" },
      { href: "#/progress", icon: "chart", label: "Progress", current: view === "progress" },
      { href: "#/help", icon: "help", label: "How it works", current: view === "help", utility: true },
      { href: "#/settings", icon: "gear", label: "Settings", current: view === "settings", utility: true }
    ]).replace('<nav class="rail"', '<nav id="rail" class="rail"');
    document.getElementById("topbar").innerHTML = UI.topBar({
      user: (plan && plan.name) || state.settings.name || "Learner", userDetail: scheduleLabel(), status: scheduleStatus()
    });
    // The top bar re-renders while the alerts list may be open, so restore its state.
    if (!document.getElementById("alerts").hidden) {
      var chip = document.querySelector('[data-action="alerts"]');
      if (chip) chip.setAttribute("aria-expanded", "true");
    }
  }

  function renderAlerts() {
    var a = alerts();
    document.getElementById("alerts").innerHTML = "<h2>Alerts</h2>" + (a.length ?
      "<ul>" + a.map(function (x) {
        return '<li><div class="row">' + (x.tag || "") + '</div><a href="' + esc(x.href) + '">' + esc(x.text) + "</a></li>";
      }).join("") + "</ul>" : '<p class="muted">You\'re on track. Nothing needs attention.</p>');
  }

  // ---------------------------------------------------------------- router

  function route() {
    var parts = location.hash.replace(/^#\/?/, "").split("/");
    return { view: parts[0] || "home", parts: parts };
  }

  var rendered = false;
  function render() {
    var r = route(), view = r.view, parts = r.parts;
    // The plan sets every date and the schedule status, so it comes first.
    if (!plan && view !== "welcome") {
      if (rendered) toast("Set up your study plan first");
      location.replace("#/welcome");
      return;
    }
    rendered = true;
    refreshSchedule();
    if (view !== "exam" && examState && examState.timer) { clearInterval(examState.timer); examState.timer = null; }
    var html;
    if (view === "day" && dayById[parts[1]]) html = viewDay(dayById[parts[1]], parts[2]);
    else if (view === "week") html = viewWeek(parseInt(parts[1], 10) || 1);
    else if (view === "scenarios") html = viewScenarios(parts[1]);
    else if (view === "exam") html = viewExam();
    else if (view === "references") html = viewReferences();
    else if (view === "progress") html = viewProgress();
    else if (view === "review") html = viewReview();
    else if (view === "settings") html = viewSettings();
    else if (view === "help") html = viewHelp();
    else if (view === "welcome") html = viewWelcome();
    else { view = "home"; html = viewHome(); }
    renderShell(view);
    document.getElementById("view").innerHTML = html;
    setSync();
    bind(view, parts);
    if (view === "references") loadReferencesMarkdown();
    if (view === "progress") loadJournal();
  }

  // Re-renders after a tick, then puts focus and the scroll position back, so
  // keyboard and screen reader users stay on the checkbox they changed.
  function renderInPlace() {
    var id = document.activeElement && document.activeElement.id;
    var main = document.getElementById("main");
    var y = window.scrollY, my = main ? main.scrollTop : 0;
    render();
    if (main) main.scrollTop = my;
    window.scrollTo(0, y);
    var el = id && document.getElementById(id);
    if (el) el.focus({ preventScroll: true });
  }

  // ---------------------------------------------------------------- overview

  function viewHome() {
    var n = programDay();
    var t = todayNumber();
    var filter = homeFilter;
    var chips = UI.chipGroup([{ label: "All weeks", value: "all", pressed: filter === "all" }].concat(weeks.map(function (w) {
      return { label: "Week " + w.week, value: String(w.week), pressed: filter === w.week };
    })), "Filter by week");

    var cards = weeks.map(function (w) {
      var wd = days.filter(function (d) { return d.week === w.week; });
      var done = wd.filter(dayDone).length;
      var html = UI.weekCard({
        week: w.week, theme: "Week " + w.week, title: w.title, done: done, total: wd.length,
        href: continueHref(w.week), bookmarked: !!state.bookmarks["week-" + w.week],
        dots: wd.map(function (d) { return { label: "D" + d.day_number, title: d.title, state: dayState(d) }; })
      });
      return html.replace('<article class="week-card"', '<article class="week-card a-w' + w.week + '"' +
        (filter !== "all" && filter !== w.week ? ' data-dim="true"' : ""));
    }).join("");

    var upcoming = days.filter(function (d) { return !dayDone(d) && (filter === "all" || d.week === filter); }).slice(0, 6);
    var upNext = upcoming.length ? UI.lessonTable(upcoming.map(function (d) {
      return {
        href: dayHref(d, firstOpenTab(d)),
        title: String(d.day_number).padStart(2, "0") + ". " + d.title,
        subtitle: "Week " + d.week + " · " + customer(d) + (dateForDay(d.day_number) ? " · " + dateForDay(d.day_number) : "") +
          (t === d.day_number ? " · today" : "") + (isLocked(d) ? " · locked" : ""),
        middle: typeTag(d.type), end: d.hours + " h"
      };
    }), ["Day", "Type", "Time"]) : UI.emptyState("Every day is complete", "Take the mock exam to check your readiness.");

    var by = domainReadiness();
    var readiness = program.exam.domains.map(function (d) {
      var x = by[d.n] || { c: 0, t: 0 }, p = pct(x.c, x.t), ready = x.t && p >= 72;
      return '<div class="domain' + (ready ? " is-ready" : "") + '"><div class="progress-head"><span>' + d.n + ". " + esc(d.name) + "</span><span>" +
        (x.t ? p + "%" + (ready ? " · ready" : "") : "—") + "</span></div>" +
        '<div class="progress" role="progressbar" aria-label="' + esc(d.name) + '" aria-valuemin="0" aria-valuemax="100" aria-valuenow="' + p + '"><span style="width:' + p + '%"></span></div></div>';
    }).join("");

    var path = '<ul class="checklist path">' + program.academy.courses.map(function (c) {
      var partner = c.access && c.access !== "public";
      return UI.checkRow("course-" + c.slug, c.n + ". " + c.title, (partner ? "Partner Academy · " : "") + "Week " + c.week, c.minutes + " min", !!state.courses[c.slug])
        .replace('<input type="checkbox"', '<input type="checkbox" data-course="' + esc(c.slug) + '"');
    }).join("") + "</ul>";
    var pathDone = program.academy.courses.filter(function (c) { return state.courses[c.slug]; }).length;

    return UI.sectionHeader("My weeks", chips) +
      '<div class="home">' + cards +
      '<div class="a-ms">' + milestoneCard(n, filter) + "</div>" +
      '<div class="a-nx">' + UI.panel("Up next", upNext, '<a class="link" href="#/week/' + ((nextDay(filter) || {}).week || 1) + '">View all days</a>') + "</div>" +
      '<div class="a-rd">' + UI.panel("Exam readiness", '<p class="small muted">From day quizzes and mock exams. A domain is ready at 72%, the passing line.</p>' + readiness,
        '<a class="link" href="#/exam">Mock exam</a>') + "</div>" +
      '<div class="a-pa">' + UI.panel("Academy path", '<p class="small muted">' + pathDone + " of " + program.academy.courses.length + " courses done.</p>" + path,
        '<a class="link" href="#/help">How it works</a>') + "</div>" +
      "</div>";
  }

  function milestoneCard(n, filter) {
    if (n == null) {
      return UI.featureCard({ eyebrow: "Get started", tag: "21 days", title: "Build your study plan",
        note: "Tell the program how long you have and when you study. It builds your schedule.", cta: "Set up my plan", href: "#/welcome" });
    }
    var m = days.filter(function (d) { return d.type !== "lab" && !dayDone(d) && (filter === "all" || d.week === filter); })[0];
    if (m) {
      return UI.featureCard({ eyebrow: "Next milestone", tag: typeLabel(m.type), title: m.title,
        note: "Day " + m.day_number + (dateForDay(m.day_number) ? ", " + dateForDay(m.day_number) : "") + ". Exam domains it trains:",
        tags: dayDomains(m).map(domainName), cta: m.type === "review" ? "Open the review" : "Open the " + typeLabel(m.type).toLowerCase(),
        href: dayHref(m, firstOpenTab(m)) });
    }
    var by = domainReadiness(), weakest = program.exam.domains.slice().sort(function (a, b) {
      return pct((by[a.n] || {}).c, (by[a.n] || {}).t) - pct((by[b.n] || {}).c, (by[b.n] || {}).t);
    })[0];
    return UI.featureCard({ eyebrow: "Next milestone", tag: "Mock exam", title: "Check your readiness across all five domains",
      note: "Weakest domain so far:", tags: [weakest.name], cta: "Start a mock exam", href: "#/exam" });
  }

  // ---------------------------------------------------------------- week

  function viewWeek(n) {
    var w = weeks.filter(function (x) { return x.week === n; })[0];
    var chips = UI.chipGroup(weeks.map(function (x) { return { label: "Week " + x.week, value: "week-" + x.week, pressed: x.week === n }; }), "Choose a week");
    if (!w) return UI.sectionHeader("Curriculum", chips) + UI.emptyState("Week " + n + " isn't available", "Choose another week.");
    var wd = days.filter(function (d) { return d.week === n; });
    var done = wd.filter(dayDone).length;
    var courseBy = {};
    program.academy.courses.concat(program.academy.extra_courses || []).forEach(function (c) { courseBy[c.slug] = c; });
    var t = todayNumber();

    var hero = '<section class="hero" data-week="' + n + '"><div><div class="row">' + weekTag(n) + UI.tag(done + " of " + wd.length + " days done") + "</div>" +
      "<h1>" + esc(w.title) + "</h1><p>" + rich(w.theme || "") + '</p><div style="max-width:560px;margin-top:var(--s5)">' +
      UI.progressBar("Progress", done, wd.length, "days") + '</div></div><div class="hero-actions">' +
      UI.button(done >= wd.length ? "Review the week" : "Continue", { href: continueHref(n) }) + "</div></section>";

    var aside = UI.panel("This week", "<h3>Outcomes</h3>" + list(w.outcomes) +
      "<h3>Academy courses</h3><ul>" + (w.academy_courses || []).map(function (s) {
        var c = courseBy[s];
        return c ? '<li><a href="' + esc(c.url) + '" target="_blank" rel="noopener">' + esc(c.title) + "</a></li>" : "<li>" + esc(s) + "</li>";
      }).join("") + "</ul><h3>Exam domains</h3><div class=\"row\">" +
      (w.exam_domains || []).map(function (dn) { return UI.tag(domainName(dn)); }).join("") + "</div>");

    var cards = wd.map(function (d) {
      var sc = dayScore(d), r = labStatus(d), locked = isLocked(d);
      var status = locked ? '<span class="tag">' + UI.icon("lock") + "Locked</span>" : dayDone(d) ? UI.tag("Complete", "success") : r && r.status === "in_progress" ? UI.tag(r.passed + "/" + r.total + " tests", "warning") : sc ? UI.tag(sc + "% done") : "";
      return '<a class="day-card' + (t === d.day_number ? " is-today" : "") + (locked ? " is-locked" : "") + '" data-week="' + n + '" href="' + dayHref(d, firstOpenTab(d)) + '">' +
        '<div class="spread"><span class="small muted">Day ' + d.day_number + (dateForDay(d.day_number) ? " · " + esc(dateForDay(d.day_number)) : "") +
        (t === d.day_number ? " · today" : "") + "</span>" + typeTag(d.type) + "</div>" +
        "<h3>" + esc(d.title) + "</h3><p>" + rich((d.story || {}).ask || "") + '</p><div class="spacer"></div>' +
        UI.progressBar("Done", sc, 100, "%") + '<div class="row">' + status + UI.tag(d.hours + " h") + "</div></a>";
    }).join("");

    return UI.sectionHeader("Curriculum", chips) +
      // The day cards sit under the header, beside the week panel, so a long panel leaves no gap above them.
      '<div class="week-top"><div class="week-main">' + hero + '<div class="day-grid">' + cards + "</div></div>" + aside + "</div>";
  }

  // ---------------------------------------------------------------- day

  function viewDay(d, tab) {
    var locked = isLocked(d);
    if (locked || !DAY_TABS.some(function (t) { return t.id === tab; })) tab = firstOpenTab(d);
    if (!state.visited[d.id]) { state.visited[d.id] = true; save(); }
    var idx = days.indexOf(d), prev = days[idx - 1], next = days[idx + 1];
    var story = d.story || {};

    var hero = '<div class="crumbs"><a href="#/week/' + d.week + '">Week ' + d.week + "</a> / Day " + d.day_number + "</div>" +
      '<section class="hero" data-week="' + d.week + '"><div><div class="row">' + weekTag(d.week) + typeTag(d.type) + UI.tag(d.hours + " hours") +
      (isLocked(d) ? '<span class="tag">' + UI.icon("lock") + "Locked</span>" : "") +
      (dateForDay(d.day_number) ? UI.tag(dateForDay(d.day_number)) : "") + "</div>" +
      "<h1>" + esc(d.title) + '</h1><p class="ask">' + rich(story.ask || "") + "</p></div>" +
      '<div class="hero-actions">' + UI.bookmark("day-" + d.id, !!state.bookmarks["day-" + d.id], "day " + d.day_number) +
      (prev ? UI.button("Day " + prev.day_number, { variant: "ghost", href: dayHref(prev) }) : "") +
      (next ? UI.button("Day " + next.day_number, { variant: "dark", href: dayHref(next), icon: "arrow" }) : "") + "</div></section>";

    if (locked) {
      // A locked day shows only its Brief, so you know what's coming without starting early.
      var b = firstBlocker(d.day_number);
      return hero + lockNotice(dayLockReason(d), b) + '<div class="day-locked">' +
        UI.tabs([{ id: "brief", label: "Brief", selected: true }], "Day " + d.day_number + " sections") +
        '<div class="tabpanel" role="tabpanel" id="panel-brief" aria-labelledby="tab-brief" tabindex="0">' + tabBrief(d, true) + "</div></div>";
    }
    var tabs = UI.tabs(DAY_TABS.map(function (t) {
      return { id: t.id, label: t.label, done: tabDone(d, t.id), selected: t.id === tab };
    }), "Day " + d.day_number + " sections");
    var panels = { brief: tabBrief(d), learn: tabLearn(d), lab: tabLab(d), quiz: tabQuiz(d), solution: tabSolution(d), notes: tabNotes(d) };
    var body = DAY_TABS.map(function (t) {
      return '<div class="tabpanel" role="tabpanel" id="panel-' + t.id + '" aria-labelledby="tab-' + t.id + '" tabindex="0"' + (t.id === tab ? "" : " hidden") + ">" + panels[t.id] + "</div>";
    }).join("");

    return hero + '<div class="day-layout"><div>' + tabs + body + "</div>" + dayAside(d) + "</div>";
  }

  function dayAside(d) {
    var c = counts(d), sc = dayScore(d), r = labStatus(d);
    var bars = [];
    if (c.readsTotal) bars.push(UI.progressBar("Readings", c.reads, c.readsTotal, ""));
    if (c.stepsTotal) bars.push(UI.progressBar("Steps", c.steps, c.stepsTotal, ""));
    if (c.quizTotal) bars.push(UI.progressBar("Quiz answered", c.quiz, c.quizTotal, ""));
    if (d.lab) bars.push(UI.progressBar("Lab tests passing", c.tests, c.testsTotal || 0, ""));
    var labTag = !d.lab ? "" : !r ? UI.tag("No test run yet") : r.status === "passed" ? UI.tag("Lab passing", "success") :
      UI.tag(r.passed + " of " + r.total + " tests pass", r.passed ? "warning" : "danger");
    return '<aside class="aside" aria-label="Day summary" data-week="' + d.week + '">' +
      UI.panel("Day progress", '<div class="score">' + sc + '%</div><div class="meter-list">' + bars.join("") + "</div>" +
        '<p class="small muted">' + (d.lab ? "Lab tests count for 40%, and steps, readings, and the quiz for 20% each." : "Steps and the quiz count for 40% each, and readings for 20%.") + "</p>" +
        (labTag ? '<div class="row">' + labTag + "</div>" : "")) +
      UI.panel("Goals", list(d.goals)) +
      (d.deliverable ? UI.panel("Deliverable", "<p>" + rich(d.deliverable) + "</p>") : "") +
      "</aside>";
  }

  function tabBrief(d, locked) {
    var story = d.story || {};
    return '<div class="cols">' +
      '<section class="panel story"><div class="panel-head"><h2>The story</h2></div><dl><dt>Customer</dt><dd>' + rich(story.customer || "") +
      "</dd><dt>Situation</dt><dd>" + rich(story.situation || "") + "</dd><dt>The ask</dt><dd><strong>" + rich(story.ask || "") + "</strong></dd></dl></section>" +
      '<div class="stack">' + UI.panel("Goals", list(d.goals)) + timePlanPanel(d) +
      UI.panel("Exam tasks", '<div class="row">' + ((d.exam_tasks || []).length ? d.exam_tasks.map(function (t) {
        return UI.tag("Task " + t + " · " + domainName(parseInt(String(t).split(".")[0], 10)));
      }).join("") : '<span class="muted">None for this day.</span>') + "</div>") +
      (locked ? "" : '<div class="row">' + UI.button("Start the readings", { href: dayHref(d, "learn"), icon: "arrow" }) + "</div>") + "</div></div>";
  }

  // A suggested split of the day's hours. Readings take their listed minutes,
  // the quiz about 2 minutes a question, and notes 10 minutes; the lab, or the
  // review practice on review days, gets the rest.
  function timeBlocks(d) {
    var blocks = (d.learn || []).map(function (r) { return { label: r.title, min: r.minutes || 15, tab: "learn" }; });
    var quizN = (d.quiz || []).length;
    var quiz = quizN ? Math.max(5, Math.round(quizN * 2 / 5) * 5) : 0, notes = 10;
    var used = blocks.reduce(function (a, b) { return a + b.min; }, 0) + quiz + notes;
    var rest = Math.max(30, Math.round((d.hours || 6) * 60) - used);
    blocks.push(d.lab ? { label: d.type === "lab" ? "Lab" : d.type === "capstone" ? "Capstone lab" : "Scenario lab", min: rest, tab: "lab" } :
      { label: "Review practice: the week's scenarios and a mock exam", min: rest, tab: "lab" });
    if (quiz) blocks.push({ label: "Quiz (" + quizN + " questions)", min: quiz, tab: "quiz" });
    blocks.push({ label: "Notes and a journal line", min: notes, tab: "notes" });
    return blocks;
  }
  function fmtMinutes(m) {
    m = Math.round(m);
    var h = Math.floor(m / 60), r = m % 60;
    return h ? h + " h" + (r ? " " + r + " min" : "") : r + " min";
  }
  // Fills each study session the day spans with blocks in order. A block that
  // doesn't fit continues in the next session.
  function timePlan(d) {
    var s = sched && sched[d.day_number];
    var sessions = s && s.sessions && s.sessions.length ? s.sessions : [{ date: null, hours: d.hours || 6 }];
    var blocks = timeBlocks(d).map(function (b) { return Object.assign({}, b); });
    var total = blocks.reduce(function (a, b) { return a + b.min; }, 0);
    var planned = sessions.reduce(function (a, x) { return a + x.hours; }, 0) * 60;
    var scale = total > planned ? planned / total : 1; // When readings run over, every block shrinks to fit.
    var out = sessions.map(function (x) { return { date: x.date, hours: x.hours, items: [] }; });
    var bi = 0, split = false;
    out.forEach(function (sess, si) {
      var left = sess.hours * 60;
      while (bi < blocks.length && (left > 0.5 || si === out.length - 1)) {
        var b = blocks[bi], want = b.min * scale;
        var take = si === out.length - 1 ? want : Math.min(want, left);
        var whole = take >= want - 0.5;
        sess.items.push({ label: b.label, tab: b.tab, min: take, note: split ? (whole ? "continued" : "") : (whole ? "" : "continues next session") });
        left -= take;
        if (whole) { bi++; split = false; } else { b.min = (want - take) / scale; split = true; }
      }
    });
    return out;
  }
  function timePlanPanel(d) {
    var sessions = timePlan(d);
    var many = sessions.length > 1;
    var body = sessions.map(function (sess, i) {
      var head = many ? '<h3>Session ' + (i + 1) + (sess.date ? ", " + esc(fmt(sess.date)) : "") + ' <span class="muted">· ' + fmtMinutes(sess.hours * 60) + "</span></h3>" : "";
      return head + '<ol class="time-plan">' + sess.items.map(function (it) {
        return '<li><span class="time-plan-label"><a href="' + dayHref(d, it.tab) + '">' + esc(it.label) + "</a>" + (it.note ? ' <span class="small muted">(' + it.note + ")</span>" : "") + "</span>" +
          '<span class="time-plan-min">' + fmtMinutes(it.min) + "</span></li>";
      }).join("") + "</ol>";
    }).join("");
    var intro = '<p class="small muted">' + (many ? "This day spans " + sessions.length + " study sessions in your plan. " : "") +
      "A suggested split of about " + fmtMinutes((d.hours || 6) * 60) + ". Readings use their listed times; the lab gets the rest.</p>";
    return UI.panel("Suggested time", intro + body);
  }

  function tabLearn(d) {
    var rd = state.reads[d.id] || [];
    if (!(d.learn || []).length) return UI.emptyState("No readings today", "Go straight to the lab.");
    var total = (d.learn || []).reduce(function (a, r) { return a + (r.minutes || 0); }, 0);
    return '<p class="muted">Study these in order. About ' + Math.round(total / 6) / 10 + " hours in total. Tick each one when you finish it.</p>" +
      '<ul class="reading-grid">' + d.learn.map(function (r, i) {
        var id = "read-" + i;
        return '<li class="reading' + (rd[i] ? " is-done" : "") + '"><input type="checkbox" id="' + id + '" data-read="' + i + '"' + (rd[i] ? " checked" : "") +
          ' aria-label="Mark ' + esc(r.title) + ' as read"><div><span class="small muted">' + (i + 1) + '.</span> <a href="' + esc(r.url) + '" target="_blank" rel="noopener">' + esc(r.title) + "</a>" +
          (r.why ? "<p>" + rich(r.why) + "</p>" : "") + '<div class="row">' + UI.tag(r.source || "Reading") + UI.tag((r.minutes || "?") + " min") + "</div></div></li>";
      }).join("") + "</ul>";
  }

  function tabLab(d) {
    var st = state.steps[d.id] || [];
    var steps = (d.steps || []).length ? UI.panel("Steps", '<ul class="checklist steps">' + d.steps.map(function (s, i) {
      var id = "step-" + i;
      return '<li class="check-row' + (st[i] ? " is-done" : "") + '"><input type="checkbox" id="' + id + '" data-step="' + i + '"' + (st[i] ? " checked" : "") + ">" +
        '<label for="' + id + '"><span class="step-n">' + (i + 1) + ".</span>" + rich(s) + "</label></li>";
    }).join("") + "</ul>") : "";
    if (!d.lab) return steps || UI.emptyState("No lab today", "This day is about review and practice.");
    var r = labStatus(d);
    var status = !r ? UI.tag("No test run yet") : r.status === "passed" ? UI.tag("Passing " + r.passed + "/" + r.total, "success") :
      UI.tag(r.passed + " of " + r.total + " tests pass", r.passed ? "warning" : "danger");
    var fails = r && r.failures && r.failures.length && r.status !== "passed" ?
      '<h3>Failing tests</h3><ul class="fails">' + r.failures.map(function (f) { return "<li><code>" + esc(f.test) + "</code> " + esc(f.message) + "</li>"; }).join("") + "</ul>" : "";
    var watch = "python3 fde.py";
    var lab = UI.panel("Lab", '<div class="row" style="margin-bottom:var(--s4)">' + status + "</div><p>" + rich(d.lab.summary || "") + "</p>" +
      '<p class="small muted">Edit this file</p><div class="cmd"><span>' + esc(d.lab.path) + "/exercise.py</span></div>" +
      '<p class="small muted">Rerun the tests on every save, with the dashboard</p><div class="cmd"><span>' + esc(watch) + '</span><button type="button" data-copy="' + esc(watch) + '">Copy</button></div>' +
      '<p class="small muted">Or run this lab once</p><div class="cmd"><span>' + esc(d.lab.command) + '</span><button type="button" data-copy="' + esc(d.lab.command) + '">Copy</button></div>' +
      fails + '<p class="small muted">Read the lab folder\'s <code>README.md</code> first. It has hints and an optional live API stretch.</p>');
    return '<div class="cols">' + lab + steps + "</div>";
  }

  function tabQuiz(d) {
    if (!(d.quiz || []).length) return UI.emptyState("No quiz today", "Use the scenario rubric to check yourself.");
    var c = counts(d);
    return '<div class="spread" style="margin-bottom:var(--s4)"><p class="muted" style="margin:0">' +
      (c.quiz ? c.quizCorrect + " of " + c.quiz + " correct so far." : "Answer each question. The explanation appears after you choose.") + "</p>" +
      (c.quiz ? UI.button("Clear my answers", { variant: "ghost", attrs: { id: "quiz-reset" } }) : "") + "</div>" +
      '<div class="quiz-grid">' + d.quiz.map(function (q, qi) { return quizQuestion(d.id, q, qi); }).join("") + "</div>";
  }

  function quizQuestion(dayId, q, qi) {
    var chosen = (state.quiz[dayId] || {})[qi];
    var answered = chosen != null;
    var opts = q.options.map(function (o, oi) {
      var cls = "opt";
      if (answered && oi === q.answer) cls += " correct";
      else if (answered && oi === chosen) cls += " wrong";
      var id = "q" + qi + "o" + oi;
      return '<label class="' + cls + '" for="' + id + '"><input type="radio" name="q' + qi + '" id="' + id + '" value="' + oi + '" data-q="' + qi + '"' +
        (answered ? " disabled" : "") + (chosen === oi ? " checked" : "") + "><span>" + rich(o) +
        (answered && oi === q.answer ? " " + UI.tag("Correct answer", "success") : "") +
        (answered && oi === chosen && oi !== q.answer ? " " + UI.tag("Your answer", "danger") : "") + "</span></label>";
    }).join("");
    return '<div class="quiz-q"><fieldset><legend>' + (qi + 1) + ". " + rich(q.q) + "</legend>" + opts + "</fieldset>" +
      (answered ? '<div class="why">' + rich(q.why || "") + "</div>" : "") + "</div>";
  }

  function tabSolution(d) {
    var sol = d.solution;
    if (!sol) return UI.emptyState("No walkthrough for this day", "");
    if (!state.solutionsSeen[d.id]) {
      var unlocked = !d.lab || labPassed(d);
      return '<div class="locked">' + UI.icon("lock") + "<p>" + (unlocked ? "Your lab passes. Compare your approach with the reference." :
        "Try the lab first. You learn most from the attempt, so the walkthrough stays hidden until you choose to open it.") + "</p>" +
        UI.button("Show the solution walkthrough", { variant: unlocked ? "primary" : "ghost", attrs: { id: "show-solution" } }) + "</div>";
    }
    return '<div class="cols"><section class="panel prose"><div class="panel-head"><h2>Walkthrough</h2></div><p>' + rich(sol.summary || "") + "</p>" + list(sol.walkthrough, true) + "</section>" +
      '<div class="stack">' + ((sol.pitfalls || []).length ? UI.panel("Common pitfalls", list(sol.pitfalls)) : "") +
      (sol.fde_takeaway ? UI.featureCard({ eyebrow: "FDE takeaway", title: sol.fde_takeaway.replace(/[`*]/g, ""), cta: "Write your notes", href: dayHref(d, "notes") }) : "") +
      (d.lab ? '<p class="small muted">Reference code: <code>' + esc(d.lab.path) + "/solution.py</code> and <code>SOLUTION.md</code>.</p>" : "") + "</div></div>";
  }

  function tabNotes(d) {
    return '<div class="cols"><section class="panel"><div class="panel-head"><h2>Your notes</h2></div><label for="day-note" class="sr-only">Your notes for this day</label>' +
      '<textarea id="day-note" placeholder="What surprised you? What would you tell a customer?">' + esc(state.notes[d.id] || "") + "</textarea>" +
      '<p class="small muted">Saved in this browser as you type.</p></section>' +
      UI.panel("Keep a journal", '<p>For a permanent, dated record in <code>progress/journal.md</code>, run:</p><div class="cmd"><span>python3 fde.py log "One thing I learned today"</span></div>' +
        '<p class="small muted">One sentence a day is enough. Write what you would tell a customer, not what the docs say.</p>') + "</div>";
  }

  // ---------------------------------------------------------------- scenarios

  function allScenarios() {
    var out = [];
    weeks.forEach(function (w) { (w.scenarios || []).forEach(function (s) { out.push(Object.assign({ week: w.week }, s)); }); });
    return out;
  }
  function scenarioScore(s, my) {
    var max = 0, got = 0;
    (s.rubric || []).forEach(function (r, i) { max += r.points; if ((my.rubric || [])[i]) got += r.points; });
    return { got: got, max: max };
  }

  function viewScenarios(openId) {
    var all = allScenarios();
    if (!all.length) return UI.sectionHeader("Scenarios") + UI.emptyState("No scenarios yet", "");
    var s = all.filter(function (x) { return x.id === openId; })[0];
    if (!s) {
      return UI.sectionHeader("Scenarios") + '<p class="muted prose">Each scenario simulates a real engagement. Write your answer as if you were sending it to the customer, score it against the rubric honestly, and only then read the model answer.</p>' +
        '<div class="scenario-grid">' + all.map(function (x) {
          var my = state.scenarios[x.id] || {}, sc = scenarioScore(x, my);
          if (!openAfter(scenarioGate(x.week))) {
            return '<article class="week-card scenario-card is-locked" data-week="' + x.week + '"><header>' + weekTag(x.week) +
              '<span class="tag">' + UI.icon("lock") + "Locked</span></header><div><h3>" + esc(x.title) + "</h3><p>" + esc(scenarioLockReason(x.week)) + "</p></div></article>";
          }
          return '<a class="week-card scenario-card" data-week="' + x.week + '" href="#/scenarios/' + esc(x.id) + '"><header>' + weekTag(x.week) +
            UI.tag(x.difficulty === "stretch" ? "Stretch" : "Core", x.difficulty === "stretch" ? "warning" : null) + "</header>" +
            "<div><h3>" + esc(x.title) + "</h3><p>" + rich(x.customer || "") + '</p></div><div class="spacer"></div>' +
            UI.progressBar("Self-score", sc.got, sc.max, "points") + "<footer>" + (my.answer ? UI.tag("Attempted") : UI.tag("Not attempted")) +
            '<span class="btn btn--primary">' + (my.answer ? "Continue" : "Start") + "</span></footer></a>";
        }).join("") + "</div>";
    }
    if (!openAfter(scenarioGate(s.week))) {
      return '<div class="crumbs"><a href="#/scenarios">Scenarios</a> / ' + esc(s.id) + "</div>" + UI.sectionHeader(s.title) +
        lockNotice(scenarioLockReason(s.week), firstBlocker(scenarioGate(s.week) + 1));
    }
    var my = state.scenarios[s.id] || {}, sc = scenarioScore(s, my);
    var rubric = '<ul class="checklist">' + (s.rubric || []).map(function (r, i) {
      return UI.checkRow("rub-" + i, r.criterion.replace(/[`*]/g, ""), null, r.points + " pt", !!(my.rubric || [])[i])
        .replace('<input type="checkbox"', '<input type="checkbox" data-rubric="' + i + '"');
    }).join("") + "</ul>";
    var model = my.revealed ? list(s.model_answer, true) + ((s.red_flags || []).length ? "<h3>Red flags</h3>" + list(s.red_flags) : "") :
      '<div class="locked"><p>Write and score your own answer first.</p>' + UI.button("Show the model answer", { variant: my.answer ? "primary" : "ghost", attrs: { id: "reveal-model" } }) + "</div>";
    return '<div class="crumbs"><a href="#/scenarios">Scenarios</a> / ' + esc(s.id) + "</div>" +
      '<section class="hero" data-week="' + s.week + '"><div><div class="row">' + weekTag(s.week) + UI.tag(s.difficulty === "stretch" ? "Stretch" : "Core") + "</div><h1>" + esc(s.title) +
      "</h1><p>" + rich(s.customer || "") + '</p></div><div class="hero-actions" id="scenario-score" aria-live="polite">' + UI.tag(sc.got + " of " + sc.max + " points", "ink") + "</div></section>" +
      '<div class="scenario-layout">' +
      '<div class="stack">' + UI.panel("Brief", '<div class="prose"><p>' + rich(s.brief) + "</p></div>") +
      UI.panel("Constraints", list(s.constraints)) + UI.panel("Your task", list(s.your_task)) + "</div>" +
      UI.panel("Your answer", '<label for="scenario-answer" class="sr-only">Your answer</label><textarea id="scenario-answer" placeholder="Write your plan here, as you would send it to the customer.">' +
        esc(my.answer || "") + '</textarea><p class="small muted">Saved in this browser as you type.</p>') +
      '<div class="stack s-score">' + UI.panel("Score yourself", '<p class="small muted">Tick only what your answer clearly does.</p>' + rubric) +
      UI.panel("Model answer", model) + "</div></div>";
  }

  // ---------------------------------------------------------------- exam

  function viewExam() {
    if (examState && examState.active) return examQuestionView();
    if (examState && examState.finished) return examResultView();
    if (!openAfter(EXAM_GATE)) {
      return UI.sectionHeader("Mock exam") + lockNotice(lockReason("The mock exam opens when day " + EXAM_GATE + " is complete.", EXAM_GATE), firstBlocker(EXAM_GATE + 1));
    }
    var all = allExamQuestions(), byDom = {};
    all.forEach(function (q) { byDom[q.domain] = (byDom[q.domain] || 0) + 1; });
    var by = domainReadiness();
    var history = state.exams.slice(-10).reverse().map(function (e) {
      var p = pct(e.correct, e.total);
      return "<tr><td>" + esc(new Date(e.ts).toLocaleString()) + "</td><td>" + e.correct + "/" + e.total + "</td><td>" + p + "%</td><td>" +
        (p >= 72 ? UI.tag("At passing level", "success") : UI.tag("Below 72%", "warning")) + "</td></tr>";
    }).join("");
    var setup = UI.panel("New attempt",
      '<div class="field"><label for="exam-domain">Domain</label><select id="exam-domain"><option value="all">All domains (' + all.length + " questions)</option>" +
      program.exam.domains.map(function (d) { return '<option value="' + d.n + '">' + d.n + ". " + esc(d.name) + " (" + (byDom[d.n] || 0) + ")</option>"; }).join("") + "</select></div>" +
      '<div class="field"><label for="exam-count">Number of questions</label><input type="number" id="exam-count" min="1" max="' + all.length + '" value="' + Math.min(30, all.length) + '"></div>' +
      '<p class="check-inline"><input type="checkbox" id="exam-timed" checked><label for="exam-timed">Timed: 2 minutes per question, like the real exam</label></p>' +
      UI.button("Start the exam", { attrs: { id: "exam-start", disabled: !all.length } }));
    var blueprint = UI.panel("Exam blueprint", '<table class="data"><thead><tr><th>Domain</th><th>Weight</th><th>Your score</th></tr></thead><tbody>' +
      program.exam.domains.map(function (d) {
        var x = by[d.n] || {};
        return "<tr><td>" + d.n + ". " + esc(d.name) + "</td><td>" + d.weight + "%</td><td>" + (x.t ? pct(x.c, x.t) + "%" : "—") + "</td></tr>";
      }).join("") + '</tbody></table><p class="small muted">' + esc(program.exam.format) + "</p>");
    var about = UI.panel("About this exam", '<p class="small">' + esc(program.exam.note) + '</p><p><a href="' + esc(program.exam.guide_url) + '" target="_blank" rel="noopener">Read the official exam guide (PDF)</a></p>');
    return UI.sectionHeader("Mock exam") + '<div class="exam-top">' + setup + blueprint + about + "</div>" +
      (history ? '<div style="margin-top:var(--s5)">' + UI.panel("Your attempts", '<div class="table-wrap"><table class="data"><thead><tr><th>When</th><th>Score</th><th>Percent</th><th>Status</th></tr></thead><tbody>' + history + "</tbody></table></div>") + "</div>" : "");
  }
  function startExam() {
    var dom = document.getElementById("exam-domain").value;
    var count = parseInt(document.getElementById("exam-count").value, 10) || 10;
    var timed = document.getElementById("exam-timed").checked;
    var pool = allExamQuestions().filter(function (q) { return dom === "all" || String(q.domain) === dom; });
    for (var i = pool.length - 1; i > 0; i--) { var j = Math.floor(Math.random() * (i + 1)); var t = pool[i]; pool[i] = pool[j]; pool[j] = t; }
    pool = pool.slice(0, Math.max(1, Math.min(count, pool.length)));
    examState = { active: true, qs: pool, i: 0, answers: {}, timed: timed, deadline: timed ? Date.now() + pool.length * 120000 : null };
    render();
  }
  function examQuestionView() {
    var e = examState, q = e.qs[e.i];
    var opts = q.options.map(function (o, oi) {
      var id = "eo" + oi;
      return '<label class="opt" for="' + id + '"><input type="radio" name="exam-opt" id="' + id + '" value="' + oi + '"' + (e.answers[e.i] === oi ? " checked" : "") + "><span>" + rich(o) + "</span></label>";
    }).join("");
    var answered = Object.keys(e.answers).length;
    var map = '<div class="qmap">' + e.qs.map(function (_, i) {
      return '<button type="button" data-jump="' + i + '"' + (e.answers[i] != null ? ' class="answered"' : "") + (i === e.i ? ' aria-current="true"' : "") +
        ' aria-label="Question ' + (i + 1) + (e.answers[i] != null ? ", answered" : "") + '">' + (i + 1) + "</button>";
    }).join("") + "</div>";
    return UI.sectionHeader("Mock exam") + '<div class="exam-layout">' +
      UI.panel("Question " + (e.i + 1) + " of " + e.qs.length,
        '<div class="row" style="margin-bottom:var(--s4)">' + UI.tag(domainName(q.domain)) + (q.scenario ? UI.tag(q.scenario) : "") + "</div>" +
        '<fieldset style="border:0;padding:0;margin:0"><legend class="exam-q">' + rich(q.q) + "</legend>" + opts + "</fieldset>" +
        '<div class="spread" style="margin-top:var(--s5)"><div class="row">' +
        UI.button("Previous", { variant: "ghost", attrs: { id: "exam-prev", disabled: e.i === 0 } }) +
        UI.button("Next", { variant: "dark", icon: "arrow", attrs: { id: "exam-next", disabled: e.i === e.qs.length - 1 } }) + "</div></div>") +
      '<aside class="aside">' + UI.panel("Your attempt", (e.timed ? '<p class="timer" id="exam-timer" aria-live="off"></p>' : "") +
        '<p class="small muted">' + answered + " of " + e.qs.length + " answered. Select a number to jump to a question.</p>" + map +
        '<div style="margin-top:var(--s5)">' + UI.button("Finish and score", { block: true, attrs: { id: "exam-finish" } }) + "</div>") + "</aside></div>";
  }
  function finishExam() {
    var e = examState;
    if (e.timer) clearInterval(e.timer);
    var correct = 0, by = {};
    e.qs.forEach(function (q, i) {
      var ok = e.answers[i] === q.answer;
      if (ok) correct++;
      by[q.domain] = by[q.domain] || { c: 0, t: 0 };
      by[q.domain].t++; if (ok) by[q.domain].c++;
      if (e.answers[i] != null) { state.examAnswers[q.qid] = ok; state.examPicks[q.qid] = e.answers[i]; }
    });
    state.exams.push({ ts: Date.now(), total: e.qs.length, correct: correct, byDomain: by });
    save();
    examState = { finished: true, qs: e.qs, answers: e.answers, correct: correct, by: by };
    render();
  }
  function examResultView() {
    var e = examState, p = pct(e.correct, e.qs.length);
    var doms = Object.keys(e.by).map(function (k) {
      var x = e.by[k], pp = pct(x.c, x.t);
      return '<div class="domain' + (pp >= 72 ? " is-ready" : "") + '"><div class="progress-head"><span>' + k + ". " + esc(domainName(parseInt(k, 10))) + "</span><span>" + x.c + "/" + x.t + "</span></div>" +
        '<div class="progress"><span style="width:' + pp + '%"></span></div></div>';
    }).join("");
    var review = e.qs.map(function (q, i) {
      var a = e.answers[i], ok = a === q.answer;
      return '<div class="quiz-q"><div class="row">' + (ok ? UI.tag("Correct", "success") : UI.tag(a == null ? "Skipped" : "Incorrect", "danger")) +
        UI.tag(domainName(q.domain)) + "</div><p><strong>" + rich(q.q) + "</strong></p>" +
        (a != null && !ok ? '<p class="small">Your answer: ' + rich(q.options[a]) + "</p>" : "") +
        '<p class="small">Correct answer: ' + rich(q.options[q.answer]) + '</p><div class="why">' + rich(q.why || "") + "</div></div>";
    }).join("");
    return UI.sectionHeader("Mock exam result") + '<div class="exam-top">' +
      UI.panel("Score", '<div class="score">' + p + "%</div><p>" + e.correct + " of " + e.qs.length + " correct. " +
        (p >= 72 ? "That's at or above the passing line." : "The passing line is about 72%. Review the explanations, then revisit the matching days.") + "</p>" +
        '<div class="row">' + UI.button("New attempt", { attrs: { id: "exam-again" } }) +
        UI.button("Review my mistakes", { variant: "ghost", href: "#/review" }) + "</div>") +
      UI.panel("By domain", doms) + "</div>" +
      '<h2 style="margin:var(--s6) 0 var(--s4)">Review every question</h2><div class="review-grid">' + review + "</div>";
  }

  // ---------------------------------------------------------------- mistakes

  // The day's first exam task is its main topic, so a day quiz question counts
  // toward that task's domain. Mock-exam questions name their own domain.
  function leadDomain(d) {
    var t = (d.exam_tasks || [])[0];
    return t == null ? 0 : parseInt(String(t).split(".")[0], 10);
  }
  // Every question whose latest answer is wrong: day quiz answers you haven't
  // cleared, and mock-exam questions you missed in your latest attempt with them.
  function mistakes() {
    var out = [];
    days.forEach(function (d) {
      (d.quiz || []).forEach(function (q, qi) {
        var a = (state.quiz[d.id] || {})[qi];
        if (a != null && a !== q.answer) {
          out.push({ key: d.id + "-" + qi, kind: "quiz", day: d, qi: qi, q: q, pick: a, domain: leadDomain(d) });
        }
      });
    });
    allExamQuestions().forEach(function (q) {
      if (state.examAnswers[q.qid] === false) {
        var pick = state.examPicks[q.qid];
        out.push({ key: q.qid, kind: "exam", q: q, pick: pick == null ? null : pick, domain: q.domain });
      }
    });
    return out;
  }
  function mistakeCard(m) {
    var q = m.q;
    var source = m.kind === "quiz" ?
      '<a class="tag" href="' + dayHref(m.day, "quiz") + '">Day ' + m.day.day_number + " quiz</a>" :
      UI.tag("Mock exam") + (q.scenario ? UI.tag(q.scenario) : "");
    var opts = q.options.map(function (o, oi) {
      var id = "rv-" + m.key + "-" + oi;
      return '<label class="opt" for="' + id + '"><input type="radio" name="rv-' + esc(m.key) + '" id="' + id + '" value="' + oi + '" data-retry="' + esc(m.key) + '">' +
        "<span>" + rich(o) + (oi === m.pick ? " " + UI.tag("Your last answer", "danger") : "") + "</span></label>";
    }).join("");
    return '<div class="quiz-q mistake"><div class="row">' + source + "</div>" +
      '<fieldset><legend>' + rich(q.q) + "</legend>" + opts + "</fieldset>" +
      '<details class="answer"' + (reviewOpen[m.key] ? " open" : "") + "><summary>Show the answer</summary>" +
      '<p class="small"><strong>Correct answer:</strong> ' + rich(q.options[q.answer]) + '</p><div class="why">' + rich(q.why || "") + "</div></details></div>";
  }
  function viewReview() {
    var all = mistakes();
    var head = UI.sectionHeader("Review my mistakes", UI.button("Back to progress", { variant: "ghost", href: "#/progress" }));
    var intro = '<p class="muted prose">Every day quiz and mock exam question whose latest answer is wrong, grouped by exam domain. ' +
      "Choose an answer to try again. A correct answer takes the question off this list.</p>";
    if (!all.length) {
      return head + intro + UI.emptyState("Nothing to review", "Questions you get wrong in day quizzes and mock exams appear here.");
    }
    var doms = (program.exam.domains || []).map(function (d) { return { n: d.n, name: d.n + ". " + d.name }; });
    if (all.some(function (m) { return !doms.some(function (d) { return d.n === m.domain; }); })) doms.push({ n: 0, name: "Other questions" });
    var count = function (n) { return all.filter(function (m) { return m.domain === n; }).length; };
    if (reviewFilter !== "all" && !count(reviewFilter)) reviewFilter = "all";
    var chips = UI.chipGroup([{ label: "All domains (" + all.length + ")", value: "all", pressed: reviewFilter === "all" }].concat(
      doms.filter(function (d) { return count(d.n); }).map(function (d) {
        return { label: "Domain " + (d.n || "other") + " (" + count(d.n) + ")", value: String(d.n), pressed: reviewFilter === d.n };
      })), "Filter by domain");
    var groups = doms.filter(function (d) { return count(d.n) && (reviewFilter === "all" || reviewFilter === d.n); }).map(function (d) {
      var ms = all.filter(function (m) { return m.domain === d.n; });
      return '<section class="mistake-group"><h2>' + esc(d.name) + ' <span class="muted">(' + ms.length + ")</span></h2>" +
        '<div class="review-grid">' + ms.map(mistakeCard).join("") + "</div></section>";
    }).join("");
    return head + intro + chips + groups;
  }
  function retryMistake(key, pick) {
    var m = mistakes().filter(function (x) { return x.key === key; })[0];
    if (!m) return;
    var ok = pick === m.q.answer;
    if (m.kind === "quiz") {
      state.quiz[m.day.id] = state.quiz[m.day.id] || {};
      state.quiz[m.day.id][m.qi] = pick;
      markQuizzesDone();
    } else {
      state.examAnswers[m.q.qid] = ok;
      state.examPicks[m.q.qid] = pick;
    }
    if (ok) delete reviewOpen[key]; else reviewOpen[key] = true;
    save();
    toast(ok ? "Correct. That question is off your list." : "Not quite. Read the explanation, then try again.");
    render();
  }

  // ---------------------------------------------------------------- references

  function viewReferences() {
    return UI.sectionHeader("References") + '<p class="muted prose">Every link was checked on 8 December 2026. Each day\'s Learn tab lists the subset to study that day, in order.</p>' +
      '<section class="panel"><div class="md" id="refs-md"><p class="muted">Loading <code>docs/REFERENCES.md</code>...</p></div></section>';
  }
  function loadReferencesMarkdown() {
    fetch("../docs/REFERENCES.md", { cache: "no-store" }).then(function (r) { return r.text(); }).then(function (md) {
      var el = document.getElementById("refs-md");
      if (el) el.innerHTML = renderMarkdown(md.replace(/^# .*\n/, ""));
    }).catch(function () {
      var el = document.getElementById("refs-md");
      if (el) el.innerHTML = "<p>Couldn't load the file. Open <code>docs/REFERENCES.md</code> directly.</p>";
    });
  }
  // A small Markdown renderer for headings, lists, links, bold, and code.
  function renderMarkdown(md) {
    var out = [], lst = null;
    function inline(s) {
      return esc(s)
        .replace(/\[([^\]]+)\]\((https?:[^)\s]+)\)/g, function (_, t, u) { return '<a href="' + u.replace(/&amp;/g, "&") + '" target="_blank" rel="noopener">' + t + "</a>"; })
        .replace(/`([^`]+)`/g, "<code>$1</code>").replace(/\*\*([^*]+)\*\*/g, "<strong>$1</strong>");
    }
    function close() { if (lst) { out.push("</" + lst + ">"); lst = null; } }
    md.split("\n").forEach(function (line) {
      var m;
      if ((m = line.match(/^(#{1,3})\s+(.*)/))) { close(); out.push("<h" + (m[1].length + 1) + ">" + inline(m[2]) + "</h" + (m[1].length + 1) + ">"); }
      else if ((m = line.match(/^\s*[-*]\s+(.*)/))) { if (lst !== "ul") { close(); out.push("<ul>"); lst = "ul"; } out.push("<li>" + inline(m[1]) + "</li>"); }
      else if ((m = line.match(/^\s*\d+\.\s+(.*)/))) { if (lst !== "ol") { close(); out.push("<ol>"); lst = "ol"; } out.push("<li>" + inline(m[1]) + "</li>"); }
      else if (line.trim() === "") { close(); }
      else { close(); out.push("<p>" + inline(line) + "</p>"); }
    });
    close();
    return out.join("\n");
  }

  // ---------------------------------------------------------------- progress

  function viewProgress() {
    var labs = days.filter(function (d) { return d.lab; });
    var passing = labs.filter(labPassed).length;
    var qs = quizStats();
    var overall = Math.round(days.reduce(function (a, d) { return a + dayScore(d); }, 0) / Math.max(1, days.length));
    var n = programDay();
    var behind = behindDays().length;
    var rows = labs.map(function (d) {
      var r = labStatus(d) || {};
      var tag = r.status === "passed" ? UI.tag("Passed", "success") : r.status === "in_progress" ? UI.tag("In progress", "warning") : UI.tag("Not started");
      return '<tr><td><a href="' + dayHref(d, "lab") + '">Day ' + d.day_number + "</a></td><td>" + esc(d.title) + "</td><td>" + (r.total ? r.passed + "/" + r.total : "—") + "</td><td>" + tag +
        "</td><td>" + esc(r.runs || 0) + "</td><td>" + esc(r.first_passed ? r.first_passed.replace("T", " ") : "—") + "</td></tr>";
    }).join("");
    var wrong = mistakes().length;
    return UI.sectionHeader("Progress", UI.button(wrong ? "Review my mistakes (" + wrong + ")" : "Review my mistakes", { variant: "dark", href: "#/review" })) +
      '<div class="stats">' + UI.statTile(overall + "%", "Overall progress") +
        UI.statTile(days.filter(dayDone).length + " / " + days.length, "Days complete") +
        UI.statTile(passing + " / " + labs.length, "Labs passing") +
        UI.statTile(qs.answered ? pct(qs.correct, qs.answered) + "%" : "—", "Quiz accuracy (" + qs.answered + " answered)") +
        UI.statTile(state.exams.length, "Mock exams taken") +
        UI.statTile(n == null ? "—" : behind ? behind + (behind === 1 ? " day" : " days") + " behind" : "On track", "Schedule") + "</div>" +
      '<div class="progress-layout">' +
      UI.panel("Lab test results", '<div class="table-wrap"><table class="data"><thead><tr><th>Day</th><th>Lab</th><th>Tests</th><th>Status</th><th>Runs</th><th>First passed</th></tr></thead><tbody>' +
        rows + '</tbody></table></div><p class="small muted">From <code>progress/progress.json</code>, written by <code>fde.py</code>.</p>') +
      UI.panel("Activity", activityChart()) + "</div>" +
      '<div class="journal-layout">' +
      UI.panel("Add to your journal", '<div class="field"><label for="journal-text">What did you learn, decide, or get stuck on?</label>' +
        '<textarea id="journal-text" maxlength="2000" required aria-describedby="journal-text-error journal-text-hint"></textarea>' +
        '<p class="field-error" id="journal-text-error" hidden></p>' +
        '<p class="small muted" id="journal-text-hint">' + (hosted ? "Saved to your hosted journal. <code>python3 fde.py sync</code> copies it to <code>progress/journal.md</code>." :
          "Saved to <code>progress/journal.md</code>, the same file <code>python3 fde.py log</code> writes.") + ' Each entry is one line, so line breaks become spaces.</p></div>' +
        UI.button("Add entry", { attrs: { id: "journal-add" } })) +
      UI.panel("Journal", '<div id="journal-list">' + journalList() + "</div>") + "</div>";
  }

  // ---------------------------------------------------------------- journal

  var journalMd = null; // progress/journal.md, or "" when it doesn't exist yet.
  function loadJournal() {
    return fetch("../progress/journal.md", { cache: "no-store" })
      .then(function (r) { return r.ok ? r.text() : ""; })
      .catch(function () { return null; })
      .then(function (md) {
        journalMd = md;
        var el = document.getElementById("journal-list");
        if (el) el.innerHTML = journalList();
      });
  }
  // Reads the entries fde.py writes: "## 2026-12-14 (program day 1)" headings,
  // then "- 09:05 text" items. Other lines, such as edits made by hand, join the
  // entry above them.
  function parseJournal(md) {
    var groups = [], g = null;
    (md || "").split("\n").forEach(function (line) {
      var m;
      if ((m = line.match(/^##\s+(\d{4}-\d{2}-\d{2})(?:.*program day (\d+))?/))) {
        g = { date: m[1], day: m[2] ? parseInt(m[2], 10) : null, entries: [] };
        groups.push(g);
      } else if (g && (m = line.match(/^\s*[-*]\s+(?:(\d{1,2}:\d{2})\s+)?(.*)/))) {
        g.entries.push({ time: m[1] || "", text: m[2] });
      } else if (g && line.trim() && !/^#\s/.test(line)) {
        if (g.entries.length) g.entries[g.entries.length - 1].text += " " + line.trim();
        else g.entries.push({ time: "", text: line.trim() });
      }
    });
    return groups;
  }
  // Journal dates and day notes in one list, newest first. A day's notes sit
  // under its newest journal date, or under the day alone if it has none.
  function journalList() {
    if (journalMd === null) return '<p class="muted">Loading <code>progress/journal.md</code>...</p>';
    var groups = parseJournal(journalMd);
    days.forEach(function (d) {
      var note = (state.notes[d.id] || "").trim();
      if (!note) return;
      var home = groups.filter(function (g) { return g.day === d.day_number; }).sort(function (a, b) { return b.date.localeCompare(a.date); })[0];
      if (home) home.notes = note;
      else groups.push({ date: null, day: d.day_number, entries: [], notes: note });
    });
    if (!groups.length) return UI.emptyState("No entries yet", "Add one here, or run python3 fde.py log \"What I learned today\".");
    groups.sort(function (a, b) { return (b.date || "").localeCompare(a.date || "") || (b.day || 0) - (a.day || 0); });
    return '<ol class="journal">' + groups.map(function (g) {
      var d = days.filter(function (x) { return x.day_number === g.day; })[0];
      var title = (g.date ? fmt(parseDay(g.date), true) : "Day notes") +
        (d ? ' · <a href="' + dayHref(d, "notes") + '">Day ' + d.day_number + ", " + esc(d.title) + "</a>" : "");
      return '<li><h3>' + title + "</h3>" +
        (g.entries.length ? '<ul class="journal-entries">' + g.entries.map(function (e) {
          return "<li>" + (e.time ? '<span class="journal-time">' + esc(e.time) + "</span> " : "") + rich(e.text) + "</li>";
        }).join("") + "</ul>" : "") +
        (g.notes ? '<div class="journal-notes"><p class="small muted">Your notes for day ' + g.day + "</p>" +
          g.notes.split(/\n\s*\n/).map(function (para) { return "<p>" + esc(para).replace(/\n/g, "<br>") + "</p>"; }).join("") + "</div>" : "") +
        "</li>";
    }).join("") + "</ol>";
  }
  function addJournal() {
    var box = document.getElementById("journal-text");
    var text = box.value.trim();
    if (!text) { fieldError("journal-text", "Write something first."); box.focus(); return; }
    fieldError("journal-text", "");
    fetch("../api/journal", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ text: text, date: isoDay(new Date()), time: new Date().toTimeString().slice(0, 5), day: programDay() }) })
      .then(function (r) {
        if (!r.ok) throw new Error(r.status);
        box.value = "";
        toast("Added to your journal");
        return loadJournal();
      })
      .catch(function () {
        fieldError("journal-text", hosted ? "Couldn't save the entry. Check your connection, then try again." :
          "Couldn't save the entry. Check that python3 fde.py is still running, then try again.");
      });
  }
  function activityChart() {
    // Counts lab test runs per calendar day from progress.json history, if any.
    var hist = (window.__fdeHistory || []);
    if (!hist.length) return UI.emptyState("No test runs yet", "Run python3 fde.py and save a lab file.");
    var byDate = {};
    hist.forEach(function (h) { var d = h.ts.slice(0, 10); byDate[d] = (byDate[d] || 0) + 1; });
    var keys = Object.keys(byDate).sort().slice(-21);
    var max = Math.max.apply(null, keys.map(function (k) { return byDate[k]; }));
    var w = 420, h = 200, bw = Math.floor((w - 20) / Math.max(keys.length, 1)) - 4;
    var bars = keys.map(function (k, i) {
      var bh = Math.max(2, Math.round((h - 30) * byDate[k] / max));
      var x = 10 + i * (bw + 4);
      return '<rect x="' + x + '" y="' + (h - 20 - bh) + '" width="' + bw + '" height="' + bh + '" rx="4" fill="var(--ink)"><title>' + k + ": " + byDate[k] + " test runs</title></rect>" +
        '<text x="' + (x + bw / 2) + '" y="' + (h - 6) + '" text-anchor="middle">' + k.slice(5) + "</text>";
    }).join("");
    return '<svg class="chart" viewBox="0 0 ' + w + " " + h + '" width="100%" role="img" aria-label="Test runs per day for the last ' + keys.length + ' active days">' + bars + "</svg>";
  }

  // ---------------------------------------------------------------- settings and help

  function viewSettings() {
    return UI.sectionHeader("Settings") + '<div class="settings">' +
      UI.panel("Profile", '<div class="field"><label for="set-name">Display name</label><input type="text" id="set-name" required aria-describedby="set-name-error" value="' + esc((plan && plan.name) || state.settings.name) + '" placeholder="Your name">' +
        '<p class="field-error" id="set-name-error" hidden></p></div>' +
        '<p class="small muted">Shown in the top bar.' + (hosted ? "" : " Stored only in this browser.") + "</p>" + UI.button("Save name", { attrs: { id: "save-name" } }) +
        (profile ? '<p class="small muted">Signed in as <strong>' + esc(profile) + '</strong>. Your progress, plan, and journal are saved to your own profile.</p>' +
          UI.button("Sign out", { variant: "ghost", href: "/cdn-cgi/access/logout" }) : "")) +
      UI.panel("Study plan", plan ? "<p>" + esc(planSummary(plan)) + "</p><p>Projected finish: <strong>" + esc(fmt(sched[TOTAL_DAYS].end, true)) + "</strong></p>" +
        UI.button("Edit my plan", { href: "#/welcome" }) : "<p>No plan yet.</p>" + UI.button("Set up my plan", { href: "#/welcome" })) +
      UI.panel("Back up your browser progress", '<p class="small muted">Checklists, quiz answers, scenario answers, notes, and mock exams live in this browser. Export them to move to another browser or machine.</p>' +
        '<div class="row">' + UI.button("Export", { variant: "dark", attrs: { id: "export" } }) +
        '<label class="btn btn--ghost" for="import-file">Import</label><input type="file" id="import-file" accept="application/json" class="sr-only">' +
        UI.button("Reset browser progress", { variant: "ghost", attrs: { id: "reset-all" } }) + "</div>") + "</div>";
  }

  function viewHelp() {
    return UI.sectionHeader("How it works") + '<div class="settings">' +
      UI.panel("The program", list(program.how_it_works) + '<p class="small muted">' + esc(program.progression_rationale) + "</p>") +
      UI.panel("Your daily routine", list([
        "Run `python3 fde.py` in the project folder. It opens this dashboard and reruns lab tests when you save.",
        "Open the day from **Continue**. Read the **Brief** first: know what the customer needs before you open a doc.",
        "Work through **Learn**, then the **Lab**, then the **Quiz**. Each tab gets a check mark when it's done.",
        "Open the **Solution** only after you try the lab, and note one thing you'd do differently.",
        "Write one sentence in **Notes** or with `python3 fde.py log`."
      ], true)) +
      UI.panel("Academy " + program.academy.path_name, '<p class="small muted">' + esc(program.academy.note) + "</p>" +
        '<ul class="checklist path">' + program.academy.courses.map(function (c) {
          return '<li class="check-row"><span class="meta">' + c.n + '.</span><span style="flex:1"><a href="' + esc(c.url) + '" target="_blank" rel="noopener">' + esc(c.title) + "</a>" +
            (c.access && c.access !== "public" ? '<small class="muted" style="display:block">' + esc(c.access) + "</small>" : "") + '</span><span class="meta">' + c.minutes + " min</span></li>";
        }).join("") + "</ul>") + "</div>";
  }

  // ---------------------------------------------------------------- setup

  var WEEKDAYS = ["Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"];
  var TIMES = { morning: "mornings", afternoon: "afternoons", evening: "evenings", flexible: "any time of day" };

  // Shows or clears the error under a field. The field points to it with
  // aria-describedby, so screen readers announce it with the field.
  function fieldError(id, msg) {
    var el = document.getElementById(id), err = document.getElementById(id + "-error");
    if (!el || !err) return;
    err.textContent = msg; err.hidden = !msg;
    if (msg) el.setAttribute("aria-invalid", "true"); else el.removeAttribute("aria-invalid");
  }

  function planSummary(p) {
    var ds = [1, 2, 3, 4, 5, 6, 0].filter(function (i) { return p.study_days[i]; }).map(function (i) { return WEEKDAYS[i]; });
    return p.hours + " hours on " + ds.join(", ") + (p.time && TIMES[p.time] ? ", " + TIMES[p.time] : "") + ".";
  }
  function draftPlan() {
    var start = document.getElementById("p-start").value || isoDay(new Date());
    var weeksN = parseInt(document.getElementById("p-weeks").value, 10) || 3;
    return {
      name: document.getElementById("p-name").value.trim(), start: start,
      deadline: isoDay(addDays(parseDay(start), weeksN * 7 - 1)), weeks: weeksN,
      study_days: [0, 1, 2, 3, 4, 5, 6].map(function (i) { return document.getElementById("p-d" + i).checked; }),
      hours: parseFloat(document.getElementById("p-hours").value) || 3,
      time: document.getElementById("p-time").value
    };
  }
  function planPreview(p) {
    var need = totalHours(), sessions = 0, deadline = parseDay(p.deadline);
    for (var d = parseDay(p.start); d <= deadline; d = addDays(d, 1)) if (p.study_days[d.getDay()]) sessions++;
    if (!sessions) return UI.emptyState("Pick at least one study day", "The schedule needs days to work with.");
    var s = buildSchedule(p), finish = s[TOTAL_DAYS].end, fits = finish <= deadline;
    var perWeek = p.study_days.filter(Boolean).length * p.hours;
    var spare = Math.round((deadline - finish) / 86400000);
    var advice;
    if (fits) {
      advice = spare >= 3 ? "You finish " + spare + " days before your deadline. Keep the spare days for review and a second mock exam." :
        "This fits, with little room to spare. If you miss a session, add an hour to the next one.";
    } else {
      var hrs = Math.ceil((need / sessions) * 2) / 2, daysPerWeek = Math.ceil(need / p.hours / p.weeks);
      advice = "This plan needs about " + Math.round(need - sessions * p.hours) + " more hours than your window has. " +
        (hrs <= 12 ? "To finish on time, study " + hrs + " hours on each study day" : "To finish on time, extend your deadline") +
        (daysPerWeek <= 7 ? ", or study " + daysPerWeek + " days a week at " + p.hours + " hours." : ".");
    }
    var weekRows = weeks.map(function (w) {
      var wd = days.filter(function (d) { return d.week === w.week; });
      return "<tr><td>" + weekTag(w.week) + "</td><td>" + esc(w.title) + "</td><td>" + esc(fmt(s[wd[0].day_number].start)) + " to " +
        esc(fmt(s[wd[wd.length - 1].day_number].end)) + "</td></tr>";
    }).join("");
    return '<div class="stats">' + UI.statTile(need + " h", "Program length") + UI.statTile(perWeek + " h", "Your hours a week") +
      UI.statTile(sessions, "Study days before your deadline") + UI.statTile(fmt(finish), "Projected finish") + "</div>" +
      '<div class="row" style="margin:var(--s5) 0 var(--s3)">' + (fits ? UI.tag("Fits your deadline", "success") : UI.tag("Doesn't fit yet", "warning")) +
      UI.tag("Deadline " + fmt(deadline)) + "</div><p>" + esc(advice) + "</p>" +
      '<div class="table-wrap"><table class="data"><thead><tr><th>Week</th><th>Theme</th><th>Your dates</th></tr></thead><tbody>' + weekRows + "</tbody></table></div>" +
      '<p class="small muted">A long program day can span two sessions, and short ones can share a session. Labs, quizzes, and scenarios stay in the same order.</p>';
  }
  function viewWelcome() {
    // The defaults fit the program with spare days: 5 weeks, Monday to Friday, 6 hours a day.
    var p = plan || { name: state.settings.name || "", start: isoDay(new Date()), weeks: 5, study_days: [0, 1, 1, 1, 1, 1, 0], hours: 6, time: "evening" };
    var dayPick = [1, 2, 3, 4, 5, 6, 0].map(function (i) {
      return '<label class="daypick"><input type="checkbox" id="p-d' + i + '"' + (p.study_days[i] ? " checked" : "") + "><span>" + WEEKDAYS[i] + "</span></label>";
    }).join("");
    var form = UI.panel(plan ? "Edit your plan" : "Welcome", (plan ? "" : '<p class="muted">Answer four questions. The program fits its ' + totalHours() +
      " hours of study to your time, and every date in the dashboard follows your plan.</p>") +
      '<div class="field"><label for="p-name">1. What should we call you?</label><input type="text" id="p-name" autocomplete="given-name" required aria-describedby="p-name-error" value="' + esc(p.name || "") + '" placeholder="Your name">' +
      '<p class="field-error" id="p-name-error" hidden></p></div>' +
      '<div class="field"><label for="p-weeks">2. How long do you have?</label><div class="row"><select id="p-weeks">' +
      [1, 2, 3, 4, 5, 6, 8, 10, 12].map(function (n) { return '<option value="' + n + '"' + (n === (p.weeks || 5) ? " selected" : "") + ">" + n + " week" + (n > 1 ? "s" : "") + "</option>"; }).join("") +
      '</select><span class="muted small">starting</span><label for="p-start" class="sr-only">Start date</label><input type="date" id="p-start" value="' + esc(p.start) + '"></div></div>' +
      '<fieldset class="field" id="p-days" aria-describedby="p-days-error"><legend>3. Which days can you study?</legend><div class="row">' + dayPick + "</div>" +
      '<p class="field-error" id="p-days-error" hidden></p></fieldset>' +
      '<div class="field"><label for="p-hours">4. How many hours on each study day? <strong id="p-hours-out">' + p.hours + ' h</strong></label>' +
      '<input type="range" id="p-hours" min="1" max="10" step="0.5" value="' + p.hours + '"></div>' +
      '<div class="field"><label for="p-time">When do you usually study? (optional)</label><select id="p-time">' +
      Object.keys(TIMES).map(function (k) { return '<option value="' + k + '"' + (p.time === k ? " selected" : "") + ">" + k.charAt(0).toUpperCase() + k.slice(1) + "</option>"; }).join("") +
      "</select></div>" + '<div class="row">' + UI.button(plan ? "Save my plan" : "Build my plan", { attrs: { id: "p-save" } }) +
      (plan ? UI.button("Cancel", { variant: "ghost", href: "#/" }) : "") + "</div>");
    return UI.sectionHeader(plan ? "Your study plan" : "Set up your study plan") +
      '<div class="setup">' + form + '<section class="panel" aria-live="polite"><div class="panel-head"><h2>Your schedule</h2></div><div id="p-preview"></div></section></div>';
  }
  function savePlan(p) {
    return fetch("../api/plan", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(p) })
      .then(function (r) { if (!r.ok) throw new Error("save failed"); })
      .catch(function () { toast(hosted ? "Saved in this browser only. Check your connection, then save your plan again." :
        "Saved in this browser only. Restart python3 fde.py so the terminal can use your plan."); })
      .then(function () { plan = p; state.plan = p; state.settings.name = p.name; save(); });
  }

  // ---------------------------------------------------------------- events

  function bind(view, parts) {
    var root = document.getElementById("view");
    root.querySelectorAll("[data-copy]").forEach(function (b) {
      b.addEventListener("click", function () {
        navigator.clipboard.writeText(b.getAttribute("data-copy")).then(function () { toast("Copied"); });
      });
    });
    root.querySelectorAll("[data-course]").forEach(function (c) {
      c.addEventListener("change", function () { state.courses[c.getAttribute("data-course")] = c.checked; save(); render(); });
    });
    root.querySelectorAll("[data-bookmark]").forEach(function (b) {
      b.addEventListener("click", function (e) {
        e.preventDefault();
        var k = b.getAttribute("data-bookmark");
        state.bookmarks[k] = !state.bookmarks[k]; save();
        b.setAttribute("aria-pressed", state.bookmarks[k] ? "true" : "false");
        toast(state.bookmarks[k] ? "Bookmarked" : "Bookmark removed");
      });
    });

    if (view === "review") {
      root.querySelectorAll("[data-filter]").forEach(function (c) {
        c.addEventListener("click", function () {
          var v = c.getAttribute("data-filter");
          reviewFilter = v === "all" ? "all" : parseInt(v, 10);
          render();
        });
      });
      root.querySelectorAll("input[data-retry]").forEach(function (r) {
        r.addEventListener("change", function () { retryMistake(r.getAttribute("data-retry"), +r.value); });
      });
    }
    if (view === "home") {
      root.querySelectorAll("[data-filter]").forEach(function (c) {
        c.addEventListener("click", function () {
          var v = c.getAttribute("data-filter");
          homeFilter = v === "all" ? "all" : parseInt(v, 10);
          render();
        });
      });
    }
    if (view === "week") {
      root.querySelectorAll("[data-filter]").forEach(function (c) {
        c.addEventListener("click", function () { location.hash = "#/week/" + c.getAttribute("data-filter").replace("week-", ""); });
      });
    }

    if (view === "day") {
      var d = dayById[parts[1]];
      UI.bindTabs(root, function (id) { history.replaceState(null, "", dayHref(d, id)); });
      function toggle(selector, attr, bucket) {
        root.querySelectorAll(selector).forEach(function (c) {
          c.addEventListener("change", function () {
            var a = state[bucket][d.id] = state[bucket][d.id] || [];
            a[+c.getAttribute(attr)] = c.checked; save(); renderInPlace();
          });
        });
      }
      toggle("[data-step]", "data-step", "steps");
      toggle("[data-read]", "data-read", "reads");
      root.querySelectorAll("input[data-q]").forEach(function (r) {
        r.addEventListener("change", function () {
          var m = state.quiz[d.id] = state.quiz[d.id] || {};
          m[+r.getAttribute("data-q")] = +r.value; markQuizzesDone(); save(); render();
        });
      });
      var qr = document.getElementById("quiz-reset");
      if (qr) qr.addEventListener("click", function () { delete state.quiz[d.id]; save(); render(); });
      var ss = document.getElementById("show-solution");
      if (ss) ss.addEventListener("click", function () { state.solutionsSeen[d.id] = true; save(); render(); });
      var note = document.getElementById("day-note");
      if (note) note.addEventListener("input", function () { state.notes[d.id] = note.value; save(); });
    }

    if (view === "scenarios" && parts[1]) {
      var sid = parts[1];
      var my = state.scenarios[sid] = state.scenarios[sid] || {};
      var ta = document.getElementById("scenario-answer");
      if (ta) ta.addEventListener("input", function () { my.answer = ta.value; save(); });
      root.querySelectorAll("[data-rubric]").forEach(function (c) {
        // Updates the score in place: a full render would move focus and the
        // scroll position while you work down the rubric.
        c.addEventListener("change", function () {
          my.rubric = my.rubric || []; my.rubric[+c.getAttribute("data-rubric")] = c.checked; save();
          var sc = scenarioScore(allScenarios().filter(function (x) { return x.id === sid; })[0] || {}, my);
          var out = document.getElementById("scenario-score");
          if (out) out.innerHTML = UI.tag(sc.got + " of " + sc.max + " points", "ink");
        });
      });
      var rv = document.getElementById("reveal-model");
      if (rv) rv.addEventListener("click", function () { my.revealed = true; save(); render(); });
    }

    if (view === "exam") {
      var st = document.getElementById("exam-start");
      if (st) st.addEventListener("click", startExam);
      var again = document.getElementById("exam-again");
      if (again) again.addEventListener("click", function () { examState = null; render(); });
      if (examState && examState.active) {
        root.querySelectorAll('input[name="exam-opt"]').forEach(function (r) {
          r.addEventListener("change", function () { examState.answers[examState.i] = +r.value; render(); });
        });
        root.querySelectorAll("[data-jump]").forEach(function (b) {
          b.addEventListener("click", function () { examState.i = +b.getAttribute("data-jump"); render(); });
        });
        var pv = document.getElementById("exam-prev"), nx = document.getElementById("exam-next"), fin = document.getElementById("exam-finish");
        if (pv) pv.addEventListener("click", function () { examState.i--; render(); });
        if (nx) nx.addEventListener("click", function () { examState.i++; render(); });
        if (fin) fin.addEventListener("click", finishExam);
        if (examState.timed) {
          var tick = function () {
            var el = document.getElementById("exam-timer");
            var left = Math.max(0, examState.deadline - Date.now());
            if (el) el.textContent = Math.floor(left / 60000) + ":" + ("0" + Math.floor((left % 60000) / 1000)).slice(-2) + " left";
            if (!left) finishExam();
          };
          tick();
          if (!examState.timer) examState.timer = setInterval(tick, 1000);
        }
      }
    }

    if (view === "welcome") {
      var upd = function () {
        var hv = document.getElementById("p-hours").value;
        document.getElementById("p-hours-out").textContent = hv + " h";
        document.getElementById("p-preview").innerHTML = planPreview(draftPlan());
      };
      root.querySelectorAll("input, select").forEach(function (el) { el.addEventListener("input", upd); el.addEventListener("change", upd); });
      upd();
      // Errors clear as soon as you fix them.
      document.getElementById("p-name").addEventListener("input", function () { if (this.value.trim()) fieldError("p-name", ""); });
      document.getElementById("p-days").addEventListener("change", function () { if (draftPlan().study_days.some(Boolean)) fieldError("p-days", ""); });
      document.getElementById("p-save").addEventListener("click", function () {
        var p = draftPlan(), first = null;
        if (!p.name) { fieldError("p-name", "Enter your name."); first = first || document.getElementById("p-name"); }
        if (!p.study_days.some(Boolean)) { fieldError("p-days", "Pick at least one study day."); first = first || document.getElementById("p-d1"); }
        if (first) { first.focus(); return; }
        savePlan(p).then(function () { toast("Plan saved"); location.hash = "#/"; });
      });
    }

    if (view === "progress") {
      var ja = document.getElementById("journal-add");
      if (ja) ja.addEventListener("click", addJournal);
    }
    if (view === "settings") {
      var sn = document.getElementById("save-name");
      if (sn) sn.addEventListener("click", function () {
        var nameInput = document.getElementById("set-name");
        if (!nameInput.value.trim()) { fieldError("set-name", "Enter your name."); nameInput.focus(); return; }
        fieldError("set-name", "");
        state.settings.name = nameInput.value.trim(); save();
        if (plan) { var np = Object.assign({}, plan, { name: state.settings.name }); savePlan(np).then(render); } else render();
        toast("Name saved");
      });
      var setStart = document.getElementById("set-start");
      if (setStart) setStart.addEventListener("click", function () {
        state.startDate = document.getElementById("start-date").value || new Date().toISOString().slice(0, 10);
        save(); toast("Start date saved"); render();
      });
      var ex = document.getElementById("export");
      if (ex) ex.addEventListener("click", function () {
        var blob = new Blob([JSON.stringify(state, null, 2)], { type: "application/json" });
        var a = document.createElement("a");
        a.href = URL.createObjectURL(blob); a.download = "fde-browser-progress.json"; a.click();
      });
      var imp = document.getElementById("import-file");
      if (imp) imp.addEventListener("change", function () {
        var f = imp.files[0]; if (!f) return;
        f.text().then(function (t) { state = Object.assign(emptyState(), JSON.parse(t)); save(); toast("Progress imported"); render(); })
          .catch(function () { toast("That file isn't a valid export"); });
      });
      var rs = document.getElementById("reset-all");
      if (rs) rs.addEventListener("click", function () {
        rs.textContent = "Select again to confirm";
        rs.addEventListener("click", function () { state = emptyState(); save(); toast("Browser progress reset"); render(); }, { once: true });
      }, { once: true });
    }
  }

  // Shell events are bound once, because the top bar and rail re-render on every view.
  function bindShell() {
    var pop = document.getElementById("alerts");
    function closeAlerts() {
      if (pop.hidden) return;
      pop.hidden = true;
      var b = document.querySelector('[data-action="alerts"]');
      if (b) { b.setAttribute("aria-expanded", "false"); b.focus(); }
    }
    document.addEventListener("click", function (e) {
      var b = e.target.closest('[data-action="alerts"]');
      if (b) {
        if (pop.hidden) { renderAlerts(); pop.hidden = false; b.setAttribute("aria-expanded", "true"); var f = pop.querySelector("a"); if (f) f.focus(); }
        else closeAlerts();
        return;
      }
      if (!pop.hidden && !pop.contains(e.target)) closeAlerts();
    });
    pop.addEventListener("click", function (e) { if (e.target.closest("a")) pop.hidden = true; });
    document.addEventListener("keydown", function (e) { if (e.key === "Escape") closeAlerts(); });
  }

  // ---------------------------------------------------------------- polling

  function setSync() {
    var el = document.getElementById("sync-status");
    if (el) el.textContent = syncText;
    var hint = document.getElementById("sync-hint");
    if (hint) hint.innerHTML = hosted ? "To update these results, run your lab tests on your computer, then run <code>python3 fde.py sync</code>." :
      watching === true ? "Tests rerun each time you save a lab file. This page shows the results within 5 seconds." :
      watching === false ? "Tests don't rerun when you save. To turn that on, stop this server and run <code>python3 fde.py</code>." :
      "To rerun tests each time you save a lab file, run <code>python3 fde.py</code>.";
  }

  // Re-renders only when it won't interrupt you: not mid-exam and not while typing.
  function canRerender() {
    var a = document.activeElement;
    var typing = a && /TEXTAREA|INPUT|SELECT/.test(a.tagName) && a.type !== "checkbox" && a.type !== "radio";
    return !(examState && examState.active) && !typing;
  }

  // Asks before reloading, so an update never throws away an answer you're typing.
  function showUpdate() {
    var bar = document.getElementById("update-bar");
    if (!bar || !bar.hidden) return;
    bar.innerHTML = "<p><strong>This dashboard was updated.</strong> Reload to use the new version. " +
      (examState && examState.active ? "Finish your mock exam first: an exam in progress isn't saved." : "Your progress is saved.") + "</p>" +
      UI.button("Reload now", { variant: "dark", attrs: { id: "update-reload" } });
    bar.hidden = false;
    document.getElementById("update-reload").addEventListener("click", function () { location.reload(); });
  }

  function refreshProgress(initial) {
    var labs = fetchJSON("../progress/progress.json").then(function (p) {
      var changed = JSON.stringify(p.labs || {}) !== JSON.stringify(labResults) || (p.start_date || null) !== serverStart;
      labResults = p.labs || {};
      serverStart = p.start_date || null;
      window.__fdeHistory = p.history || [];
      var last = (p.history || []).slice(-1)[0];
      syncText = last ? "Last test run " + last.ts.replace("T", " ") : "No test runs yet.";
      return changed;
    }).catch(function () {
      // The file is gone, for example after a reset, so drop the old results too.
      var changed = Object.keys(labResults).length > 0 || serverStart !== null;
      labResults = {}; serverStart = null; window.__fdeHistory = [];
      syncText = "No test runs yet.";
      return changed;
    });
    // Picks up progress saved in another window, such as a reset, if it's newer than this one.
    var browser = initial ? Promise.resolve(false) : fetchJSON("../progress/state.json").then(function (s) {
      if (!s || (s.updated || 0) <= (state.updated || 0) || !canRerender()) return false;
      adoptState(s);
      return true;
    }).catch(function () { return false; });
    // Notices when the dashboard or curriculum files change under an open page.
    var status = initial ? Promise.resolve() : fetchJSON("../api/status").then(function (s) {
      watching = !!s.watching;
      if (appVersion && s.version && s.version !== appVersion) showUpdate();
    }).catch(function () {});
    return Promise.all([labs, browser, status]).then(function (r) {
      setSync();
      if ((r[0] || r[1]) && !initial && canRerender()) render();
    });
  }

  function init() {
    var view = document.getElementById("view");
    if (location.protocol === "file:") {
      view.innerHTML = UI.panel("Start the local server", "<p>Browsers block the dashboard from reading local files. In the project folder, run <code>python3 fde.py</code>.</p>");
      return;
    }
    // The hosted version says who signed in. Each person's browser copy gets its
    // own key, so on a shared computer one person's progress never reaches
    // another person's profile.
    fetchJSON("../api/status").then(function (s) {
      watching = !!s.watching; hosted = !!s.hosted; appVersion = s.version || null;
      if (hosted && s.user) {
        profile = s.user;
        STORE_KEY = "fde.v1:" + profile;
        state = loadState();
        lastStamp = state.updated || 0;
      }
    }).catch(function () {}).then(function () {
      return fetchJSON("../curriculum/program.json");
    }).then(function (p) {
      program = p;
      return Promise.all(p.weeks.map(function (w) {
        return fetchJSON("../curriculum/" + w.file).catch(function () { return null; });
      }));
    }).then(function (ws) {
      weeks = ws.filter(Boolean).sort(function (a, b) { return a.week - b.week; });
      weeks.forEach(function (w) {
        (w.days || []).forEach(function (d) { d.week = w.week; days.push(d); dayById[d.id] = d; });
      });
      days.sort(function (a, b) { return a.day_number - b.day_number; });
      return fetchJSON("../progress/plan.json").then(function (p) { plan = p; }).catch(function () { plan = state.plan || null; });
    }).then(function () {
      // Keep whichever copy of your progress is newer: this browser's or the file's.
      return fetchJSON("../progress/state.json").catch(function () { return null; }).then(function (s) {
        var mine = state.updated || 0, theirs = (s && s.updated) || 0;
        if (s && theirs > mine) adoptState(s);
        else if ((!s || mine > theirs) && localStorage.getItem(STORE_KEY)) pushState();
      });
    }).then(function () {
      // Progress saved before quizDone existed: record quizzes already fully answered.
      if (markQuizzesDone()) save();
    }).then(function () {
      return refreshProgress(true);
    }).then(function () {
      bindShell();
      render();
      window.addEventListener("hashchange", function () { render(); window.scrollTo(0, 0); });
      // Skips checks while the tab is hidden, and checks at once when you come back.
      setInterval(function () { if (!document.hidden) refreshProgress(false); }, hosted ? HOSTED_POLL_MS : POLL_MS);
      document.addEventListener("visibilitychange", function () { if (!document.hidden) refreshProgress(false); });
    }).catch(function (e) {
      view.innerHTML = UI.panel("Couldn't load the curriculum", "<p>" + esc(e.message) + "</p>");
    });
  }

  init();
})();
