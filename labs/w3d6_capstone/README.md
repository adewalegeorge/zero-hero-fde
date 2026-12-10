# Lab w3d6 capstone: Patient-message triage pilot

## Story

**Customer:** Lumen Health Clinics (fictional), 22 primary care clinics with a
patient portal.
**Your role:** Forward deployed engineer (FDE), leading a pilot from design to
the go or no-go readout.

Lumen's portal receives about 1,800 patient messages a day. Six front-desk
coordinators read them in arrival order and forward each one to the nurse line,
scheduling, pharmacy, billing, or records. The median wait before a message
reaches the right team is 4.5 hours, and last winter a message about chest
tightness sat in the queue for most of a day. That incident started this
project.

Dr. Amara Osei, the chief medical officer, sponsors the pilot. She has set one
rule that isn't negotiable: **no urgent message may be missed**. Rafael Ortiz,
the compliance officer, adds three more: identifiers such as phone numbers and
medical record numbers (MRNs) don't go to the model, the system can't be talked
out of its job by a message, and every message the system can't classify goes
to a human. The finance team has approved up to $50 a month for model usage in
the pilot.

You have 12 labeled messages that clinicians wrote to cover the hard cases,
including one with an injected instruction. Your task is to build the triage
pipeline, evaluate it, and produce the readiness report Dr. Osei will use to
decide.

## Goals

By the end of this lab, you can:

- Combine the week's techniques in one pipeline: redaction, an injection-safe
  prompt, structured output with validation and retry, a fail-safe fallback, and
  a deterministic guard.
- Explain why a code-level guard, not the prompt, carries a safety rule that
  must hold every time.
- Evaluate against labeled data with a per-class metric (urgent recall), not
  only overall accuracy.
- Forecast cost and write a readiness report with explicit pass or fail checks.

## Steps

1. Read `fixtures/messages.json` and `fake_model.py`. The fake model is a
   reasonable classifier with realistic flaws. Find each flaw before you start.
2. Read `exercise.py`. `SYSTEM_PROMPT` and the constants are provided.
3. Implement `redact()` and `build_request()`.
4. Implement `parse_classification()` and `classify()`.
5. Implement `find_red_flag()`, `apply_guard()`, and `triage()`.
6. Implement `evaluate()`, `forecast_cost()`, and `readiness_report()`.
7. Run the tests until they pass:

   ```bash
   python3 fde.py test w3d6
   ```

8. Print `readiness_report(...)["markdown"]` for the evaluation with and without
   the guard. Write three sentences for Dr. Osei that explain the difference.

## Hints

- The fake model reads only the text inside `<patient_message>` tags in the first
  user turn. If your request doesn't wrap the message, nothing classifies.
- On a retry, send the assistant's invalid reply back with the validation error.
  The model fixes what you name.
- Run the guard on the original message. Redaction shouldn't hide symptoms, but
  the guard must never depend on that.
- Twelve examples are enough to show the design works, not to launch. Note in
  your readout how many labeled messages you need before wave 2.

## Stretch (optional)

- Add three adversarial messages of your own (a symptom described in slang, a
  message in Spanish, a second injection style) and see which layer catches each.
- Use `log_record()` from w3d4 to log every triage decision, and check that no
  identifiers reach the log.
- Add a `human_review` queue for `fallback` and `injection_suspected` messages,
  and report its expected daily size.

## Exam mapping

Claude Certified Architect – Foundations, Domain 4 (Task 4.3: structured output;
Task 4.4: validation and retry loops), Domain 5 (Task 5.2: escalation; Task 5.5:
human review), and Domain 1 (Task 1.4: programmatic enforcement instead of
prompt guidance for rules the model must not break).
