// Runs dashboard/logic.js on the cases in a JSON file and prints the results,
// so tests/test_fde.py can compare them with fde.py.
//
// Usage: node tests/parity.js cases.json
"use strict";

const fs = require("fs");
const path = require("path");
const logic = require(path.join(__dirname, "..", "dashboard", "logic.js"));

function iso(d) {
  return d.getFullYear() + "-" + String(d.getMonth() + 1).padStart(2, "0") + "-" + String(d.getDate()).padStart(2, "0");
}

const input = JSON.parse(fs.readFileSync(process.argv[2], "utf8"));
const days = input.days.slice().sort((a, b) => a.day_number - b.day_number);

const schedules = input.plans.map((plan) => {
  const s = logic.buildSchedule(days, plan);
  const out = {};
  Object.keys(s).forEach((n) => { out[n] = [iso(s[n].start), iso(s[n].end)]; });
  return out;
});

const sessions = input.plans.map((plan) => {
  const s = logic.buildSchedule(days, plan);
  const out = {};
  Object.keys(s).forEach((n) => { out[n] = s[n].sessions.map((x) => [iso(x.date), x.hours]); });
  return out;
});

const blockers = input.progress.map((p) => {
  const out = {};
  days.forEach((d) => {
    const b = logic.firstBlocker(days, d.day_number, p.labs, p.quiz, p.quizDone);
    out[d.day_number] = b ? b.day_number : null;
  });
  return out;
});

process.stdout.write(JSON.stringify({ schedules, sessions, blockers }));
