# Solution walkthrough: w3d2 Hooks and CI

Read this after you attempt the lab. The reference code is in `solution.py`.

## What the solution does

1. **`decide()`** routes by `tool_name`. Bash commands go through three checks:
   - A regular expression on the whole command catches `curl ... | sh` and
     `bash <(curl ...)`, because the pipe is the dangerous part.
   - The command is split on `;`, `&&`, `||`, and `|`, and each segment is
     tokenized with `shlex`. A leading `sudo` is dropped. `_check_rm()` looks for
     a recursive flag and a root or home target. `_check_push()` looks for a
     force flag or a `+` refspec, then checks each destination branch. A force
     push with no branch is blocked because the hook can't prove it's safe.
   - Each token is checked against the secret rules. A bare word such as
     `secrets` in `grep secrets` isn't a path, so only tokens with a slash, or
     `.env` names, count.
   Edit-type tools check `file_path`. The path is made relative to `cwd` first,
   so the guard judges the repository path, not where the checkout lives.
2. **`main()`** fails closed. If the input can't be parsed, the guard blocks.
3. **`build_settings()`** returns two `PreToolUse` entries: one for `Bash` and one
   for `Edit|Write|MultiEdit`. `$CLAUDE_PROJECT_DIR` makes the command work from
   any folder.
4. **`parse_review()`** checks the envelope first (`is_error`, `subtype`), then
   prefers `structured_output`. It normalizes each finding and drops malformed
   ones instead of crashing, so one bad item doesn't cost the whole review.
5. **`filter_findings()`** applies the severity and confidence floors, removes
   findings already reported on an earlier run, and sorts the rest.
6. **`to_pr_comment()`** starts with a hidden marker, so the CI job can edit its
   previous comment instead of adding a new one on each push.

## Why it matters to an FDE

- Security teams approve controls, not promises. A hook runs on every matching
  tool call, whatever the model decides. Instructions in `CLAUDE.md` guide
  behavior; hooks enforce it. Permission modes control prompting. Keep customer
  repos out of `bypassPermissions`.
- A reviewer that cries wolf gets muted. Precision comes from the prompt's
  explicit criteria (what to report, what to skip, what each severity means).
  The filter is a backstop, not the fix. If one category keeps producing false
  positives, turn that category off while you improve its criteria.
- The same session that wrote code is a weak reviewer of that code. Run review
  as a separate `claude -p` invocation with only the diff and the criteria.
- Tests are the oracle. In CI and on laptops, "done" means the tests pass, and
  the failing test output is the best feedback you can give Claude.

## Common mistakes

- Checking only the first command in `cd x && rm -rf /`.
- Matching `-f` anywhere in a command. `rm -f file.txt` and `git push -f` to a
  feature branch are fine.
- Allowing a force push with no branch because "it might be a feature branch".
- Exiting 1 to block. Only exit code 2 blocks a `PreToolUse` call. Other non-zero
  codes report an error and let the call continue.
- Treating `.env.example` as a secret. Engineers need it, and a guard that blocks
  normal work gets disabled.
- Relying on "only report high-confidence issues" in the prompt. Self-reported
  confidence is a weak signal; categorical criteria are stronger.
- Posting a new comment on every push, so the pull request fills with
  duplicates.
