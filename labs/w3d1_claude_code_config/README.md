# Lab w3d1: Claude Code configuration

## Story

**Customer:** Atlas Freight (fictional), a logistics company with 300 engineers
and a monorepo that mixes a Java 8 routing engine with newer Python services.
**Your role:** Forward deployed engineer (FDE), week one of a Claude Code rollout.

Atlas Freight gave Claude Code to 40 engineers last month. The feedback is mixed.
The Routing team says Claude keeps suggesting Java 17 features in a Java 8
module. The Billing team says Claude ignores their "money is `Decimal`" rule.
A new hire says Claude never follows the team conventions that everyone else
sees. Priya Raman, the platform lead, found the cause in an hour: all the
guidance lives in one 900-line `CLAUDE.md` on her own laptop, in
`~/.claude/CLAUDE.md`. Nobody else has it, and her copy loads Terraform rules
into every Java session.

Your task is to design a project configuration that every engineer gets from
version control, that loads only what applies to the file at hand, and that
helps engineers pick plan mode or direct execution.

## Goals

By the end of this lab, you can:

- Explain the `CLAUDE.md` hierarchy (user, project, subdirectory) and predict
  which memory files apply to a given file.
- Keep `CLAUDE.md` modular with `@path` imports, and know what doesn't count as
  an import.
- Scope conventions to files with `.claude/rules/*.md` and `paths:` globs, and
  choose rules over subdirectory `CLAUDE.md` files when files are spread out.
- Recommend plan mode or direct execution for a task, with reasons.

## Steps

1. Explore `fixture_repo/`. It's a trimmed copy of the Atlas Freight monorepo
   with a project `CLAUDE.md`, subdirectory `CLAUDE.md` files, `@` imports,
   path-scoped rules in `.claude/rules/`, and a custom command in
   `.claude/commands/`. Note which instructions apply everywhere and which apply
   to one team.
2. Read `exercise.py`. Each function has a docstring that states the contract the
   tests check.
3. Implement `parse_frontmatter()`. Rules and skills share this format.
4. Implement `glob_match()`. Translate the glob to a regular expression. Handle
   `**/` (zero or more folders), `*`, `?`, and `{a,b}`.
5. Implement `rules_for()`. A rule without `paths` applies to every file.
6. Implement `resolve_memory_files()` and `resolve_imports()`.
7. Implement `choose_mode()`.
8. Write your own rule at `fixture_repo/.claude/rules/testing.md`. Atlas Freight's
   tests are spread across every service: Python files named `test_*.py` or
   `*_test.py`, and Java files under `src/test/`. Give the rule a `paths:` list
   that matches all of them and none of the production code. Add three or four
   testing conventions in the body.
9. Run the tests until they pass:

   ```bash
   python3 fde.py test w3d1
   ```

## Hints

- Order matters in the memory hierarchy. Broad instructions load first, and
  more specific ones load closer to the file.
- `os.path.dirname("services/billing/api/invoices.py")` gives you the folders
  to walk. Split on `/` and join one part at a time.
- In a glob, handle `**/` before `**`, and `**` before `*`.
- Remove fenced code blocks before inline code spans. A fence contains backticks
  too.
- Use a `seen` set in `resolve_imports()`. The fixture's `architecture.md` and
  `glossary.md` import each other on purpose.

## Stretch (optional)

- Open `fixture_repo/` in Claude Code, run `/memory`, and compare the list with
  what `resolve_memory_files()` returns for a file you open.
- Split the Billing rules into `.claude/rules/billing-money.md` with
  `paths: ["services/billing/**/*.py"]`, and decide whether that is better than
  `services/billing/CLAUDE.md`. Write down your reason.
- Write a second custom command, `.claude/commands/explain-module.md`, that tells
  Claude to send discovery to the Explore subagent and keep a scratchpad of
  findings, so a large module doesn't flood the main context.

## Exam mapping

Claude Certified Architect – Foundations, Domain 3 (Task 3.1: `CLAUDE.md`
hierarchy and `@import`; Task 3.3: path-specific rules; Task 3.4: plan mode
versus direct execution) and Domain 5 (Task 5.4: managing context in large
codebase exploration).
