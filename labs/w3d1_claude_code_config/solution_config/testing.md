---
paths:
  - "**/test_*.py"
  - "**/*_test.py"
  - "**/src/test/**/*.java"
---

# Tests

- Python tests use pytest and the shared fixtures in `services/conftest.py`.
  Don't add new fixtures when an existing one fits.
- Java tests use JUnit 4. Name the class after the class under test plus `Test`.
- Each test checks one behavior. Name it after that behavior, such as
  `test_invoice_total_ignores_voided_lines`.
- Don't mock the class under test. Mock only network and clock boundaries.
