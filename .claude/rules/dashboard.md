---
paths: ["dashboard/**"]
---

# Dashboard

- Keep it plain JavaScript with no build step and no dependencies. It must work when `fde.py serve` serves the files as they are.
- `dashboard/logic.js` holds the schedule and day-lock rules, and `fde.py` has the same rules in Python. Change both together; `tests/parity.js` and `tests/test_fde.py` check that they agree.
- Build new UI from the components in `dashboard/ui/` and the tokens in `ui/tokens.css`. `docs/design/DESIGN.md` is the design contract.
- Keep the dashboard accessible to WCAG 2.2 AA: one `h1` per view and headings in order, a name on every control, text contrast of at least 4.5:1, the shared `--focus` ring, and targets of at least 24 by 24 pixels.
- After a change, check the affected view in a browser at `http://localhost:8021/`.
