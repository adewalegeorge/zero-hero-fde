# Python services

- Python 3.11, formatted with `black`, typed with `mypy --strict`.
- Use `structlog` for logging. Never log request bodies; they contain customer
  addresses.
