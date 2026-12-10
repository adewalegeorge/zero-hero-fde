# Pilot plan: Claude Code for Atlas Freight billing fixes

## Use case

The Billing team (14 engineers) fixes about 60 bug tickets a month in
`services/billing`. Most fixes are small, but engineers spend most of the time
finding the code path and writing the regression test. Claude Code with the
project configuration from w3d1 and the guard hook from w3d2 targets that time.
It's first because the code is well tested, the team volunteered, and the bug
backlog (212 tickets) is a visible pain for the CFO's office.

## Stakeholders

- Executive sponsor: Lena Fischer, VP Engineering. Owns the go or no-go decision.
- Day-to-day owner: Tomas Ruiz, Billing engineering manager.
- Users: 8 Billing engineers in the first slice.
- Approvers: Dana Okafor (security) signed off on the hook and permission
  settings; Priya Raman (platform) owns the shared configuration.

## Baseline

Measured from Jira and GitHub over the 8 weeks before the pilot, before anyone
had access:

- Median time from "in progress" to merged for billing bug tickets: 3.4 days.
- Billing bug tickets closed per engineer per week: 1.1.
- Share of bug-fix pull requests merged with a new regression test: 41%.

## Success measures

Agreed with Lena Fischer on 2 November 2026, measured over pilot weeks 3 to 6:

- Median bug ticket cycle time falls from 3.4 days to 2.4 days or less.
- Bug tickets closed per engineer per week rise from 1.1 to 1.5 or more.
- Bug-fix pull requests with a new regression test rise from 41% to 75% or more.

## First slice

One workflow: billing bug tickets labeled `bug` and estimated at 3 points or
less. One team: the 8 Billing engineers who volunteered. Feature work, the
legacy Java engine, and database migrations are out of scope.

## Rollout waves

1. Wave 1, pilot (weeks 1-6): 8 Billing engineers. Weekly office hours with the
   FDE, and a shared channel for prompts and skills that worked.
2. Wave 2, expansion (weeks 7-12): about 75 engineers across Billing, Dispatch,
   and Platform. Gate: wave 1 met every success measure. Two pilot engineers
   become champions and run the onboarding sessions.
3. Wave 3, general availability (from week 13): all 300 engineers, including the
   Java teams, with path-specific rules for `legacy/`. Gate: wave 2 met every
   success measure and no security incidents.

## Risks

- Engineers accept fixes without reading them. Owner: Tomas Ruiz. Mitigation:
  normal code review stays mandatory, and the CI reviewer flags missing tests.
- Secrets or production data reach a session. Owner: Dana Okafor. Mitigation:
  the guard hook blocks `.env` and `secrets/`, and pilot laptops have no
  production credentials.
- The measures move for reasons other than Claude Code, such as a quiet month.
  Owner: the FDE. Mitigation: compare against the Dispatch team, which has no
  access in wave 1, over the same weeks.
- Usage fades after week 2. Owner: Tomas Ruiz. Mitigation: weekly office hours,
  and a skill library seeded with the three workflows engineers use most.
