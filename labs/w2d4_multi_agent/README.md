# Lab w2d4: Multi-agent orchestration

## Story

**Customer:** Lumen Ridge Research (fictional), a 40-person market research firm.
**Your role:** Forward deployed engineer (FDE).

Lumen Ridge sells market studies to retailers, including Northwind Outfitters
(fictional). Their analysts spend about 30 hours on each first-draft study, mostly
collecting web sources and reading client documents. A prototype "research
agent" cut that to two hours, but the head of research, Dr. Amara Lindqvist,
stopped using it after it reported a market size with no source, quietly picked
one of two conflicting statistics, and returned nothing at all when a single web
search timed out. Her rule for the rebuild: every claim cites a source and a
location, disagreements stay visible, and a partial report with marked gaps beats
no report.

## Goals

By the end of this lab, you can:

- Build a hub-and-spoke coordinator that plans subtasks and routes every
  subagent call through itself.
- Write self-contained subagent prompts, because subagents don't inherit the
  coordinator's context.
- Keep claim-source mappings (source, location, confidence) intact from subagent
  to final report.
- Detect conflicting claims and keep both with attribution instead of picking
  one.
- Recover locally from a transient subagent failure, and record a gap when
  recovery fails, without failing the whole run.

## Steps

1. Read "How we built our multi-agent research system". Note how the lead agent
   describes subtasks and what each subagent returns.
2. Read `exercise.py`. The prompts and the `Finding` class are complete.
3. Implement `build_subagent_prompt()`. Ask yourself: if a contractor read only
   this prompt, could they do the work?
4. Implement `detect_conflicts()`. Corroboration and conflict are different
   outcomes; the tests check both.
5. Implement `Coordinator.__init__()` and `plan()`.
6. Implement `dispatch()`: one fresh request per attempt, parsing and filtering,
   and local retries.
7. Implement `run()`. A failed subtask becomes a gap with enough detail for the
   analyst to follow up.
8. Run the tests:

   ```bash
   python3 fde.py test w2d4
   ```

## Hints

- The coordinator plans with `DEFAULT_MODEL`, and subagents use `FAST_MODEL`.
  Subagents do narrow, high-volume work; the coordinator does the judgment.
- "No findings" is a successful search. A timeout is a failure. Keep them apart
  so the analyst knows whether to look again.
- Treat a reply that isn't valid JSON like a failed call: retry it locally.
- In the Claude Agent SDK, the coordinator spawns subagents with the Task tool
  (its `allowedTools` must include `"Task"`), and parallel subagents come from
  several Task calls in one coordinator turn. This lab models the same data flow
  with plain function calls.

## Stretch (optional)

- Run the dispatches concurrently with `concurrent.futures.ThreadPoolExecutor`
  and keep the findings in subtask order.
- Add gap filling: after `run()`, ask the planner model for follow-up subtasks
  that target the topics in `gaps` and `conflicts`, then run one more round.
- Add a `date` field to `Finding` and only flag a conflict when two claims cover
  the same period.

## Exam mapping

Claude Certified Architect – Foundations, Domain 1 (Task 1.2: coordinator-subagent
patterns; Task 1.3: explicit context passing) and Domain 5 (Task 5.3: error
propagation with partial results; Task 5.6: provenance and conflicting sources).
