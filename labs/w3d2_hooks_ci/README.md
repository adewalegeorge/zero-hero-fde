# Lab w3d2: Hooks and CI

## Story

**Customer:** Atlas Freight (fictional), a logistics company with 300 engineers.
**Your role:** Forward deployed engineer (FDE), week two of the Claude Code rollout.

The pilot engineers love Claude Code, and now Atlas Freight wants it in two more
places: on every laptop with fewer permission prompts, and in CI as an automatic
pull request reviewer. Dana Okafor, the security lead, won't sign off yet. Last
quarter a contractor's script force-pushed over `main` and wiped two days of
commits, and an engineer once pasted a production `.env` into a ticket. She
wants guarantees, not instructions in a `CLAUDE.md` that the model "usually"
follows. Marcus Lee, who runs developer experience, has a different worry: the
last AI reviewer they tried posted 40 style nits per pull request, and engineers
muted it within a week.

Your task is to build a `PreToolUse` guard hook that blocks the dangerous
actions every time, and the parsing and filtering layer for a CI review job
that posts only findings engineers act on.

## Goals

By the end of this lab, you can:

- Write a command hook that reads tool calls as JSON on stdin and blocks them
  with exit code 2 and a reason Claude can act on.
- Explain why a hook, not a `CLAUDE.md` instruction or a permission mode, is the
  right tool for a rule that must hold every time.
- Wire the hook into `settings.json` with matchers.
- Parse `claude -p --output-format json` output, filter findings by explicit
  severity and confidence, avoid duplicate comments on re-runs, and format a pull
  request comment.

## Steps

1. Read `exercise.py`, including `REVIEW_PROMPT`. Notice that the prompt lists
   what to report and what to skip. That list does most of the work.
2. Implement `decide()`. Split chained Bash commands into segments and check each
   one. Use `shlex.split()` to tokenize, and fall back to `str.split()` when the
   quotes don't balance.
3. Implement `main()`. It reads stdin, calls `decide()`, writes the reason to
   stderr, and returns the exit code. It fails closed on bad input.
4. Implement `build_settings()`.
5. Implement `parse_review()`, `filter_findings()`, and `to_pr_comment()`.
6. Run the tests until they pass:

   ```bash
   python3 fde.py test w3d2
   ```

7. Try the hook by hand:

   ```bash
   echo '{"tool_name":"Bash","tool_input":{"command":"git push -f origin main"}}' \
     | python3 labs/w3d2_hooks_ci/exercise.py; echo "exit=$?"
   ```

## Hints

- Exit code 2 blocks the tool call and sends stderr to Claude. Write the reason
  so that Claude can choose a safe alternative on its own.
- `git push --force` with no branch pushes whatever the current branch is. The
  hook can't see that, so it blocks.
- `HEAD:main` and `+main` are refspecs. The destination is the part after the
  colon, without the `+`.
- `claude -p` with `--json-schema` returns the validated object in
  `structured_output`. Without it, you get free text in `result`, which is why
  the fallback parser exists.

## Stretch (optional, uses a real Claude Code install)

- Copy `exercise.py` to `.claude/hooks/guard_hook.py` in a scratch repo, write
  `build_settings()` output to `.claude/settings.json`, and ask Claude Code to
  run `rm -rf /tmp/../`. Watch the hook block it, and read how Claude responds to
  the reason.
- Write a GitHub Actions job that runs
  `claude -p "$(cat review_prompt.txt)" --output-format json --json-schema schema.json`
  on each pull request, pipes the output to `parse_review()`, and posts
  `to_pr_comment()`. Pass the previous run's findings as `already_reported`.

## Exam mapping

Claude Certified Architect – Foundations, Domain 3 (Task 3.5: tests as the
oracle for iterative refinement; Task 3.6: Claude Code in CI/CD with `-p`,
`--output-format json`, and `--json-schema`) and Domain 4 (Task 4.1: explicit
criteria that reduce false positives).
