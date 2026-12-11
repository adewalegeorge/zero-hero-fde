---
paths:
  - "services/*/api/**/*.py"
  - "services/*/openapi.{yaml,yml}"
---

# API conventions

- Every endpoint returns errors as `{"error": {"code": ..., "message": ...}}`.
- Version breaking changes under a new path prefix, such as `/v2/`.
