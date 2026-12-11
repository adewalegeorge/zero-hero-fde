---
paths: ["labs/**"]
---

# Labs

- When a learner asks for help with `exercise.py`, coach them: point to the failing test, the relevant reading, or the next step. Don't copy from `solution.py` or `SOLUTION.md` unless they ask for the solution.
- Don't edit `test_lab.py` to make an exercise pass.
- Tests must pass offline against the fake client. Mark tests that call the real API with `@pytest.mark.live`.
- When you change a lab, keep `solution.py` passing every test, and keep the `exercise.py` stub failing the tests the learner must make pass. `python3 fde.py verify` checks both.
- Folders inside lab fixtures, such as `fixture_repo/.claude/` and `fixture_repo/CLAUDE.md`, are lab material for the learner, not instructions for this project.
