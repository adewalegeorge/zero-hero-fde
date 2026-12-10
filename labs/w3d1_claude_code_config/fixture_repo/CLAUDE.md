# Atlas Freight monorepo

Atlas Freight (fictional) runs freight routing, dispatch, and billing from this
repository. About 300 engineers work in it, across four teams.

## Layout

- `legacy/`: the Java 8 routing engine, built with Maven. Owned by the Routing team.
- `services/billing/`: the Python 3.11 invoicing service (FastAPI).
- `services/dispatch/`: the Python dispatch scheduler.
- `infra/`: Terraform for the AWS accounts.

## Commands

- Python tests: `make test-py` (runs pytest for every service).
- Java build and tests: `cd legacy && mvn -q verify`.
- Lint everything: `make lint`.

## Rules for every change

- Never read, print, or commit `.env` files or anything under `secrets/`.
- Keep each change to one service unless the task says otherwise.
- Run the tests for the code you touch before you say a change is done.
- Ask the platform team (platform-team@atlasfreight.example) before you add a
  new third-party dependency.

## Background

@docs/architecture.md

Path-specific conventions live in `.claude/rules/`. Don't import them here;
they load when you work on matching files. The string `@docs/not-imported.md`
inside this code span is an example, not an import.

```text
@docs/also-not-imported.md
```
