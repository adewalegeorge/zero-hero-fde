# Lab w3d5: Pilot plan and adoption

## Story

**Customer:** Atlas Freight (fictional), a logistics company with 300 engineers.
**Your role:** Forward deployed engineer (FDE), turning a trial into a program.

Three weeks in, Atlas Freight has working configuration, a guard hook, a CI
reviewer, and an incident skill. Lena Fischer, VP Engineering, now has to decide
whether to fund 300 seats. She asks for a pilot plan she can defend to the CFO
by Friday. On her desk are five candidate use cases from different teams:

| Candidate | Pitch |
|---|---|
| Billing bug fixes | "Our backlog is 212 tickets." |
| Java 8 to 17 migration | "It's the most expensive project we have." |
| Auto-approve carrier invoices | "Finance spends 400 hours a month on this." |
| Incident summaries | "SRE loses 20 hours a month." |
| "AI for everything" hackathon | "Let people explore." |

Some are good pilots. Some are good ideas that would make bad pilots. One has no
way to show success, and one puts money decisions in front of a model with no
human review.

Your task is to score the candidates, build a plan for the winner with a
measured baseline and agreed success measures, and write the plan as a document
Lena can forward.

## Goals

By the end of this lab, you can:

- Qualify a use case on value, feasibility, data access, risk, and
  measurability, with disqualifiers that a high average can't hide.
- Capture a baseline before you build, and agree success measures up front.
- Choose the smallest valuable first slice, and plan rollout waves with gates.
- Write a pilot plan an executive can act on.

## Steps

1. Take the Delivery Methodology course before you start. It isn't linked
   publicly: Claude Partner Network members open it from the FDE learning path on
   the [Anthropic Partner Academy](https://anthropic.skilljar.com/). If you can't
   open it, start from this README and `SOLUTION.md`.
2. Read `exercise.py`. Each function has a docstring that states the contract the
   tests check.
3. Implement `score_use_case()`. Score the five candidates in the story with your
   own 1-5 ratings and note which ones the disqualifiers catch.
4. Implement `build_pilot_plan()`.
5. Implement `lint_pilot_doc()`.
6. Write your plan in `my_pilot_plan.md` for the candidate you picked. Use real
   numbers from the story, name a sponsor and an owner, and give every risk an
   owner.
7. Run the tests until they pass:

   ```bash
   python3 fde.py test w3d5
   ```

## Hints

- A baseline you measure after launch is a guess. The plan refuses to build
  without one.
- Two or three success measures are enough. Ten measures means nobody agrees on
  what success is.
- The first slice is one workflow and one team you can support personally. A
  pilot across every team tells you nothing about why it worked or didn't.
- In the linter, split the document on lines that start with `## `.

## Stretch (optional)

- Write a one-page executive readout for the end of week 6, assuming the pilot
  met two of three measures. Lead with the decision you need, then the evidence,
  then the plan for the missed measure.
- Draft the "next workload" list: three use cases the pilot users asked for,
  scored with `score_use_case()`.

## Exam mapping

This lab covers delivery practice from the Academy FDE path rather than one exam
task. It supports Domain 5 (Task 5.5: human review for high-risk decisions) and
the success-criteria thinking behind every evaluation question.
