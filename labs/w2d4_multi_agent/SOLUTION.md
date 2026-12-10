# Solution walkthrough: w2d4 multi-agent orchestration

Read this after you attempt the lab. The reference code is in `solution.py`.

## What the solution does

1. **`build_subagent_prompt()`** puts four things in one string: the overall
   research goal, the subtask id and query, any context from earlier work, and
   the output contract. The subagent's request has one user message and nothing
   else, so the prompt is its entire world.
2. **`plan()`** asks the default model for subtasks in JSON and validates the
   agent names before any work starts. A typo in the plan fails fast instead of
   surfacing as a confusing `KeyError` halfway through.
3. **`dispatch()`** makes a fresh request per attempt, using the fast model and
   the subagent's own system prompt. It parses the JSON and drops any finding
   without a source, a location, or a numeric confidence. If the call raises or
   the reply isn't valid JSON, it retries. After the last attempt, it raises
   `SubagentError` with the exception type in the message.
4. **`detect_conflicts()`** groups findings by normalized topic. If a group
   contains different claims, the whole group goes into the conflict list with
   every source attached. Matching claims from two sources aren't a conflict.
5. **`run()`** plans, dispatches each subtask, and catches `SubagentError` per
   subtask. Each failure becomes a gap that says what was attempted, which agent
   ran it, and what went wrong. The report includes a coverage ratio, so readers
   see at a glance how complete it is.

## Why it matters to an FDE

- Research and analysis customers judge your system by its worst claim. One
  unsourced number in a client deliverable costs more trust than ten good
  findings earn.
- Partial results with marked gaps are what a human analyst can work with. A run
  that crashes on one timeout throws away nine good subtasks.
- When the coordinator handles all routing, you get one place to log, budget, and
  enforce rules. Subagents that talk to each other directly are hard to debug.

## Common mistakes

- **Assuming shared memory.** Writing "analyze the documents we discussed" in a
  subagent prompt. The subagent never saw that discussion.
- **Summarizing away provenance.** Passing "the market is about EUR 2 billion" to
  synthesis without the source and page.
- **Averaging or picking a winner.** Reporting EUR 1.85 billion, or only the
  higher-confidence figure, hides a real disagreement the analyst needs to see.
- **Suppressing failures.** Returning `{"findings": []}` when the search timed
  out tells the report "no evidence exists", which is false.
- **Failing the whole run.** Letting one exception escape `run()`.
- **Giving every subagent every tool.** A synthesis agent with web search starts
  searching instead of synthesizing.
