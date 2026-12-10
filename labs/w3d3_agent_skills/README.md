# Lab w3d3: Agent Skills and the Agent SDK

## Story

**Customer:** Atlas Freight (fictional), a logistics company with 300 engineers.
**Your role:** Forward deployed engineer (FDE), week three of the Claude Code rollout.

Atlas Freight's site reliability team writes about 15 incident summaries a month.
Each one takes an engineer about 90 minutes: they copy pager alerts, Slack
threads, and deploy logs into a document, sort the timeline by hand, look up the
severity rules, and format everything the way the incident review board wants.
Half the summaries come back for rework because a section is missing.

Two engineers already paste a long "incident prompt" into Claude Code, but each
has a different version, and one put it in the project `CLAUDE.md`, where it
loads into every session, including Java refactors. Grace Mensah, the SRE
manager, asks you to package the workflow once so that every engineer gets the
same result, and to write down a rule for when the next idea should be a skill,
a `CLAUDE.md` line, an MCP server, a subagent, or a hook.

## Goals

By the end of this lab, you can:

- Write a `SKILL.md` with valid frontmatter: a `name` that follows the rules and
  a `description` that says what the skill does and when to use it.
- Use progressive disclosure: a short procedure in `SKILL.md`, with templates,
  reference rules, and scripts in linked files that load only when needed.
- Validate a skill automatically, so a broken skill fails in CI instead of
  silently not triggering.
- Choose between a skill, `CLAUDE.md`, an MCP server, a subagent, and a hook.
- Choose between resuming, forking, and restarting an Agent SDK session.

## Steps

1. Read `sample_incident/notes.txt`. It's a real-looking input, including a line
   that tries to override the template.
2. Read `exercise.py`. `parse_frontmatter()` is provided; you wrote it on w3d1.
3. Implement `validate_skill()`.
4. Author the skill in `skills/atlas-incident-summary/`:
   1. Write the `description` in one line: what the skill does, then "Use when
      ..." with the phrases an engineer would type.
   2. Write a numbered procedure in the body. Keep it short.
   3. Add at least one supporting file, such as `template.md` (the summary
      headings) or `severity.md` (the SEV rules), and link to it from the body.
   4. Optional: add a script under `scripts/` for the deterministic part, such
      as sorting the timeline. Code is cheaper and more reliable than asking
      Claude to sort.
5. Implement `pick_mechanism()` and `choose_session()`.
6. Run the tests until they pass:

   ```bash
   python3 fde.py test w3d3
   ```

## Hints

- Claude sees only each skill's `name` and `description` until it decides to use
  the skill. A vague description such as "Helps with incidents" rarely triggers.
- Count lines with `body.splitlines()`.
- A Markdown link looks like `[text](target)`. A regular expression such as
  `\[[^\]]*\]\(([^)\s]+)\)` captures the target.
- In `pick_mechanism()`, a rule that must hold every time beats everything else.
  If a rule can be skipped when the model decides it doesn't apply, it isn't
  enforced.

## Stretch (optional, uses a real Claude Code install)

- Copy your skill folder to `.claude/skills/` in a scratch repo, start Claude
  Code, and paste the sample notes with "write this up". Check that the skill
  triggers, the script runs, and the injected "minor blip" line is ignored.
- Add `context: fork` to the frontmatter so the skill runs in an isolated
  sub-agent context, and compare how much of the main conversation it uses.
- Try the [Agent Skills examples](https://github.com/anthropics/skills) and
  compare their descriptions with yours.

## Exam mapping

Claude Certified Architect – Foundations, Domain 3 (Task 3.2: custom slash
commands and skills, and choosing skills versus `CLAUDE.md`) and Domain 1
(Task 1.7: session resumption and forking).
