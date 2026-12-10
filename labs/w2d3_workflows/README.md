# Lab w2d3: Workflows before agents

## Story

**Customer:** Northwind Outfitters (fictional), an outdoor-gear retailer with a
support organization of 120 agents.
**Your role:** Forward deployed engineer (FDE).

Northwind's VP of customer experience, Elena Okafor, read about autonomous
agents and wants "one agent that handles every ticket end to end". Her support
operations manager, Tomás Reyes, is worried: 70% of tickets fall into five
predictable categories, the team needs every reply to follow the return policy,
and a duplicate-refund incident last year cost $18,000. You've agreed to show
Elena that most of the value comes from simpler, testable workflows: a router
that sends tickets to the right handler, a chain with checks between steps, a
vote for high-stakes classifications, and a reviewer loop for reply quality.

## Goals

By the end of this lab, you can:

- Name the workflow patterns in "Building effective agents" (prompt chaining,
  routing, parallelization, orchestrator-workers, evaluator-optimizer) and say
  when each one fits.
- Build a router that sends a cheap classification to the fast model and handles
  unexpected labels safely.
- Build a prompt chain with programmatic gates between steps.
- Use voting to turn several samples into one decision, and treat a tie as a
  signal to escalate.
- Run an evaluator-optimizer loop where the evaluator works in a fresh context.
- Explain when a fixed pipeline beats dynamic decomposition, and why large
  reviews work better as per-file passes plus a cross-file pass.

## Steps

1. Read "Building effective agents" end to end. Write one sentence per pattern
   on when you'd use it at Northwind.
2. Read `exercise.py`. Every function makes single-turn calls, and the system
   prompt constants are already written.
3. Implement `route()`. Send the classification to `FAST_MODEL`, normalize the
   label, and fall back to `other`.
4. Implement `chain()`. Call the gate after every step and stop as soon as it
   returns `False`.
5. Implement `vote()`. Count only parseable labels, and return `None` on a tie.
6. Implement `evaluator_optimizer()`. Keep the evaluator call separate from the
   generator's history, and count rounds as evaluations.
7. Run the tests:

   ```bash
   python3 fde.py test w2d3
   ```

8. Write a half-page note to Elena: which Northwind ticket types get a workflow,
   which (if any) need an agent, and what evidence would change your mind.

## Hints

- Routing is a classification problem. It deserves the cheapest model that is
  accurate enough, and a catch-all path for labels you didn't expect.
- A gate is ordinary code: a regex, a schema check, a length limit. It costs
  nothing and catches bad intermediate output before it spreads.
- Majority voting only helps when the samples are independent. In production,
  send the calls in parallel; this lab sends them in sequence so the fake client
  stays deterministic.
- Self-review in the same conversation is weak: the model already believes its
  reasoning. A fresh evaluator call with a different system prompt is a stronger
  check.

## Stretch (optional)

- Add `review_files(client, files)`: one call per file for local issues, then one
  cross-file call that receives only the per-file findings. Compare it with one
  call that reviews all files at once.
- Run `route()` against the real API with 20 sample tickets and measure accuracy
  per category, not only overall.

## Exam mapping

Claude Certified Architect – Foundations, Domain 1 (Task 1.6: fixed pipelines
versus dynamic decomposition, prompt chaining) and Domain 4 (Task 4.6:
independent review instances and multi-pass review).
