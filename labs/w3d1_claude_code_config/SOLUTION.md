# Solution walkthrough: w3d1 Claude Code configuration

Read this after you attempt the lab. The reference code is in `solution.py`, and
the reference testing rule is in `solution_config/testing.md`.

## What the solution does

1. **`parse_frontmatter()`** reads the block between the two `---` lines. A key
   with no value starts a block list, so the next `- item` lines belong to it.
   An inline `[a, b]` value is split on commas. Quotes are stripped from every
   string. This covers every rule and skill file you meet this week, without
   PyYAML.
2. **`glob_match()`** expands braces first (`*.{yaml,yml}` becomes two
   patterns), then translates each pattern to an anchored regular expression.
   `**/` becomes `(?:.*/)?`, so it matches zero folders as well as many. That is
   why `**/test_*.py` matches a test at the repo root.
3. **`rules_for()`** walks the rules folder, reads each rule's `paths`, and keeps
   the rule when it has no `paths` (a global rule) or when any glob matches.
4. **`resolve_memory_files()`** builds the candidate list in load order: user
   file, project root (`CLAUDE.md`, then `.claude/CLAUDE.md`), then one
   `CLAUDE.md` per folder on the way down to the file. It keeps only files that
   exist. Sibling folders are never on the path, so Billing's rules never reach
   a Dispatch file.
5. **`resolve_imports()`** removes code first, then finds `@path` tokens that
   don't follow a word character (so `platform-team@atlasfreight.example` isn't
   an import). It resolves each path relative to the importing file, recurses
   depth first, and stops at five hops or at a file it has already seen.
6. **`choose_mode()`** collects reasons to plan. Any reason is enough. A task with
   no reasons is small and well scoped, so direct execution is faster and safe.

## Why it matters to an FDE

- "Claude ignores our conventions" is the most common Claude Code complaint in
  a new rollout, and the cause is usually configuration, not the model. The
  first diagnostic question is "where do those instructions live?" Instructions
  in `~/.claude/CLAUDE.md` apply to one person only.
- Context is a budget. A 900-line `CLAUDE.md` costs tokens on every request and
  buries the three rules that matter for the file at hand. Path-scoped rules and
  imports keep each session focused.
- Plan mode is how you stop a 45-file migration from turning into 45 files of
  rework. On a large monorepo, combine it with the Explore subagent and a
  scratchpad file so discovery output doesn't flood the main conversation.

## Common mistakes

- Putting team conventions in the user-level `CLAUDE.md`. They don't reach
  teammates through version control.
- Using a subdirectory `CLAUDE.md` for conventions that cover files spread across
  the repo, such as tests. A glob rule (`**/test_*.py`) covers every folder in
  one file.
- Translating `**/` to `.*/`. That requires at least one folder, so a test file
  at the root doesn't match.
- Importing every rules file into `CLAUDE.md`. That loads them all, every time,
  and defeats path scoping.
- Treating `@` in an email address or a code example as an import.
- Using plan mode for a one-line fix with a clear stack trace. It adds a round
  trip and no safety.
