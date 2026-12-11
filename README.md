# Zero to hero: Claude forward deployed engineer

A self-paced learning environment that takes you from first API call to running
a customer pilot with Claude. The suggested pace is 21 study days, but you set
your own: choose when the program ends, which days of the week you study, and how
many hours a day. The dashboard fits the lessons to your calendar, so with longer
sessions you can finish in fewer days. It follows the order of Anthropic Academy's
**Claude Forward Deployed Engineer** learning path, and it drills the five
domains of the **Claude Certified Architect – Foundations** exam.

Every day is a customer story with goals, ordered readings, steps, a lab with
automated tests, a quiz, and a solution walkthrough you open after you try.

![The dashboard overview: cards for the three weeks with progress bars, an Up next list of days with dates and lab types, the next milestone, and an On track status chip.](docs/images/dashboard.jpg)

## What's inside

| Part | Where | What it does |
|---|---|---|
| Curriculum | `curriculum/` | 21 lessons of stories, goals, readings, steps, quizzes, and solutions, plus customer scenarios and exam-style questions. |
| Labs | `labs/` | 18 hands-on labs. You edit `exercise.py`; tests check your work offline. |
| Progress watcher | `fde.py` | Runs your tests, records results, and compares your progress with the calendar. |
| Dashboard | `dashboard/` | Interactive view of the plan: checklists, quizzes, scenarios, mock exam, progress, and a review of the questions you got wrong. |
| References | `docs/REFERENCES.md` | Every Anthropic source the program uses. Each link was checked on 8 December 2026. |

## Quick start

You need Python 3.9 or later and pytest (`pip install pytest`).

Run one command from this folder each time you sit down to study:

```bash
python3 fde.py
```

It does the following:

- Sets your start date to today the first time you run it.
- Prints today's day number, title, and lab file.
- Opens the dashboard in your browser at `http://localhost:8021/`, or the next
  free port. The address redirects to `/dashboard/`. The server shows only the
  files the dashboard needs: folder listings are turned off.
- Watches every lab and reruns its tests each time you save a file. The
  dashboard shows the new results within 5 seconds.

To stop, press Ctrl+C. Your progress is already saved, so you don't need to
save anything first. To start on a different date, run
`python3 fde.py start 2026-12-14` once before you begin.

## Daily routine

1. Read the story and the goals. Know what the customer needs before you open a doc.
2. Study the **Learn** list in order. Tick each item in the dashboard.
3. Work through the steps. Edit the lab's `exercise.py` until `python3 fde.py test <id>` passes.
4. Answer the quiz. Read every explanation, including those for the questions you got right.
5. Open the solution walkthrough and the lab's `SOLUTION.md`. Note one thing you'd do differently.
6. Log one sentence: `python3 fde.py log "Truncation hides in stop_reason, not in the text."`

Days open in order. Day N opens when day N-1 is complete: its lab tests pass,
if it has a lab, and every quiz question is answered. Until then, the dashboard
shows only the day's brief, and `fde.py test`, `watch`, and `day` tell you what's
missing. A week's customer scenarios open with its review day, and the mock exam
opens after day 7.

Days 6 and 13 are scenario drills, day 20 is the capstone, and days 7, 14, and 21
are reviews. On review days, attempt the week's customer scenarios in the
dashboard and take a mock exam.

## The three weeks

| Week | Theme | Academy courses | Exam domains |
|---|---|---|---|
| 1 | Foundations: single calls, done well | AI Capabilities and Limitations, AI Fluency for Builders, Claude Platform and Model Foundations, Choosing the right Claude model | 4 Prompt engineering and structured output, 5 Context management and reliability |
| 2 | Build: tools, agents, and MCP | Claude Platform 101, Introduction to Model Context Protocol | 1 Agentic architecture, 2 Tool design and MCP, 5 Reliability |
| 3 | Ship: Claude Code, skills, and pilot delivery | Claude Code 101, Claude Code in action, Introduction to agent skills, Delivery Methodology, Driving enterprise adoption of Claude | 3 Claude Code configuration and workflows, plus production and delivery |

