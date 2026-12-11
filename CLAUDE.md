# Zero to hero: Claude forward deployed engineer

A self-paced study environment: a curriculum of 21 lessons, offline Python labs
with tests, a local dashboard, and a command-line tool. Everything runs locally.
There is no hosting and no build step.

## Layout

- `fde.py`: the command-line tool and the local dashboard server. Python 3.9+, standard library only.
- `dashboard/`: plain JavaScript, HTML, and CSS, with hash routing. `ui/` holds the shared components and design tokens.
- `curriculum/`: the program and week files, in the shape `curriculum/SCHEMA.md` describes.
- `labs/<id>/`: `exercise.py` (the learner's file), `solution.py`, `test_lab.py`, `README.md`, and `SOLUTION.md`. Shared helpers are in `labs/common/`.
- `tests/`: tests for `fde.py` and the dashboard rules.
- `progress/`: the learner's personal data. Git ignores it.

## Commands

- Run everything: `python3 fde.py verify`. It checks every reference solution, validates the curriculum, and runs `tests/`.
- One lab: `python3 fde.py test w1d1`. To test the reference instead of the exercise, set `FDE_TARGET=solution`.
- Dashboard: `python3 fde.py serve`, then open `http://localhost:8021/`.

## Rules for every change

- Run `python3 fde.py verify` before you call a change done.
- Don't commit, merge, or push unless the learner asks. When they do, use Gitflow: `feature/*` from `develop`, merged with `--no-ff`; `main` changes only through `release/*` or `hotfix/*`.
- Never put API keys, tokens, or personal data in the repository. Learners sign in with `ant auth login`, export `ANTHROPIC_API_KEY`, or put it in the ignored `.env` file, which `labs/common/live.py` loads for live runs. Don't read or print `.env`.
- Labs run offline against the fake client in `labs/common/fakes.py`. Live API tests run only when `FDE_LIVE=1`.
- Write prose, comments, and commit messages in the Google developer documentation style: second person, present tense, active voice, and sentence-case headings.

Area-specific rules are in `.claude/rules/`.
