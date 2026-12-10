# Solution walkthrough: w3d3 Agent Skills and the Agent SDK

Read this after you attempt the lab. The reference code is in `solution.py`, and
the reference skill is in `solution_skills/atlas-incident-summary/`.

## What the solution does

1. **`validate_skill()`** stops early when there is nothing to check (no
   `SKILL.md`, or no frontmatter). Otherwise it collects every problem in one
   pass, so an author fixes everything at once:
   - `_check_name()` applies the naming rules: lowercase letters, numbers, and
     hyphens, at most 64 characters, no reserved words, and the same as the
     folder name.
   - `_check_description()` checks length and looks for "when". The description
     is the only part Claude reads when it decides whether to use a skill, so it
     must carry the trigger.
   - The body must exist and stay under 500 lines.
   - Every relative link must resolve. A broken link means Claude reaches for a
     template that isn't there, in the middle of the workflow.
2. **The reference skill** has a two-sentence description and a short procedure.
   The template, the severity guide, and the timeline script live in separate
   files. Claude loads each one only at the step that needs it. The script does
   the deterministic work (sorting and de-duplicating timestamps), which costs no
   tokens and never gets it wrong. The last paragraph tells Claude to treat the
   notes as data, which handles the injected "minor blip" line.
3. **`pick_mechanism()`** walks a priority list. Enforcement comes first, because
   only a hook guarantees an action. Access comes next, because no instruction
   helps if Claude can't reach the system. Context isolation comes before
   always-on conventions and on-demand procedures. Each extra flag adds a reason
   that names the complementary mechanism.
4. **`choose_session()`** forks when you want to compare approaches from the same
   starting analysis, restarts with a summary when the old tool results are
   stale, and otherwise resumes, listing the files that changed.

## Why it matters to an FDE

- Skills are how a customer's best engineer becomes everyone's default. The
  workflow is versioned with the repo, reviewed like code, and costs almost no
  context until someone needs it.
- Customers often ask for "a skill" when they need something else. A rule that
  must never be broken is a hook. Data in Jira or PagerDuty needs an MCP server.
  A one-line convention belongs in `CLAUDE.md`. Getting this right early avoids a
  rebuild later.
- Long investigations span days. Resuming a session after a large refactor
  replays tool results that are no longer true. A fresh session with a short,
  structured summary is more reliable.

## Common mistakes

- Writing the description as a title ("Incident summaries"). Claude can't tell
  when to use it.
- Pasting the template, the severity rules, and examples into `SKILL.md`. The
  whole file loads when the skill triggers, and the procedure gets lost.
- Asking Claude to sort and de-duplicate timestamps instead of using a script.
- Putting an on-demand workflow in `CLAUDE.md`, so it costs context in every
  session.
- Using a skill to enforce a rule ("never edit migrations"). Skills guide; hooks
  enforce.
- Forking when you only want to continue. Forks diverge; changes in one branch
  don't appear in the other.
