/* Rules the dashboard and fde.py must agree on: the study schedule and the day
 * locks. fde.py has the same rules in Python, and tests/test_fde.py runs both
 * on the same data to check that they match.
 *
 * Loads in the browser as window.FDELogic, and in Node.js as a module.
 */
(function (root, factory) {
  if (typeof module === "object" && module.exports) module.exports = factory();
  else root.FDELogic = factory();
})(this, function () {
  "use strict";

  function parseDay(s) { return new Date(s + "T00:00:00"); }
  function addDays(d, n) { var x = new Date(d); x.setDate(x.getDate() + n); return x; }

  // Spreads program days over the study sessions in order. Each day takes its
  // hours out of your sessions, so a long day can span two sessions and short
  // days can share one. days must be sorted by day_number. Returns
  // {day_number: {start, end, sessions}} with Date values, where sessions
  // lists the {date, hours} each study session gives the day.
  function buildSchedule(days, p) {
    var out = {}, cur = parseDay(p.start), left = +p.hours, guard = 0;
    function nextStudy(d) { while (!p.study_days[d.getDay()] && guard++ < 4000) d = addDays(d, 1); return d; }
    cur = nextStudy(cur);
    days.forEach(function (d) {
      var need = d.hours || 6, first = null, sessions = [];
      while (need > 1e-9 && guard++ < 4000) {
        if (left <= 1e-9) { cur = nextStudy(addDays(cur, 1)); left = +p.hours; }
        if (!first) first = cur;
        var take = Math.min(need, left); need -= take; left -= take;
        sessions.push({ date: cur, hours: take });
      }
      out[d.day_number] = { start: first, end: cur, sessions: sessions };
    });
    return out;
  }

  // What's left before a day qualifies. A day qualifies once its lab has ever
  // passed (if it has a lab) and its quiz has ever been fully answered, so
  // retrying a quiz or breaking a passing lab doesn't lock later days again.
  //   labs:     progress.json "labs", keyed by lab id.
  //   quiz:     your current answers, {day_id: {question_index: answer}}.
  //   quizDone: days whose quiz you have fully answered at some point.
  function dayGaps(day, labs, quiz, quizDone) {
    var gaps = [];
    if (day.lab) {
      var r = (labs || {})[day.lab.id];
      if (!(r && (r.status === "passed" || r.first_passed))) {
        gaps.push({ kind: "lab", passed: (r && r.passed) || 0, total: (r && r.total) || 0 });
      }
    }
    var total = (day.quiz || []).length;
    var answered = Object.keys((quiz || {})[day.id] || {}).length;
    if (answered < total && !(quizDone || {})[day.id]) gaps.push({ kind: "quiz", answered: answered, total: total });
    return gaps;
  }

  // The first day before day n that doesn't qualify, or null if day n is open.
  function firstBlocker(days, n, labs, quiz, quizDone) {
    for (var i = 0; i < days.length; i++) {
      var d = days[i];
      if (d.day_number >= n) break;
      if (dayGaps(d, labs, quiz, quizDone).length) return d;
    }
    return null;
  }

  return { buildSchedule: buildSchedule, dayGaps: dayGaps, firstBlocker: firstBlocker };
});
