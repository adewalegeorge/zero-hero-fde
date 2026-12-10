/* FDE learning environment dashboard. Plain JavaScript, no build step.
 *
 * Data sources:
 *   ../curriculum/program.json and week1-3.json   The curriculum (read-only).
 *   ../progress/progress.json                     Lab test results written by fde.py.
 *   localStorage["fde.v1"]                         Your checklists, quiz answers, scenario
 *                                                  answers, and mock exam attempts.
 */
(function () {
  "use strict";

  var STORE_KEY = "fde.v1";
  var TOTAL_DAYS = 21;
  var POLL_MS = 5000;

  var program = null;
  var weeks = [];
  var days = [];          // Every day, in program order.
  var dayById = {};
  var labResults = {};    // From progress.json.
  var serverStart = null; // Start date from progress.json, if set.
  var examState = null;   // The mock exam in progress.

  // ---------------------------------------------------------------- state

  function loadState() {
    try {
      var s = JSON.parse(localStorage.getItem(STORE_KEY) || "{}");
      return Object.assign(emptyState(), s);
    } catch (e) {
      return emptyState();
    }
  }
  function emptyState() {
    return { startDate: null, steps: {}, reads: {}, quiz: {}, scenarios: {}, exams: [],
             examAnswers: {}, courses: {}, solutionsSeen: {}, notes: {} };
  }
  var state = loadState();
  function save() { localStorage.setItem(STORE_KEY, JSON.stringify(state)); }

  // ---------------------------------------------------------------- helpers

  function esc(s) {
    return String(s == null ? "" : s)
      .replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;").replace(/'/g, "&#39;");
  }
  // Renders the small markup subset the curriculum uses: **bold** and `code`.
  function rich(s) {
    return esc(s)
      .replace(/`([^`]+)`/g, "<code>$1</code>")
      .replace(/\*\*([^*]+)\*\*/g, "<strong>$1</strong>");
  }
  function pct(n, d) { return d ? Math.round((100 * n) / d) : 0; }
  function meter(p, ok) {
    return '<div class="meter' + (ok ? " ok" : "") + '" role="progressbar" aria-valuemin="0" aria-valuemax="100" aria-valuenow="' +
      p + '"><i style="width:' + p + '%"></i></div>';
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
  function startDate() { return serverStart || state.startDate; }
  function programDay() {
    var s = startDate();
    if (!s) return null;
    var start = new Date(s + "T00:00:00");
    var today = new Date(); today.setHours(0, 0, 0, 0);
    return Math.floor((today - start) / 86400000) + 1;
  }
  function dateForDay(n) {
    var s = startDate();
    if (!s) return null;
    var d = new Date(s + "T00:00:00");
    d.setDate(d.getDate() + n - 1);
    return d.toLocaleDateString(undefined, { weekday: "short", day: "numeric", month: "short" });
  }
  function typeBadge(t) {
    var cls = { lab: "info", scenario: "warn", capstone: "accent", review: "" }[t] || "";
    return '<span class="badge ' + cls + '">' + esc(t || "lab") + "</span>";
  }
  function domainName(n) {
    var d = (program.exam.domains || []).filter(function (x) { return x.n === n; })[0];
    return d ? d.name : "Domain " + n;
  }

  // ---------------------------------------------------------------- scoring

  function labStatus(day) {
    if (!day.lab) return null;
    return labResults[day.lab.id] || null;
  }
  function dayScore(day) {
    var parts = [];
    var steps = day.steps || [], reads = day.learn || [], quiz = day.quiz || [];
    var st = state.steps[day.id] || [], rd = state.reads[day.id] || [], qz = state.quiz[day.id] || {};
    if (steps.length) parts.push({ w: day.lab ? 20 : 40, v: steps.filter(function (_, i) { return st[i]; }).length / steps.length });
    if (reads.length) parts.push({ w: 20, v: reads.filter(function (_, i) { return rd[i]; }).length / reads.length });
    if (quiz.length) parts.push({ w: day.lab ? 20 : 40, v: Object.keys(qz).length / quiz.length });
    if (day.lab) {
      var r = labStatus(day);
      parts.push({ w: 40, v: r && r.total ? r.passed / r.total : 0 });
    }
    var tw = parts.reduce(function (a, p) { return a + p.w; }, 0);
    if (!tw) return 0;
    return Math.round((100 * parts.reduce(function (a, p) { return a + p.w * p.v; }, 0)) / tw);
  }
  function quizStats() {
    var answered = 0, correct = 0, total = 0;
    days.forEach(function (d) {
      (d.quiz || []).forEach(function (q, i) {
        total++;
        var a = (state.quiz[d.id] || {})[i];
        if (a != null) { answered++; if (a === q.answer) correct++; }
      });
    });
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
      var doms = {};
      (d.exam_tasks || []).forEach(function (t) { doms[parseInt(String(t).split(".")[0], 10)] = true; });
      (d.quiz || []).forEach(function (q, i) {
        var a = (state.quiz[d.id] || {})[i];
        if (a == null) return;
        Object.keys(doms).forEach(function (k) { if (by[k]) { by[k].t++; if (a === q.answer) by[k].c++; } });
      });
    });
    return by;
  }

  // ---------------------------------------------------------------- views

  function render() {
    var hash = location.hash.replace(/^#\/?/, "");
    var parts = hash.split("/");
    var view = parts[0] || "home";
    document.querySelectorAll("nav a").forEach(function (a) {
      var nav = a.getAttribute("data-nav");
      var current = nav === view || (nav === "week" && view === "day");
      if (current) a.setAttribute("aria-current", "page"); else a.removeAttribute("aria-current");
    });
    var main = document.getElementById("main");
    if (view !== "exam" && examState && examState.timer) { clearInterval(examState.timer); examState.timer = null; }
    var html;
    if (view === "day" && dayById[parts[1]]) html = viewDay(dayById[parts[1]]);
    else if (view === "week") html = viewWeek(parseInt(parts[1], 10) || 1);
    else if (view === "scenarios") html = viewScenarios(parts[1]);
    else if (view === "exam") html = viewExam();
    else if (view === "references") html = viewReferences();
    else if (view === "progress") html = viewProgress();
    else html = viewHome();
    main.innerHTML = html;
    bind(view, parts);
    if (view === "references") loadReferencesMarkdown();
  }

  function viewHome() {
    var n = programDay();
    var shown = n == null ? null : Math.max(1, Math.min(n, TOTAL_DAYS));
    var labsAll = days.filter(function (d) { return d.lab; });
    var labsDone = labsAll.filter(function (d) { var r = labStatus(d); return r && r.status === "passed"; });
    var due = n == null ? [] : labsAll.filter(function (d) { return d.day_number < n; });
    var behind = due.filter(function (d) { var r = labStatus(d); return !(r && r.status === "passed"); });
    var qs = quizStats();
    var overall = Math.round(days.reduce(function (a, d) { return a + dayScore(d); }, 0) / Math.max(1, days.length));
    var today = shown ? days.filter(function (d) { return d.day_number === shown; })[0] : null;

    var schedule;
    if (n == null) {
      schedule = '<p>Set a start date to turn on the schedule tracker.</p>' +
        '<div class="row"><label for="start-date" class="sr-only">Start date</label><input type="date" id="start-date">' +
        '<button class="primary" id="set-start">Start the program</button></div>' +
        '<p class="small muted">Or run <code>python3 fde.py start</code> in a terminal.</p>';
    } else if (n < 1) {
      schedule = "<p>Your program starts in " + (1 - n) + " day(s).</p>";
    } else if (behind.length) {
      schedule = '<p><span class="badge bad">Behind schedule</span> ' + behind.length + " lab(s) were due before today: " +
        behind.map(function (d) { return '<a href="#/day/' + d.id + '">' + d.id + "</a>"; }).join(", ") +
        ".</p><p class=\"small muted\">Do the oldest lab first. Each lab builds on the one before it.</p>";
    } else {
      schedule = '<p><span class="badge ok">On track</span> Every lab due before today passes its tests.</p>';
    }

    var todayCard = today ?
      '<div class="card lead"><div class="eyebrow">Today · day ' + shown + " of " + TOTAL_DAYS + "</div>" +
      "<h1>" + esc(today.title) + "</h1>" +
      '<p class="muted">' + rich((today.story || {}).ask || "") + "</p>" +
      '<div class="row">' + typeBadge(today.type) + '<span class="badge">' + esc(today.hours || "?") + ' hours</span>' +
      '<a class="btn primary" href="#/day/' + today.id + '">Open today\'s plan</a></div></div>' :
      '<div class="card lead"><div class="eyebrow">Welcome</div><h1>' + esc(program.title) + "</h1><p>" + esc(program.subtitle) +
      '</p><a class="btn primary" href="#/day/w1d1">Start with day 1</a></div>';

    var stats = '<div class="card"><div class="spread"><h2>Your progress</h2><span class="big-number">' + overall + '%</span></div>' +
      meter(overall) +
      '<div class="stat-row" style="margin-top:0.9rem">' +
      '<div class="stat"><b>' + labsDone.length + "/" + labsAll.length + '</b><span>labs passing</span></div>' +
      '<div class="stat"><b>' + qs.correct + "/" + qs.answered + '</b><span>quiz answers correct</span></div>' +
      '<div class="stat"><b>' + state.exams.length + '</b><span>mock exams taken</span></div>' +
      '<div class="stat"><b>' + Object.keys(state.courses).filter(function (k) { return state.courses[k]; }).length + "/" +
      program.academy.courses.length + '</b><span>Academy courses</span></div></div>' +
      '<div style="margin-top:0.9rem">' + schedule + "</div></div>";

    var weekCols = weeks.map(function (w) {
      var items = days.filter(function (d) { return d.week === w.week; }).map(function (d) {
        var sc = dayScore(d);
        var r = labStatus(d);
        var done = d.lab ? (r && r.status === "passed") : sc >= 80;
        var label = done ? "Complete" : (sc ? sc + "% done" : "Not started");
        return '<li><a class="day-link' + (shown === d.day_number ? " today" : "") + '" href="#/day/' + d.id + '">' +
          '<span class="day-num' + (done ? " done" : "") + '">' + d.day_number + "</span>" +
          '<span class="day-title">' + esc(d.title) + "<small>" + esc(dateForDay(d.day_number) || d.id) + " · " + label + "</small></span>" +
          typeBadge(d.type) + "</a></li>";
      }).join("");
      return '<div class="card"><div class="eyebrow">Week ' + w.week + "</div><h2>" + esc(w.title) + '</h2><ul class="day-list">' + items + "</ul></div>";
    }).join("");

    var by = domainReadiness();
    var domains = program.exam.domains.map(function (d) {
      var x = by[d.n] || { c: 0, t: 0 };
      var p = pct(x.c, x.t);
      return '<div class="domain-bar"><div><div class="label">' + d.n + ". " + esc(d.name) + " <small>(" + d.weight + "% of exam)</small></div>" +
        meter(p, p >= 72) + '</div><div class="small">' + (x.t ? p + "%" : "—") + "</div></div>";
    }).join("");

    var courses = program.academy.courses.map(function (c) {
      var id = "course-" + c.slug;
      return '<li><input type="checkbox" id="' + id + '" data-course="' + esc(c.slug) + '"' + (state.courses[c.slug] ? " checked" : "") + ">" +
        '<label for="' + id + '"' + (state.courses[c.slug] ? ' class="done-text"' : "") + "><b>" + c.n + ".</b> " + esc(c.title) +
        ' <span class="muted small">(' + c.minutes + " min, week " + c.week + ')</span> <a href="' + esc(c.url) + '" target="_blank" rel="noopener">Open</a>' +
        (c.access && c.access !== "public" ? '<span class="ref-why">' + esc(c.access) + "</span>" : "") + "</label></li>";
    }).join("");

    return '<section class="hero">' + todayCard + stats + "</section>" +
      '<section class="weeks" aria-label="Weeks">' + weekCols + "</section>" +
      '<section class="grid grid-2" style="margin-top:1rem">' +
      '<div class="card"><h2>Exam readiness by domain</h2><p class="small muted">From your day quizzes and mock exams. The bar turns green at 72%, the exam\'s passing line (720 of 1,000).</p>' +
      domains + '<a class="btn" href="#/exam">Take a mock exam</a></div>' +
      '<div class="card"><h2>Academy FDE path</h2><p class="small muted">The ' + esc(program.academy.path_name) + ", in its own order. Tick each course when you finish it.</p>" +
      '<ul class="checklist">' + courses + "</ul></div></section>" +
      '<section class="card" style="margin-top:1rem"><h2>How this program works</h2><ul>' +
      program.how_it_works.map(function (x) { return "<li>" + rich(x) + "</li>"; }).join("") +
      "</ul><p class=\"small muted\">" + esc(program.progression_rationale) + "</p></section>";
  }

  function viewWeek(n) {
    var w = weeks.filter(function (x) { return x.week === n; })[0];
    var tabs = '<div class="tabs" role="navigation" aria-label="Weeks">' + weeks.map(function (x) {
      return '<a href="#/week/' + x.week + '"' + (x.week === n ? ' aria-current="page"' : "") + ">Week " + x.week + "</a>";
    }).join("") + "</div>";
    if (!w) return tabs + '<div class="card"><p>Week ' + n + " isn't available yet.</p></div>";
    var courseBy = {};
    program.academy.courses.concat(program.academy.extra_courses || []).forEach(function (c) { courseBy[c.slug] = c; });
    var cards = days.filter(function (d) { return d.week === n; }).map(function (d) {
      var sc = dayScore(d);
      return '<a class="card" style="text-decoration:none;color:inherit;display:block" href="#/day/' + d.id + '">' +
        '<div class="spread"><span class="eyebrow">Day ' + d.day_number + " · " + d.id + "</span>" + typeBadge(d.type) + "</div>" +
        "<h3 style=\"margin-top:0.3rem\">" + esc(d.title) + '</h3><p class="small muted">' + rich((d.story || {}).ask || "") + "</p>" + meter(sc, sc === 100) +
        '<p class="small muted" style="margin-top:0.4rem">' + sc + "% complete · exam tasks " + esc((d.exam_tasks || []).join(", ") || "none") + "</p></a>";
    }).join("");
    return tabs + '<div class="card" style="margin-bottom:1rem"><div class="eyebrow">Week ' + w.week + "</div><h1>" + esc(w.title) + "</h1><p>" + rich(w.theme || "") + "</p>" +
      '<div class="grid grid-2"><div><h3>Outcomes</h3><ul>' + (w.outcomes || []).map(function (o) { return "<li>" + rich(o) + "</li>"; }).join("") + "</ul></div>" +
      "<div><h3>Academy courses</h3><ul>" + (w.academy_courses || []).map(function (s) {
        var c = courseBy[s]; return c ? '<li><a href="' + esc(c.url) + '" target="_blank" rel="noopener">' + esc(c.title) + "</a></li>" : "<li>" + esc(s) + "</li>";
      }).join("") + "</ul><h3>Exam domains</h3><ul>" + (w.exam_domains || []).map(function (dn) { return "<li>" + dn + ". " + esc(domainName(dn)) + "</li>"; }).join("") +
      "</ul></div></div></div>" + '<div class="grid grid-3">' + cards + "</div>";
  }

  function viewDay(d) {
    var idx = days.indexOf(d);
    var prev = days[idx - 1], next = days[idx + 1];
    var story = d.story || {};
    var st = state.steps[d.id] || [], rd = state.reads[d.id] || [];

    var learn = (d.learn || []).map(function (r, i) {
      var id = "read-" + i;
      return '<li><input type="checkbox" id="' + id + '" data-read="' + i + '"' + (rd[i] ? " checked" : "") + ">" +
        '<label for="' + id + '"><a href="' + esc(r.url) + '" target="_blank" rel="noopener">' + esc(r.title) + "</a>" +
        '<span class="ref-meta"><span class="badge">' + esc(r.source || "") + '</span><span class="badge">' + esc(r.minutes || "?") + " min</span></span>" +
        (r.why ? '<span class="ref-why">' + rich(r.why) + "</span>" : "") + "</label></li>";
    }).join("");

    var steps = (d.steps || []).map(function (s, i) {
      var id = "step-" + i;
      return '<li><input type="checkbox" id="' + id + '" data-step="' + i + '"' + (st[i] ? " checked" : "") + ">" +
        '<label for="' + id + '"' + (st[i] ? ' class="done-text"' : "") + '><span class="step-n">' + (i + 1) + ".</span>" + rich(s) + "</label></li>";
    }).join("");

    var lab = "";
    if (d.lab) {
      var r = labStatus(d);
      var badge = !r ? '<span class="badge">No test run yet</span>' :
        r.status === "passed" ? '<span class="badge ok">Passing ' + r.passed + "/" + r.total + "</span>" :
        r.status === "in_progress" ? '<span class="badge warn">' + r.passed + "/" + r.total + " passing</span>" :
        '<span class="badge">0/' + r.total + " passing</span>";
      var fails = r && r.failures && r.failures.length && r.status !== "passed" ?
        '<details style="margin-top:0.5rem"><summary class="small">Failing tests (' + r.failed + ")</summary><ul class=\"small\">" +
        r.failures.map(function (f) { return "<li><code>" + esc(f.test) + "</code> " + esc(f.message) + "</li>"; }).join("") + "</ul></details>" : "";
      lab = '<div class="card"><div class="spread"><h2>Lab</h2>' + badge + "</div><p>" + rich(d.lab.summary || "") + "</p>" +
        '<div class="lab-box"><div class="small muted">Folder</div><div class="cmd"><code>' + esc(d.lab.path) + "/</code></div>" +
        '<div class="small muted">Edit <code>exercise.py</code>, then run</div>' +
        '<div class="cmd"><code>' + esc(d.lab.command) + '</code><button class="ghost" data-copy="' + esc(d.lab.command) + '">Copy</button></div>' +
        '<div class="small muted">Or rerun on every save</div><div class="cmd"><code>python3 fde.py watch ' + esc(d.lab.id) + '</code><button class="ghost" data-copy="python3 fde.py watch ' + esc(d.lab.id) + '">Copy</button></div></div>' +
        fails + '<p class="small muted" style="margin-top:0.5rem">Read the lab folder\'s <code>README.md</code> first. It has hints and an optional live-API stretch.</p></div>';
    }

    var quiz = d.quiz && d.quiz.length ? '<div class="card"><div class="spread"><h2>Check your understanding</h2><span class="small muted" id="quiz-score"></span></div>' +
      d.quiz.map(function (q, qi) { return quizQuestion(d.id, q, qi); }).join("") +
      '<button class="ghost" id="quiz-reset">Clear my answers</button></div>' : "";

    var sol = d.solution;
    var seen = state.solutionsSeen[d.id];
    var r2 = labStatus(d);
    var unlocked = !d.lab || (r2 && r2.status === "passed");
    var solution = sol ? '<div class="card"><h2>Solution explained</h2>' + (seen ?
      "<p>" + rich(sol.summary || "") + "</p><h3>Walkthrough</h3><ol>" + (sol.walkthrough || []).map(function (x) { return "<li>" + rich(x) + "</li>"; }).join("") + "</ol>" +
      ((sol.pitfalls || []).length ? "<h3>Common pitfalls</h3><ul>" + sol.pitfalls.map(function (x) { return "<li>" + rich(x) + "</li>"; }).join("") + "</ul>" : "") +
      (sol.fde_takeaway ? '<p class="why"><strong>FDE takeaway:</strong> ' + rich(sol.fde_takeaway) + "</p>" : "") +
      (d.lab ? '<p class="small muted">Reference code: <code>' + esc(d.lab.path) + "/solution.py</code> and <code>SOLUTION.md</code>.</p>" : "")
      : '<div class="reveal locked">' + (unlocked ?
        '<p>Your lab passes. Compare your approach with the reference.</p>' :
        '<p class="warn-box">Try the lab first. You learn most from the attempt, so the walkthrough stays hidden until you choose to open it.</p>') +
        '<button class="' + (unlocked ? "primary" : "") + '" id="show-solution">Show the solution walkthrough</button></div>') + "</div>" : "";

    var note = '<div class="card"><h2>Notes</h2><label for="day-note" class="sr-only">Your notes for this day</label>' +
      '<textarea id="day-note" placeholder="What surprised you? What would you tell a customer?">' + esc(state.notes[d.id] || "") + "</textarea>" +
      '<p class="small muted">Saved in this browser. For a permanent journal, run <code>python3 fde.py log "note"</code>.</p></div>';

    var sc = dayScore(d);
    var side = '<div class="sticky stack"><div class="card"><div class="eyebrow">Day progress</div><div class="big-number">' + sc + "%</div>" + meter(sc, sc === 100) +
      '<p class="small muted" style="margin-top:0.5rem">' + (d.lab ? "Lab tests count for 40%, steps 20%, readings 20%, and the quiz 20%." : "Steps and the quiz count for 40% each, readings for 20%.") + "</p></div>" +
      '<div class="card"><h3>Goals</h3><ul>' + (d.goals || []).map(function (g) { return "<li>" + rich(g) + "</li>"; }).join("") + "</ul></div>" +
      (d.deliverable ? '<div class="card"><h3>Deliverable</h3><p>' + rich(d.deliverable) + "</p></div>" : "") +
      '<div class="row">' + (prev ? '<a class="btn" href="#/day/' + prev.id + '">← ' + esc(prev.id) + "</a>" : "") +
      (next ? '<a class="btn" href="#/day/' + next.id + '">' + esc(next.id) + " →</a>" : "") + "</div></div>";

    return '<div class="crumbs"><a href="#/week/' + d.week + '">Week ' + d.week + "</a> / Day " + d.day_number + "</div>" +
      '<div class="day-head"><div class="row">' + typeBadge(d.type) + '<span class="badge">' + esc(d.hours || "?") + " hours</span>" +
      (d.exam_tasks || []).map(function (t) { return '<span class="badge info">Exam task ' + esc(t) + "</span>"; }).join("") +
      (dateForDay(d.day_number) ? '<span class="badge">' + esc(dateForDay(d.day_number)) + "</span>" : "") + "</div>" +
      "<h1 style=\"margin-top:0.5rem\">" + esc(d.title) + "</h1></div>" +
      '<div class="day-layout"><div class="stack">' +
      '<div class="card story"><h2>The story</h2><dl><dt>Customer</dt><dd>' + rich(story.customer || "") + "</dd><dt>Situation</dt><dd>" + rich(story.situation || "") +
      "</dd><dt>The ask</dt><dd><strong>" + rich(story.ask || "") + "</strong></dd></dl></div>" +
      (learn ? '<div class="card"><h2>Learn, in this order</h2><ul class="checklist">' + learn + "</ul></div>" : "") +
      (steps ? '<div class="card"><h2>Steps</h2><ul class="checklist">' + steps + "</ul></div>" : "") +
      lab + quiz + solution + note + "</div>" + side + "</div>";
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
        (answered && oi === q.answer ? ' <span class="badge ok">Correct answer</span>' : "") +
        (answered && oi === chosen && oi !== q.answer ? ' <span class="badge bad">Your answer</span>' : "") + "</span></label>";
    }).join("");
    return '<div class="quiz-q"><fieldset><legend>' + (qi + 1) + ". " + rich(q.q) + "</legend>" + opts + "</fieldset>" +
      (answered ? '<div class="why">' + rich(q.why || "") + "</div>" : "") + "</div>";
  }

  function viewScenarios(openId) {
    var list = [];
    weeks.forEach(function (w) { (w.scenarios || []).forEach(function (s) { list.push(Object.assign({ week: w.week }, s)); }); });
    if (!list.length) return '<div class="card"><p>No scenarios yet.</p></div>';
    var s = list.filter(function (x) { return x.id === openId; })[0];
    if (!s) {
      return "<h1>Customer scenarios</h1><p class=\"muted\">Each scenario simulates a real engagement. Write your answer as if you were sending it to the customer, score it against the rubric honestly, and only then read the model answer.</p>" +
        '<div class="grid grid-2">' + list.map(function (x) {
          var my = state.scenarios[x.id] || {};
          var score = scenarioScore(x, my);
          return '<a class="card" style="text-decoration:none;color:inherit" href="#/scenarios/' + esc(x.id) + '"><div class="spread"><span class="eyebrow">Week ' + x.week + " · " + esc(x.id) + "</span>" +
            '<span class="badge ' + (x.difficulty === "stretch" ? "warn" : "info") + '">' + esc(x.difficulty || "core") + "</span></div><h3 style=\"margin-top:0.3rem\">" + esc(x.title) +
            '</h3><p class="small muted">' + rich(x.customer || "") + "</p><p class=\"small\">" + (my.answer ? "Self-score: " + score.got + "/" + score.max : "Not attempted") + "</p></a>";
        }).join("") + "</div>";
    }
    var my = state.scenarios[s.id] || {};
    var sc = scenarioScore(s, my);
    var rubric = (s.rubric || []).map(function (r, i) {
      var id = "rub-" + i;
      return '<li><input type="checkbox" id="' + id + '" data-rubric="' + i + '"' + ((my.rubric || [])[i] ? " checked" : "") + '><label for="' + id + '">' + rich(r.criterion) + ' <span class="badge">' + r.points + " pt</span></label></li>";
    }).join("");
    return '<div class="crumbs"><a href="#/scenarios">Scenarios</a> / ' + esc(s.id) + "</div><h1>" + esc(s.title) + "</h1>" +
      '<div class="day-layout"><div class="stack"><div class="card story"><h2>Brief</h2><p>' + rich(s.brief) + "</p><dl><dt>Customer</dt><dd>" + rich(s.customer || "") + "</dd></dl></div>" +
      '<div class="card"><h2>Constraints</h2><ul>' + (s.constraints || []).map(function (c) { return "<li>" + rich(c) + "</li>"; }).join("") + "</ul>" +
      "<h2>Your task</h2><ul>" + (s.your_task || []).map(function (c) { return "<li>" + rich(c) + "</li>"; }).join("") + "</ul></div>" +
      '<div class="card"><h2>Your answer</h2><label for="scenario-answer" class="sr-only">Your answer</label><textarea id="scenario-answer" style="min-height:260px" placeholder="Write your plan here.">' + esc(my.answer || "") + "</textarea></div>" +
      '<div class="card"><div class="spread"><h2>Score yourself</h2><span class="badge accent">' + sc.got + " / " + sc.max + ' points</span></div><ul class="checklist">' + rubric + "</ul></div>" +
      '<div class="card"><h2>Model answer</h2>' + (my.revealed ?
        "<ol>" + (s.model_answer || []).map(function (c) { return "<li>" + rich(c) + "</li>"; }).join("") + "</ol>" +
        ((s.red_flags || []).length ? "<h3>Red flags</h3><ul>" + s.red_flags.map(function (c) { return "<li>" + rich(c) + "</li>"; }).join("") + "</ul>" : "") :
        '<div class="reveal locked"><p class="warn-box">Write and score your own answer first.</p><button id="reveal-model"' + (my.answer ? ' class="primary"' : "") + ">Show the model answer</button></div>") +
      "</div></div><div class=\"sticky stack\"><div class=\"card\"><h3>How to use this</h3><ol class=\"small\"><li>Read the brief and constraints like a customer email.</li><li>Write a plan you could send.</li><li>Tick only the rubric items your answer clearly does.</li><li>Read the model answer and red flags. Rewrite one paragraph.</li></ol></div></div></div>";
  }
  function scenarioScore(s, my) {
    var max = 0, got = 0;
    (s.rubric || []).forEach(function (r, i) { max += r.points; if ((my.rubric || [])[i]) got += r.points; });
    return { got: got, max: max };
  }

  function viewExam() {
    var all = allExamQuestions();
    if (examState && examState.active) return examQuestionView();
    if (examState && examState.finished) return examResultView();
    var counts = {};
    all.forEach(function (q) { counts[q.domain] = (counts[q.domain] || 0) + 1; });
    var history = state.exams.slice(-8).reverse().map(function (e) {
      return "<tr><td>" + esc(new Date(e.ts).toLocaleString()) + "</td><td>" + e.correct + "/" + e.total + "</td><td>" + pct(e.correct, e.total) + "%</td><td>" +
        (pct(e.correct, e.total) >= 72 ? '<span class="badge ok">At passing level</span>' : '<span class="badge warn">Below 72%</span>') + "</td></tr>";
    }).join("");
    return "<h1>Mock exam</h1><p class=\"muted\">Scenario-based questions written in the style of the " + esc(program.exam.name) + ". " + esc(program.exam.format) + "</p>" +
      '<div class="grid grid-2"><div class="card"><h2>Set up an attempt</h2>' +
      '<p><label for="exam-domain">Domain</label><br><select id="exam-domain"><option value="all">All domains (' + all.length + " questions)</option>" +
      program.exam.domains.map(function (d) { return '<option value="' + d.n + '">' + d.n + ". " + esc(d.name) + " (" + (counts[d.n] || 0) + ")</option>"; }).join("") + "</select></p>" +
      '<p><label for="exam-count">Number of questions</label><br><input type="number" id="exam-count" min="1" max="' + all.length + '" value="' + Math.min(30, all.length) + '"></p>' +
      '<p><label><input type="checkbox" id="exam-timed" checked> Timed: 2 minutes per question, like the real exam</label></p>' +
      '<button class="primary" id="exam-start"' + (all.length ? "" : " disabled") + ">Start</button>" +
      (all.length ? "" : '<p class="small muted">Questions appear once the week files load.</p>') + "</div>" +
      '<div class="card"><h2>Exam blueprint</h2><table><thead><tr><th>Domain</th><th>Weight</th></tr></thead><tbody>' +
      program.exam.domains.map(function (d) { return "<tr><td>" + d.n + ". " + esc(d.name) + "</td><td>" + d.weight + "%</td></tr>"; }).join("") +
      '</tbody></table><p class="small muted" style="margin-top:0.6rem">' + esc(program.exam.note) + ' <a href="' + esc(program.exam.guide_url) + '" target="_blank" rel="noopener">Read the official exam guide (PDF)</a>.</p></div></div>' +
      (history ? '<div class="card" style="margin-top:1rem"><h2>Your attempts</h2><table><thead><tr><th>When</th><th>Score</th><th>Percent</th><th>Status</th></tr></thead><tbody>' + history + "</tbody></table></div>" : "");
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
    var dots = e.qs.map(function (_, i) { return '<span class="' + (e.answers[i] != null ? "answered" : "") + (i === e.i ? " current" : "") + '"></span>'; }).join("");
    var opts = q.options.map(function (o, oi) {
      var id = "eo" + oi;
      return '<label class="opt" for="' + id + '"><input type="radio" name="exam-opt" id="' + id + '" value="' + oi + '"' + (e.answers[e.i] === oi ? " checked" : "") + "><span>" + rich(o) + "</span></label>";
    }).join("");
    return '<div class="card"><div class="spread"><span class="eyebrow">Question ' + (e.i + 1) + " of " + e.qs.length + " · " + esc(q.scenario || domainName(q.domain)) + "</span>" +
      (e.timed ? '<span class="timer" id="exam-timer" aria-live="off"></span>' : "") + '</div><div class="exam-progress" aria-hidden="true">' + dots + "</div>" +
      '<fieldset style="border:0;padding:0;margin:0"><legend class="exam-q">' + rich(q.q) + "</legend>" + opts + "</fieldset>" +
      '<div class="spread" style="margin-top:1rem"><div class="row"><button id="exam-prev"' + (e.i === 0 ? " disabled" : "") + ">Previous</button>" +
      '<button id="exam-next"' + (e.i === e.qs.length - 1 ? " disabled" : "") + ">Next</button></div>" +
      '<button class="primary" id="exam-finish">Finish and score</button></div></div>';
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
      if (e.answers[i] != null) state.examAnswers[q.qid] = ok;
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
      return '<div class="domain-bar"><div><div class="label">' + k + ". " + esc(domainName(parseInt(k, 10))) + "</div>" + meter(pp, pp >= 72) + '</div><div class="small">' + x.c + "/" + x.t + "</div></div>";
    }).join("");
    var review = e.qs.map(function (q, i) {
      var a = e.answers[i], ok = a === q.answer;
      return '<div class="quiz-q"><div class="row"><span class="badge ' + (ok ? "ok" : "bad") + '">' + (ok ? "Correct" : a == null ? "Skipped" : "Incorrect") + "</span>" +
        '<span class="small muted">Task ' + esc(q.task || "") + " · " + esc(q.scenario || "") + "</span></div><p style=\"margin-top:0.4rem\"><strong>" + rich(q.q) + "</strong></p>" +
        (a != null && !ok ? '<p class="small"><span class="badge bad">Your answer</span> ' + rich(q.options[a]) + "</p>" : "") +
        '<p class="small"><span class="badge ok">Correct answer</span> ' + rich(q.options[q.answer]) + '</p><div class="why">' + rich(q.why || "") + "</div></div>";
    }).join("");
    return '<div class="grid grid-2"><div class="card"><div class="eyebrow">Result</div><div class="big-number">' + p + "%</div>" + meter(p, p >= 72) +
      "<p style=\"margin-top:0.6rem\">" + e.correct + " of " + e.qs.length + " correct. " + (p >= 72 ? "That's at or above the passing line." : "The passing line is about 72%. Review the explanations below, then revisit the matching days.") + "</p>" +
      '<button class="primary" id="exam-again">New attempt</button></div><div class="card"><h2>By domain</h2>' + doms + "</div></div>" +
      '<div class="card" style="margin-top:1rem"><h2>Review every question</h2>' + review + "</div>";
  }

  function viewReferences() {
    return '<h1>References</h1><p class="muted">Every link was checked on 8 December 2026. Each day\'s page lists the subset to study that day, in order.</p>' +
      '<div class="card md" id="refs-md"><p class="muted">Loading <code>docs/REFERENCES.md</code>...</p></div>';
  }
  function loadReferencesMarkdown() {
    fetch("../docs/REFERENCES.md", { cache: "no-store" }).then(function (r) { return r.text(); }).then(function (md) {
      var el = document.getElementById("refs-md");
      if (el) el.innerHTML = renderMarkdown(md);
    }).catch(function () {
      var el = document.getElementById("refs-md");
      if (el) el.innerHTML = "<p>Couldn't load the file. Open <code>docs/REFERENCES.md</code> directly.</p>";
    });
  }
  // A small Markdown renderer for headings, lists, links, bold, and code.
  function renderMarkdown(md) {
    var out = [], list = null;
    function inline(s) {
      return esc(s)
        .replace(/\[([^\]]+)\]\((https?:[^)\s]+)\)/g, function (_, t, u) { return '<a href="' + u.replace(/&amp;/g, "&") + '" target="_blank" rel="noopener">' + t + "</a>"; })
        .replace(/`([^`]+)`/g, "<code>$1</code>").replace(/\*\*([^*]+)\*\*/g, "<strong>$1</strong>");
    }
    function close() { if (list) { out.push("</" + list + ">"); list = null; } }
    md.split("\n").forEach(function (line) {
      var m;
      if ((m = line.match(/^(#{1,3})\s+(.*)/))) { close(); out.push("<h" + m[1].length + ">" + inline(m[2]) + "</h" + m[1].length + ">"); }
      else if ((m = line.match(/^\s*[-*]\s+(.*)/))) { if (list !== "ul") { close(); out.push("<ul>"); list = "ul"; } out.push("<li>" + inline(m[1]) + "</li>"); }
      else if ((m = line.match(/^\s*\d+\.\s+(.*)/))) { if (list !== "ol") { close(); out.push("<ol>"); list = "ol"; } out.push("<li>" + inline(m[1]) + "</li>"); }
      else if (line.trim() === "") { close(); }
      else { close(); out.push("<p>" + inline(line) + "</p>"); }
    });
    close();
    return out.join("\n");
  }

  function viewProgress() {
    var rows = days.filter(function (d) { return d.lab; }).map(function (d) {
      var r = labStatus(d) || {};
      var badge = r.status === "passed" ? '<span class="badge ok">Passed</span>' : r.status === "in_progress" ? '<span class="badge warn">In progress</span>' : '<span class="badge">Not started</span>';
      return '<tr><td><a href="#/day/' + d.id + '">' + d.id + "</a></td><td>" + esc(d.title) + "</td><td>" + (r.total ? r.passed + "/" + r.total : "—") + "</td><td>" + badge +
        "</td><td>" + esc(r.runs || 0) + "</td><td>" + esc(r.first_passed ? r.first_passed.replace("T", " ") : "—") + "</td></tr>";
    }).join("");
    return "<h1>Progress</h1>" +
      '<div class="card"><div class="spread"><h2>Lab test results</h2><span class="small muted">From <code>progress/progress.json</code>, written by <code>fde.py</code></span></div>' +
      '<table><thead><tr><th>Lab</th><th>Title</th><th>Tests</th><th>Status</th><th>Runs</th><th>First passed</th></tr></thead><tbody>' + rows + "</tbody></table></div>" +
      '<div class="card" style="margin-top:1rem"><h2>Activity</h2>' + activityChart() + "</div>" +
      '<div class="grid grid-2" style="margin-top:1rem"><div class="card"><h2>Schedule</h2><p>Start date: <strong>' + esc(startDate() || "not set") + "</strong>" + (serverStart ? " (from <code>fde.py start</code>)" : "") + "</p>" +
      '<div class="row"><label for="start-date" class="sr-only">Start date</label><input type="date" id="start-date" value="' + esc(startDate() || "") + '"><button id="set-start">Save start date</button></div>' +
      '<p class="small muted">A date set with <code>python3 fde.py start</code> takes priority over this one.</p></div>' +
      '<div class="card"><h2>Back up your browser progress</h2><p class="small muted">Checklists, quiz answers, scenario answers, and mock exams live in this browser. Export them to move to another machine.</p>' +
      '<div class="row"><button id="export">Export</button><label class="btn" for="import-file">Import</label><input type="file" id="import-file" accept="application/json" class="sr-only">' +
      '<button id="reset-all" class="ghost">Reset browser progress</button></div></div></div>';
  }
  function activityChart() {
    // Counts lab test runs per program day from progress.json history, if any.
    var hist = (window.__fdeHistory || []);
    if (!hist.length) return '<p class="muted">No test runs yet. Run <code>python3 fde.py test w1d1</code> to get started.</p>';
    var byDate = {};
    hist.forEach(function (h) { var d = h.ts.slice(0, 10); byDate[d] = (byDate[d] || 0) + 1; });
    var keys = Object.keys(byDate).sort().slice(-21);
    var max = Math.max.apply(null, keys.map(function (k) { return byDate[k]; }));
    var w = 640, h = 140, bw = Math.floor((w - 20) / Math.max(keys.length, 1)) - 4;
    var bars = keys.map(function (k, i) {
      var bh = Math.max(2, Math.round((h - 30) * byDate[k] / max));
      var x = 10 + i * (bw + 4);
      return '<rect x="' + x + '" y="' + (h - 20 - bh) + '" width="' + bw + '" height="' + bh + '" rx="3" fill="var(--accent)"><title>' + k + ": " + byDate[k] + ' test runs</title></rect>' +
        '<text x="' + (x + bw / 2) + '" y="' + (h - 6) + '" text-anchor="middle">' + k.slice(5) + "</text>";
    }).join("");
    return '<svg viewBox="0 0 ' + w + " " + h + '" width="100%" role="img" aria-label="Test runs per day for the last ' + keys.length + ' active days">' + bars + "</svg>";
  }

  // ---------------------------------------------------------------- events

  function bind(view, parts) {
    var main = document.getElementById("main");
    main.querySelectorAll("[data-copy]").forEach(function (b) {
      b.addEventListener("click", function () {
        navigator.clipboard.writeText(b.getAttribute("data-copy")).then(function () { toast("Copied"); });
      });
    });
    var setStart = document.getElementById("set-start");
    if (setStart) setStart.addEventListener("click", function () {
      var v = document.getElementById("start-date").value || new Date().toISOString().slice(0, 10);
      state.startDate = v; save(); toast("Start date saved"); render();
    });
    main.querySelectorAll("[data-course]").forEach(function (c) {
      c.addEventListener("change", function () { state.courses[c.getAttribute("data-course")] = c.checked; save(); render(); });
    });

    if (view === "day") {
      var d = dayById[parts[1]];
      main.querySelectorAll("[data-step]").forEach(function (c) {
        c.addEventListener("change", function () {
          var a = state.steps[d.id] = state.steps[d.id] || [];
          a[+c.getAttribute("data-step")] = c.checked; save(); render();
        });
      });
      main.querySelectorAll("[data-read]").forEach(function (c) {
        c.addEventListener("change", function () {
          var a = state.reads[d.id] = state.reads[d.id] || [];
          a[+c.getAttribute("data-read")] = c.checked; save(); render();
        });
      });
      main.querySelectorAll("input[data-q]").forEach(function (r) {
        r.addEventListener("change", function () {
          var m = state.quiz[d.id] = state.quiz[d.id] || {};
          m[+r.getAttribute("data-q")] = +r.value; save(); render();
        });
      });
      var qz = state.quiz[d.id] || {}, got = 0, n = 0;
      (d.quiz || []).forEach(function (q, i) { if (qz[i] != null) { n++; if (qz[i] === q.answer) got++; } });
      var qs = document.getElementById("quiz-score");
      if (qs) qs.textContent = n ? got + " of " + n + " correct" : "";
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
      main.querySelectorAll("[data-rubric]").forEach(function (c) {
        c.addEventListener("change", function () { my.rubric = my.rubric || []; my.rubric[+c.getAttribute("data-rubric")] = c.checked; save(); render(); });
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
        main.querySelectorAll('input[name="exam-opt"]').forEach(function (r) {
          r.addEventListener("change", function () { examState.answers[examState.i] = +r.value; });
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

    if (view === "progress") {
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
        rs.textContent = "Click again to confirm";
        rs.addEventListener("click", function () { state = emptyState(); save(); toast("Browser progress reset"); render(); }, { once: true });
      }, { once: true });
    }
  }

  // ---------------------------------------------------------------- polling

  function refreshProgress(initial) {
    return fetchJSON("../progress/progress.json").then(function (p) {
      var changed = JSON.stringify(p.labs) !== JSON.stringify(labResults) || p.start_date !== serverStart;
      labResults = p.labs || {};
      serverStart = p.start_date || null;
      window.__fdeHistory = p.history || [];
      document.getElementById("sync-status").textContent = "Test results updated " + (p.updated ? p.updated.replace("T", " ") : "");
      var typing = document.activeElement && /TEXTAREA|INPUT/.test(document.activeElement.tagName) && document.activeElement.type !== "checkbox" && document.activeElement.type !== "radio";
      if (changed && !initial && !(examState && examState.active) && !typing) render();
    }).catch(function () {
      document.getElementById("sync-status").textContent = "No test results yet. Run python3 fde.py status.";
    });
  }

  function init() {
    if (location.protocol === "file:") {
      document.getElementById("main").innerHTML = '<div class="card"><h1>Start the local server</h1><p>Browsers block the dashboard from reading local files. In the project folder, run:</p><p><code>python3 fde.py serve</code></p><p>Then open <code>http://localhost:8021/dashboard/</code>.</p></div>';
      return;
    }
    fetchJSON("../curriculum/program.json").then(function (p) {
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
      return refreshProgress(true);
    }).then(function () {
      render();
      window.addEventListener("hashchange", function () { render(); window.scrollTo(0, 0); });
      setInterval(function () { refreshProgress(false); }, POLL_MS);
    }).catch(function (e) {
      document.getElementById("main").innerHTML = '<div class="card"><h1>Couldn\'t load the curriculum</h1><p>' + esc(e.message) + "</p></div>";
    });
  }

  init();
})();
