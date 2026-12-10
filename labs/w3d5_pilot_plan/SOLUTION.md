# Solution walkthrough: w3d5 Pilot plan and adoption

Read this after you attempt the lab. The reference code is in `solution.py`, and
the reference plan is in `reference_pilot_plan.md`.

## What the solution does

1. **`score_use_case()`** validates every criterion, inverts risk, and computes a
   weighted score out of 100. It then checks disqualifiers separately. A
   candidate with no data access can't pilot, however valuable it looks.
2. **`build_pilot_plan()`** enforces the order of work. It refuses to plan
   without a baseline, refuses a measure with no baseline, and refuses a target
   that doesn't improve on the baseline. It computes the percentage change, so
   the plan states the size of the promise. It keeps the first slice to one
   workflow and a supportable group, and derives three waves with gates.
3. **`lint_pilot_doc()`** splits the document into `##` sections and checks what
   an executive needs: every section present and filled, numbers in the
   baseline and the measures, an owner for every risk, and no placeholders.

## How the story's candidates score

- **Billing bug fixes**: high value, high feasibility, full data access, low
  risk, and straightforward to measure. The pilot.
- **Java 8 to 17 migration**: high value but large, slow to show results, and
  hard to measure in six weeks. Backlog; revisit after wave 2 with plan mode.
- **Auto-approve carrier invoices**: risk 5 with no human review. Disqualified
  as described. A version that drafts approvals for a human is a fair
  candidate later.
- **Incident summaries**: small, measurable, and already built. A good second
  workload.
- **Hackathon**: no measure of success. Disqualified as a pilot, though fine as
  an enablement event.

## Why it matters to an FDE

- Pilots fail on scope and measurement far more often than on model quality.
  The baseline and the agreed measures are what turn "people like it" into a
  funded rollout.
- Disqualifiers protect the customer and you. A pilot with no data access or
  no sponsor stalls, and the stall is blamed on Claude.
- The next workload comes from the pilot users. Track what they ask for.

## Common mistakes

- Starting to build before you measure the baseline.
- Agreeing on success measures after the results are in.
- Choosing the most impressive use case instead of the one that can show
  results in six weeks.
- A first slice that spans several teams and workflows.
- Risks without owners. Nobody acts on them.