## Commands

| Command | What it does |
|---|---|
| `python3 fde.py` | Study mode: today's plan, the dashboard, and the test watcher in one command. |
| `python3 fde.py start [YYYY-MM-DD]` | Sets the program start date. |
| `python3 fde.py today` | Prints today's story, goals, readings, steps, and lab. |
| `python3 fde.py day w2d3` | Prints any day. |
| `python3 fde.py test w1d1` | Runs one lab's tests and records the result. |
| `python3 fde.py watch [w1d1]` | Reruns tests each time you save a lab file. |
| `python3 fde.py status` | Runs every lab and reports whether you're ahead or behind. |
| `python3 fde.py serve` | Serves the dashboard on port 8021. |
| `python3 fde.py verify` | Checks that every reference solution passes, and runs the tests in `tests/` for the day locks, the schedule, and the local server. Use it if something seems broken. |
| `python3 fde.py log "note"` | Adds a dated note to `progress/journal.md`. You can also add notes, and read them all, on the dashboard's **Progress** page. |

## Optional: call the real API

The labs run offline against a fake client, so you need no API key and spend
nothing. To try your code against Claude:

1. Use Python 3.10 or later and run `pip install anthropic`.
2. Set up credentials in one of three ways:
   - Run `ant auth login`. This keeps your key out of every file.
   - Add `export ANTHROPIC_API_KEY="your-key"` to your shell profile, such as
     `~/.zshrc`, and open a new terminal.
   - Run `cp .env.example .env` in the project folder. Then open `.env` and put
     your key after `ANTHROPIC_API_KEY=`. Live tests read this file. A key
     exported in your shell takes priority over it.
3. Run a lab's live tests: `FDE_LIVE=1 python3 fde.py test w1d1`.

Live calls cost money. The default model is `claude-opus-5-5`.

Git ignores `.env`, so your key stays on your machine. Keep `.env.example`
without a key: Git tracks it, so anything you put there becomes public. Never
paste a key into a lab file or any other file that Git tracks.

## Where your progress lives

- `progress/progress.json`: lab test results, written by `fde.py`.
- `progress/journal.md`: your journal entries, from `fde.py log` or the dashboard.
- `progress/state.json`: checklists, quiz answers, scenario answers, notes, and
  mock exams. The dashboard keeps them in your browser's local storage and copies
  them here as you work, so `fde.py` can check the day locks. When you open the
  dashboard, the newer of the two copies wins, so you can switch browsers without
  losing work. You can also back them up from **Settings** with
  **Export**.

## About the sources

The program is built from Anthropic's public learning material: Anthropic
Academy courses, the Claude Developer Platform and Claude Code docs, Anthropic
Engineering articles, the Anthropic courses and cookbooks on GitHub, and the
public exam guide. Anthropic hasn't reviewed or endorsed this environment; it
organizes their material into a schedule with labs and tests. The exam-style
questions are original practice items, not questions from the real exam.

The FDE learning path and the certification exams are on the Anthropic Partner
Academy (`anthropic.skilljar.com`) and are open to people at Claude Partner
Network organizations. Seven of the path's courses are also free for everyone on
Claude Academy (`academy.claude.com`), and the curriculum links there. For the
three partner-only courses, each day names a public substitute.

## License

- The software is under the [MIT License](LICENSE). That covers `fde.py`,
  `dashboard/`, `tests/`, and the lab code in `labs/`.
- The written content is under the
  [Creative Commons Attribution 4.0 International License](LICENSE-CONTENT).
  That covers `curriculum/`, `docs/`, and each lab's `README.md` and
  `SOLUTION.md`.

Anthropic and Claude are trademarks of Anthropic, PBC. The material this
project links to keeps its owners' terms.
